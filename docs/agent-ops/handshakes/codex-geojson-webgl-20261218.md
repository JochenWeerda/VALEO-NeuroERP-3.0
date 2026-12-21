# M4 – GeoJSON im Browser

Chromium mit Vite-Produktionsbuild der Vorschau und lokalen Rasterantworten:
KML mit zwei Ebenen geladen, Ebene ausgeblendet und Popup geprüft. Beim
Wechsel zu GeoJSON verschwinden Karte und Popup. Nach erneutem Laden ist
der Punkt [0, 0] anklickbar. HTML-Markierungen erscheinen als Text.
Prüfung mit CHROMIUM_PATH=/tmp/chromium node scripts/check-poi-webgl.mjs
im Frontend bestanden. Vollständige CRM-Abnahme mit echten Kacheln offen.

## Befund für ADDRESS-VALUE-OBJECT

Die 21 isolierten Tests in tests/test_address_value_object.py bestehen.
Separat reproduziert: parse_address({"lat": 0, "lon": 0}) liefert für
beide Felder None. Die Aliaswahl in app/core/address.py verwirft Nullen.
Dateibesitz bei Claude respektiert. Nächster Schritt im zuständigen Paket:
zwischen fehlenden und numerischen Nullwerten unterscheiden und die
Priorität gegenüber widersprüchlichen Aliaswerten prüfen.
