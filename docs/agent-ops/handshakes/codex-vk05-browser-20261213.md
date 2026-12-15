# VK-05 – Browserprüfung der Mengenkontrolle

## Stand am 13.12.2026

Aufbauend auf #356 (6aa1a58af3) prüft
`playwright-tests/specs/verkauf/vk05-mengenkontrolle.spec.ts` die Einstiege
`/sales/rechnungen`, `/verkauf/rechnungen` und `/sales/rechnungen-liste`.
Die Prüfung verlangt genau einen Kundentreffer und mindestens zwei offene
Lieferscheine in einer Währung. Sie prüft Auswahl, Abwahl, Probedruck
(Dateiname, PDF-Kopf und Dateiende) und das Verwerfen der Anzeige beim
Filialwechsel. Erwartet werden ausschließlich Vorschau und PDF als POST
unter dem O2C-Pfad. Der Probedruck bezieht sich auf den gesamten Filter,
auch wenn nur ein Lieferschein markiert ist.

## Wiederholung am gemeinsamen Prüfstand

1. Frontend und API auf demselben Stand ab #356 bereitstellen. API ausschließlich
   gegen `valeo_probe`. Mit `python scripts/pruefstand_db.py --status` prüfen.
2. Bestehende Testanmeldung über `VALEO_USER_ADMIN`, `VALEO_PASS_ADMIN`,
   ggf. `VALEO_OIDC_TOKEN_URL` und `VALEO_BASE_URL` verwenden. Der angemeldete
   Mandant benötigt Lieferschein-Leserecht und Rechnungs-Bearbeitungsrecht.
3. `VK05_SEARCH` auf die eindeutige Nummer eines synthetischen Testkunden setzen,
   `VK05_START` und `VK05_END` auf ISO-Kalendertage, `VK05_BRANCH` auf 0 bis 19
   (Standard 0). Ohne Suchbegriff wird die Prüfung übersprungen.
4. `pnpm exec playwright test playwright-tests/specs/verkauf/vk05-mengenkontrolle.spec.ts --project=full --workers=1`
   ausführen. Für die Abnahme sind drei bestandene Fälle erforderlich.
   Keine Anmeldedaten, Sitzungen oder Kundenbelege als Nachweis einchecken.

## Nachweis und Grenzen

Lokal bestanden drei Chromium-Durchläufe mit isoliert eingebundener
InvoiceControl-Komponente, echtem LookupField, FastAPI-Router und PDF-Erzeugung.
Ein temporärer Testserver lieferte dieselbe Komponente auf allen drei Pfaden.
Die Testidentität und die Zeilen stammen aus der API-Testfixture mit einem
zweiten synthetischen Lieferschein. Die Kundensuche erhielt einen Testtreffer.
Dieser Vorlauf prüft weder den SPA-Router noch Keycloak oder die realen Listen.
Die angemeldete Prüfung bleibt offen. Keine Freigabe zur Sammelbuchung.
