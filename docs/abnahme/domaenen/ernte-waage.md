# Abnahmeblatt Annahme, Waage und Ernte (Wiegung bis Gutschrift)

Erzeugt mit `python scripts/domaenen_abnahme.py` aus [`ernte-waage.yaml`](ernte-waage.yaml); nicht von Hand bearbeiten.

- Reifematrix: D06; L3-Referenz: `l3-einkauf-referenz`
- Prozesse: 13 — abgenommen 0, teilweise 13, fehlt 0; hoechste offene Luecke: P1
- Erhoben: 2026-11-23 von Cursor

## Prozessliste (L3-Referenz)

| ID | Prozess | L3 | VALEO-Maske | Rolle | Nachweis | Status |
|---|---|---|---|---|---|---|
| EW-01 | Anlieferung voranmelden (LKW-Registrierung, Warteschlange, Hofliste) | Waage > Hofliste (Datum, Uhrzeit, Wiegeschein-Nr., KFZ-Kennzeichen, Erstgewicht, Name, Spediteur); Anmeldung vor der Waage | `annahme/lkw-registrierung` (studio_versioniert)<br>`annahme/warteschlange` (studio_versioniert)<br>`annahme/wartezeit` (studio_versioniert)<br>`waage/hofliste` (studio_versioniert, **Platzhalter**) | ERNTE (Warteschlange schreiben), LAGER (Hofliste schreiben) | `tests/test_intake_weighing_screen_contracts.py::test_registration_preserves_upload_and_real_article_identity` | teilweise |
| EW-02 | Wiegung erfassen (Erst-/Zweitwiegung, Brutto, Tara, Netto, Wiegeschein) | Waage > Neue Wiegung (F1), Zweit-Wiegung (F2), Wiegeschein-Nr.; Netto = Erst- minus Zweitgewicht; Lager-Umbuchung (F5) | `waage` (studio_versioniert)<br>`waage/wiegungen` (studio_versioniert)<br>`weighing` (studio_versioniert)<br>`annahme/waage-1` (studio_versioniert)<br>`annahme/waage-2` (studio_versioniert)<br>`agrar/wiegeschein-detail` (studio_versioniert) | LAGER (Schreiben), Mandantenkontext verpflichtend | `tests/test_wiegung_kanonisch_vertrag.py::test_netto_ist_brutto_minus_tara`<br>`tests/test_wiegung_kanonisch_vertrag.py::test_vertauschte_waegungen_sind_ein_fehler_und_kein_netto`<br>`tests/test_wiegung_kanonisch_vertrag.py::test_fremder_wiegeschein_ist_nicht_lesbar`<br>`tests/test_weighing_ticket_validation.py::test_derive_billing_weight_from_moisture_engine` | teilweise |
| EW-03 | Waagenstamm, Eichung und Datei-Import | Waage-Optionen (Waage-Stammdaten), Datei-Schnittstelle zur Waage | `waage/neu` (studio_versioniert)<br>`waage/vorlagen` (studio_versioniert, **Platzhalter**) | LAGER (Schreiben) | `tests/test_waage_tenant_postgres.py::test_waage_tenant_http_rls_and_migration_rollback` | teilweise |
| EW-04 | Getreideannahme erfassen (Annahmeschein mit Artikel, Kontrakt, Spediteur, Zwischenhaendler, NUTS-2) | ERFASSUNG > Ernte (Ernte-Abrechnung) — Annahmesch.-Nr., Lagerhalle, Wiegesch.-Nr., Reiter Kunde/Rechnung/Kontrakt/Spediteur/NaWaRo/ZW-Haendler, "wie vorheriger AS" (F11) | `agrar/ernte` (studio_versioniert)<br>`agrar/ernte/neu` (weiterleitung)<br>`agrar/ernte/:id` (studio_versioniert)<br>`agrar/ernte-annahme-erfassung` (studio_versioniert)<br>`agrar/ernte-annahme-erfassung/:id` (studio_versioniert)<br>`annahme/rohwaren-annahme` (studio_versioniert)<br>`annahme/rohware` (studio_versioniert) | beleg_write (EINKAUF_BEARBEITEN); Lesen EINKAUF_LESEN | `tests/test_harvest_rule_store_sql.py::test_real_rule_measurement_calculation_approval_and_repeat`<br>`tests/test_harvest_service.py::TestCalculateNetWeight` | teilweise |
| EW-05 | Qualitaet erfassen (Feuchte, Besatz, hl-Gewicht, Protein) und nachtragen | Ernte-Abrechnung > Labor-Werte (Bezeichnung, Laborwert, Einheit), Import Analysegeraet; Muster/Proben | `annahme/qualitaets-check` (studio_versioniert)<br>`annahme/muster` (studio_versioniert)<br>`agrar/annahmen-qualitaet-nachtrag` (studio_versioniert)<br>`agrar/qualitaet/laborwerte` (studio_versioniert, **Platzhalter**)<br>`agrar/ernte-qualitaetsfreigabe` (studio_versioniert, **Platzhalter**) | AGRAR bzw. QUALITAET (Schreiben); Finalisieren mit Rolle AGRAR_BEARBEITEN | `packages/frontend-web/tests/e2e/uat/uat-qualitaet-nachtrag.spec.ts::TC-QNT-001`<br>`tests/test_workspace_agrar_chain.py::test_finalize_quality_protocol_writes_outbox_on_probe`<br>`tests/test_quality_protocol_pg_concurrency.py` | teilweise |
| EW-06 | Trocknungsregeln und Trocknungsabzug | Trocknungs-/Feuchteabzug nach Tabelle je Fruchtart; Trocknungskosten in der Abrechnung | `agrar/trocknungsregeln` (studio_versioniert, **Platzhalter**)<br>`agrar/silo-trocknung` (studio_versioniert, **Platzhalter**) | AGRAR (Regeln pflegen) | `tests/test_drying_rule_engine.py::test_wheat_factor_from_base_example`<br>`tests/test_moisture_engine.py::test_moisture_engine_deducts_weight_for_high_moisture`<br>`tests/test_process_kernel_wave72_trocknungsengine_contracts.py::test_preview_higher_feuchte_yields_higher_abzug` | teilweise |
| EW-07 | Ernte-Abrechnung berechnen und freigeben (vorlaeufig/endgueltig, Vier-Augen) | Ernte-Abrechnung > Preis fuer Artikel, Freigabe nein/vorlaeufig/endgueltig, "Berechnung und Freigabe" | `agrar/ernte-annahme-abrechnung` (studio_versioniert)<br>`agrar/harvest-settlement/:id` (studio_versioniert)<br>`annahme/abrechnung` (studio_versioniert) | Berechnen EINKAUF_BEARBEITEN; Regel und Berechnung freigeben nur EINKAUF_ADMIN/FINANCE_ADMIN, nie der Ersteller selbst und kein Agent | `tests/test_harvest_rule_store_sql.py::test_real_rule_measurement_calculation_approval_and_repeat`<br>`tests/test_harvest_rule_store_sql.py::test_author_cannot_self_approve_and_quality_exception_is_bound`<br>`tests/test_harvest_control_api.py::test_http_calculation_uses_the_same_persistent_domain_proof` | teilweise |
| EW-08 | Gutschrift an den Landwirt (Selbstfakturierung), Wareneingang und Buchung | Ernte-Abrechnung > Freigabe endgueltig erzeugt Rechnungs-Nr. (Gutschrift) und bucht den Wareneingang | `agrar/ernte-annahme-abrechnung` (studio_versioniert) | AGRAR (Freigabe); Gutschrift, Einwand und E-Rechnung in der Belegmaske der Eingangsrechnung | `tests/test_harvest_rule_store_sql.py::test_real_financial_release_is_atomic_and_replay_has_no_second_effect`<br>`tests/test_harvest_rule_store_sql.py::test_financial_failure_rolls_back_stock_invoice_and_control_receipt`<br>`tests/test_ers_ernte_docflow.py::test_gutschrift_ist_warenwert_und_leistungen_gehen_auf_eigene_rechnung`<br>`tests/test_ers_ernte_docflow.py::test_gebuchte_leistungsrechnung_wird_gegen_die_gutschrift_aufgerechnet`<br>`tests/test_beleg_erechnung.py::test_gutschrift_389_verkaeufer_ist_der_landwirt` | teilweise |
| EW-09 | Sammelabrechnung mehrerer Annahmen einer Periode | Abrechnung mehrerer Annahmescheine je Zeitraum, Uebergabe an Offene Posten | `agrar/sammelabrechnung` (studio_versioniert) | AGRAR (Schreiben) | `tests/test_rohware_sammelabrechnung_endpoints.py::test_create_calculate_book_and_conflict_on_delete` | teilweise |
| EW-10 | Einlagerung in Lager und Silozellen | Lagerhalle im Annahmekopf; Wareneingang mit Annahme; Silo-/Partieverteilung | `agrar/silo-belegung` (studio_versioniert, **Platzhalter**)<br>`silo` (studio_versioniert, **Platzhalter**)<br>`silo/kapazitaeten` (studio_versioniert, **Platzhalter**)<br>`annahme/silo-zuweisung` (studio_versioniert)<br>`agrar/silo-qualitaet` (studio_versioniert, **Platzhalter**)<br>`lager/silo-uebersicht` (studio_versioniert, **Platzhalter**) | LAGER (Schreiben) | `tests/test_agri_flush_physical_sql.py::test_flush_physically_moves_stock_and_only_clears_traversed_edge`<br>`tests/test_harvest_rule_store_sql.py::test_real_financial_release_is_atomic_and_replay_has_no_second_effect` | teilweise |
| EW-11 | Laborauftrag, Befund und Chargensperre | Probenahme, Labor-Auftrag je Charge, Befund mit Freigabe oder Sperre | `qualitaet/labor` (studio_versioniert)<br>`qualitaet/labor-auftrag` (studio_versioniert)<br>`qualitaet/labor/:id` (studio_versioniert)<br>`labor/proben` (studio_versioniert)<br>`charge/probenahme` (studio_versioniert)<br>`charge/qualitaets-freigabe` (studio_versioniert, **Platzhalter**) | AGRAR bzw. QUALITAET (Schreiben), Mandantenkontext | `tests/test_labor_api.py::test_labor_auftrag_befund_creates_qs_followup_und_speichert` | teilweise |
| EW-12 | Erntekampagne planen, abschliessen und Erntebilanz | Erntekampagne und Erntebilanz (Auswertung ueber Annahmen je Saison) | `agrar/ernte-kampagne-erfassung` (studio_versioniert, **Platzhalter**)<br>`agrar/ernte/kampagnenabschluss` (studio_versioniert, **Platzhalter**)<br>`agrar/erntefenster-konfig` (studio_versioniert)<br>`auswertungen/erntebilanz` (studio_versioniert) | ERNTE (Schreiben) | `tests/test_process_kernel_wave9_domain.py` | teilweise |
| EW-13 | NaWaRo-Erntemeldung und Nachhaltigkeitsnachweis zur Annahme | Ernte-Abrechnung > Reiter NaWaRo, Checkbox "Nachhaltige Biomasse", NUTS-2-Code; Erntererklaerung drucken | `agrar/nawaro-erntemeldung` (studio_versioniert, **Platzhalter**)<br>`strecke/nawaro-ernterklaerung-drucken` (studio_versioniert) | ERNTE bzw. AGRAR (Schreiben) | — | teilweise |

