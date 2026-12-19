# M4 – Mindesthaltbarkeitsdatum im Lager

Bestandsbewegung und Umlagerung ließen einen Datumsfehler vor der
Fehlerbehandlung durch. Der Einlagerungsvorschlag verwarf den Fehler.
Alle drei Pfade liefern jetzt HTTP 422 mit einem festen Hinweis ohne
Wiedergabe der Eingabe. Leere und fehlende Werte bleiben optional.
Die bisherige ISO-Auswertung einschließlich gültiger Schalttage bleibt erhalten.

Neun ungültige Fälle vorab rot, danach 69 isolierte Tests grün. Die
18 neuen Fälle prüfen die Endpunktfunktionen ohne Datenbankzugriff.
Nächster Schritt ist der Abgleich der Fehlermeldung im Lager-Frontend.

OpenAPI separat mit Projektversionen geprüft, 3425 Pfade aktuell. Alle übrigen datenbankfreien Prüfungen grün.
