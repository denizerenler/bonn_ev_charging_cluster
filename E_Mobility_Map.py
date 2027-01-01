from __future__ import annotations

import html
from pathlib import Path

import folium
from folium.plugins import HeatMap, MarkerCluster
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

EARTH_RADIUS_M = 6_371_000.0
BONN_BOUNDS = (50.61, 50.80, 6.96, 7.25)  # (lat_min, lat_max, lon_min, lon_max)


def _find_col(columns: list[str], candidates: list[str]) -> str | None:
    lower_map = {str(c).lower().strip(): c for c in columns}
    for cand in candidates:
        key = cand.lower().strip()
        if key in lower_map:
            return lower_map[key]
    for c in columns:
        cl = str(c).lower()
        if any(cand.lower() in cl for cand in candidates):
            return c
    return None


def _parse_float_series(s: pd.Series) -> pd.Series:
    cleaned = (
        s.astype(str)
        .str.replace("\u00a0", "", regex=False)
        .str.replace(",", ".", regex=False)
        .str.extract(r"(-?\d+(?:\.\d+)?)", expand=False)
    )
    return pd.to_numeric(cleaned, errors="coerce")


def _detect_header_row_csv(path: Path, encoding: str, sep: str, max_scan: int = 25) -> int:
    with path.open("r", encoding=encoding, errors="replace") as f:
        for idx in range(max_scan):
            line = f.readline()
            if not line:
                break
            low = line.lower()
            if ("breitengrad" in low and "längengrad" in low) or (
                "latitude" in low and "longitude" in low
            ):
                return idx
    return 0


def _read_bnetza_table(register_path: Path) -> pd.DataFrame:
    suffix = register_path.suffix.lower()
    if suffix in {".csv", ".txt"}:
        last_err: Exception | None = None
        for encoding in ("utf-8-sig", "cp1252", "latin-1"):
            for sep in (";", ",", "\t"):
                try:
                    header_row = _detect_header_row_csv(register_path, encoding, sep)
                    df = pd.read_csv(
                        register_path,
                        sep=sep,
                        encoding=encoding,
                        skiprows=header_row,
                        low_memory=False,
                    )
                    cols_low = " ".join(str(c).lower() for c in df.columns)
                    if len(df.columns) > 1 and (
                        "breitengrad" in cols_low
                        or "längengrad" in cols_low
                        or "latitude" in cols_low
                        or "postleitzahl" in cols_low
                    ):
                        return df
                except Exception as exc:
                    last_err = exc
        raise RuntimeError(f"CSV konnte nicht geparst werden: {last_err}")

    if suffix in {".xlsx", ".xls"}:
        for skip in (0, 9, 10, 11):
            df = pd.read_excel(register_path, skiprows=skip)
            cols_low = " ".join(str(c).lower() for c in df.columns)
            if "breitengrad" in cols_low or "latitude" in cols_low:
                return df
        return pd.read_excel(register_path)

    raise ValueError(f"Nicht unterstütztes Format: {suffix}")


def load_bnetza_bonn(register_path: Path) -> pd.DataFrame:
    df = _read_bnetza_table(register_path)
    cols = [str(c) for c in df.columns]
    df.columns = cols

    col_lat = _find_col(cols, ["Breitengrad", "lat", "latitude"])
    col_lon = _find_col(cols, ["Längengrad", "Laengengrad", "lon", "longitude"])
    col_ort = _find_col(cols, ["Ort", "Stadt", "Gemeinde"])
    col_plz = _find_col(cols, ["Postleitzahl", "PLZ"])
    col_kw = _find_col(cols, ["Nennleistung Ladeeinrichtung", "Nennleistung", "kw"])
    col_betreiber = _find_col(cols, ["Betreiber", "Operator"])

    if not col_lat or not col_lon:
        raise KeyError(f"Koordinatenspalten nicht gefunden. Vorhanden: {cols[:15]}")

    ort_series = (
        df[col_ort].fillna("Bonn").astype(str).str.strip()
        if col_ort
        else pd.Series("Bonn", index=df.index)
    )
    plz_series = (
        df[col_plz].astype(str).str.extract(r"(\d{5})", expand=False).fillna("")
        if col_plz
        else pd.Series("", index=df.index)
    )
    betreiber_series = (
        df[col_betreiber].fillna("k. A.").astype(str).str.strip()
        if col_betreiber
        else pd.Series("k. A.", index=df.index)
    )
    kw_series = (
        _parse_float_series(df[col_kw]).fillna(0.0)
        if col_kw
        else pd.Series(0.0, index=df.index)
    )

    out = pd.DataFrame(
        {
            "lat": _parse_float_series(df[col_lat]),
            "lon": _parse_float_series(df[col_lon]),
            "ort": ort_series,
            "plz": plz_series,
            "kw": kw_series,
            "betreiber": betreiber_series,
        }
    ).dropna(subset=["lat", "lon"])

    swapped = out["lat"].between(6.96, 7.25) & out["lon"].between(50.61, 50.80)
    if swapped.any():
        out.loc[swapped, ["lat", "lon"]] = out.loc[swapped, ["lon", "lat"]].to_numpy()

    plz_num = pd.to_numeric(out["plz"], errors="coerce")
    is_bonn_plz = plz_num.between(53111, 53229, inclusive="both")
    is_bonn_ort = out["ort"].str.lower().str.contains("bonn", na=False)

    lat_min, lat_max, lon_min, lon_max = BONN_BOUNDS
    in_bbox = out["lat"].between(lat_min, lat_max) & out["lon"].between(lon_min, lon_max)

    return out[(is_bonn_plz | is_bonn_ort) & in_bbox].reset_index(drop=True)