## Befunde je Prozess

- **EW-01 Anlieferung voranmelden (LKW-Registrierung, Warteschlange, Hofliste):** Voranmeldung und Warteschlange haben Endpunkte (annahme.py, hofliste.py mit Statusfolge vorgemeldet bis abgefahren). Der genannte Test prueft nur den Maskenvertrag (Felder, Submit-Endpunkt), nicht den Prozess; die Registrierung ist nur mit Fake-DB getestet (test_compat_lkw_registrierung.py), die Hofliste nur als Schema (test_fachliche_vertiefung_wave1.py). Die Maske waage/hofliste ist eine generische Platzhaltermaske (nur Kennung, Name, Status, Datum, nur Export) und zeigt weder Uhrzeit, Wiegeschein-Nr., Erstgewicht noch Spediteur.
- **EW-02 Wiegung erfassen (Erst-/Zweitwiegung, Brutto, Tara, Netto, Wiegeschein):** Doppelwiegung gegen PostgreSQL und HTTP geprueft: Netto = Brutto minus Tara (201), vertauschte oder gleiche Wiegungen 422 statt abs(), Wiegung ohne Gewicht erzeugt keinen Beleg, Pruefbedingungen der Datenbank, Scheinnummer je Mandant, Richtung EL/VL, fremder Wiegeschein 404. Der Test ist nur mit migriertem Pruefstand lauffaehig (sonst skip); ein Einzeltest (503 bei Schreibfehler) nutzt Mock-DB und zaehlt nicht. Abrechnungsgewicht aus Feuchte/Besatz ist rein getestet. Offen: Erstgewicht speichern und die Zweitwiegung spaeter auf demselben Schein nachtragen (PUT /weighing-tickets/{id}) ist nicht gegen die Datenbank belegt; /waage/wiegungen/dual verlangt beide Gewichte in einem Schritt. Zuordnung Wiegeschein zu Kontrakt (allocate-contract) ist nur ueber die reine Mengenermittlung getestet. Wiegeschein-Druck existiert als Vordruck/Vorschau (beleg_vordrucke, report_print_service), nicht als belegter Druck mit echten Scheindaten. Die Waagenhardware wird nur ueber Datei-Import (ASCII) angebunden.
- **EW-03 Waagenstamm, Eichung und Datei-Import:** Ein Integrationstest gegen PostgreSQL und HTTP deckt Waage anlegen/lesen/aendern/loeschen, Mandantengrenze (fremde Waage 404, Fremdschluessel 422, ohne Mandant 403, Rolle LAGER_LESEN 403), Eichdaten mit Plausibilitaet, ASCII-Import mit Wiederholung, Fehlerqueue (retry, delete) und Qualitaetszeilen am Wiegeschein sowie die Zeilensicherheit (RLS) als valeo_app. Er laeuft nur mit WAAGE_TENANT_SQL_TEST=1 im abgestimmten Wartungsfenster und ist in der regulaeren Suite uebersprungen. Die Maske waage/vorlagen ist eine generische Platzhaltermaske, obwohl der Endpunkt /waagen-vorlagen (anlegen, aendern, anwenden) besteht; dessen Test nutzt Mocks.
- **EW-04 Getreideannahme erfassen (Annahmeschein mit Artikel, Kontrakt, Spediteur, Zwischenhaendler, NUTS-2):** Die Annahme wird im Nachweistest ueber den echten Dienst gegen PostgreSQL angelegt (Kunde, Artikel, Lager, Wiegeschein werden auf den Mandanten geprueft); Nettogewicht und Qualitaetsstufe sind rein getestet. Die Annahmen-Endpunkte (Anlegen, Liste, Aendern, Stornieren, derive-nuts2, last, Frachtkosten) haben keinen HTTP-Test gegen PostgreSQL: test_harvest_acceptance_service_unit.py und test_harvest_release_safety.py arbeiten mit Mock-DB, test_gap_fixes_batch6.py prueft nur 404 auf nicht vorhandene Annahmen. Die Masken agrar/ernte/:id und agrar/ernte-annahme-erfassung sind Altmuster-Masken (builder_altmuster), agrar/ernte/neu leitet nur weiter, annahme/rohware ist Altmuster. Verteilungszeilen auf Silo/Partie (HarvestAcceptanceLine) legt nur der partie_service an; im Annahme-Endpunkt gibt es keinen Weg dafuer (L3 Aufteilungs-Buchung).
- **EW-05 Qualitaet erfassen (Feuchte, Besatz, hl-Gewicht, Protein) und nachtragen:** Eine echte Browserkette gegen das laufende Backend liegt vor: Annahmen per API anlegen, Laborwerte (Feuchte mit Dezimalkomma, hl-Gewicht, Besatz) in der Worklist tippen, Batch speichern, Zeilen verschwinden (Nachtrag-Maske agrar/annahmen-qualitaet-nachtrag). Qualitaetsprotokoll finalisieren schreibt Ausgangsereignis und ist danach gesperrt (409); zwei konkurrierende Transaktionen koennen ein finalisiertes Protokoll nicht mehr aendern (beide gegen PostgreSQL). Nicht als Nachweis gezaehlt: wms-silo-semantic-chain.spec.ts (Status-Listen mit 422/503 als Erfolg) und test_harvest_acceptance_service_unit.py (Mock-DB). CSV-/JSON-Import eines Laborberichts besteht (/quality-protocols/import/csv, /import/json), eine Geraeteanbindung (L3 "Import Analysegeraet") nicht. Die Kette Annahmen-Nachtrag (/quality-batch) hat keinen Backend-Test; der Browsertest setzt feste Stammdaten-ID des Kunden voraus.
- **EW-06 Trocknungsregeln und Trocknungsabzug:** Rechenkern fuer Mais-Tabelle, Raps-Trockensubstanz und Weizen-Faktor ist rein getestet (ohne Mock), ebenso die Feuchtekorrektur des Abrechnungsgewichts und die zustandslose Trocknungsvorschau (HTTP-Vertrag, Hash deterministisch, hoehere Feuchte gibt hoeheren Abzug). Nicht belegt: Pflege der Regelsaetze (anlegen, Lookup-Zeilen, Faktorbereiche) ueber HTTP gegen PostgreSQL — test_agrar_settlements_api.py akzeptiert dort 200/403/404 und beweist nichts. Der Nachweisfall der kontrollierten Berechnung (EW-07) rechnet mit Feuchte 0 und trifft den Trocknungsabzug nicht. annahme/trocknung ist eine Stammdaten-Lesemaske ohne Bearbeiten-Endpunkt.
- **EW-07 Ernte-Abrechnung berechnen und freigeben (vorlaeufig/endgueltig, Vier-Augen):** Gegen PostgreSQL und ueber HTTP geprueft: Regel anlegen, Vier-Augen-Freigabe, Messnachweis bestaetigen, Berechnung (Summe 5.417,50 EUR, Besatzabzug 375 kg bei 1,5 %), Wiederholung mit gleichem Schluessel liefert dasselbe Ergebnis, Historie unveraenderlich und seitenweise lesbar; geaenderte Quelle (Protokoll, Wiegeschein, Preis, Position, Summe) kann nicht freigegeben werden, Selbstfreigabe und abgelaufene Freigabe sind gesperrt, fremder Mandant 404. Die Rollenabweisung vor Datenbankzugriff im HTTP-Test nutzt Mock-DB (zaehlt nicht). Die Maske agrar/harvest-settlement/:id ist nativ; annahme/abrechnung ist handgebaut. Die Regelpflege und Freigabe der Abrechnungssteuerung (HarvestControls) ist nur in die Screen-Studio-Seite eingebettet und hat keine Fachroute.
- **EW-08 Gutschrift an den Landwirt (Selbstfakturierung), Wareneingang und Buchung:** Die endgueltige Freigabe ist gegen PostgreSQL belegt: genau eine Lagerbewegung (Wareneingang), eine gebuchte DocFlow-Gutschrift (purchase_invoice, Quelle self_billing) mit Nummer aus dem Nummernkreis und genau ein ausgeglichener Buchungssatz; Leistungen gehen auf eine eigene Rechnung und werden gegen die Gutschrift aufgerechnet; die Wiederholung erzeugt nichts Zweites; bei Fehler im Hauptbuch werden Lager, Gutschrift und Kontrollquittung zurueckgerollt. Die E-Rechnung 389 (Verkaeufer Landwirt) erzeugt die Belegmaske, KoSIT-geprueft. Der Altbeleg self_billing_invoices mit eigenen Endpunkten ist entfernt (ers_altweg_abbau_20261215).
- **EW-09 Sammelabrechnung mehrerer Annahmen einer Periode:** HTTP-Vertraege gegen PostgreSQL: mindestens zwei Annahmen (422), Entwurf, Berechnen (Menge und Betrag summiert), Buchen legt einen Offenen Posten an, Buchen ohne Berechnen 409, Neuberechnen nach Buchen 409, Loeschen gebuchter Sammelabrechnung 409, Entwurf loeschbar. Der Betrag im Test ist Menge mal Preis je Tonne (700 EUR aus 2.000 kg zu 250 und 1.000 kg zu 200 EUR/t); die Annahmen tragen Feuchte 14 und Besatz 1, ein Abzug wird nicht ausgewiesen — die Sammelabrechnung geht damit nicht durch die kontrollierte Berechnung mit Regelbindung und Vier-Augen (EW-07). Die Maske agrar/sammelabrechnung ist Altmuster.
- **EW-10 Einlagerung in Lager und Silozellen:** Der Wareneingang in das Lager der Annahme ist mit der Freigabe belegt (eine Bewegung, Vorbestand plus Netto, EW-08). Fuer Silozellen ist die Spuel-/Umlagerungsbuchung gegen PostgreSQL geprueft (Bestaende, zwei Bewegungen, keine Teilbuchung bei Ueberziehung, Kapazitaet, Mandant, Sperre, Rollback bei Auditfehler); das ist keine Einlagerung aus der Annahme. Die Einlagerungs-Endpunkte (silo_operations_api: einlagern, auslagern, Zellen) sind nur als Pydantic- und 422/404-Smoke getestet; test_agri_silo_material_flow.py und test_silo_leermeldung_partie_pflicht.py nutzen Mocks. annahme/silo-zuweisung ist eine Stammdaten-Lesemaske (kein Bearbeiten-Endpunkt). lager/silo-uebersicht (Route lager/silo-uebersicht und lager/silo-mobil) ist eine generische Platzhaltermaske. Die Silo-Maske agrar/silo-belegung ist nativ.
- **EW-11 Laborauftrag, Befund und Chargensperre:** HTTP-Vertraege gegen PostgreSQL: Laborauftrag zu eigener Charge (201), zu unbekannter Charge 404, Detail, Befund mit Entscheidung "sperren" ergibt Folgeaktion charge_sperren und Status abgeschlossen, Analysewerte werden gespeichert. Nicht gelesen wird, dass die Charge danach tatsaechlich gesperrt ist und ob die Sperre die Abrechnung oder Auslagerung blockiert. Browserkette fehlt.
- **EW-12 Erntekampagne planen, abschliessen und Erntebilanz:** Der Nachweis prueft das Kampagnenmodell rein (Planmenge, Fortschritt, Statuswechsel) und nicht den Endpunkt /ernte-kampagnen, der eine eigene Tabelle (ErnteKampagneDB) beschreibt. Der Endpunkt nimmt tenant_id aus Body und Pfad statt aus dem verifizierten Mandantenkontext, und Detail, Starten, Abschliessen und Loeschen filtern nicht nach Mandant; der Schutz kommt allein aus der Zeilensicherheit (domain_agrar.ernte_kampagnen steht in alembic/versions/rls_rollout_20261026.py) und ist fuer diesen Endpunkt nicht getestet. Die Erntebilanz-Auswertung ist nicht gegen echte Annahmen belegt. agrar/erntefenster-konfig ist Altmuster.
- **EW-13 NaWaRo-Erntemeldung und Nachhaltigkeitsnachweis zur Annahme:** Masken und Tabellen (NaWaRo-Druckmeldungen, Raps-Profile) bestehen, NUTS-2 wird aus der Postleitzahl abgeleitet (nur Mock-Unit-Test). Es gibt keinen Test, der Erntemeldung oder Erntererklaerung gegen die Datenbank prueft. Der EUDR-Chargenvertrag (test_eudr_chargenkennzeichnung_vertrag.py, PostgreSQL/HTTP) gehoert zur Compliance und deckt die NaWaRo-Erklaerung nicht ab.

