<img width="1916" height="1030" alt="Ladesäule_Bonn_Zentrale" src="https://github.com/user-attachments/assets/bce91933-5174-43b9-a7f5-2f4c3c83c51c" /># E-Mobility Ladeinfrastruktur-Analyse Bonn

Eine reproduzierbare Python-Pipeline zur datengetriebenen Analyse und Visualisierung von Ladeinfrastruktur-Ballungsräumen (Clustern) in Bonn auf Basis des öffentlichen Ladesäulenregisters der Bundesnetzagentur (BNetzA) – komplett ohne GIS-Software (z. B. QGIS) und ohne API-Keys.

## Vorschau

### Gesamtübersicht Bonn (Ballungsräume & Dichte-Heatmap)
![Gesamtübersicht der Ladeinfrastruktur-Ballungsräume in Bonn]!(<img width="1916" height="1030" alt="Ladesäule_Bonn_Zentrale" src="https://github.com/user-attachments/assets/8a966f39-bcfa-4595-b824-0039cf61e98c" />)



### Detailansicht Zentrum / Beuel (Cluster, Heatmap & Einzelstandorte)
![Detailansicht Bonn Zentrum und Beuel mit DBSCAN-Clustern](<img width="1891" height="1026" alt="Ladesäule_Bonn_2027" src="https://github.com/user-attachments/assets/e68a7155-a0ef-446b-9d7c-0a51a7321398" />)


> **Aktuelle Kennzahlen (Beispiel-Lauf):** `633` Einträge im Stadtgebiet Bonn · `40` erkannte Cluster · DBSCAN-Parameter: `350 m` Radius / mind. `4` Ladepunkte[cite: 1, 2]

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
E-Mobility/
├── E_Mobility_Map.py                # Hauptskript (Import, Clustering, HTML-Export)
├── requirements.txt                 # Python-Abhängigkeiten
├── docs/
│   ├── Ladesäule_Bonn_2027.jpg      # Gesamtübersicht
│   └── Ladesäule_Bonn_Zentrale.jpg  # Detailansicht Zentrum / Beuel
├── data/
│   └── raw/                         # BNetzA-Stammregister (nicht im Repo enthalten)
└── outputs/
    └── bonn_ballungsraeume.html     # Generierte Karte
