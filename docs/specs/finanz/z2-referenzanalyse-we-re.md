# Z2b–Z2d: Referenzanalyse, WE/RE und Umsetzungsplan

Stand 08.12.2026 · ergänzt `zahlungsverkehr-bestand-gap.md` (keine zweite Roadmap) und `op-schreiber-z2.md`.

## 1. Ausgangslage

| Stand | Inhalt |
|---|---|
| main | Z1 (#315), Zahlungsbuchung/Geldtransit (#312), Z3 Bankabgleich bucht (#316), Z2a Auszifferung/Zahlungsmeldung (#318) |
| #319 (Z2b) | Dauerauftrag → Rechnungsentwurf, WF-Trigger-OP-Aktionen entfernt, Memo-Verrechnung ohne OP-Minderung, OP-Schreiber-Ratsche. **Strecke herausgenommen** (Nutzervorgabe 08.12.: eine entstandene Verpflichtung darf nicht verschwinden) |
| Strecke heute | eigene Tabelle `public.streckengeschaefte` neben Docflow; Abschluss legt einen Kreditoren-OP **ohne** Hauptbuchbuchung an |
| Docflow Einkauf | Kette `purchase_order → goods_receipt → purchase_invoice` vorhanden; `purchase_invoice` bucht (Aufwand/Vorsteuer an Kreditor) und legt den OP an |
| Nicht fakturiert | Verkaufsseite: Projektion „nicht fakturierter Lieferschein“ in der Kontroll-Arbeitsliste. **Einkaufsseite: nichts** – keine WE/RE-Buchung, keine Liste „geliefert, nicht berechnet“ |

## 2. Referenzen und Lizenzen (Quellen geprüft 08.12.2026, Sparse-Checkout, nur gelesen)

Alle geprüften Referenzen stehen unter Copyleft. VALEO ist MIT – **keine Code-, Test- oder Datenübernahme**, nur
öffentlich dokumentierte Konzepte, unabhängig implementiert. Keine Fremdkomponente wird eingebunden; das
Third-Party-Register bleibt daher unverändert.

| Fremdrepository (Commit) | Modul | Funktion | Lizenz | VALEO-Entsprechung | Entscheidung |
|---|---|---|---|---|---|
| frappe/erpnext (0fdbc90) | `stock/doctype/purchase_receipt/services/gl_composer.py` | Wareneingang bucht Bestand an *Stock Received But Not Billed* | GPL-3.0 | Docflow `goods_receipt` | Architekturreferenz (WE/RE) |
| frappe/erpnext | `accounts/doctype/purchase_invoice/services/gl_composer.py` | Rechnung löst SRBNB gegen Kreditor auf, Preisdifferenz separat | GPL-3.0 | `finance_eingangsrechnung_buchung` | Architekturreferenz |
| frappe/erpnext | `buying/.../purchase_order/services/drop_ship.py` | Strecke: `delivered_by_supplier`, kein Wareneingang, Lieferstand aus der Bestellung | GPL-3.0 | `streckengeschaefte` | Referenz – **Lücke**: ERPNext bucht bei Strecke bis zur Rechnung nichts |
| tryton (8a77b16) | `modules/sale_supply_drop_shipment` | Streckenlieferung als eigener Versand mit Lieferanten- und Kundenbewegung | GPL-3.0 | Strecke + Docflow | Architekturreferenz |
| tryton | `modules/account_stock_continental/stock.py` | Bewegung *supplier → customer* bucht **Wareneinsatz an Wareneingangskonto**, kein Bestandskonto berührt; Rechnung löst das Wareneingangskonto auf | GPL-3.0 | – | **Leitmodell für Z2d** |
| OCA/contract (9850225) | `contract`, `contract_termination`, `contract_price_revision`, `contract_line_successor`, `contract_mandate` | Verträge mit Positionen, Intervall, Pause/Kündigung, Preisrevision, Mandat | AGPL-3.0 | `dauerauftraege` | Architekturreferenz (Z2b-Folge) |
| OCA/purchase-workflow (6797c64) | `purchase_stock_picking_invoice_link` u. a. | Verknüpfung Wareneingang ↔ Rechnungszeile | AGPL-3.0 | Docflow-Kette | Architekturreferenz (Z2c) |
| OCA/account-reconcile (243dc18) | `account_reconcile_oca` | Abstimmung Bank/OP | AGPL-3.0 | Z3 | Referenz (bereits in Z3) |
| alyf-de/banking (b97ae95) | `banking` | Bankzuordnung, Skonto | GPL-3.0 | Z3/Z5 | Referenz (Z5) |

## 3. Zielmodell Strecke (Z2d) – WE/RE

Leitsatz: Die Verpflichtung entsteht mit der **bestätigten Lieferung**, nicht erst mit der Rechnung; die Vorsteuer
entsteht erst mit der ordnungsgemäßen Rechnung (§ 15 Abs. 1 Nr. 1 UStG). Strecke erzeugt **keinen** eigenen Bestand.

| Schritt | Beleg (Docflow) | Hauptbuch | OP / Sichtbarkeit |
|---|---|---|---|
| Bestellung beim Lieferanten | `purchase_order` (Streckenkennzeichen) | – | Bestellobligo |
| Verkauf an Kunden | `sales_order` | – | Auftragsbestand |
| Lieferung Lieferant → Kunde bestätigt (Wiegeschein/Liefernachweis) | Streckenlieferung (Einkauf **und** Verkauf, eine Referenz) | **Wareneinsatz an WE/RE** (netto, ohne Vorsteuer) | Liste „geliefert, nicht berechnet“ = offene WE/RE-Salden je Lieferant |
| Ausgangsrechnung | `sales_invoice` | Forderung an Erlös + USt | Debitoren-OP |
| Eingangsrechnung | `purchase_invoice` mit Bezug | **WE/RE an Kreditor**, Vorsteuer an Kreditor, Differenz (Preis/Menge/Qualität) auf Wareneinsatz | Kreditoren-OP; WE/RE-Position ausgeglichen |
| Zahlungen | Payment Engine (Z1/Z3) | wie bisher | OP ausgeziffert |
| Abschluss | – | – | Rohertrag: erwartet (Kontrakt), vorläufig (nach Lieferung), endgültig (nach beiden Rechnungen) |

Regeln: keine Doppelbuchung (Rechnung prüft offenen WE/RE-Saldo je Streckenposition); Teillieferungen und Mengeneinheiten
über `app/core/agrar_units.py`; Monats-/Jahreswechsel: WE/RE bleibt offen und erscheint im Abschluss als
„Verbindlichkeit aus Lieferung ohne Rechnung“; Storno bucht gegen.

Übergang: Bis Z2d bleibt der bisherige Strecken-OP (Altlast in der Ratsche) – er wird **in Z2d** durch die WE/RE-Buchung
ersetzt; Alt-OPs ohne Buchung gelten als Testdaten (Nutzerentscheidung 08.12.2026) und werden dabei entfernt.

## 4. Weitere Ziele

- **Z2b-Folge Daueraufträge** (Referenz OCA contract): Vorgangsart unterscheiden (Verkaufsauftrag, Lieferung,
  Ausgangsrechnung, Eingangsrechnung, Zahlung, Dauerbuchung, Lastschrift); Intervall, Saisonregel, Preisbindung oder
  aktuelle Preisfindung, Pause/Kündigung, Vorschau, **Idempotenz je Ausführungsperiode** (eindeutig
  `dauerauftrag_id + periode`), Scheduler über den Prozesskernel. Warenlieferungen erzeugen einen Auftrag/Lieferschein,
  keine endgültige Rechnung.
- **Z2c ERS und Rechnungsprüfung**: ERS erzeugt eine kanonische `purchase_invoice` als umsatzsteuerliche Gutschrift
  (§ 14 Abs. 2 S. 2 UStG, Vereinbarung, Bezeichnung „Gutschrift“), Steuerfindung inkl. § 24 UStG, bestehender
  `self_billing_buchung`-Weg; Rechnungsprüfung = Three-Way-Match (Bestellung – Wareneingang bzw. Liefernachweis –
  Rechnung) **ohne** eigene OP-Anlage.
- **OP-Integrität**: Ratsche zusätzlich datenbankseitig – Trigger protokolliert jede OP-Änderung mit Herkunft
  (`application_name`/Kommando), damit auch ORM-, Job- und Agentenwege erfasst werden; Abstimmungsbericht Hauptbuch ↔
  Personenkonten ↔ OP (nur Ausweis, keine stille Korrektur).

## 5. Abgleich mit der bestehenden Roadmap

| Vorschlag 08.12. | Bestehende Roadmap | Einordnung |
|---|---|---|
| Z2b Daueraufträge, OP-Schreibwege | Z2 | #319 + Folge-PR Daueraufträge |
| Z2c ERS, Rechnungsprüfung | Z2 (Rest) | Z2c |
| Z2d Strecke WE/RE | neu | **Z2d**, vorgezogen (fachliche Lücke) |
| Z4 Zahlungsbedingungen | Z4 | unverändert |
| Z5 Skonto | Z5 | unverändert (Kanzleifreigabe) |
| Z6 Abstimmung HB/Personenkonten/OP | – (Z6 = Lastschrift) | als **Z9** angehängt, Bericht früh (mit Z2d) |
| Z7 Agrar-E2E | Querschnitt | je Wave E2E-Tests; Gesamtlauf als **Z10** |
| Z8 Produktivfreigabe | Fahrplan M7/M8 | dort geführt |
| – | Z6 Lastschrift, Z7 Verrechnung, Z8 Stämme | bleiben |

Reihenfolge: #319 → Z2d (WE/RE, Strecke) → Z2c (ERS, Three-Way-Match) → Daueraufträge-Folge → Z4 → Z5 → Z9 → Z6–Z8.

## 6. Grundsatzentscheidungen

**Nutzerentscheidung 08.12.2026:** (a) Strecke **bucht bei bestätigter Lieferung** Wareneinsatz an WE/RE (netto, zum
Kontrakt- bzw. Bestellpreis), die Eingangsrechnung löst WE/RE auf. (b) Bisherige Strecken-OPs ohne Buchung gelten als
**Testdaten** und werden mit Z2d entfernt (wie Altbestellungen, Entscheidung 10.11.).

Offen zur Freigabe durch die Kanzlei:

1. **WE/RE-Konto** je Kontenrahmen (SKR03/SKR04) – Vorschlag nur im privaten Paket, keine Kontonummer im Repo.
2. **Bewertung der WE/RE-Position**: Kontrakt- bzw. Bestellpreis netto; Differenzen bei Rechnungseingang auf Wareneinsatz.
Bis zur Freigabe von 1–2 bucht Z2d nicht; die Liste „geliefert, nicht berechnet“ (aus bestätigten Streckenlieferungen
ohne Rechnung) ist sofort sichtbar und ersetzt den buchungslosen OP erst, wenn die Buchung freigegeben ist.

## 7. Umsetzung Z2d (Nutzerentscheidung 08.12.2026: Architekturentscheidung Z2d)

Strecke ist im Zielmodell **kein eigener Datensatz**, sondern die Docflow-Kette mit Bestellfall „Direktlieferung“:
`purchase_order` (bestellfall=direktlieferung) → `goods_receipt` als Liefernachweis → `purchase_invoice`, verkaufsseitig
`sales_order`/`sales_invoice` mit Versandart „direkt“. Die Sondertabelle `public.streckengeschaefte` samt Router und
Maske ist eine redundante Parallelstruktur und wird entfernt (Z2d-3, ADR Entwicklungsphase).

| PR | Inhalt |
|---|---|
| **Z2d-1** | Migration `we_re_20261208` (Tabelle `domain_erp.we_re_positionen`, Kontierungsrolle `we_re`); `app/finance/we_re.py` (Bewertungshierarchie, Buchung Wareneinsatz an WE/RE, Klärung); Docflow-Kommando `strecke_bestaetigen` (`POST /docflow/{id}/strecke-bestaetigen`, Beleg `completed` ohne Lagerzugang); Liste `GET /fibu/we-re/offen`; Produktivmarke `app/core/produktivmarke.py` |
| Z2d-2 | Eingangsrechnung verrechnet WE/RE (WE/RE + Differenz Wareneinsatz an Kreditor, Vorsteuer aus der zentralen Steuerfindung); kumulierte Rechnungs- gegen Liefermengen, keine Doppelverrechnung, Teil-/Sammelrechnung, Rechnung vor Lieferung, Storno |
| Z2d-3 | `streckengeschaefte` entfernen (Tabelle, Router, Maske, Navigation), buchungslose Strecken-OPs per Folgemigration mit Produktivmarke löschen, Ratschen-Altlast streichen; Abstimmungsbericht WE/RE-Nebenbuch ↔ Hauptbuchkonto; Rohertrag D5: erwartet/vorläufig/endgültig |

Bewertung (Z2d-1): verbindlicher Kontraktpreis (Preismodell fest, Kontraktzeile genau dieses Artikels, Einheit über
`agrar_units`) → Bestellpreis (Quellposition, Preiseinheit) → Preisformel (MATIF/Pool/Folge: noch nicht festgestellt →
weiter) → vorläufiger Abrechnungspreis (Lieferbeleg) → Klärung. Eine Schätzung wird nie automatisch gebildet; sie
kommt erst mit ausdrücklicher, begründeter Erfassung. Gespeichert: Preis, Quelle, Herkunft, Regelversion `WERE-2026.12`.
Nebenkosten (Fracht, Maut, Energie) und Qualitätsabschläge folgen mit Z2d-2 über die Rechnungsdifferenz bzw. eigene
Positionen der Lieferung; eine separate Frachtabrechnung wird nicht doppelt erfasst.

### Z2d-2 und unabhängiger Code-Review (08.12.2026)

| Prüfpunkt | Umsetzung |
|---|---|
| Einzeiliger Kontrakt eines anderen Artikels als Preisquelle | entfernt: Kontraktpreis nur aus der Zeile **genau dieses** Artikels; mehrdeutig = kein Kontraktpreis |
| Auflösung von Klärungen | `klaerung_aufloesen` / `POST /fibu/we-re/{id}/klaerung-aufloesen`: neu bewerten und kontieren, nur dann buchen; früherer Grund, wer, wann an der Position; zweite Auflösung abgelehnt; vorab berechnete Lieferungen löst die Rechnung |
| Historischer Stichtag | `offene_positionen(bis=…)` rechnet gebucht/verrechnet/storniert nach Journaldatum zum Stichtag – Dezember-Lieferung mit Januar-Rechnung ist zum 31.12. offen |
| Decimal bis in den Buchungsdienst | WE/RE- und Eingangsrechnungszeilen übergeben Decimal; keine Nullzeilen (Ledger-Vertrag `validate_balanced`) |
| Eindeutige Bestellreferenz | mehrere verknüpfte Bestellungen = Fehler statt `LIMIT 1` |
| Abstimmung | `abstimmung` / `GET /fibu/we-re/abstimmung?stichtag=`: Nebenbuch gegen Hauptbuch der WE/RE-Konten, Rechnungen ohne Kreditoren-OP; weist aus, korrigiert nicht |

Integrationstests (`tests/test_we_re_strecke.py`, Prüfstand, echte Dienste): Rechnung zum Lieferpreis, darüber (323 €/t)
und darunter, Qualitätsabschlag als Preisminderung, Teilrechnung + Restrechnung, doppelte Rechnung, Storno über Docflow
und erneute Buchung, Rechnung vor Lieferung, mehrere Artikel/Warengruppen und Steuersätze (7 %/19 %), fremde
Frachtrechnung, Dezember/Januar mit Stichtagsabstimmung, Klärung auflösen, widersprüchliche Bestellverknüpfung.

#### Zweiter Review (PR #321, 08.12.2026)

| Prüfpunkt | Umsetzung |
|---|---|
| Verrechnung nur nach Steuerschlüssel | positions- und kontengenau: je verrechneter Menge verlässt der **Rechnungsanteil** den Rechnungsaufwand, WE/RE wird um den WE/RE-Wert ausgeglichen, die Differenz geht auf das **Wareneinsatzkonto der Lieferung** (AGRAR-Zeilen je Position) |
| Mehrfachverrechnung im laufenden Plan | im Plan reservierte Mengen und Beträge zählen mit; Rechnungsmenge über der Liefermenge = Mengenabweichung (nicht gebucht) |
| Klärung bei Teilrechnung | erst `erledigt`, wenn die ganze Liefermenge berechnet ist; Restmenge bleibt sichtbar |
| Stichtag | Rechnungs-, Storno- und Auflösungsdatum aus den Journalen; Erledigung nach Rechnungsdatum; Kreditoren-OP-Prüfung nur für bis zum Stichtag gebuchte Rechnungen |
| Abstimmung | zusätzlich **je WE/RE-Konto und je Lieferant**; WE/RE-Buchungen ohne Positionsbezug als „nicht zugeordnet“; alle als `we_re` kontierten Konten zählen |
| Paralleltest | `tests/test_we_re_parallel.py`: zwei unabhängige, committende Verbindungen – genau eine Rechnung verrechnet, die zweite wartet auf die Zeilensperre und scheitert; eindeutiger Index unter gleichzeitigen Einfügungen |
| Sammelrechnung | Docflow `POST /docflow/{id}/quellen` (`quelle_uebernehmen`): weitere Wareneingänge (bzw. Lieferscheine) in eine ungebuchte Rechnung – gleicher Partner und Währung, Restmengen, Verknüpfung je Quelle; Belegkommando R2 |
| Journalnummer, Berechtigung | Auflösung weiterer Klärungen derselben Lieferung erhält eine fortlaufende Nummer (`WERE-<Lieferung>-K<n>`, eindeutiger Index je Mandant); der Klärungsendpunkt bucht nur mit Finanz-Schreibrecht **und** angemeldeter Person |

Offen: **Mengenabzug mit Schlussabrechnung** (Restmenge ausbuchen) folgt mit Z2c (Rechnungsprüfung).

### Z2d-3 – Oberfläche und Ablösung der Altstruktur (08.12.2026)

| PR | Inhalt |
|---|---|
| Z2d-3a (#322) | Belegmaske: „Streckenlieferung bestätigen“ statt „Einlagern“ bei Direktlieferung (Einlagern gesperrt), „Wareneingang/Lieferschein übernehmen“ (Sammelrechnung), „Preis/Menge laut Rechnung“; Liste `fibu/we-re`; E2E-Test mit Kontierung und Vier-Augen-Freigabe |
| Z2d-3b | Sondertabelle `public.streckengeschaefte`, Router `/strecke/streckengeschaefte`, Modell, Schema, Studio-Screen `strecke/streckengeschaeft`, Cockpit `disposition/strecken-disposition`, Seiten und Frontend-API entfernt; Strecke-Menü zeigt „Streckenbestellungen“ (Docflow) und „Geliefert, nicht berechnet“; Folgemigration `strecke_altstruktur_entfernen_20261208` (mit Z2d-4, da das Baseline-Gate Modulentfernung und neue Migration im selben PR nicht zulässt) löscht nur buchungslose Strecken-OPs (keine Buchung zur Rechnungsnummer) und bricht bei Produktivmarke ab; Ratschen-Altlast `strecke.py` gestrichen; Domänenabnahme KS-14/15/16/18 auf den neuen Weg |

Unverändert bleiben `strecke/disposition` und `strecke/vorlaeufige-streckengeschaefte` (lesen Touren), die
NaWaRo-Masken und die Frachttarife.

### Z2d-4 – Streckenvorgang und Rohertrag je Vorgang

**Befund:** Docflow verknüpft Verkaufsauftrag und Streckenbestellung nicht – Einkaufs- und Verkaufsseite einer Strecke
laufen getrennt (Domänenabnahme KS-14). Ohne diese Verknüpfung gibt es keinen Rohertrag je Vorgang.

**Zielbild** (Konzept ERPNext *Drop Ship*: Sales Order → Purchase Order mit `delivered_by_supplier`; Tryton
*sale_supply_drop_shipment*: ein Streckenversand verbindet Verkauf und Einkauf – beides nur Konzept):

1. Neuer Docflow-Übergang **Verkaufsauftrag → Streckenbestellung** (`sales_order → purchase_order`, Bestellfall
   Direktlieferung, Lieferanschrift = Kunde); die Strecke ist damit ein Vorgang mit beiden Seiten.
2. **Streckenlieferung bestätigen** meldet die Lieferung auch verkaufsseitig (Lieferschein ohne Lagerabgang, Versandart
   direkt) – Wiegeschein und Liefernachweis einmal für beide Seiten.
3. **Rohertrag je Vorgang** als Projektion aus Belegen und Buchungen, keine zweite Rohertragsrechnung:
   * erwartet = Auftrag − Bestellung (Kontrakt-/Bestellpreise),
   * vorläufig = Verkauf (Rechnung oder Auftrag) − WE/RE-Wert der bestätigten Lieferung,
   * endgültig = Ausgangsrechnung − Eingangsrechnung (inkl. verrechneter Differenzen, Nebenkosten, Skonto/Boni aus den
     Buchungen);
   * Sichten je Vorgang, Artikel, Kontrakt, Kunde, Lieferant; die periodische D5-Rechnung bleibt die Gesamtsicht und
     wird über dieselben Konten abgestimmt.

**Umgesetzt (Z2d-4):** Übergang `sales_order → purchase_order` (`order_to_drop_ship`): Lieferant als Eingabe,
Bestellfall Direktlieferung mit Hinweis auf den Auftrag, Lieferanschrift geerbt; Positionen mit Einkaufspreis des
Artikelstamms als Vorschlag (sonst 0 → Bewertung der Lieferung wird Klärung), Vorsteuerschlüssel des Artikels, ohne
Verkaufskontrakt; Preis der freigegebenen Streckenbestellung über „Preis/Menge“ korrigierbar. Rohertrag je Vorgang
(`app/finance/rohertrag_vorgang.py`, `GET /fibu/rohertrag-vorgaenge?gruppe=vorgang|artikel|kontrakt|kunde|lieferant`,
Studio-Liste `fibu/rohertrag-vorgaenge`); Test mit dem Beispiel der Nutzervorgabe (erwartet 625, vorläufig 625,
endgültig 550). **Z2d-5:** Die Streckenbestätigung legt in derselben Transaktion den Kundenlieferschein aus dem Auftrag an
(bestätigte Mengen, Versandart direkt, kein Lagerabgang); ist der Auftrag schon direkt berechnet, nur ein Hinweis.
Offen: Skonto/Boni (Z5),
Gruppenwahl in der Liste (heute je Vorgang; andere Gruppen über die API).

## 8. Z2c – Selbstfakturierung (ERS), Rechnungsprüfung, Mengenabzug mit Schlussabrechnung (Plan)

**Bestand (08.12.2026):**

| Struktur | Inhalt | Nutzer | Bewertung |
|---|---|---|---|
| `self_billing_docflow` + `domain_finance.self_billing_invoices` | Gutschriftsverfahren mit Docflow-`purchase_invoice` als führendem Beleg; Vereinbarung (§ 14 Abs. 2 S. 2 UStG, `require_self_billing_agreement`, Gültigkeit am Liefertag) und Steuerprofil inkl. § 24 UStG; Buchung über `self_billing_buchung` → `buche_eingangsrechnung` | Erntefreigabe, `/self-billing` | **kanonisch** |
| `/einkauf/ers` + `domain_einkauf.ers_invoices`, `ers_suppliers` | „ERS-Lauf“: eigene Rechnungstabelle, Kreditoren-OP **ohne Buchung** (Altlast der OP-Ratsche), eigene Qualifikation statt Vereinbarung | keine Maske | Parallelstruktur → entfernen |
| `/einkauf/invoice-verification` + `domain_einkauf.invoice_verification` | eigener Drei-Wege-Abgleich, Kreditoren-OP **ohne Buchung** bei Freigabe | `einkauf_kpis` (Kennzahl) | Parallelstruktur → entfernen; Kennzahl aus Docflow/Freigabe |
| `procurement_match_service.calculate_ers_credit` / `procurement_ers_credits` | Berechnungshilfe | prüfen | **entfernt 26.12.2026 (EK-07):** addierte Überlieferung (Lieferant bekommt Geld) und Rechnungsüberzahlung (Lieferant schuldet Geld) zu einer „Gutschrift“ ohne Beleg. Ersetzt durch die Rückforderung je Rechnungsposition als Docflow-`purchase_credit_memo` aus der Eingangsrechnung (`POST /procurement/match/orders/{id}/rueckforderung`), gebucht über `buche_einkaufsgutschrift`. Tabelle bleibt bis zur Folgemigration |
| Docflow-Freigabe | Abweichung Rechnung ↔ Bestellung/Wareneingang (Preis/Menge), Dublette → Vier-Augen-Freigabe (R3) | Eingangsrechnung | **kanonische Rechnungsprüfung** |

**Ziel:**

1. **ERS = Gutschriftsverfahren über Docflow**: am Wareneingang (auch Streckenlieferung) die Aktion „Gutschrift erstellen“
   → `purchase_invoice` als umsatzsteuerliche Gutschrift (Kennzeichnung „Gutschrift“, Vereinbarung zum Liefertag,
   Steuerprofil inkl. § 24 UStG), gebucht über `buche_eingangsrechnung` mit WE/RE-Verrechnung; E-Rechnung/KoSIT wo
   anwendbar; Widerspruch des Gutschriftempfängers = Storno und Neuabrechnung. Die kaufmännische Rechnungskorrektur
   bleibt die Eingangsgutschrift (`purchase_credit_memo`) – strikt getrennt.
2. **Rechnungsprüfung** = Docflow-Freigabe (Drei-Wege-Abgleich Bestellung – Wareneingang bzw. Liefernachweis –
   Rechnung, Toleranzen, Dublette, Teil-/Sammelrechnung, Bankverbindung Z1); Altwege `/einkauf/ers` und
   `/einkauf/invoice-verification` samt Tabellen entfernen (Folgemigration mit Produktivmarke), Kennzahlen aus Docflow.
3. **Mengenabzug mit Schlussabrechnung**: Kennzeichen „Schlussrechnung zur Lieferung“ an der Eingangsrechnung/Gutschrift;
   die nicht berechnete Restmenge der WE/RE-Position (Feuchte, Besatz, Gewichtsdifferenz) wird mit der Buchung
   ausgeglichen – WE/RE an Wareneinsatz der Lieferung, Position `verrechnet`; Abzüge nachvollziehbar an der Position.
4. Ratsche: `ers_settlement.py` und `purchase_invoice_verification.py` aus `OFFEN_Z2C` – danach ist die Altlastenliste leer.
   Stand 26.12.2026: `ers_settlement.py` (Weg `/einkauf/ers`) entfernt, aus `OFFEN_Z2C` gestrichen; die Tabellen
   `ers_invoices`/`ers_suppliers` bleiben bis zur Folgemigration. Ebenfalls 26.12.2026:
   `purchase_invoice_verification.py` (Weg `/einkauf/invoice-verification`, legte bei der Freigabe einen Kreditoren-OP
   ohne Buchung an; kein Leser in Masken oder Frontend) entfernt - `OFFEN_Z2C` ist leer. Die Tabelle
   `domain_einkauf.invoice_verification` bleibt bis zur Folgemigration mit den ERS-Alttabellen.
   Folgemigration `ers_alttabellen_entfernen_20261226`: `procurement_ers_credits`, `ers_invoices`, `ers_suppliers` und
   `invoice_verification` entfernt (Abbruch, wenn ein Mandant mit Produktivmarke darin Zeilen hat). Z2c ist damit
   abgeschlossen.

## 9. Generisches Mengen- und Qualitätsabrechnungsmodell (Analyse 08.12.2026, Plan)

**Bestand (rekursiv geprüft):**

| Komponente | Inhalt |
|---|---|
| `modules/agrar/services/harvest_calculator.py` | 14 Abrechnungspositionen der Ernteannahme mit Formel je Position: angelieferte Menge → Windabgang/Besatz (Freigrenze) → gereinigte Menge → Feuchte/Trocknungsverlust → Zwischenmenge → Hektolitergewicht → Lagerschwund → Nettogewicht; Trocknungskosten, Feuchtigkeitsabzug, Lagergeld, Fracht, Wiegegebühren; Gutschriftsbetrag |
| `moisture_engine.py`, `drying_rule_engine.py` | Abrechnungsgewicht aus Nettogewicht, Feuchte, Besatz (Referenzwerte konfigurierbar); Trocknungsschwund und -kosten (Tabelle, Faktor, Trockenmasse-Normierung) |
| `price_adjustment_service.py` | konfigurierbare Preisanpassungen (Hektolitergewicht, Besatz, Mykotoxine, …) |
| `harvest_rule_store.py`, ADR „Ernte-Abrechnungsregel“ | versionierte, unveränderliche Regeln und Berechnungsnachweise (Hash, Provenienz, getrennte Freigabe) – ohne Regel keine finanzielle Abrechnung |
| `quality_protocol_service.py`, ADR-018/-020/-022 | Labordaten mit Versionierung; Referenzmodell Kontrakt–Charge–Qualität–Settlement; Regelmodell Reklamation/Abzug |
| `weighing_domain.py`, Wiegescheine | physische Menge (brutto/tara/netto) |
| Docflow + WE/RE (Z2d) | Lieferung, Rechnung/Gutschrift, Positionskorrektur, Schlussabrechnung mit Mengenabzug |

**Befund:** Die Rechenbausteine sind vorhanden und versioniert, aber (1) die Positionen tragen keine fachliche Kategorie,
(2) sie sind nur an die Ernteannahme/Selbstfakturierung gebunden, nicht an Docflow-Wareneingang, Strecke und
Eingangsrechnung, (3) Mengenabzug, Preisanpassung und Nebenkosten fließen im WE/RE-Weg noch nicht getrennt.

**Ziel (keine Parallelarchitektur – Erweiterung der Bausteine):**

| Kategorie | Bedeutung | Quelle | Wirkung |
|---|---|---|---|
| A physische Warenbewegung | gewogene/gelieferte Menge | Wiegeschein / Wareneingang | Lager (eigener Bestand) bzw. keine Lagerwirkung (Strecke); **nie** durch Abzüge verändert |
| B abrechnungsrelevante Menge | A nach Feuchte, Besatz, Schwund, Gewichtsdifferenz | `moisture_engine`/`drying_rule_engine`/`harvest_calculator` (Mengenschritte) | Rechnungs-/Gutschriftmenge; Differenz A−B = Mengenabzug (WE/RE-Abzug bzw. Bewertung) |
| C preisliche Zu-/Abschläge | Protein, Öl, HL-Gewicht, Mykotoxin, Kontraktformel | `price_adjustment_service`, Kontraktpreismodell | Preis je Einheit bzw. eigene Preisanpassungsposition |
| D separate Dienstleistungen/Nebenkosten | Trocknung, Reinigung, Lagergeld, Fracht, Maut, Wiegegebühr | `harvest_calculator` (Kostenpositionen), Frachttarife | eigene Belegpositionen mit eigenem Steuerschlüssel (Leistung, nicht Ware); in der Strecke Bezugskosten des Vorgangs |

Schritte: (1) Kategorie A–D und Regelversion je Position im bestehenden Ergebnis (`HarvestPositionResult`), (2) ein
Docflow-Kommando „Qualitätsabrechnung übernehmen“ am Wareneingang/Gutschrift-Entwurf, das B als Menge, C als Preis bzw.
Anpassungsposition und D als eigene Positionen schreibt (mit Nachweis-Hash des Rule-Store), (3) Rohertrag je Vorgang
nimmt C und D **je Behandlung** (Korrektur 08.12.2026, Nutzervorgabe: nie pauschal Bezugskosten) - C
(Anschaffungspreiskorrektur) und aktivierungsfähige Anschaffungsnebenkosten in den Wareneinsatz des Vorgangs, eine
eigenständige Dienstleistung als eigene Kosten ohne Doppelzählung, (4) Tests je Kategorie inkl. „Abzug ändert keinen
Lagerbestand“.

**Stand 08.12.2026 (Schritt 1+2 umgesetzt):**
- Kern `app/core/abrechnungskategorien.py`; Ernteabrechnung stempelt Kategorie/Behandlung je Position (persistiert).
- Physischer Schwund als eigene Warenbewegung (`app/services/inventory_schwund.py`, Belegarten `schwund_*`).
- Docflow-Kommando `qualitaetsabrechnung_uebernehmen`: B wird Menge der Warenposition; C wirkt als Preis je Einheit
  (Docflow-Positionen sind nie negativ - ein Abschlag kann keine eigene Zeile sein; Ausgangspreis, C-Beträge,
  Sollnetto, Rundung in den Metadaten); D als eigene Positionen mit eigenem Steuerschlüssel. Strecke: C und
  Anschaffungsnebenkosten in den Wareneinsatz der Lieferung, Dienstleistung auf eigener Kontierung; WE/RE-Nebenbuch
  nur mit Warenmengen. Neuberechnung vom Ausgangspreis, nur vor der Buchung.
- Offen: Zugänge (REST/Maske/MCP), Übernahme direkt aus der Ernteannahme (Vorzeichen: Dienstleistungen an den
  Landwirt sind eigene Leistungen mit Umsatzsteuer, nicht Einkauf), Rohertrag je Behandlung, ERS.

## 10. ERS über Docflow (Nutzerentscheidung 10.12.2026, Plan)

**Entscheidung:** Die Qualitätsabrechnung bekommt keine freie Maskeneingabe. Ihr Zugang ist die Freigabe der
Ernteannahme. Regelversion und Nachweis-Hash stammen aus dem geprüften Berechnungsnachweis (`harvest_rule_store`).
Steuerschlüssel ergeben sich aus Partnerprofil und Artikelstamm. Der Anwender wählt keinen Schlüssel.

**Befund (Bestand 10.12.2026):**

| Stelle | Bestand | Problem |
|---|---|---|
| `harvest_calculator` Pos. 110 | Gutschriftsbetrag = Warenwert − (Lagergeld + Fracht + Wiegegebühr + Trocknung) | Leistungen werden mit dem Warenwert saldiert |
| `_release_acceptance` | Steuer = Satz der Ware (7 %, § 24) auf den **Saldo** | 19-%-Leistungen an den Landwirt laufen zum Satz der Ware; Umsatzsteuer auf die Leistungen fehlt |
| `self_billing_docflow` | Docflow-`purchase_invoice`-Entwurf mit **einer** Pauschalzeile „SELF-BILLING“ über das Saldo-Netto | keine Warenposition, keine Menge B, kein Bezug zum Nachweis |
| Einordnung Schritt 1 | „Frachtkosten“ = D/`anschaffungsnebenkosten` | Die Fracht wird dem Landwirt abgezogen, er trägt sie. Damit ist sie eine Leistung an ihn (D/`dienstleistung`) |
| `agrar_trocknung_abrechnung_service` | eigene Trocknungsberechnung je Partie (`agrar_trocknung_abrechnungen`) | Parallelberechnung neben dem Rechner. Eigener Auftrag; keine Rechnung daraus |
| OP-Aufrechnung Debitor/Kreditor | fehlt | Gutschrift (Kreditor) und Leistungsrechnung (Debitor) stehen getrennt |

**Ziel:**

- Die **Gutschrift** (§ 14 Abs. 2 Satz 2 UStG, Docflow-`purchase_invoice`, Quelle `self_billing`) führt **eine
  Warenposition**: Menge B (Nettogewicht in dt), Preis je dt aus dem Kontraktpreis, C im Preis
  (`qualitaet`-Metadaten). Regelversion und Nachweis-Hash stammen aus dem freigegebenen Nachweis. Netto = Warenwert.
  Die Steuer der Ware kommt aus `resolve_self_billing_tax_code` (Regelbesteuerung bzw. § 24).
- **Leistungen D an den Landwirt** (Trocknung, Lagergeld, Fracht, Wiegegebühr) gehen auf einen eigenen
  Docflow-`sales_invoice`-Entwurf an denselben Partner. Je Leistung gibt es eine Position mit dem
  Leistungsartikel aus dem Stamm (`steuerschluessel_verkauf`). Fehlt ein Leistungsartikel, entsteht ein Klärfall
  und die Freigabe bricht ab. Freigabe und Buchung laufen wie beim Lagergeld über die Belegmaske.
- **Aufrechnung** von Gutschrift und Leistungsrechnung als eigener Schritt: OP-Verrechnung Kreditor/Debitor mit
  Aufrechnungsbeleg, Protokoll und Storno.
- Die Erweiterungstabelle `self_billing_invoices` (Widerspruch § 14 Abs. 2 Satz 3, Beanstandung, E-Rechnung) wird
  nicht entfernt, solange diese Funktionen nicht am Docflow-Kopf hängen.

**Schnitte:**

1. Fracht als Leistung einordnen; Gutschrift mit Warenposition (B, C, Nachweis) und Netto = Warenwert;
   Leistungsrechnung D als Entwurf mit Steuer aus dem Artikelstamm; Tests: Steuer je Satz, Summe Gutschrift −
   Leistungen = bisheriger Saldo, keine Lagerwirkung von B/C/D, Wiederholung legt nichts doppelt an.
2. OP-Aufrechnung Kreditor/Debitor (Aufrechnungsbeleg, Storno, Zahlungslauf zahlt nur den Saldo).
3. Widerspruch, Beanstandung und E-Rechnung an den Docflow-Kopf; danach die Erweiterung `self_billing_invoices`
   und `self_billing_service` entfernen (eigener PR ohne neue Module).

**Stand 10.12.2026 (Schnitt 1 umgesetzt):** `app/services/ers_ernte.py`. Die Erntefreigabe prüft die Grundlage, bevor
sie etwas schreibt: Nettogewicht, Preis je t aus dem Rechenweg, Leistungsartikel im Stamm, Warenwert = Saldo + Leistungen.
Die Gutschrift trägt eine Warenposition (Menge = gerundete t × 10 dt, Preis je t mit Preisbezug 10 dt, deshalb centgenau
gleich dem Warenwert des Rechners). Kategorie B und Nachweis-Hash der freigegebenen Berechnung stehen in den Metadaten.
Die Leistungen gehen als `sales_invoice`-Entwurf (Quelle `ernte_leistung`) mit den Leistungsartikeln
`LEISTUNG-TROCKNUNG`, `-LAGERGELD`, `-FRACHT`, `-WIEGEN`. Ihre Steuer kommt aus `steuerschluessel_verkauf`.
Fehlt ein Artikel, bricht die Freigabe ab. Offen: Schnitt 2 (Aufrechnung) vor Inbetriebnahme, Schnitt 3.

**Stand 10.12.2026 (Schnitt 2 umgesetzt):** `app/finance/aufrechnung.py`. Beim Buchen der Leistungsrechnung
(Quelle `ernte_leistung`) wird in derselben Transaktion gegen die Gutschrift derselben Annahme aufgerechnet:
Verbindlichkeit an Forderung, beide Personenkonten, beide Posten ausgeziffert (Zahlungsart `aufrechnung`). Fehlt
ein Personenkonto, entsteht ein Klärfall. `debitorkonto_fuer_kunde` greift wie der Kreditor auf das Konto am
Geschäftspartner zurück. Vor dem Storno einer der beiden Rechnungen wird die Aufrechnung gegengebucht und beide
Posten sind wieder offen. Der Zahlungsvorschlag und das Anlegen eines Zahlungslaufs halten die Gutschrift zurück,
solange ihre Leistungsrechnung ungebucht ist. Offen: Schnitt 3; außerdem weitere Abrechnungswege mit eigenen OPs
(`ers_settlement.py`, `rohware_sammelabrechnung.py`, `agrar_settlement_service.py`) und die
Parallelberechnung `agrar_trocknung_abrechnung_service`.
