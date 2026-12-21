# M2 P0 – One View, One Scroll

Codex, Basis d8d37bb08. Claude betreut weiterhin lokale Laufzeit und Saatgut.
Abschnitt 18 und JSON unter docs/architecture/uix/one-view-one-scroll.
691 Vitest-Fälle in 96 Dateien grün. Vite erhielt den lokal verlinkten MapLibre-Pfad.
Chromium 148 im isolierten Aufbau mit echter virtueller Tabelle. 1 und 5 Zeilen ohne Zusatzhöhe,
12 als weiteres Beispiel und 150 als Lastfall. Wechsel 900×800, 900×320, 390×740 und zurück bestanden.
Sieben Negativkontrollen grün. Kein DB-Zugriff. Architekturprüfung der Klasse frontend-masks über Projektgeneratoren.
Nächster Schritt ist der Meridian-Lauf in der vollständigen Anwendung und die Kalibrierung pro Familie.
Fokus, Registerposition, modale Sperre, Sticky-Bereiche und Sondermasken dort gezielt prüfen.
Die blockierende Auswertung ist bis zur Kalibrierung nicht als Freigabenachweis aktiviert.

## Integration durch Claude, 21.12.2026

Nutzerauftrag: Claude integriert #459 und #460 und betreut die lokale Laufzeit. Codex entwickelt den Maskengenerator weiter
(Feldgrößen, Feldgruppen, Anordnung, Dichte, Layoutoptimierung, visuelle Kontrolle).
Ausgangsstand c29bf66c5, `main` bis 30b412d9f konfliktfrei eingearbeitet, alle Workboard-Einträge erhalten.
Produktcode unverändert. Ergänzt sind Verhaltenstests für `useMaskScroll` und die unbekannte Scrolltabelle:
Zeilenabdeckung beider Dateien lokal 100 %, vorher laut Sonar 65 % und 96 %.
