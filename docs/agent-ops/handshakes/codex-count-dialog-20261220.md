# M4 LG-07 – Inventurpositionen

Basis d779cf25 nach PR #453. Der React-Test prüft die GET-Adresse und zwei Zeilen
mit Charge, Nullbestand, negativer Differenz, Dezimalkomma und unterschiedlichen Lagereinheiten.
Die Antwort ist simuliert. Kein Nachweis einer Buchung oder angemeldeten Sitzung.
14 Lesedialog- und 38 POI-Tests bestanden. Für MapLibre war der verlinkte Paketpfad lokal in Vite freigegeben.
ESLint grün. Architekturprüfung ohne zugeordnete Klasse, DB-Gates über CI.
Nächster Schritt ist der Abgleich der Erfassungsmaske mit dem Zählblattvertrag für LG-07.
CRM-Probe bleibt offen, da Port 3001 und Chromium hier fehlen.