## Luecken

| Prio | Prozess | Luecke | Eintrag |
|---|---|---|---|
| P1 | EW-01 | Hofliste als Arbeitsliste der Waage (offene Fahrzeuge mit Uhrzeit, Wiegeschein-Nr., Kennzeichen, Erstgewicht, Name, Spediteur; von dort Zweitwiegung starten) fehlt: waage/hofliste ist eine Platzhaltermaske | — |
| P1 | EW-07 | Abrechnungsregel anlegen, Messung bestaetigen und Berechnung freigeben (HarvestControls) ist nur im Screen-Studio erreichbar, nicht als Fachmaske der Ernte-Abrechnung; ohne genehmigte Vertragsregel ist die endgueltige Abrechnung gesperrt, der Sachbearbeiter hat in der Fachmaske keinen regulaeren Weg dorthin | — |
| P1 | EW-12 | Endpunkt /ernte-kampagnen trennt Mandanten nicht am Endpunkt (tenant_id aus Body/Pfad, Detail/Start/ Abschluss/Loeschen ohne Mandantenfilter); Mandantengrenze nicht durch Test belegt | — |
| P2 | EW-01 | Kette Anmeldung > Warteschlange > Hofliste > Wiegung gegen PostgreSQL nicht belegt (nur Fake-DB und Schematests) | — |
| P2 | EW-02 | Zweitwiegung auf offener Erstwiegung (L3 F1/F2 mit Zwischenspeicherung des Erstgewichts) nicht als Integrationstest gegen PostgreSQL belegt | — |
| P2 | EW-02 | Wiegeschein-Druck mit echten Scheindaten (Erst-/Zweitwiegung, Netto, Charge) nicht belegt, nur Vordruck-Vorschau | — |
| P2 | EW-02 | Direkte Waagenanbindung (Live-Gewicht) fehlt, nur Datei-Import ASCII; im L3-Betrieb Hardware-Schnittstelle | — |
| P2 | EW-02 | Zuordnung Wiegeschein zu Kontrakt als Integrationstest gegen PostgreSQL fehlt | — |
| P2 | EW-02 | Browserkette Wiegung erfassen durch die Maske mit echtem Backend fehlt | — |
| P2 | EW-03 | Maske waage/vorlagen ist eine Platzhaltermaske ohne Vorlagenfelder und ohne Aktion "anwenden" | — |
| P2 | EW-03 | Waagen-Vorlagen (anwenden) gegen PostgreSQL nicht belegt, nur Mock-Test | — |
| P2 | EW-03 | Waage-Integrationstest laeuft nur im Wartungsfenster (WAAGE_TENANT_SQL_TEST=1), nicht in der regulaeren Suite | — |
| P2 | EW-04 | Annahme anlegen, aendern, stornieren und lesen als HTTP-Vertragstest gegen PostgreSQL fehlt (nur Mock-DB und 404-Smoke) | — |
| P2 | EW-04 | Aufteilungs-Buchung (Annahme auf mehrere Silos/Partien/Kontrakte) ueber Endpunkt und Maske nicht vorhanden oder nicht belegt | — |
| P2 | EW-04 | Browserkette Annahme erfassen > Wiegeschein zuordnen > speichern mit echtem Backend fehlt; Erfassungsmasken sind Altmuster | — |
| P2 | EW-05 | Import vom Analysegeraet (NIR/Labor) fehlt; vorhanden ist nur Datei-Import CSV/JSON des Laborberichts | — |
| P2 | EW-05 | Endpunkt quality-batch und Qualitaetsprotokoll anlegen/aendern ueber HTTP gegen PostgreSQL nicht belegt (nur Browsertest mit fester Kunden-ID) | — |
| P2 | EW-05 | Masken annahme/qualitaets-check, annahme/muster und agrar/qualitaet/laborwerte nicht im Browser gegen das Backend durchgespielt | — |
| P2 | EW-06 | Regelsatz-Pflege (Trocknungsregeln, Lookup-Zeilen, Faktorbereiche) als HTTP-Vertragstest gegen PostgreSQL fehlt | — |
| P2 | EW-06 | Trocknungs- und Feuchteabzug in der kontrollierten Ernte-Abrechnung gegen PostgreSQL nicht belegt (Nachweisfall Feuchte 0) | — |
| P2 | EW-06 | Browserkette Trocknungsregel pflegen > Abrechnung zeigt Trocknungsabzug fehlt | — |
| P2 | EW-07 | Vorlaeufige Freigabe (provisional) und anschliessende endgueltige Abrechnung nicht als Test belegt, nur der Weg draft > final | — |
| P2 | EW-07 | Browserkette Annahme > Berechnen > Freigeben durch die Abrechnungsmaske mit echtem Backend fehlt | — |
| P2 | EW-08 | Versand der Gutschrift an den Landwirt (PDF, XRechnung) mit echten Daten nicht belegt | — |
| P2 | EW-08 | Browserkette Freigabe > Gutschrift sichtbar > Lagerbestand erhoeht fehlt | — |
| P2 | EW-09 | Sammelabrechnung rechnet Menge mal Preis ohne Qualitaets-, Trocknungs- und Besatzabzug und ohne Regelbindung der Einzelabrechnung; Abgleich mit EW-07 fehlt | — |
| P2 | EW-09 | Browserkette Sammelabrechnung anlegen > berechnen > buchen fehlt; Maske ist Altmuster | — |
| P2 | EW-10 | Einlagerung aus der Annahme in eine Silozelle (Zielzelle, Partie, Bestand der Zelle) ueber Maske und Endpunkt nicht belegt; Zuweisungsmaske ist nur lesend | — |
| P2 | EW-10 | Silo-Einlagern/Auslagern als HTTP-Test gegen PostgreSQL fehlt (nur Pydantic- und 404/422-Smoke) | — |
| P2 | EW-10 | Maske lager/silo-uebersicht (und lager/silo-mobil) ist eine Platzhaltermaske ohne Silo, Fuellstand, Material | — |
| P2 | EW-11 | Wirkung der Befund-Sperre auf Charge, Silo-Auslagerung und Abrechnung nicht gegen PostgreSQL belegt | — |
| P2 | EW-11 | Browserkette Laborauftrag > Befund > Charge gesperrt fehlt | — |
| P2 | EW-12 | Kampagne anlegen, starten, abschliessen als HTTP-Test gegen PostgreSQL fehlt | — |
| P2 | EW-12 | Erntebilanz (auswertungen/erntebilanz) summiert Annahmen nicht nachweisbar gegen echte Daten | — |
| P2 | EW-13 | NaWaRo-Erntemeldung und Erntererklaerung (Druck) ohne jeden Test gegen Datenbank oder HTTP | — |
| P2 | EW-13 | Verknuepfung der Nachhaltigkeitsangabe und des NUTS-2-Codes mit der Annahme (Reiter NaWaRo) nicht belegt | — |
| P3 | EW-02 | Lager-Umbuchung direkt aus der Wiegung (L3 F5) nicht vorhanden; Lagerzugang entsteht erst mit der Freigabe der Annahme (EW-07) | — |
| P3 | EW-04 | Funktion "wie vorheriger Annahmeschein" (L3 F11, Endpunkt /last) nicht belegt | — |

