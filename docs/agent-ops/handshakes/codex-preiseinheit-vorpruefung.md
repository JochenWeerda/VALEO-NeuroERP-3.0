# Preiseinheit vor der Umstellung prüfen

Stand 13.12.2026 für PR #338 bei f327e5a einschließlich #340. Die Migration ersetzt
einheit_preiseinheit durch preiseinheit_abweichend. Ein UPDATE mit mehreren aktiven
Treffern kann ein beliebiges Kürzel auswählen. Ohne Treffer geht der Freitext beim
Entfernen der Spalte verloren. Die Vorprüfung ändert weder Daten noch Migration.

## Durchführung auf dem Altschema

1. Im autorisierten Lesekontext eines Mandanten die bestehende Sitzungsvariable
   `app.tenant_id` und die Sichtbarkeit aller Artikel und aktiven Einheiten prüfen.
   Keine Rollenänderung, kein Ausschalten der Zeilenfilter. Für Agenten gilt
   `PGAPPNAME=agent:codex-preiseinheit`.
2. In einer schreibgeschützten Transaktion das [SQL](../../../scripts/sql/preiseinheit_vorpruefung.sql)
   ausführen. In psql vom Projektverzeichnis aus mit
   `\i scripts/sql/preiseinheit_vorpruefung.sql`. Die Abfrage liefert nur Zählwerte.
3. Je Mandant die Gesamtzahl mit dem autorisierten Artikelbestand abgleichen.
   Eine fehlende Ergebniszeile bedeutet fehlenden Kontext oder keinen sichtbaren
   Bestand und belegt keine erfolgreiche Prüfung. Teilansichten genügen ebenfalls nicht.
4. Bei unbekannten oder mehrdeutigen Angaben vor Entfernung der Spalte eine eindeutige
   Zuordnung oder verlustfreie Sicherung abstimmen. Leere Texte separat bewerten.
   Keine Rohwerte, Kunden- oder Mandantenkennungen ins Workboard übernehmen.

Die fünf Kategorien summieren sich zur Gesamtzahl. `ohne_angabe` zählt NULL,
`leertext` reine Leerzeichen einschließlich Tabs. `eindeutig` bedeutet genau einen
aktiven Treffer nach den Aliasregeln, keine fachliche Bestätigung der Einheit.
`unbekannt` umfasst auch ausschließlich inaktive oder mandantenfremde Treffer.
`mehrdeutig` erfasst etwa aktive Kürzel kg und KG im selben Mandanten.
Bei Änderungen der Migration die Normalisierung erneut vergleichen und unmittelbar
vor einem abgestimmten Wechsel neu prüfen. Die Abfrage sperrt keine Artikel.

## Nachweis und Grenze

Der Fall `test_aliase_mehrdeutigkeit_und_mandantengrenze` in
[tests/test_preiseinheit_vorpruefung.py](../../../tests/test_preiseinheit_vorpruefung.py)
nutzt `bericht(require_db)` mit synthetischen VALUES in einer Lesetransaktion.
Er prüft die Auswertung und Mandantentrennung, keine realen Bestände oder RLS-Policies.
Eine Freigabe für #338 oder eine Migration ist damit nicht verbunden.
