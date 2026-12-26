# Abnahmeblatt Verkauf (Angebot bis Rechnung)

Erzeugt mit `python scripts/domaenen_abnahme.py` aus [`verkauf.yaml`](verkauf.yaml); nicht von Hand bearbeiten.

- Reifematrix: D01; L3-Referenz: `l3-vertrieb-referenz`
- Prozesse: 10 — abgenommen 1, teilweise 9, fehlt 0; hoechste offene Luecke: P2
- Erhoben: 2026-11-23 von Cursor

## Prozessliste (L3-Referenz)

| ID | Prozess | L3 | VALEO-Maske | Rolle | Nachweis | Status |
|---|---|---|---|---|---|---|
| VK-01 | Angebot erfassen und in Auftrag umwandeln | ERFASSUNG > Verkauf > Angebot (gelber Kopf, Positionen mit Detailzeile, Summen) | `sales/angebote` (studio_versioniert)<br>`sales/angebot/neu` (studio_versioniert)<br>`sales/angebot/:id` (studio_versioniert) | VERKAUF (beleg_write); Preise nur mit Preisrecht | `tests/test_docflow_partial_conversion_postgres.py`<br>`tests/test_docflow_conversion_options_http.py`<br>`tests/test_beleg_rechte.py` | teilweise |
| VK-02 | Auftrag erfassen und bestaetigen | ERFASSUNG > Verkauf > Auftrag (F5), Kreditlimit im Kopf, LS/Rechnung direkt aus dem Auftrag | `sales/auftraege` (studio_versioniert)<br>`sales/orders/new` (studio_versioniert)<br>`sales/sales-order/:id` (studio_versioniert) | VERKAUF (beleg_write) | `tests/test_docflow_auftragsbestaetigung.py`<br>`tests/test_docflow_auftraege_uebernahme.py`<br>`tests/test_rls_domain_sales.py` | teilweise |
| VK-03 | Lieferschein erfassen, kommissionieren und ausbuchen | ERFASSUNG > Verkauf > Lieferschein (F6), Charge, Selbstabholung, "wie vorheriger LS" (F11) | `sales/lieferungen` (studio_versioniert)<br>`sales/lieferungen/neu` (studio_versioniert)<br>`sales/delivery-note/:id` (studio_versioniert)<br>`verkauf/lieferschein-erfassung` (studio_versioniert) | VERKAUF und LAGER (Lager ohne Preise) | `tests/test_lieferschein_pickliste_docflow.py`<br>`tests/test_docflow_teilmengen_statushistorie.py`<br>`tests/test_beleg_rechte.py` | teilweise |
| VK-04 | Sofort-Rechnung aus dem Lieferschein | Lieferschein > Sofort-Rechnung | `sales/rechnungen` (studio_versioniert)<br>`sales/invoices/new` (studio_versioniert)<br>`verkauf/rechnung/:id` (studio_versioniert) | VERKAUF; Buchen Sachbearbeitung, Storno Buchhaltung/Bereichsleitung | `tests/test_mcp_rechnung_aus_docflow_lieferschein.py`<br>`tests/test_docflow_teilmengen_statushistorie.py::test_teilrechnungen_aus_dem_lieferschein_bis_zur_gelieferten_menge`<br>`tests/test_beleg_aktionen.py` | teilweise |
| VK-05 | Fakturierung (Sammelrechnungslauf ueber gelieferte Lieferscheine) | ABRECHNUNG > Faktur > Verkauf (F8) — Auswahl nach Niederlassung, Zeitraum, Kunde; Aufbereiten, Kontrolle, Druck | `sales/rechnungen` (studio_versioniert)<br>`verkauf/rechnungen` (studio_versioniert)<br>`sales/rechnungen-liste` (studio_versioniert) | VERKAUF / Fakturierung | `tests/test_o2c_kette_docflow.py::test_sammelfakturierung_nimmt_gebuchte_und_abgeschlossene_lieferscheine`<br>`tests/test_o2c_kette_docflow.py::test_sammellauf_erzeugt_eine_rechnung_und_ist_idempotent`<br>`tests/test_o2c_kette_docflow.py::test_fakturierungslauf_ueber_alle_kunden_einer_niederlassung`<br>`packages/frontend-web/src/__tests__/pages/belege/invoice-run-all.test.tsx`<br>`packages/frontend-web/src/__tests__/pages/belege/invoice-control.test.tsx`<br>`tests/test_vk05_routen.py`<br>`tests/test_vk05_api.py`<br>`tests/test_vk05_auswahl.py`<br>`tests/test_vk05_kontrolldruck.py`<br>`tests/test_o2c_kette_docflow.py::test_vk05_auslieferung_teilrechnung_und_mandant`<br>`tests/test_o2c_kette_docflow.py::test_vk05_storno_und_direktrechnung` | abgenommen |
| VK-06 | Rechnungsausgangsbuch | DATEI > Hauptmodule > Rechnungsausgangsbuch (F9) — Filter, Storno anzeigen, Uebergabe Fibu, EUR/sFr | `sales/rechnungen` (studio_versioniert)<br>`verkauf/rechnungen` (studio_versioniert) | VERKAUF lesen; Buchhaltung | `tests/test_beleg_erechnung.py`<br>`tests/test_docflow_gobd.py` | teilweise |
| VK-07 | Verkaufsgutschrift | Lieferschein "Gutschrift kennzeichnen"; Rechnungsausgangsbuch Korrektur | `sales/credit-notes` (studio_versioniert)<br>`sales/credit-note-editor` (studio_versioniert) | VERKAUF; Buchen Sachbearbeitung | `tests/test_gutschrift_umsatzsteuer.py`<br>`tests/test_beleg_aktionen.py::test_die_gutschrift_mit_bezugsrechnung_bucht_die_sachbearbeitung` | teilweise |
| VK-08 | Storno von Rechnung und Lieferung | Rechnungsausgangsbuch > Stornieren; LS loeschen | `sales/lieferung-storno` (studio_versioniert, **Platzhalter**)<br>`sales/rechnungen` (studio_versioniert) | Storno gebuchter Belege nur Buchhaltung/Bereichsleitung, mit Grund | `tests/test_beleg_aktionen.py::test_storno_aus_der_maske_braucht_einen_grund_und_das_recht`<br>`tests/test_docflow_teilmengen_statushistorie.py::test_stornierte_rechnung_gibt_ihre_menge_wieder_frei`<br>`tests/test_beleg_rechte.py::test_gebuchtes_storniert_nur_buchhaltung_und_bereichsleitung` | teilweise |
| VK-09 | Kreditlimit pruefen | Auftrag/Lieferschein-Kopf Kredit-Limit | `sales/kreditlimit-pruefung` (studio_versioniert) | VERKAUF lesen | `tests/test_sales_credit.py` | teilweise |
| VK-10 | Unerledigte Auftragspositionen (Rueckstand) | Auftrag offen/teilgeliefert | `verkauf/unerledigte-auftrags-positionen` (studio_versioniert) | VERKAUF lesen | `tests/test_docflow_teilmengen_statushistorie.py::test_ein_auftrag_drei_teillieferscheine_dann_ist_schluss` | teilweise |