## Maskenabnahme (maschinell)

Bereiche im Inventar: agrar, annahme, silo, waage, weighing. Routen: 120 — screen_definition 8, studio_versioniert 110, weiterleitung 2.

Generische Platzhaltermasken (nur Kennung/Name/Status/Datum, nur Export): 38:

- `agrar/daily-prices` — Daily prices
- `agrar/duenger-rechner` — Duenger rechner
- `agrar/ernte-kampagne-erfassung` — Ernte kampagne erfassung
- `agrar/ernte-qualitaetsfreigabe` — Ernte qualitaetsfreigabe
- `agrar/ernte/kampagnenabschluss` — Kampagnenabschluss
- `agrar/feldbuch-massnahmen-liste` — Feldbuch-Massnahmen
- `agrar/feldbuch-schlagkartei-liste` — Schlagkartei
- `agrar/futter/mischfutter-optimierung` — Mischfutter optimierung
- `agrar/kalkulation/deckungsbeitrag` — Deckungsbeitrag
- `agrar/maschinen/wartung` — Wartung
- `agrar/nawaro-erntemeldung` — Nawaro erntemeldung
- `agrar/nawaro-kaskade` — Nawaro kaskade
- `agrar/nawaro-vertraege` — Nawaro vertraege
- `agrar/pflanzenschutz-liste` — Pflanzenschutz liste
- `agrar/planung/duengeplanung` — Duengeplanung
- `agrar/planung/fruchtfolge` — Fruchtfolge
- `agrar/psm/anwendungsprotokoll` — Anwendungsprotokoll
- `agrar/psm/tankmischung` — Tankmischung
- `agrar/qualitaet/ausnahmen` — Ausnahmen
- `agrar/qualitaet/laborwerte` — Laborwerte
- `agrar/qualitaet/mykotoxine` — Mykotoxine
- `agrar/saatgut/prognose` — Prognose
- `agrar/saatgut/vermehrung` — Vermehrung
- `agrar/saatzucht-partien-liste` — Saatzucht-Partien
- `agrar/sektion-auswahl` — Sektion auswahl
- `agrar/silo-belegung` — Silo belegung
- `agrar/silo-qualitaet` — Silo qualitaet
- `agrar/silo-trocknung` — Silo trocknung
- `agrar/soil-samples` — Soil samples
- `agrar/sorten` — Sorten
- `agrar/trocknungsregeln` — Trocknungsregeln
- `agrar/umwelt/nitrat` — Nitrat
- `agrar/vermehrungsvertraege-liste` — Vermehrungsvertraege
- `agrar/wetter` — Wetter
- `kontrakte/kontraktklassen-liste` — Kontraktklassen
- `waage/hofliste` — Hofliste Waage
- `waage/vorlagen` — Vorlagen
- `waage/wiegeschein-detail` — Wiegeschein detail

Aktionen der Domaenenmasken: 262, davon serverwirksam 108; ohne CLI 0; nicht verfuegbar 0; nicht deklariert 0.

## Demo- und Festwerte (Stichwortsuche in den Seitenquellen)

Keine Treffer.

## Rollen

Schreibwege ohne erkennbare Rollenpruefung systemweit: 0 (`python scripts/check_write_routes_roles.py --check`). Die Rolle je Prozess steht in der Prozessliste; sie ist am Endpunkt gelesen, nicht nur an der Navigation.