def detect_ballungsraeume(
    df: pd.DataFrame,
    eps_meters: float = 350.0,
    min_samples: int = 4,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if df.empty:
        df_empty = df.copy()
        df_empty["cluster_id"] = pd.Series(dtype=int)
        return df_empty, pd.DataFrame(
            columns=["cluster_id", "lat", "lon", "punkte", "sum_kw", "max_kw", "radius_m"]
        )

    coords_rad = np.radians(df[["lat", "lon"]].to_numpy())
    eps_rad = eps_meters / EARTH_RADIUS_M

    labels = DBSCAN(
        eps=eps_rad, min_samples=min_samples, metric="haversine"
    ).fit_predict(coords_rad)
    df_clustered = df.copy()
    df_clustered["cluster_id"] = labels

    clusters = (
        df_clustered[df_clustered["cluster_id"] >= 0]
        .groupby("cluster_id", as_index=False)
        .agg(
            lat=("lat", "mean"),
            lon=("lon", "mean"),
            punkte=("lat", "count"),
            sum_kw=("kw", "sum"),
            max_kw=("kw", "max"),
        )
        .sort_values("punkte", ascending=False)
        .reset_index(drop=True)
    )

    if clusters.empty:
        clusters["radius_m"] = pd.Series(dtype=float)
        return df_clustered, clusters

    radii: list[float] = []
    for _, row in clusters.iterrows():
        cid = int(row["cluster_id"])
        members = (
            df_clustered[df_clustered["cluster_id"] == cid][["lat", "lon"]].to_numpy()
        )
        lat1, lon1 = np.radians(row["lat"]), np.radians(row["lon"])
        lat2, lon2 = np.radians(members[:, 0]), np.radians(members[:, 1])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = (
            np.sin(dlat / 2) ** 2
            + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
        )
        dists = 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
        radii.append(max(float(dists.max()) + 60.0, 180.0))

    clusters["radius_m"] = radii
    return df_clustered, clusters


def _resolve_register_path(register_path: str) -> Path:
    src = Path(register_path)
    if src.exists():
        return src
    raw_dir = src.parent
    if raw_dir.exists():
        candidates = sorted(
            [
                p
                for p in list(raw_dir.glob("*.csv")) + list(raw_dir.glob("*.xlsx"))
                if not p.name.startswith("~$")
            ],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if candidates:
            print(f"Hinweis: '{src}' nicht gefunden, nutze '{candidates[0]}'.")
            return candidates[0]
    raise FileNotFoundError(
        f"Stammregister nicht gefunden unter '{src}'. Bitte BNetzA-CSV/XLSX in '{raw_dir}' ablegen."
    )


def _add_base_layers(m: folium.Map) -> None:
    """Setzt Esri als verlässliche Standard-Basiskarte (ohne API-Key)."""
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri",
        name="Esri World Street Map (Standard)",
        overlay=False,
        control=True,
        show=True,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri",
        name="Esri Light Gray (ruhig für Cluster)",
        overlay=False,
        control=True,
        show=False,
    ).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri",
        name="Esri Satellit (World Imagery)",
        overlay=False,
        control=True,
        show=False,
    ).add_to(m)

