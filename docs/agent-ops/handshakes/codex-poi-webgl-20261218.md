# CRM – WebGL im Vite-Build am 18.12.2026

PR 418 nach elf grünen Prüfungen in main 40849d39. Beim isolierten
Produktionsbuild der Vorschau fehlte assets/maplibre-gl-worker.mjs.
Vite bündelt den Worker jetzt explizit und MapLibre erhält vor der ersten
Karte die erzeugte URL.

In packages/frontend-web mit installiertem Playwright Chromium ausführen
`node scripts/check-poi-webgl.mjs`. Alternativ CHROMIUM_PATH setzen.
Vor der Korrektur fehlte der Worker, danach bestand der Browser-Test
mit zwei gleichnamigen Ebenen, Einwilligung, Filter, Klartext-Popup und
Löschen. 47 Vitest-Fälle bestanden. Synthetische KML, Raster lokal simuliert.
Nächster Schritt ist der Test im vollständigen CRM mit realen Rasterkacheln.

## Sonar-Nachprüfung für PR 420

S6759 betraf die Parameter von PoiMap. Die Ebenenliste und ihre Bindung
sind jetzt schreibgeschützt. Typprüfung und 47 Tests bestanden.
Der getrennte main-Job 154949984973 scheiterte beim Upload an SonarCloud.
Wiederholung angefordert. Beide CI-Ergebnisse getrennt prüfen.
