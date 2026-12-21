# M4 CRM – Ebenenwechsel in Chromium

Basis 171abed9 nach #455. Im Frontend mit CHROMIUM_PATH und node scripts/check-poi-webgl.mjs geprüft.
Chromium 148 separat aus @sparticuz/chromium, keine Änderung der Projektabhängigkeiten.
Zwei gleichnamige Ebenen zeigen nach Wechsel unterschiedliche Punkte als Text. Alle ausblenden entfernt
Canvas, Popup und Details. Alle einblenden lädt bis zur erneuten Zustimmung keine neuen Kacheln.
WebGL mit synthetischen Kacheln und 38 Vitest-Fälle grün. Vite erhielt lokal den verlinkten MapLibre-Pfad.
Architekturprüfung ohne passende Klasse. Kein DB-Zugriff. Nächster Schritt ist der angemeldete Test mit
freigegebenen synthetischen Punkten auf dem CRM-Prüfstand. Port 3001 hier nicht erreichbar.
