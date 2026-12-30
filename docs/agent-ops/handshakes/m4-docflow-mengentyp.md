# M4 Belegumwandlung · 30.12.2026

Der Studio-Aufruf konnte true und false als 1 und 0 an die Belegumwandlung weitergeben. Die gemeinsame Pydantic-Prüfung lehnt Wahrheitswerte vor der Zahlenumwandlung pro Position ab. Das gilt auch für das Hinzufügen einer Quelle zum Sammelbeleg. Numerische Null, Ganzzahlen und bisher zulässige Dezimaltexte bleiben gültig.

Vor der Korrektur vier fehlgeschlagene Fälle. Danach 25 isolierte Tests aus test_beleg_teilmengen_adapter.py und test_docflow_convert_mengen_unit.py bestanden. Der Adaptertest prüft, dass das Umwandlungskommando bei ungültiger Eingabe nicht ausgeführt wird. Kein Datenbankzugriff. Nächster Schritt ist der Abgleich der CI einschließlich der PostgreSQL-Tests vor dem Review.

## Sammelbeleg und Wiederholung

Der Dienst bildet für fehlende Mengen und eine leere Zuordnung denselben Idempotenzinhalt, behandelt aber nur fehlende Mengen als volle Restmenge. Deshalb weist die API bei der Quellübernahme eine explizit leere Zuordnung vor dem Zugriff auf den Wiederholungsspeicher ab. Weglassen und null bleiben zulässig. Die einfache Umwandlung behält ihren bisherigen Vertrag.

Vorher 1 Fehler und 45 bestandene Tests, danach 46 bestanden (Adapter, convert_mengen_unit, docflow_service_unit, isoliert ohne Datenbank). Der neue Test prüft die Eingabegrenze. Ein echter Wiederholungsversuch gegen den Prüfstand und das unabhängige Review stehen noch aus.
