# E-Mobility Ladeinfrastruktur-Analyse Bonn

Eine reproduzierbare Python-Pipeline zur datengetriebenen Analyse und Visualisierung von Ladeinfrastruktur-Ballungsräumen (Clustern) in Bonn auf Basis des öffentlichen Ladesäulenregisters der Bundesnetzagentur (BNetzA) – komplett ohne GIS-Software (z. B. QGIS) und ohne API-Keys.

## Vorschau

### Gesamtübersicht Bonn (Ballungsräume & Dichte-Heatmap)
![Gesamtübersicht der Ladeinfrastruktur-Ballungsräume in Bonn](outputs/Ladesäule_Bonn_2027.png)

### Detailansicht Zentrum / Beuel (Cluster, Heatmap & Einzelstandorte)
![Detailansicht Bonn Zentrum und Beuel mit DBSCAN-Clustern](outputs/Ladesäule_Bonn_Zentrale.png)

### Kartenlegende

* **Rote / orangefarbene Kreise mit Zahl (z. B. `112 LP`):** Mit **DBSCAN** erkannte Ballungsräume (Cluster) innerhalb eines `350 m`-Radius – die Zahl gibt die Summe der Ladepunkte (LP) im Cluster an.
* **Kleine runde Marker (grün / gelb / orange):** Einzelne Ladesäulen-Gruppen aus dem `MarkerCluster` – je höher die Anzahl der nahegelegenen Einträge, desto wärmer die Farbe.
* **Heatmap (blau → gelb → rot):** Gewichtete räumliche Dichte der Ladeinfrastruktur; rote Bereiche markieren die stärkste Konzentration (z. B. Bonn Zentrum / Nordstadt, Beuel, Bundesviertel). 

> **Aktuelle Kennzahlen (Beispiel-Lauf):** `633` Einträge im Stadtgebiet Bonn · `40` erkannte Cluster · DBSCAN-Parameter: `350 m` Radius / mind. `4` Ladepunkte

## Funktionen

* **Robuster BNetzA-Import:** Liest offizielle CSV- und XLSX-Exports automatisch ein (inkl. dynamischer Kopfzeilen- und Encoding-Erkennung sowie Korrektur vertauschter Koordinaten).
* **Räumliches Clustering (DBSCAN):** Erkennt reale Ballungsräume in Bonn mithilfe der Haversine-Distanz (`eps_meters=350`, `min_samples=4`).
* **Interaktive Karte (`folium`):** Exportiert eine eigenständige HTML-Karte (`outputs/bonn_ballungsraeume.html`) mit:
  * Markierten Ballungsräumen (inkl. Ladepunkt-Anzahl, Summen- und Maximalleistung)
  * Gewichteter Dichte-Heatmap
  * Einzelnen Ladesäulen im `MarkerCluster`
  * KPI-Übersicht
* **Verlässliche Basiskarten ohne API-Key:** Nutzt **Esri World Street Map** als Standard (mit Umschalter auf *Esri Light Gray* und *Esri Satellit*).

## Projektstruktur

```text
bonn_ev_charging_cluster/
├── E_Mobility_Map.py                # Hauptskript (Import, Clustering, HTML-Export)
├── README.md                        # Projektdokumentation
├── data/
│   └── raw/
│       └── Ladesaeulenregister.csv  # BNetzA-Stammregister
└── outputs/
    ├── bonn_ballungsraeume.html     # Generierte interaktive Karte
    ├── Ladesäule_Bonn_2027.png      # Gesamtübersicht
    └── Ladesäule_Bonn_Zentrale.png  # Detailansicht Zentrum / Beuel