## Befunde je Prozess

- **VK-01 Angebot erfassen und in Auftrag umwandeln:** Angebot ist DocFlow-Beleg der Familie beleg (Variante sales_offer); Umwandlung mit Teilmengen, Wiederholung und Mandantengrenze gegen PostgreSQL/RLS geprueft, Rechte je Bereich geprueft. Im Browser nur Ladetest (playwright-tests/specs/sales/angebote-smoke.spec.ts), keine Umwandlung durch die Maske.
- **VK-02 Auftrag erfassen und bestaetigen:** Auftrag und Auftragsbestaetigung (Stand confirmed) laufen ueber DocFlow, Bestaetigen auch ueber die Maske (test_belegaktion_bestaetigen_ueber_die_maske). Kreditlimit wird geprueft (VK-09). Browser: nur Ladetest des Editors (order-flow.spec.ts).
- **VK-03 Lieferschein erfassen, kommissionieren und ausbuchen:** Teillieferscheine bis zur Auftragsmenge, Ueberlieferung abgewiesen, Lagerabgang genau einmal ueber die Pickliste, Lager sieht keine Preise. Nicht belegt: L3-Spalten zur Rueckverfolgung (Charge, Serie, Gefahrgutpunkte, Bio) in den Lieferscheinpositionen und "wie vorheriger LS".
- **VK-04 Sofort-Rechnung aus dem Lieferschein:** Rechnung entsteht als DocFlow-Folgebeleg aus dem Lieferschein (Maske und MCP denselben Weg), Teilrechnungen bis zur gelieferten Menge, Folgebeleg genau einmal. Browserkette fehlt.
- **VK-05 Fakturierung (Sammelrechnungslauf ueber gelieferte Lieferscheine):** Stand 13.12.2026: O2CChainService.list_invoice_candidates liest abgeschlossene Lieferscheinpositionen nach Mandant, Kunde, Niederlassung und Belegdatum in Betriebszeit. Aktive Teilrechnungen belegen Mengen, stornierte geben sie frei. Eine aktive Direktrechnung zum Auftrag sperrt den Lieferweg. Auswahl ohne Reservierung. PostgreSQL-Nachweis aus PR 344 im Workboard. invoice_control_pdf verlangt Lieferschein-Leserecht und Bearbeitungsrecht fuer Verkaufsrechnungen. Der Probedruck zeigt Mengen ohne Preise nach Waehrung, Artikel und Einheit getrennt. POST /api/v1/sales/o2c/invoice-preview und invoice-control.pdf verwenden den verifizierten Mandanten und dieselben Rollen. Die Rechnungslisten nutzen die Partnerauswahl der Beleganlage. Nur der ausgewaehlte Treffer liefert die Kunden-ID fuer Vorschau und PDF. Vor der Uebernahme je Kunde und Waehrung trennen und Mengen in DocFlow unter Sperre erneut pruefen (convert und quelle_uebernehmen). Browserabnahme 26.12.2026 (Rolle SALES_BEARBEITEN, Pruefstand): sales/rechnungen-liste -> Sammelfakturierung pruefen: Kunde ueber die Suche, Zeitraum, Mengen pruefen, Lieferschein auswaehlen, Auswahl erneut pruefen, Probedruck als PDF (200 application/pdf), keine API-Fehler. Gefunden und behoben: ein gebuchter Lieferschein (Warenausgang, Status posted) fehlte - die Auswahl nahm nur 'completed' (Abschluss ueber die Pickliste). Sammellauf 26.12.2026: POST /api/v1/sales/o2c/invoice-run prueft die Auswahl erneut (Versionen, offene Mengen, eine Waehrung) und erzeugt genau eine ungebuchte Rechnung - Umwandlung des ersten Lieferscheins, die weiteren per quelle_uebernehmen, je mit den offenen Mengen. Derselbe Laufschluessel liefert dieselbe Rechnung, auch nach Abbruch mittendrin (abgeleiteter Schluessel je Schritt). Veraltete Version: 409, nichts erzeugt. Browser (SALES_BEARBEITEN): Auswahl erneut pruefen -> Rechnung erzeugen -> SIV-2026-000001 (450,00 EUR netto, ungebucht, ein Lieferschein verknuepft) -> Rechnung oeffnen. Fakturierungslauf 26.12.2026 (L3 F8): POST /api/v1/sales/o2c/invoice-run-all/overview bereitet alle Kunden einer Niederlassung und eines Zeitraums auf (je Kunde und Waehrung die offenen Lieferscheine mit Versionen, nur lesend, hoechstens 5000 Positionen); POST /api/v1/sales/o2c/invoice-run-all rechnet genau diese Liste ab - je Gruppe ein idempotenter Einzellauf, abgelehnte Kunden stehen mit Grund im Ergebnis und halten die anderen nicht auf. Browser (SALES_BEARBEITEN): Fakturierungslauf -> Aufbereiten (zwei Kunden) -> Lauf starten -> SIV-2026-000002 (315,00 EUR) und SIV-2026-000003 (540,00 EUR), beide ungebucht.
- **VK-06 Rechnungsausgangsbuch:** Rechnungsliste ist die Belegliste der Familie (beleg-liste/sales-invoice). XRechnung aus dem gebuchten Beleg ins GoBD-Archiv geprueft. Nicht belegt: Spalten Fibu-Uebergabe, Storno-Filter und Summen je Waehrung wie im L3-Ausgangsbuch.
- **VK-07 Verkaufsgutschrift:** Umsatzsteuer je Position ueber Steuerschluessel, Erloes netto, Forderung brutto, Reverse Charge nicht automatisch, doppelte Nummer abgewiesen; MCP-Trockenlauf schreibt nichts. Browserkette fehlt.
- **VK-08 Storno von Rechnung und Lieferung:** Storno aus der Belegmaske verlangt Grund und Recht, stornierte Rechnung gibt die Menge frei, Statushistorie unveraenderlich. Die Route sales/lieferung-storno ist gesondert zu pruefen (siehe Maskenabnahme).
- **VK-09 Kreditlimit pruefen:** Pruefregel rein getestet (kein Limit, Warnung ab 80 %, Sperre ab 100 %, verfuegbarer Rahmen). Nicht belegt: Wirkung der Sperre beim Freigeben eines Auftrags gegen die Datenbank.
- **VK-10 Unerledigte Auftragspositionen (Rueckstand):** Restmengen je Position fuehrt DocFlow (Teillieferscheine bis zur Auftragsmenge). Die Rueckstandsliste ist eine generische Platzhaltermaske und zeigt weder Auftrag, Artikel noch Restmenge.

