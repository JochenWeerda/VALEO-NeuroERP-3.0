# M4 – OSM-Raster im Chromium-Test

Im Frontend bestanden beide Varianten von node scripts/check-poi-webgl.mjs.
Standard lokal, mit POI_LIVE_TILE=1 genau eine echte Kachel für synthetische
Testpunkte über HTTPS_PROXY und die lokale CA. HTTP 200, PNG-Signatur,
256 × 256 und Übergabe an Chromium geprüft. Weitere Kacheln simuliert.
KML-Ebenen, GeoJSON-Wechsel und Text-Popup bestanden in beiden Varianten.
Offen bleibt die vollständige CRM-Sitzung mit sichtbarem Kartenhintergrund.