def build_bonn_cluster_map(
    register_path: str = "data/raw/Ladesaeulenregister.csv",
    output_html: str = "outputs/bonn_ballungsraeume.html",
    eps_meters: float = 350.0,
    min_samples: int = 4,
) -> Path:
    src = _resolve_register_path(register_path)
    bonn_df = load_bnetza_bonn(src)
    clustered_df, clusters = detect_ballungsraeume(
        bonn_df, eps_meters=eps_meters, min_samples=min_samples
    )

    center = (
        [float(bonn_df["lat"].mean()), float(bonn_df["lon"].mean())]
        if not bonn_df.empty
        else [50.7374, 7.0982]
    )
    # tiles=None verhindert doppelte Standard-Tiles, damit _add_base_layers sauber greift
    m = folium.Map(location=center, zoom_start=12, tiles=None, control_scale=True)
    _add_base_layers(m)

    # Layer 1: Ballungsräume (DBSCAN-Cluster)
    cluster_layer = folium.FeatureGroup(name="Ballungsräume (Cluster)", show=True)
    for _, c in clusters.iterrows():
        cid = int(c["cluster_id"])
        punkte = int(c["punkte"])
        sum_kw = float(c["sum_kw"])
        max_kw = float(c["max_kw"])
        is_hpc_focus = max_kw >= 150.0
        color = "#dc2626" if is_hpc_focus else "#d97706"
        popup_html = (
            f"<b>Ballungsraum #{cid}</b><br>"
            f"Ladepunkte: <b>{punkte}</b><br>"
            f"Summenleistung: <b>{sum_kw:.0f} kW</b><br>"
            f"Max. Säule: {max_kw:.0f} kW"
        )
        folium.Circle(
            location=[float(c["lat"]), float(c["lon"])],
            radius=float(c["radius_m"]),
            color=color,
            weight=2.5,
            fill=True,
            fill_opacity=0.18,
            popup=popup_html,
            tooltip=f"Cluster #{cid} ({punkte} LP)",
        ).add_to(cluster_layer)

        folium.Marker(
            location=[float(c["lat"]), float(c["lon"])],
            icon=folium.DivIcon(
                icon_size=(54, 24),
                icon_anchor=(27, 12),
                html=(
                    f'<div style="background:{color};color:#fff;font-weight:700;'
                    f"font-size:12px;padding:3px 7px;border-radius:999px;"
                    f'text-align:center;box-shadow:0 2px 6px rgba(0,0,0,.3);">{punkte} LP</div>'
                ),
            ),
            popup=popup_html,
        ).add_to(cluster_layer)
    cluster_layer.add_to(m)

    # Layer 2: Heatmap
    if not bonn_df.empty:
        weights = np.clip(bonn_df["kw"].to_numpy() / 150.0, 0.2, 3.0)
        heat_points = np.column_stack(
            [bonn_df["lat"].to_numpy(), bonn_df["lon"].to_numpy(), weights]
        ).tolist()
        HeatMap(heat_points, name="Dichte-Heatmap", radius=28, blur=20).add_to(m)

    # Layer 3: Einzelne Ladesäulen aus dem Stammregister
    station_layer = folium.FeatureGroup(name="Einzelne Ladesäulen (BNetzA)", show=False)
    mc = MarkerCluster().add_to(station_layer)
    for _, row in clustered_df.iterrows():
        kw = float(row["kw"])
        betreiber_esc = html.escape(str(row["betreiber"]))
        plz_esc = html.escape(str(row["plz"]))
        folium.CircleMarker(
            location=[float(row["lat"]), float(row["lon"])],
            radius=5 if kw < 150.0 else 7,
            color="#0f766e" if kw >= 150.0 else "#2563eb",
            fill=True,
            fill_opacity=0.8,
            popup=f"<b>{betreiber_esc}</b><br>{kw:.0f} kW · PLZ {plz_esc}",
        ).add_to(mc)
    station_layer.add_to(m)

    # KPI-Box
    kpi_html = f"""
    <div style="
        position: fixed; top: 16px; left: 16px; z-index: 9999;
        width: 255px; background: rgba(15, 23, 42, 0.92); color: #f8fafc;
        padding: 14px 16px; border-radius: 10px; font-family: system-ui, sans-serif;
        box-shadow: 0 8px 24px rgba(0,0,0,0.25); font-size: 13px;
    ">
      <div style="font-weight:700;font-size:14px;margin-bottom:6px;">Bonn · Ballungsräume</div>
      <div>Einträge (Bonn): <b>{len(bonn_df)}</b></div>
      <div>Erkannte Cluster: <b>{len(clusters)}</b></div>
      <div>Parameter: <b>{eps_meters:.0f} m / min {min_samples} LP</b></div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(kpi_html))
    folium.LayerControl(collapsed=False).add_to(m)

    out_path = Path(output_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    m.save(str(out_path))
    return out_path


if __name__ == "__main__":
    result = build_bonn_cluster_map()
    print(f"Karte gespeichert: {result}")