## Luecken

| Prio | Prozess | Luecke | Eintrag |
|---|---|---|---|
| P2 | VK-01 | Browserkette Angebot > Auftrag durch die Belegmaske mit echtem Backend fehlt | — |
| P2 | VK-02 | Browserkette Auftrag erfassen > bestaetigen > Lieferschein durch die Belegmaske fehlt | — |
| P2 | VK-03 | Agrarspalten der Lieferscheinposition (Charge, Gefahrgut, Bio/Nachhaltigkeit) gegen L3 nicht abgeglichen | — |
| P2 | VK-04 | Browserkette Lieferschein > Rechnung buchen durch die Belegmaske fehlt | — |
| P2 | VK-06 | Ausgangsbuch-Sicht mit Fibu-Uebergabestatus, Storno-Filter und Summen je Waehrung nicht belegt | — |
| P2 | VK-07 | Browserkette Gutschrift mit Bezugsrechnung durch die Belegmaske fehlt | — |
| P2 | VK-08 | Maske sales/lieferung-storno gegen den Storno-Weg der Belegmaske abgleichen oder entfernen | — |
| P2 | VK-09 | Kreditlimitsperre beim Freigeben eines Auftrags als Integrationstest gegen PostgreSQL fehlt | — |
| P2 | VK-10 | Rueckstandsliste als echte Liste offener Auftragspositionen mit Restmenge aus DocFlow, mit Integrationstest | — |
| P3 | VK-03 | Funktion "wie vorheriger Lieferschein" (L3 F11) nicht vorhanden oder nicht belegt | — |

## Maskenabnahme (maschinell)

Bereiche im Inventar: sales, verkauf, vertrieb. Routen: 51 — studio_versioniert 51.

Generische Platzhaltermasken (nur Kennung/Name/Status/Datum, nur Export): 7:

- `sales/auftrag-lieferschein-abgleich` — Auftrag lieferschein abgleich
- `sales/auftragskette` — Auftragskette
- `sales/kalkulationen/neu` — Kalkulation
- `sales/lieferung-storno` — Lieferung storno
- `verkauf/betriebs-auftraege` — Betriebs auftraege
- `verkauf/kommissions-auftraege` — Kommissions auftraege
- `vertrieb/kundenumsatz` — Kundenumsatz

Aktionen der Domaenenmasken: 119, davon serverwirksam 66; ohne CLI 0; nicht verfuegbar 0; nicht deklariert 0.

## Demo- und Festwerte (Stichwortsuche in den Seitenquellen)

Keine Treffer.

## Rollen

Schreibwege ohne erkennbare Rollenpruefung systemweit: 0 (`python scripts/check_write_routes_roles.py --check`). Die Rolle je Prozess steht in der Prozessliste; sie ist am Endpunkt gelesen, nicht nur an der Navigation.
