---
title: Workboard-Archiv vom 22.12.2026
type: reference
audience: [agent, entwickler]
owner: Claude Code
status: archiviert
last_reviewed: 2026-12-22
version: 1.0.0
description: 167 Abschnitte aus dem aktiven Workboard, deren PR oder Zweig nachweislich in main gemergt ist.
---

# Abgeschlossene Arbeiten bis 22.12.2026

Abnahme durch Claude (Plan 15.12., Paket 4): Jeder Abschnitt nennt mindestens einen PR oder Zweig, der in `main` gemergt ist, und keinen offenen PR. Der Wortlaut ist unveraendert; der Status im Kopf spiegelt den Stand vor dem Archivieren.

## M2-SEMANTISCHE-FELDGROESSEN-20261221 — gemergt (#467, 7f032aae4), Codex

Meilenstein M2. Ziel: Die im Forschungsbericht definierten semantischen Feldgrößen `micro` bis `full` und `adaptive` als typisierten ScreenDefinition-Vertrag durch Compiler und UniversalMaskRenderer führen. Dateibesitz: `schema.ts`, Renderplan-Feldabbildung, `FastFormRenderer`, eigene Feldgrößen-CSS, der eng begrenzte Chromium-Schritt in `e2e-critical.yml`, die fehlenden Maskenpfade der Architecture-Impact-Map, das vom Preflight verlangte generierte Belegvertrag-Schema und fokussierte Frontendtests sowie zugehörige Dokumentation. Abnahme: unbekannte Größen stoppen in der Validierung, Compiler erhält die Größe, Desktop begrenzt kurze Fachfelder ohne Eingabelängenbegrenzung und kleine Viewports fallen auf volle verfügbare Breite zurück. Keine Maskenmigration, Datenbank-, Laufzeit- oder Containeränderung. Claudes PR #465 bleibt unberührt.

Stand 21.12.2026: 30 fokussierte Vitest-Fälle, TypeScript und ESLint grün. Architecture-Impact vollständig gemappt, alle neun DB-freien Generatorchecks grün. Der lokale Chromium-Download ist in der Cloud gesperrt; deshalb ist die Geometrieprüfung als blockierender Schritt der PR-CI verdrahtet und noch nicht als bestanden gewertet.

## M2-ERGONOMIE-DICHTE-20261221 — gemergt (#460, c444123b9), Codex

Forschungsbericht, density.css und Dichteprüfung. Scrollvertrag separat in #459.

## M4-POI-ISSUES-20261221 — zur CI-Abnahme, Codex

Codex: poi-preview.tsx und Test. Claude: lokaler Rebuild und Saatgut #414, S1b, S1c. Kein gemeinsamer Prüfstand. [Handshake](../handshakes/codex-claude-poi-20261221.md)

## M0-FEUCHTE-20261218 — zur CI-Abnahme, Codex

Besitz: test_rls_domain_inventory.py und Übergabe. Kollision im Mandantenvererbungstest ausschließen.

## M4-KML-ZAHLEN-20261218 — zur CI-Abnahme, Codex

Besitz: POI-Parser, Koordinatentests und Übergabe. KML-Zahlen mit fremden Zahlensystemen nicht als Standorte übernehmen.

## M4-CRM-WEBGL-20261218 — PR 420 in main 62cd5514e, Codex

Besitz: isolierter Browser-Test im Frontend, poi-map.tsx samt Test und Übergabe. Ziel: Karte mit echten MapLibre-Modulen, synthetischen Punkten und lokal beantworteten Rasteranfragen prüfen.

## M4-CRM-OSM-20261217 — PR 418 in main 40849d39, WebGL über PR 420 integriert (47 Tests grün, [Übergabe](../handshakes/codex-poi-osm-20261217.md)), Codex

Besitz: LaunchpadBoard, PoiPreview, neue POI-Karte, Tests und Übergabe. Abnahme: CRM-Dialog neben externer Karte, OSM nur auf Wunsch, schaltbare lokale Punkte ohne Weitergabe von Attributen.

## M0-GESCHAEFTSTAG-20261218 — PR 419 mit 10 grünen Prüfungen in main (c547ec483), main-CI läuft, Codex

Besitz: tests/test_psm_sachkunde.py und tests/test_artikel_pflichtdokumente.py, eigene Übergabe. Ziel: UTC-Tageswechsel ohne Änderung der produktiven Validierungen prüfen.

## M4-CRM-POI-ATTRIBUTE-20261217 — zur Abnahme (PR #415, 25 Parserfälle grün), Codex

Teilpaket des offenen OSM-Auftrags. Besitz: lib/maps/poi-import.ts, zugehöriger Parser-Test und eigene Übergabe. Ziel: GeoJSON-Eigenschaften für die spätere Importvorschau verlustfrei erhalten. Abnahme: verschachtelte Werte, Null, Zahlen und kollidierende Namen bleiben erhalten; keine Änderung von Koordinaten oder Quellobjekten. KML-ExtendedData und Kartenoberfläche bleiben separat offen. Kein Echtdatenimport.

## M4-POI-UNMOUNT-20261218 — zur CI-Abnahme, Codex

Besitz: POI-Vorschau, Komponententest und Übergabe. Nach Schließen ausstehende Dateiinhalte nicht parsen.

## M4-POI-LAUNCH-20261218 — zur CI-Abnahme, Codex

Besitz: Einstieg des WebGL-Tests über die CRM-Kachel und Übergabe.

## M4-CRM-INFOKARTE-20261214 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Nutzerauftrag 14.12.2026: Kachel Info-Karte unter CRM & Außendienst mit der geteilten Karte Futtermittelbetriebe PLZ 26 verbinden. Besitz: Launchpad-Konfiguration, LaunchpadBoard, Karten-Link-Helfer, zugehörige Navigationstests und eigener Handoff. Abnahme: Kachel und App-Suche öffnen die explizite HTTPS-Karte sicher in einem neuen Tab. Folgepaket: POI-Ebenen auf OpenStreetMap mit nachvollziehbarem KML-/GeoJSON-Import; Google My Maps ist die Quelle, kein OSM-Datenfeed. Keine Kundenkoordinaten übertragen, keine automatische Übernahme ungeprüfter Registerdaten von 2018.

Stand 14.12.2026: Kachel, App-Katalog und Suche öffnen die aufgelöste Kartenadresse. 23 Navigationstests, Typprüfung, ESLint, Agent-Handbuch und sieben Masken-/Katalogchecks grün. vor_push stoppt ohne TEST_DATABASE_URL. [Übergabe und offenes OSM-Folgepaket](../handshakes/codex-crm-info-karte-20261214.md). PR 359 nach zehn grünen Workflows als 50cf259 in main übernommen; main-CI läuft. PR 340 ist im Zielzweig von 338, PR 341 bis 343 sind in main. Doc-Drift-Neustart mangels Dispatch-Funktion weiterhin offen.

## M4-CRM-POI-IMPORT-20261214 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Teilpaket aus M4-CRM-POI-OSM. Besitz: `packages/frontend-web/src/lib/maps/poi-import.ts`, eigener Parser-Test und Import-Übergabe sowie dieser Eintrag. Ziel: KML-Ordner und GeoJSON-Punkte für eine lokale Vorschau in getrennte Ebenen überführen. Abnahme: Koordinatengrenzen, leere Werte, beschädigte Dateien und externe XML-Verweise stoppen oder werden gezählt ausgewiesen; keine stillen Punktverluste. Keine Netzwerkabfrage, Persistenz oder CRM-Zuordnung. Die Oberfläche bleibt separat offen. KMZ benötigt vorerst einen entpackten KML-Export.

Stand 14.12.2026: Parser erhält getrennte KML-Ordner einschließlich leerer und gleichnamiger Ebenen sowie verschachtelte Pfade. GeoJSON gruppiert über properties.layer. Akzeptierte und abgewiesene Datensätze werden gezählt; ungültige Koordinaten und nicht unterstützte Geometrien erhalten Positionsnummer und Fehlergrund. DTD, externe NetworkLinks, übergroße Dateien und übertiefe Ordner werden abgewiesen. [Import-Übergabe](../handshakes/codex-crm-poi-import-20261214.md). 24 synthetische Parserfälle, strenge Typprüfung und ESLint grün. Keine Echtdaten importiert; OSM-Oberfläche und fachliche Abnahme bleiben offen.

## M2-LAGER-FACHVERTRAEGE-20261204 — zur Abnahme, Codex

Zweig `codex/m2-lager-fachvertraege-20261204`. Dateibesitz umfasst Aktionsverträge der Lager-Masken und ihre fokussierten Tests. Abnahme durch Claude nach Übergabe. Keine Prüfstandsmigration.

Kontrolllauf und vorläufige Bewertung nutzen ihre deklarierten Kommandos. Fremdware respektiert den Abbruch im Eingabefluss. 31 Frontend-Tests bestanden. [Übergabe](../handshakes/codex-lager-fachvertraege-20261204.md)

Nachlieferung LG-05: Eigene Studio-Liste für Anlage, Positionsansicht und Buchung. PostgreSQL-Verträge decken Anlage, Schreibwirkung, Wiederholung und parallele Buchung ab. Die Browserabnahme bleibt offen.

Uebernahme Claude Code 04.12.: auf main nachgezogen, CLI-Register (`mask:lager/umlagerung:positionen`) ergaenzt; Backend-Vertraege gegen den Pruefstand gruen (7, inkl. paralleler Buchung), Frontend 40 gruen, Typpruefung gruen.

## M2-VERKAUF-FACHVERTRAEGE-20261204 — zur Abnahme, Codex

Zweig `codex/m2-verkauf-fachvertraege-20261204`. Dateibesitz umfasst den Aktionsvertrag für Dauerauftragsstammdaten sowie die O2C-Leseprojektion und Maskenanbindung für offene Auftragspositionen.

Daueraufträge zeigen die fachliche Nummer und werden mit Bestätigung und Begründung deaktiviert. Die Liste offener Auftragspositionen zeigt Lieferrestmengen aus DocFlow und öffnet den Auftrag. [Übergabe](../handshakes/codex-verkauf-fachvertraege-20261204.md)

## ARCH-IMPACT-PREFLIGHT-WIRE — zur Abnahme, Cursor Cloud Agent

Meilenstein: M0 / Architecture OS Qualitaet.
**Owner:** Cursor Cloud Agent (bc-e746f00c). **Stand:** zur Abnahme 2026-11-29 (Europe/Berlin). Status `abgeschlossen` erst nach Merge; kein Self-Merge.
**Ziel:** `vor_push` druckt den Impact-Preflight vor dem Pruefstand-Zwang; Fail-safe auf alle Register; selektive Register nur mit `VOR_PUSH_SELECTIVE_REGISTERS=1` (Standard aus); AGENTS-Anti-Loop-Absatz; Protocol After.
**Abnahme:** `tests/test_vor_push.py` 45 passed, `tests/test_architecture_impact_preflight.py` 26 passed, `tests/test_architecture_impact_map.py` 25 passed, ohne Postgres. Smoke ohne `TEST_DATABASE_URL`: Impact-Druck, danach SystemExit wegen fehlendem Pruefstand (Exit 1).
**Handoff:** `drucke_impact_preflight` sitzt nach dem Konfliktmarker-Check und vor `_pruefstand_umgebung`. Selektive Register bleiben aus, bis `VOR_PUSH_SELECTIVE_REGISTERS` exakt `1` ist. `unmapped_structural`, unbekannte Register-IDs und Map-Fehler pruefen alle `REGISTER`. Die CLI-Datei ist unveraendert; der Import ist lazy. AGENTS-Anti-Loop liegt in diesem Slice.
**Dateibesitz:** `scripts/vor_push.py`, `tests/test_vor_push.py`, `AGENTS.md` (Absatz), `docs/architecture/agents/architecture-protocol.md`, `docs/architecture/agents/architecture-os-rollout-prompt.md`, `docs/architecture/quality-gates/architecture-drift-checks.md`, Wire-Abschnitt in `docs/architecture/quality-gates/architecture-impact-preflight.md`, `docs/agent-ops/slices/ARCH-IMPACT-PREFLIGHT-WIRE.yaml`, Workboard-Zeile.
**Nicht:** Generator-Umbau, Evidence-Vertrag, CLOUD-AGENT-PG-DISPATCH, CLI-Neufassung, externes Hook-Home, Auftrag C, Selective default-on. MAP-Eintrag bleibt unveraendert.
**Blocked_by:** ARCH-IMPACT-PREFLIGHT-CLI — erfuellt, PR #239 ist auf main.

## PREISE-OHNE-SCHEINWERTE-20261104 — lokal abgenommen, Codex

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex (Slice Preisquellen). **Stand:** reserviert 2026-11-04. **Ziel:** Historie und Kundenpreis nur aus fachlich passenden Quellen oder mit ausdruecklichem 404 liefern. **Dateibesitz:** ausschliesslich die zwei Preis-Endpunkte in `mask_frontend_bridges.py`, zugehoerige Tests und eigene QA; Workboard-Integration durch Lead. **Abnahme:** keine erfundenen Preise, Kunden oder Daten; Mandanten-/Auth-Vertrag unveraendert; negative Vertragstests ohne DB-Abfragen. **Stand:** Implementierung und HTTP-/OpenAPI-Vertragstest mit produktivem Fehlerhandler geprueft (1 passed, Exit 0, ohne DB); generierte Projektionen synchronisiert; alle Doc-Generator-Checks, Pagination, Godfile, SQL-Fstrings und fuenf Feldvertraege gruen; Doc-Drift 0. **Ergebnis:** Beide Wege liefern 404 ohne erfundene Daten und ohne DB-Abfrage. Tagespreishistorie und Kundenvereinbarungen erfordern Artikel bzw. Kunde und … (gekuerzt; Volltext unter PREISE-OHNE-SCHEINWERTE-20261104 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## GESAMTINTEGRATION-20261105 — lokal abgenommen, Codex Lead

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: die vollstaendig gruenen PR-Staende 104/106/108/110/111/112 in einem eigenen pruefbaren Integrationszweig zusammenfuehren. Basis PSM 2a43fd5dc einschliesslich der Tabellenstilllegungen; zusaetzlich Omnibox 29c5e8ea0, Preis 059c7e744 und VVVO d991345d7. Besitz: Konfliktaufloesung dieser eigenen Slices, generierte Projektionen, gemeinsame gezielte Pruefung und eigener QA/Handshake. Keine fremden Hauptbaumdateien uebernehmen, keine Live-Migration oder Rechtevergabe. Abnahme: gemeinsame Verträge, Artefaktabgleich und Gesamt-CI; Branch-Schutz bleibt aktiv, reguläre Review erforderlich.

## VVVO-MANDANTENFILTER-20261105 — lokal abgenommen, Codex Lead

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: VVVO-Pruefung und Sachkunde-Status nur per ID und Mandant lesen; das VVVO-Update eigenstaendig mandantenfiltern und Erfolg nur bei tatsaechlich aktualisierter Zeile melden. Fremde und unbekannte IDs antworten gleich. Dateibesitz: app/services/compliance_vvvo_sachkunde_service.py, eigener PostgreSQL-TEMP-Verhaltenstest, QA/Handshake und dieser Anhang im Branch codex/vvvo-mandantenfilter-20261105. Abnahme: eigene Aenderung, fremde/fehlende ID, unveraenderte Fremddaten und simuliertes Umhaengen zwischen Lesen/Schreiben; bestehende Service-Tests. Keine Registerzusammenfuehrung, Rollenfreigabe, produktive Migration oder neue DB. Pruefstand valeo_probe nach Statuspruefung, nur eigene TEMP-Daten mit Rollback; dies beweist SQL-Praedikate, keine JWT-/RLS-Gesamtfreigabe.

Abnahme VVVO-MANDANTENFILTER: 21 Tests bestanden, Gegenprobe alter Service 3 gezielt rot/1 gruen. Eigene TEMP-Daten … (gekuerzt; Volltext unter VVVO-MANDANTENFILTER-20261105 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## CI-134-NACHLAUF-20261114 — lokal abgenommen, Codex Subagent ci_dependency_audit

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: konkrete roten Jobs von PR134/e733d8828 beheben (Backend, Frontend, Scanner-Reproduktion). Besitz zunaechst Analyse exakter Logs, danach nur durch Lead zugewiesene eindeutig betroffene Dateien, eigene Tests/QA. Keine Gates/Schwellen senken oder pauschale Wiederholung; bestandene Security-Audits erhalten. Abnahme gezielte Regression und exakter CI-Nachlauf. Keine DB/Container pro Test. Workboard/Integration Lead.

## M0-VOR-PUSH-PRUEFKETTE-20261119 — zur Abnahme, Claude Code (M0)

Owner: Claude Code. Meilenstein: M0 (gruene Basis). Nutzerauftrag 19.11.2026: wiederkehrende CI-Rotursachen (nicht registrierte Routen/Tabellen/Masken, nicht aktualisierte Verzeichnisse, Drift der Test-DB) nicht mehr vergessen.
Ergebnis: scripts/vor_push.py (Pruefstand wie CI, alle Register, betroffene Tests gestaffelt, stiller DB-Skip = Fehler), scripts/tabellenkatalog_lineage.py (Lineage ohne DB), tests/test_vor_push.py, CLAUDE.md-Abschnitt. Ein lokaler Claude-Code-Hook blockiert jeden Push bei Rot.
Befund dabei: valeo_probe nur aus Alembic (ohne Seed und Rollen) liess Inventur- und POS-Retoure-Tests lokal scheitern, die als "Umgebung" galten.
Dateibesitz: scripts/vor_push.py, scripts/tabellenkatalog_lineage.py, tests/test_vor_push.py, CLAUDE.md (Abschnitt).

## M3-JOURNAL-SCHREIBER-20261119 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3 laut docs/roadmap/fahrplan-verkaufsprodukt.md (Integritaet: Periodensteuerung fuer alle Schreiber).
Ziel erreicht: Das Journal wird nur ueber FinanceTransactionService geschrieben. Ratsche tests/test_journal_schreiber_ratsche.py: Rohschreiber 9 -> 0.
Umgestellt: Abgrenzung, Buchungsvorlagen, Massenimport, Konnektorlaeufe, POS-Tagesabschluss. Ohne Journal: Periodenabschluss (Scheinkopf), Lagergeld (keine USt/OP), Bestandskorrektur/Inventur (Menge als Betrag), manueller OP-Ausgleich. Offene Posten lesen das Nebenbuch domain_erp statt des leeren public.offene_posten.
Offen: POS-Umsatzsteuer (Handshake an Codex docs/agent-ops/handshakes/claude-an-codex-pos-umsatzsteuer-20261119.md), Lagergeld-Abrechnung als Ausgangsrechnung, Bestandsbewertung, Migration public.offene_posten entfernen (nach #157), Saldenvortrag/Jahresabschluss.
Dateibesitz: … (gekuerzt; Volltext unter M3-JOURNAL-SCHREIBER-20261119 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## M3-STORNO-GEBUCHT-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3 (Integritaet Journal/Abschluss). PR #164.
Befund: FinanceTransactionService.reverse setzt das Original auf reversed und bucht die Gegenbuchung posted. Abschluss, UStVA, Bilanz/GuV/BWA, Kontenblatt, Kontenabfrage, Nebenbuch-Abstimmung (subsidiary_ledger), Bankabgleich und DATEV-Export zaehlten nur posted -> jeder Storno als negative Buchung (Entwicklungsdatenbank: drei Faelle).
Ergebnis: status IN ('posted', 'reversed') an allen Stellen; Ratsche und Datenbankprobe tests/test_journal_storno_gebucht.py.
Folgend (eigene PRs): #165 Schein-Fibu (public.offene_posten/buchungen/konten/anlagen) entfernt + Nebenbuch-Abstimmung echt; #167 Finanz-Altwege ohne Migration; #166 POS-Umsatzsteuer je Satz (auf #161).
Dateibesitz: bank_reconciliation.py, chart_of_accounts.py, financial_reports.py, subsidiary_ledger_reconciliation.py, finance/ustva.py, … (gekuerzt; Volltext unter M3-STORNO-GEBUCHT-20261123 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## M3-FIBU-ALTSPEICHER-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3. PRs #165 (Schein-Fibu), #167 (Finanz-Altwege, gestapelt auf #165).
- PR #165: app/routers/fibu_router.py und public.offene_posten/buchungen/konten/anlagen entfernt (Buchen am Journal vorbei, Mahnstufe ohne Mahnung, Zahlungslauf ohne Zahlung); Nebenbuch-Abstimmung je Nebenbuch gegen Sammelkonto (SKR03 1400/1600) ueber posted+reversed; public.nebenbuch_abstimmungen erstmals per Migration mit RLS.
- PR #167: Wechselkurse, Buchungsschemata, Kostenstellen, Abschlusschecklisten, Intercompany in app/finance/router.py (Tabellen ohne Migration, DELETE Checkliste ohne Wirkung, zwei unerreichbare Wege) entfernt; fuehrend /exchange-rates, /booking-templates, /kostenrechnung, /closing-checklists. Ratsche tests/test_finance_modelle_frisch.py.
Dateibesitz: app/finance/router.py, models.py, schemas.py, steuerschluessel.py (DEBITORENKONTO), app/core/container_config.py, … (gekuerzt; Volltext unter M3-FIBU-ALTSPEICHER-20261123 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## CUSTOMER-MASTER-PROFILE-UEBERNAHME-20261119 — zur Abnahme, Claude Code (M2, Codex-Pause)

Owner: Claude Code (uebernommen von Codex, PR #153, Codex ruht 19.-22.11.2026). Branch claude/uebernahme-kundenstamm-20261119.
Codex' Stand unveraendert uebernommen; dazu: main eingemergt; ADR in die Pflichtform gebracht (Status/Datum, Kontext, Entscheidung, Konsequenzen); Aktion stammdaten_pflegen als high mit Bestaetigung (Server verlangt Begruendung; aendert Bank/Steuer); Reiter-Vertrag auf die kanonischen partner_*-Gruppen; Zahlungsbedingung/Standardtour/Spediteur bis zum Lookup in unsupportedFields (keine Eingabe technischer Schluessel); USt-IdNr./EU-Betriebsnummer als fachliche Kennung freigegeben.
Mitbehoben, weil Codex' strengerer Feldvertrag (produktive OpenAPI statt Test-App) es aufdeckte: ueberdeckte GET /einkauf/anfragen(/{id}) in app/einkauf/router.py entfernt (die OpenAPI zeigte den toten untypisierten Weg).

## M3-EIN-MAHNWEG-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3 ("Ein Mahnweg statt drei").
Befund: /dunning/process|run (eigene Stufen-/Gebuehrenlogik), /finance/mahnlauf/run (FinanceDunningService) und "Mahnstufe eskalieren" samt Maskenaktion open-items/{id}/actions/mahnen (eigener Verlauf domain_finance.finance_mahnstufen_audit, keine Mahnung, keine Stufe am Posten) liefen nebeneinander. Der Mahnlauf eskalierte bei jedem Lauf (zweimal am Tag = Stufe 2) und setzte ohne Mahnregeln erfundene Gebuehren 5/10/20 EUR an. POST /dunning legte Mahnungen an Regeln und Fristen vorbei an; PUT /dunning/{id}/paid zifferte den Posten ohne Zahlungsbuchung aus.
Ergebnis: FinanceDunningService.run_dunning ist der eine Weg (Auswahl Rechnung/Posten/Debitor, Stichtag, commit-Schalter); erneute Mahnung erst nach Ablauf der Frist der letzten Mahnung; hoechste Stufe mahnt nicht endlos; ohne Regeln 409; prozentuale Gebuehr und … (gekuerzt; Volltext unter M3-EIN-MAHNWEG-20261123 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

## M3-MAHNSTUFEN-VERLAUF-ENTFERNEN-20261123 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (ein Mahnweg, Nachzug zu #168). domain_finance.finance_mahnstufen_audit hat seit dem einen Mahnweg keinen Leser und keinen Schreiber mehr; Migration mahnstufen_verlauf_entfernen_20261123 entfernt sie (haelt bei Zeilen bestehender Mandanten an; Rueckweg aus pg_dump mit RLS).

## M2-NAVIGATION-PLATZHALTER-20261123 — zur Abnahme, Claude Code (M2)
Meilenstein: M2. Sechs Maskenaktionen standen als "nicht verfuegbar" (stubReason), obwohl sie nur navigieren: Fahrer -> Tourenplanung/Dokumentenablage, Fahrzeug-Stamm -> Fahrzeugliste, Bewerbungen/Einwilligung -> Einwilligungserklaerungen und zurueck zu den Bewerbungen. Jetzt navigationRoute + localEffect "navigation" auf bestehende Zielmasken; Ratsche aktionen_nicht_verfuegbar 24 -> 18. Offen bleiben 18 echte Platzhalter (Drucken, Unfallanzeige, Einwilligung erteilen/widerrufen, Profile, Frachtprobe ...).
Dateibesitz: app/core/screen_definitions_capture.py, app/core/screen_governance.py, tests/test_bewerbung_einwilligung_masken.py, erzeugte Kataloge.

## M2-CONTROL-CENTER-NACHWEIS-20261123 — zur Abnahme, Claude Code (M2)
Meilenstein: M2. Das Control-Center laeuft ueber den Fach-Host IntakeWeighingPage mit registriertem Admin-Renderer (ControlCenterSurface, useDomainDispatch); die Nachweiskette app/core/mask_runtime_evidence.py kannte admin_workbench nicht und fuehrte die Route als "handgebaut". Eintrag ergaenzt, Ratsche handgebaut_routen 3 -> 2, Studio-Katalog Gate E. Verbleibend handgebaut: annahme/abrechnung, lager/materialfluss.

## M0-VOR-PUSH-FIXTURVERTRAG-20261123 — zur Abnahme, Claude Code (M0)
Meilenstein: M0. scripts/vor_push.py nimmt tests/test_multi_domain_uix_fixture_contract.py immer mit (woertliche Kopien der ScreenDefinitions im Frontend; #172 war erst in CI rot). Hook-Kopie ~/.claude/hooks/vor_push.py nachgezogen.

## M3-SALDENVORTRAG-20261123 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Hauptbuch: Saldenvortrag, Jahresabschluss). Neue Fachaktion POST /api/v1/finance/closing/saldenvortrag (FINANCE_ADMIN): erst wenn alle zwoelf Perioden des Jahres gesperrt sind, eine Eroeffnungsbuchung am 01.01. des Folgejahres - Bestandskonten gegen 9000, Jahresergebnis auf 0860 Gewinnvortrag / 0868 Verlustvortrag (SKR04 2970/2978); gebucht = posted+reversed; ein Jahr nur einmal (409). SKR03-Einrichtung legt 9000/0860/0868 an.
Offen: GuV-/Bilanz-Abschlussbuchungen (Abschlusskonten) und Ergebnisverwendung als eigene Schnitte; Maskenaktion im Abschluss-Cockpit.
Dateibesitz: app/services/finance_saldenvortrag_service.py, app/api/v1/endpoints/finance_actions.py (Saldenvortrag), app/finance/steuerschluessel.py (SKR03_KONTEN), tests/test_saldenvortrag.py.

## M3-POS-UMSATZSTEUER-20261119 — zur Abnahme, Claude Code (M3)
Meilenstein: M3. PR #166. Handshake docs/agent-ops/handshakes/claude-an-codex-pos-umsatzsteuer-20261119.md (Codex-Pause, von Claude umgesetzt).
Befund: POST /pos/tagesabschluss buchte den ganzen Kassenumsatz brutto auf 8400, ohne Umsatzsteuer.
Ergebnis: Kassiervorgang speichert Brutto je Satz (pos_fiscal_transactions.vat_breakdown, Migration pos_ust_je_satz_20261119); Abschluss bucht je Satz Erloes netto und Umsatzsteuer ueber genau einen Verkaufs-Steuerschluessel aus domain_erp.tax_keys; Altvorgaenge ohne Saetze sperren; alle Pruefungen vor der TSE-Signatur.
Dateibesitz: app/api/v1/endpoints/compat.py (Tagesabschluss), app/finance/steuerschluessel.py (kassen_verkaufsschluessel), app/services/fiscalization/service.py, app/services/pos_accounting_service.py, Tests test_pos_umsatzsteuer_je_satz, test_process_kernel_wave1_contracts.

## M5-PRODUKTION-GEHEIMNISSE-PFLICHT-20261124 — zur Abnahme, Claude Code (M5)
Meilenstein: M5 (Produktions-Compose ohne Vorgabepasswoerter und ohne Dev-Token). docker-compose.production.yml: alle Geheimnisse (Postgres, OIDC-Client, Keycloak-DB/-Admin, Grafana-Admin) als ${VAR:?...} - ohne gesetztes Geheimnis bricht der Start ab statt mit leerem Kennwort zu laufen. Vertragstest tests/test_produktion_compose_geheimnisse.py (Pflicht, keine Vorgabewerte, kein API_DEV_TOKEN). check_production_readiness --contract-only: ready.
Offen in M5: Geheimnisse rotieren (Passwoerter stehen in der Git-Historie, s. README-DOKU-20261110), Sicherung mit Restore-Probe, Mandanten-Anlage als ein Kommando, Agent-Schreibfreigabe schliessen (Nutzerentscheid vor Go-Live).

## M0-EFFECT-REDOS-20261123 — lokal abgenommen, Codex Lead
Befund GitHubDependabot710/GHSA-7589-6fvf-x4pw: effect3.21.3 im pnpm-Lock ueber @prisma/config6.19.0, behoben ab3.22.1. Besitzer Lead: package.json nur effect-Override, pnpm-lock.yaml nur gezielte Aufloesung, eigener enger Sicherheitsnachweis/QA/Handshake. Erst Pfad/Version/Integritaet pruefen; keine fremden node_modules, DB/Container oder generellen Paketupdates; keine Ausnahme/Schwellenlockerung.

23.11 Effect: exakt3.22.1, eingefrorener Lock-Check36 Workspaces und isolierter Integritaets-/ReDoS-Verhaltenstest bestanden. Keine DB-/Docker-/fremde Installationsaenderung. QA und Handshake effect-redos-20261123; main-Integration/Sicherheitsnachlauf offen.

## M3-LAGERGELD-RECHNUNG-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Lagergeld als Ausgangsrechnung). Der Lagergeld-Lauf stand auf "posted" ohne Rechnung, Erloes oder offenen Posten. Neu: POST /api/v1/inventory/storage-fees/runs/{run_id}/rechnungen legt je Einlagerer einen DocFlow-Rechnungsentwurf (sales_invoice, Quelle lagergeld) mit einer Position je Lagergeld-Zeile an; Verkaufs-Steuerschluessel ausdruecklich (keine Vorgabe), wiederholbar ohne Doppel. Freigabe und Buchung ueber die Belegmaske.
Dateibesitz: app/services/lagergeld_rechnung.py, app/domains/inventory/api/storage_fees.py, tests/test_lagergeld_rechnung.py.

M2-READVIEW-IMPORT: Detail- und Cockpit-Maske verwenden direkte Modulimporte. Die 77 Mask-Builder-Testdateien sind mit 562 Tests gruen. main b881f45da integriert, beide Workboard-Eintraege erhalten, OpenAPI-Drift-Check gruen.

## M3-BESTANDSBEWERTUNG-BUCHUNG-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Bestandsbewertung Schnitt 2, gestapelt auf PR #184). Bestandskorrektur, Schwund, MHD-Abschreibung und Inventurdifferenzen erzeugen einen Buchungsentwurf (draft) zum gleitenden Durchschnitt: Zugang Soll Bestand an Gegenkonto Zugang, Abgang Soll Gegenkonto Abgang an Bestand, Konten nur aus domain_einkauf.lager_kontenzuordnung (keine Ersatzkonten). Gebucht wird ueber den Freigabeweg des Hauptbuchs (APPROVAL-001). Fehlt Bewertung oder Zuordnung: Bestand operativ gebucht, Luecke gemeldet (melde_fehlende_bewertung). Fix: positive adjustment zaehlte im Durchschnitt als Abgang.
Befund: Advisory GHSA-6jcc-5g8w-32mx (i18next deepExtend, DoS, moderate, veroeffentlicht 23.11.2026 20:53 UTC) sperrte den Node-Dependency-Gate aller PRs (i18next 25.5.3, behoben ab 26.3.4).
Ergebnis: Herstellerfix (ADR-080) — i18next ^26.3.4, Lock 26.7.2; gemergt als #183 (4859a973d).

## M0-VOR-PUSH-SPERRE-20261124 — zur Abnahme, Claude Code (M0)
Meilenstein: M0. scripts/vor_push.py nimmt selbst die Pruefstand-Sperre (%TEMP%/valeo_vor_push.lock, PID-Pruefung, verwaiste Sperre wird uebernommen, Frist 45 min). Bisher sperrte nur der Claude-Code-Hook; eine Sitzung, die vor_push direkt aufrief, baute valeo_probe mitten in fremden Laeufen neu auf. Der Hook setzt VALEO_PRUEFSTAND_SPERRE=gehalten (keine Doppelsperre). Gilt damit fuer Claude, Cursor und Codex, sobald sie scripts/vor_push.py aus main nutzen.

## M4-CR-P0-MANDANTENLECK-20261123 — zur Abnahme, Cursor (M4, P0)
Meilenstein: M4. Owner: Cursor. Stand: zur Abnahme; nach Merge #178 auf main `90d553658` nachgezogen (PR #188).
Quelle: docs/abnahme/domaenen/crm.md (D04) / Reifematrix 20261123 (PR #181).
P0-Luecken geschlossen: CR-01 lookup ohne tenant_id; CR-01 KIM customers ohne Mandantenfilter; CR-03 KIM-Ansprechpartner ohne Filter; CR-04 _kunde_finden Fallback public.kunden ohne Mandant; CR-11 CrmMergeService ohne tenant_id; zusaetzlich CustomerService.get_from_db_any_key Altbestand-Fallback.
Dateibesitz: app/core/public_kunden_mandant.py, app/services/business_partner_service.py (search_lookup), app/api/v1/endpoints/crm_kim.py, app/api/v1/endpoints/crm_360_sql.py, app/services/crm_merge_service.py, app/services/customer_service.py (Altbestand-Fallback), tests/test_m4_cr_p0_mandantenleck.py, QA docs/quality-assurance/m4-cr-p0-mandantenleck-20261124.md, Workboard.
Abnahme: Integrationstest gegen PostgreSQL mit Fremdmandant 404/leere Liste; eigener Mandant bleibt lesbar; CI/Review offen.
Hinweis Bahn: M4-LO-P0 (ops_fahrer/transporte, PR #190) und M4-PM-P0 (Charge/Freigabe) bleiben offen fuer Bahn Logistik bzw. Produktion.

## STAMM-GEBINDERECHNUNG-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Mengeneinheiten nach a.eins, Schnitt 2a, PR #187). Reiner Rechenkern app/core/gebinde_rechnung.py: Gebindetypen 0-9 (6/7 deaktiv wie in a.eins), Ergebnismenge mit Rundung, Anzahl aus effektiver Menge mit Anbruch, Faktorherkunft (speziell vor allgemein). Fehlender Faktor -> GebindeNichtRechenbar, nie geraten. Offen 2b: Gebindefelder am Stamm und Anbindung an Belegpositionen.

## STAMM-MENGENEINHEITEN-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Nutzerauftrag 24.11.2026: Mengeneinheiten nach a.eins, PR #186). Felder der Grundmengeneinheit (Nummer, Langtext, ISO-Name, DataNorm, Statistikkennzeichen, Rundung 0-4 nur nach oben bei aktiven Einheiten, Preisbezug, UN-Mengeneinheit Rec. 20), mitgelieferte Grundeinheiten, eRechnung liest den UN-Code aus dem Stamm, Maske stammdaten/mengeneinheit erweitert. Fachgrundlage docs/design/mengeneinheiten-aeins-uebernahme.md.

## STAMM-GEBINDERECHNUNG-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Mengeneinheiten nach a.eins, Schnitt 2a, PR #187). Reiner Rechenkern app/core/gebinde_rechnung.py: Gebindetypen 0-9 (6/7 deaktiv wie in a.eins), Ergebnismenge mit Rundung, Anzahl aus effektiver Menge mit Anbruch, Faktorherkunft (speziell vor allgemein). Fehlender Faktor -> GebindeNichtRechenbar, nie geraten. Offen 2b: Gebindefelder am Stamm und Anbindung an Belegpositionen.

## M3-BESTANDSBEWERTUNG-GLEITEND-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Bestandsbewertung Schnitt 1, PR #184; Nutzerentscheid gleitender Durchschnitt). Einstandspreis beim Lagerzugang aus DocFlow (unit_cost/total_cost, Storno zum Zugangspreis), app/services/bestandsbewertung.py: gleitender_durchschnitt und bewerte je Lagereinheit; nicht umrechenbare Einheit -> BewertungNichtBestimmbar. Schnitt 2 (Buchungsentwurf) gestapelt auf diesem Zweig.

## M3-PREISBEZUG-POSITION-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3/M4 (kaufmaennischer Rechenkern, Nutzerauftrag 24.11.2026). app/core/kaufmaennisch.py als eine Quelle der Positionsrechnung (DocFlow _line_amounts delegiert): Decimal durchgaengig, kaufmaennisch je Position gerundet, Belegsumme aus gerundeten Positionen. document_items.price_unit_quantity (Preis je Preisbezugsmenge, Bestand 1 = bisherige Bedeutung); Menge bleibt in ihrer Einheit, Umwandlung uebernimmt den Preisbezug. Golden Master tests/golden_master/diesel_220050.json (9 Positionen, 660,10 statt 660,11). Offen: beleg_anlage.position_in_preiseinheit rechnet Menge in die Preiseinheit um und nutzt float - auf Preisbezug umstellen.

## M0-TEST-CONVERT-WARTEN-20261124 — zur Abnahme, Claude Code (M0)
Meilenstein: M0. native-docflow-convert.test.tsx griff synchron auf die Positionszeile des Uebernahme-Dialogs zu, die erst nach dem Dialog rendert; unter CI-Last rot (#186, Lauf 45371355464 Versuch 1). Test wartet jetzt auf die Zeile (findByLabelText); 5 Laeufe hintereinander gruen.

## M3-BERICHTE-NUR-GEBUCHT-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3. Bilanz, GuV und BWA (financial_reports.py) zaehlten Journalbuchungen ohne Status mit (je.status IS NULL); domain_erp.journal_entries.status ist auf frischer Installation nullbar ohne Vorgabe. Jetzt nur posted/reversed wie alle Journalleser (#164); Ratsche in tests/test_journal_storno_gebucht.py. Offen: status NOT NULL mit Vorgabe draft per Migration (Bestand pruefen).

## M4-BESTANDSBUCHUNG-IDEMPOTENT-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Schnitt 2b-2, Nutzerauftrag 24.11.2026). domain_inventory.bestandsbuchung_schluessel (PK tenant+schluessel, RLS je Befehl, FK auf die Bewegung): Belegfluss (docflow_lagerzugang, Schluessel je Position/Storno) und Lagerplatz (WarehouseService.book_stock_movement, WMS idempotency_key, Pickbestaetigung) beanspruchen den Schluessel vor allen Wirkungen. Wiederholung, parallele Zweitbuchung und Abbruch getestet. Offen: LVS-Buchungsverantwortung (lvs_relevanz aus PR #191) - welcher Weg bestandsfuehrend ist.

## M4-FOLGEARTIKEL-FK-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Coverage-Matrix Artikelmodell, Punkt Beziehungen referenziell). domain_shared.artikel_folgeartikel: zusammengesetzte Fremdschluessel (tenant_id, artikel_nr|folge_artikel_nr) auf articles (tenant_id, article_number), ON UPDATE/DELETE CASCADE, Pruefbedingung verschieden; Anlageweg antwortet 404 statt 500. Bestand frisch und gewachsen: 0 Zeilen.

## M3-JOURNAL-STATUS-PFLICHT-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Folge aus PR #195). domain_erp.journal_entries.status: Vorgabe draft, NOT NULL, Pruefbedingung auf die vier Status des Buchungsdienstes (draft/posted/cancelled/reversed). Gewachsener Bestand: 0 Eintraege ohne Status, Migration in zurueckgerollter Transaktion geprueft.

## M3-SALDENVORTRAG-AKTION-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3. Maskenaktion Saldenvortrag buchen in fibu/abschluss-checklist-detail (Studio): POST /api/v1/finance/closing/saldenvortrag mit Eingabe Jahr, Recht finance.closing.saldenvortrag (Projektion aus finance_admin), dangerLevel high, forbiddenForAgents (ADR-086). Fachweg seit PR #174.

PR 179, CI-Lauf 45472996604: Die Kontaktmaske liest die kanonische CRM-Route mit einer typisierten data-Huelle. Die gemeinsame Entity-Projektion uebernimmt die Kontakt-ID und die vier Kopffelder; position stammt aus job_title. Der Feldvertrag prueft die deklarierten Projektionspfade. Kontakt aus der Altlastenliste entfernt. Sechs Feldvertrags- und HTTP-Tests unter der gemeinsamen Pruefsperre bestanden.

## M4-BUCHUNGSDIENST-SCHLUESSEL-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung, Schritt 1). InventoryService.process_stock_movement nimmt buchungsschluessel (bestandsbuchung_schluessel, PR #194) und commit=False (Transaktion beim Aufrufer) - Voraussetzung, damit die 13 Direktschreiber auf den einen Dienst umgestellt werden koennen.

## M4-KONSOLIDIERUNG-KORREKTUR-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung Schritt 2, gestapelt auf PR #200 und #201). Bestandskorrektur/Schwund/MHD (inventory_operations.create_bestandskorrektur) bucht ueber InventoryService.process_stock_movement mit Buchungsschluessel korrektur:<id>: echter Vorher-/Nachherbestand statt 0, Unterdeckung 422. Ratsche-Baseline inventory_operations 2->1.

## M4-STORNO-BEWERTUNG-KONSISTENT-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4/M3 (Bestandsbuchung und Bewertung, gestapelt auf PR #202). inventory_correction_service.storno_korrektur markierte auch das Original mit storno_ref; die Bestandsbewertung las das als Storno - ein stornierter Zugang ergab Bestand -10 statt 10. Rueckverweis entfernt (storno_ref nur vorwaerts). Umstellung des Storno-Dienstes auf InventoryService folgt (Mock-Tests in test_dom_inv_004 vorher auf echte DB umstellen).

## M0-JOURNALTEST-OHNE-DDL-20261125 — zur Abnahme, Claude Code (M0)
Meilenstein: M0 (main ohne haengende Laeufe). tests/test_journal_status_pflicht.py (aus PR #196) spielte die Migration auf der echten domain_erp.journal_entries zurueck und vor; ALTER TABLE wartete in der vollen CI-Suite hinter offenen Transaktionen frueherer Tests ohne Ende (#201, Backend 90 min, abgebrochen). Jetzt Einordnungslogik an einer temporaeren Kopie, lock_timeout 5 s; mit gleichzeitig offener Lesetransaktion auf der Journaltabelle gruen.

## M4-KONSOLIDIERUNG-FUTTER-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Futterproduktion (feed_inventory_link_service.book_snapshot_movements) ueber InventoryService.process_stock_movement: echter Bestandsverlauf statt 0/0, Unterdeckung abgewiesen (Freigabe 409 statt negativem Lagerbestand), Buchungsschluessel futter:<auftrag>:<ef>:<art>; Dienst nimmt source_document_type/id. Ratsche: feed_inventory_link_service 1->0.

## M4-KONSOLIDIERUNG-INVENTUR-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Inventurverbuchung (inventory_counts.post_inventory_count) ueber InventoryService.process_stock_movement mit Buchungsschluessel inventur:<zaehlung>:<zeile>: echter Bestandsverlauf statt 0/0, Artikelbestand mandantengebunden (vorher WHERE id ohne Mandant), kein Phantomlager 'INVENTUR' mehr (422). Ratsche: inventory_counts 1->0.

## M5-UMGEBUNG-AGENTENMATRIX-20261125 — zur Abnahme, Claude Code (M5)
Meilenstein: M5 (Nutzerentscheid 25.11.2026). app/core/umgebung.py: VALEO_UMGEBUNG local|ci|staging|production, nicht gesetzt = production (geschlossen). Agenten schreiben autonom nur in LOCAL/CI ueber alle deklarierten Kommandowege; STAGING/PRODUCTION Freigabe je Aktion; Fachregeln der Maske gelten ueberall. docker-compose.yml setzt local. Fiskaly-Werte aus .env.example entfernt (Werte nicht ausgegeben). Bestand der Umgebungen: docs/security/umgebungen-und-agentenrechte.md (nur LOCAL und CI in Betrieb).

## M7-M8-VORARBEITEN-20261125 — zur Abnahme, Claude Code (M7/M8)
Abhaengigkeiten M7/M8 gegen M6 und Bestand: docs/roadmap/m7-m8-vorarbeiten.md. Ohne M6 startbar: Loeschkonzept, Installationsprobe, Demo-Mandant, Lizenzpruefung, Helm. Pruefpunkte Aufbewahrungsfristen (gobd_retention: Buchungsbelege 8 statt 10 Jahre seit BEG IV, PSM 3, DueV 7, Fristbeginn Kalenderjahresende) - Bestaetigung durch Steuerberater/Fachbereich offen, kein Code geaendert.

## M6-SPIEGEL-KUNDEN-20261125 — zur Abnahme, Claude Code (M6)
Objektart kunde in der Spiegeluebernahme (domain_crm.customers): Kundennummer, Name, Anschrift, USt-ID, Sperre; wiederholbar, Aenderungen mit Felddifferenz, Fremdbestand als Fehlerzeile. L3-Debitorennummer ohne Ziel bis ADR Stufe 3b - im Differenzbericht 'nicht_zugeordnet'. Dateibesitz: app/services/spiegel_uebernahme.py, tests/test_spiegel_uebernahme.py.

## M6-SPIEGEL-BESTAND-20261125 — zur Abnahme, Claude Code (M6)
Objektart bestand: erster Abzug bucht Anfangsbestand ueber InventoryService (opening_balance, Schluessel spiegel:bestand:<artikel>:<lager>); Folgeabzuege vergleichen L3-Bestand mit dem Lagersaldo aus dem Bestandsjournal (direction_sql) und melden Abweichungen, ohne zu buchen (auch bei unveraendertem L3-Inhalt). Fremdbestand ohne Quellreferenz, unbekannter Artikel/Lager = Fehlerzeile. Gestapelt auf #212.

## M6-SPIEGEL-OP-ABGLEICH-20261125 — zur Abnahme, Claude Code (M6)
OP-Abgleich L3 (FIBU_OP1) gegen domain_erp.offene_posten ueber das Partnerkonto (L3-Nummer = debtor/creditor_account, Nutzerentscheid 25.11.): je Posten gleich/abweichend/fehlt in VALEO, dazu fehlt in L3 und Salden je Konto; liest nur, schreibt nur das Spiegelprotokoll. Anfangs-OP-Uebernahme bleibt Saldenvortrag unter Finance. Dateibesitz: app/services/spiegel_op_abgleich.py, tests/test_spiegel_op_abgleich.py.

## M6-L3-TESTDATENABZUG-20261125 — zur Abnahme, Claude Code (M6)
Nutzerangabe: L3 = Firebird mit SQL-Maske und Calc-Uebergabe. Runbook docs/migration/m6-l3-testdatenabzug.md mit Firebird-Abfragen (3 Artikel je Gruppe, Bestand, pseudonymisierte Kunden, OPs, Belege) und DSGVO-Regeln (pseudonymisiert in der Abfrage, nur lokal, nicht an KI-Dienste, eigener Testmandant, Loeschen mit Protokoll). scripts/l3_testdaten_import.py: Klartextsperre (E-Mail/Telefon/IBAN/Strasse), Ausgabe nur Zaehlwerte, --loeschen nur fuer l3-test*. .gitignore sperrt l3_abzug_*.

## M6-SPIEGEL-LIEFERANTEN-20261125 — zur Abnahme, Claude Code (M6)
Objektart lieferant -> domain_einkauf.lieferanten (fuehrender Kreditorenstamm laut ADR); L3-KREDITORKTO = creditor_account am Partner (Nutzerentscheid 25.11.); Landwirt als Kunde und Lieferant = ein Partner mit beiden Konten; Testdatenabzug um Lieferanten-Abfrage ergaenzt.

## M7-LOESCHPRUEFUNG-20261126 — zur Abnahme, Claude Code (M7)
Loeschpruefung nach gobd_retention: Belege (Docflow) und Journal je Kategorie in_frist/gesperrt/loeschbar mit IDs, Lieferschein ueber verknuepfte Rechnung, Loeschsperren, Ablaufhemmung (Vorbehalt ohne Festsetzungsfrist-Datum). Nur Bericht, keine Loeschung. Dateibesitz: app/services/loeschpruefung.py, tests/test_loeschpruefung.py.

## M6-SPIEGEL-PREISE-20261126 — zur Abnahme, Claude Code (M6)
Objektarten preisliste/artikelpreis/kundenpreis (app/services/spiegel_preise.py): Preistabelle -> price_lists, Artikelpreis mit Gueltigkeit und Staffel -> price_list_items, Kundenpreis -> business_partner_price_agreements. Preisbezug je Preiseinheit verlustfrei in den Einzelpreis (sonst Fehlerzeile; Diesel 168,79 je 100 l = 1,6879). Konditionen/Aktionen offen.

## M6-SPIEGEL-BELEGABGLEICH-20261126 — zur Abnahme, Claude Code (M6)
Taeglicher Belegabgleich L3 gegen nachvollzogene VALEO-Belege (source_system='l3', source_ref=L3-Nummer): gleich/abweichend (Datum, netto, brutto)/nicht nachvollzogen, fehlt in L3, Summen je Belegart; liest nur. Testdatenabzug um Belegabfrage ergaenzt.

## M6-SPIEGEL-KUNDENRABATTE-20261126 — zur Abnahme, Claude Code (M6)
Objektart kundenrabatt: L3 WWS_KUNDRABATT (nur Prozent) -> business_partner_discount_items (Kaskadenstufe customer_article_discount), Test bis get_customer_article_discount. Aktionen/Rabattstaffeln offen (Rangfolge in der Kaskade fachlich klaeren); KONDITIONEN ist Lohn, entfaellt.

## M7-LOESCHLAUF-20261126 — zur Abnahme, Claude Code (M7)
Nutzerentscheid 26.11.: Vier-Augen-Freigabe. Loeschauftrag (domain_shared.loeschauftraege, Migration loeschauftrag_20261126) beantragt -> freigegeben (zweite Person, nie Agent/technisches Konto, DB-Check) -> ausgefuehrt mit Loeschnachweis ohne Inhalte; nur mit Festsetzungsfrist-Datum; erneute Pruefung bei Ausfuehrung; freigeschaltet: Handelsbriefe, Lieferscheine ohne Buchungsbezug.

## M3-PERSONENKONTEN-20261126 — zur Abnahme, Claude Code (M3)
Nutzerentscheid 26.11.: Personenkonten im Hauptbuch. journal_entry_lines.partner_konto (Migration personenkonto_journalzeile_20261126); FinanceTransactionService nimmt es als Zeilenzusatz; Ausgangsrechnung (SalesPostingService.post_ausgangsrechnung_with_op) und Eingangsrechnung setzen Debitor-/Kreditorkonto des Partners; app/finance/personenkonto.py: Sammelkonten je Kontenrahmen, Saldenliste je Personenkonto. Fix Nebenbuchabstimmung: Kreditoren suchte LIKE '44%' (im SKR03 Erloese), Debitoren LIKE '14%' (im SKR04 Vorsteuer) -> Sammelkonto des Kontenrahmens. Weitere Buchungswege (Gutschriften, Abrechnungen) folgen.

## M6-AKTIONSPREISE-20261126 — zur Abnahme, Claude Code (M6)
Nutzerentscheid 26.11.: guenstigerer Preis gilt. Kaskadenstufe aktion (Preisliste Typ aktion, nach der Preisliste, nur wenn guenstiger; Kontrakt/Kundenpreis gehen vor; nicht additiv). Spiegeluebernahme aktion/aktionspreis aus WWS_AKTIONSPREISE; auf Lager/Kundenauswahl beschraenkte Aktionen = Fehlerzeile.

## M6-SALDENABGLEICH-20261126 — zur Abnahme, Claude Code (M6)
Monatlicher Saldenabgleich L3 (DEBITOREN/KREDITOREN, Saldo zum Monatsende) gegen personenkonto.saldenliste je Personenkonto: gleich/abweichend/fehlt in VALEO, fehlt in L3, Zeilen ohne Personenkonto; liest nur. Gestapelt auf #223.

## M3-PERSONENKONTEN-WEGE-20261126 — zur Abnahme, Claude Code (M3)
Personenkonto auch in Verkaufs-/Einkaufsgutschrift und Ernte-Abrechnung; Storno kopiert es. Ernte-Abrechnung: Verbindlichkeitskonto ohne Angabe = Kreditorenkonto des Kontenrahmens (vorher fest 3300 = im SKR03 Wareneingang); Aufwandskonto-Vorgabe 5000/5490 (SKR04-Stil) bleibt offene Fachfrage. BEFUND Selbstfakturierung (self_billing.py Buchungsweg): importiert nicht vorhandenes Modell Buchung -> Weg bricht ab (500); inhaltlich zudem falsch (Soll Kreditor an Erloes 4200, USt auf 1400 = Forderungen). Neubau ueber Finance braucht Entscheid zur USt-Pauschalierung (§ 24 UStG). Offen: Genossenschaft, Fracht.

## M3-PERSONENKONTEN-GEN-FRACHT-20261126 — zur Abnahme, Claude Code (M3)
Personenkonto auch fuer Genossenschaft (Auseinandersetzungsguthaben § 73 GenG: Kreditorenkonto des Partners ueber business_partner_cooperative_memberships.membership_number) und Fracht (Spediteur als Lieferant). Damit tragen alle Journal-Buchungswege auf die Sammelkonten das Personenkonto, ausser der defekten Selbstfakturierung (Entscheid USt-Pauschalierung offen).

## M7-LIZENZPRUEFUNG-20261126 — zur Abnahme, Claude Code (M7)
Lizenzpruefung: app/core/lizenz.py (Ed25519-Signatur ueber kanonisches JSON: Kunde, Module, Mandanten, Ablauf), ModuleRegistry.is_enabled schneidet in STAGING/PRODUCTION (VALEO_UMGEBUNG ausdruecklich) mit der Lizenz; ohne gueltige Lizenz nur core. Herstellerwerkzeug scripts/lizenz_ausstellen.py (privater Schluessel nie im Repo). Produktions-Compose setzt VALEO_UMGEBUNG=production und verlangt Lizenzdatei + oeffentlichen Schluessel.

## M3-GOVERNANCE-BESCHLUESSE-20261201 — zur Abnahme, Claude Code (PR #263, ADR-089 Schnitt 11a)

Governance-Kern: Organe, Mandate, Sitzungen, Beschluesse, Abstimmungen und Nachweise; gefasst ist nicht wirksam (archiviertes Protokoll, Zweitbestaetigung Vorsitz, ggf. Nachtragspruefung § 48 Abs. 2 GenG). Migration `governance_beschluesse_20261201` mit festem DDL. `scripts/check_fachrollen.py` nimmt die Teilnehmerklassen `RESOLUTION_ADMIN` und `SYSTEM_ADMIN` der Beschlussordnung ausdruecklich aus (`KEINE_FACHROLLEN`): sie sind keine Anmelderollen.

## M3-GENO-ZUFLUSS-20261130 — zur Abnahme, Claude Code (PR #262)

Dividendenzufluss nach § 44 Abs. 2 EStG: Zufluss ist der im GV-Beschluss bestimmte Auszahlungstag, sonst der Tag nach der Beschlussfassung (bisher der Beschlusstag; am Jahreswechsel das falsche Jahr fuer den Freistellungsauftrag). Beschluss nimmt `auszahlungstag`; die Mitgliederabrechnung rechnet mit `zuflusstag()`. Dazu die Production-Readiness-Gap-Analyse der eG-Finanzbuchhaltung (`docs/quality-assurance/geno-production-readiness-gap-20261130.md`) und ADR-087 (Nettozuschreibung). Keine Migration.

## STUDIO-AKTIONEN-DEKLARIERT-20261202 — zur Abnahme, Claude Code (PR #264)

Ratsche `aktionen_nicht_deklariert` 264 -> 0: tote Oeffnen-/Bearbeiten-Knoepfe entfernt, echte Wege deklariert (Maskenkommandos, Fachwege, lokale Wirkung), Seiten auf `useMaskRowCommands`. Uebernahme M2-CRM-ROLLENPOSTFACH von Codex (ruht bis ca. 06.12.). Nebenbefunde: Bearbeiter aus dem Token statt aus dem Rumpf (Klaerfall, Nachweisraum), Klaerfall-Zuordnen scheiterte mit 422. Betriebsprofil: Maske auf die Felder der Ressource, Bearbeiten ueber den Teil-PUT, VVVO-Nr. als eigene Spalte (Futtermittellieferung, Rueckruf, QS; Migration `crm_betriebsprofil_vvvo_20261202`), Kontaktname als lesbares Gegenstueck zur Kontakt-ID. Routen-Tests pruefen auch die Produktions-App main:app; Altlast `config/mask_endpoint_altlast.json` dadurch leer (6 -> 0). QA: `docs/quality-assurance/masken-aktionen-deklariert-20261202.md`.

## BELEGMASKE-PARTNER-NEUANLAGE-20261202 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026 (Belegmaske, Schritt 2 von 4): Das Partnerfeld im neuen Beleg sucht schnell (150 ms Verzoegerung, bisherige Treffer bleiben beim Weitertippen stehen, Pfeiltasten/Enter/Esc ohne Maus) und bietet "Neuen Kunden/Lieferanten anlegen" an - als Knopf und bei "kein Treffer". Der Sprung merkt den Belegentwurf (sessionStorage, nur dieser Tab), die Stammanlage kehrt nach dem Speichern mit dem neuen Partner in den Beleg zurueck (`runtime/stamm-ruecksprung.ts`, nur interne Ruecksprungziele). Kunden- und Lieferantenanlage fuehren das Feld Suchbegriff (leer = Vorschlag, gehoert dem Geschaeftspartner). Tests: `stamm-ruecksprung.test.ts`, `lookup-field.test.tsx`, `native-create.test.tsx`, `tests/test_suchbegriff.py`. Artikel in der Position (03.12.): Auswahl statt Freitext (`/belege/{art}/artikel-auswahl`, Suchbegriff/Nummer/Name ueber Index), die Wahl fuellt Bezeichnung, Einheit, Steuerschluessel, Charge (FEFO) und Preis (Preiskaskade `pricing.calculate_price`, nur mit Preisrecht) vor und zeigt Lagerplatz, letzten erhaltenen und angebotenen Preis des Partners (`/artikel-vorbelegung`, `app/services/beleg_artikel.py`, Migration `beleg_artikel_indizes_20261203`); Belegmasken 1.16.0. Folgt: Lieferadresse/Abladestelle mit Ruecksprung, Kopffelder als Auswahl, Nummernreservierung, Belegauswahl ueber das Nummernfeld, Ratsche gegen freie Bezugsfelder.

## BELEGMASKE-ABLADESTELLE-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026: Lieferadresse und Abladestelle werden gewaehlt, nicht getippt. Neues Kopffeld `lieferung.abladestelle` (Auswahl aus den Anschriften des Geschaeftspartners, `/belege/{art}/abladestellen?partner=`): oben die zuletzt fuer diesen Artikel bzw. zuletzt ueberhaupt benutzte, dann Standard- und Lieferanschriften. Beim Speichern prueft der Server, dass die Anschrift zum Partner des Belegs gehoert, und schreibt den Adresstext (`app/services/beleg_abladestellen.py`, eingebunden in Anlegen und Aendern). "Neue Abladestelle" legt als Schnellanlage am Feld eine Lieferanschrift am Geschaeftspartner an (Stammdaten, CRM-Schreibrecht) und waehlt sie sofort - auch im Dialog "Beleg bearbeiten", ohne dessen Eingaben zu verlieren. Nebenbefund aus #266 behoben: im Dialog "Beleg bearbeiten" fehlte der Partner fuer die Positionsvorbelegung (letzte Preise); der Belegkopf liefert `partner_id`, der Dialog gibt ihn weiter (`runtime/BezugsKontext.ts`). Belegmasken 1.17.0. Tests: `tests/test_beleg_abladestellen.py`, `abladestelle.test.tsx`.

## STEUER-WAVE-A2-20261203 — zur Abnahme, Claude Code

Zentrale Steuerfindung (`app/finance/steuerfindung/`): 16 fachliche Kategorien mit Art und Rechtsgrundlage, versionierte Saetze je Mandant (`domain_erp.steuersaetze`, Migration `steuersaetze_20261203`, RLS, Freigabestatus; Saat 19/7/0 %, § 24 7,8 %/5,5 % ab 2025; Einrichtung neuer Mandanten ueber `richte_skr03_ein`) und die deterministische Entscheidung je Position (`engine.bestimme`). Tests nach den Faellen der Vorgabe Abschnitt 16 (1-19 auf Entscheidungsebene, Versionierung, keine stillen Annahmen): `tests/test_steuerfindung.py`, `tests/test_steuersaetze.py`. Anbindung an Belegposition und Gutschrift folgt in Wave B/C; keine produktive Konten-/Buchungsaenderung.

## STEUER-WAVE-B1-20261203 — zur Abnahme, Claude Code

Steuerstatus des Geschaeftspartners mit Gueltigkeit (Vorgabe 03.12.2026 Abschnitt 3): vorhandene `domain_crm.supplier_tax_profiles` erweitert (Migration `partner_steuerstatus_20261203`: Bestaetigung, Quelle, Nachweis, Pruefstatus, § 24-Umsatzgrenze, Wertepruefungen), `app/finance/steuerfindung/partnerstatus.py` (Status am Datum fuer die Steuerfindung, Erfassung ohne Ueberschreiben der Historie), Kundenakte-Aktion "Steuerstatus" und Anzeige im Reiter Steuern. Steuerart am Partner = nur noch Ansaessigkeit; Landwirt-Arten als unbestaetigter Status uebernommen. Tests: `tests/test_partner_steuerstatus.py` (Jahreswechsel, Zweifel, Umsatzgrenze, Pflegeweg, Datenuebernahme).

## STEUER-WAVE-B2-20261203 — zur Abnahme, Claude Code

VIES-Pruefung mit Protokoll (Vorgabe 03.12.2026 Abschnitt 6): `app/finance/steuerfindung/ust_id_pruefung.py` (VIES-REST mit anfragender eigener USt-IdNr., Status NOT_CHECKED/VALID/INVALID/QUALIFIED_*/SERVICE_UNAVAILABLE/REVIEW_REQUIRED, ungueltig != Ausfall), Tabelle `domain_crm.ust_id_pruefungen` (Migration `ust_id_pruefungen_20261203`, RLS), Lesepfad und Wiederholungslauf `/finance/ust-id/pruefungen[/wiederholen]`; die Aktion "Steuerangaben" prueft geaenderte EU-Nummern sofort, ohne das Speichern bei Ausfall aufzuhalten. BZSt-qualifiziert vorgesehen, Anbindung nach Zugang. Tests: `tests/test_ust_id_pruefung.py`.

## STEUER-WAVE-B3-20261203 — zur Abnahme, Claude Code

Gutschriftsverfahren (Vorgabe 03.12.2026 Abschnitt 4, Testfaelle 23/24): Vereinbarung mit Datum, Gueltigkeit und Nachweis (Migration `selbstfakturierung_20261203`), Pruefung "vorherige Vereinbarung am Liefertag" in Ausstellung, Buchung und Erntefreigabe; steuerlicher Widerspruch als eigener Vorgang (`app/finance/steuerfindung/gutschrift.py`, `POST /self-billing/{id}/widerspruch`): Rechnungswirkung entfaellt, Vorsteuerkorrektur offen, Dokument unveraendert, Protokoll am Beleg. Tests: `tests/test_selbstfakturierung.py`; bestehende Gutschrift-Suiten gruen.

## STEUER-WAVE-C1-20261203 — zur Abnahme, Claude Code

Steuerfindung am Beleg (Vorgabe 03.12.2026): je Position entschieden aus Artikel (Steuerklasse, neue Merkmale Urerzeugnis/forstwirtschaftlich - Migration `steuerfall_merkmale_20261203`, Artikelmaske), Partnerstatus, VIES-Status, Ansaessigkeit und Warenbewegung (neuer Baustein `warenbewegung` mit Abgangs-/Bestimmungsland; Folgebelege erben die Bausteine ihrer Zielart - vorher gingen bei der Umwandlung alle Kopfbausteine verloren). Pruefend statt ersetzend bis Wave D: Hinweise im Belegkopf, Entscheidung je Position und Abweichungen im Protokoll bei der Freigabe, `GET /belege/{art}/{id}/steuerpruefung`; keine Sperre. Belegmasken 1.22.0. Tests: `tests/test_steuerfindung_beleg.py`.

## STEUER-WAVE-C2-20261203 — zur Abnahme, Claude Code

Nachweismanagement (Vorgabe 03.12.2026 Abschnitte 5/7): `domain_compliance.steuernachweise` (Migration `steuernachweise_20261203`) mit Status, Frist, Verantwortlichem, Eskalation und Referenz (MRN); bei der Freigabe eines Verkaufsbelegs mit Auslandsziel automatisch angelegt (`steuerfindung.beleg.nachweisbedarf`), Status fliesst in die Steuerfindung (ausstehend = Wiedervorlage, Frist ueberschritten = "fehlt"-Hinweis), Register-Gelangensbestaetigung zaehlt als Nachweis, Folgebelege nutzen den des Vorgaengers. API `/finance/steuernachweise[/{id}/erfassen]`. Tests in `tests/test_steuerfindung_beleg.py`.

## STEUER-WAVE-C3-20261204 — zur Abnahme, Claude Code

§ 13b-Tatbestand als Auswahl je Position (Abs. 1, Abs. 2 Nr. 1-12; `metadata.rc_tatbestand`, beim Speichern geprueft, im Bearbeiten-Dialog uebernommen), Reverse Charge in der Steuerfindung nur mit Tatbestand. Neuer Kopfbaustein `einfuhr` (Zoll-MRN, Datum, EUSt, abziehbar) fuer Wareneingang und Eingangsrechnung; Erfassungshinweis entfaellt mit MRN. Belegmasken 1.23.0. Tests in `tests/test_steuerfindung_beleg.py`.

## STEUER-WAVE-D1-20261204 — zur Abnahme, Claude Code

Zuordnung Steuerkategorie -> Konten/UStVA-Kennzahlen/DATEV-BU als eigenes, versioniertes Objekt mit Freigabe (Vorgabe 03.12.2026 Abschn. 9/10): `domain_erp.steuerzuordnungen` (Migration `steuerzuordnungen_20261204`), `app/finance/steuerfindung/zuordnungen.py` mit SKR03-Vorlage 2026 als Entwurf (DATEV-BU leer - Kanzlei), Freigabe nur vollstaendig mit Begruendung (Finance-Admin), freigegeben unveraenderlich. API `/finance/steuerzuordnungen` (Liste mit fehlenden Feldern, Vorlage, Entwurf pflegen, freigeben). **Fachliche Freigabe durch den Nutzer/die Kanzlei steht aus.** Tests: `tests/test_steuerzuordnungen.py`.

## SONAR-CI-HAERTUNG-20261204 — zur Abnahme, Claude Code

Anlass PR #281 (CE-Abbruch bei SonarCloud, "Too many duplication references"). Duplikat-Messung ohne deklarative Routentabellen (`route-builders/**/generated/**`, Konsistenz per check-routing-integrity.mjs), Binaerdateien aus der Analyse, `sonar.typescript.tsconfigPaths` (archivierte tsconfigs), Ersatzzeichen U+FFFD in `mask-builder-customer.json` behoben plus Kodierungspruefung, JUnit-Bericht `test-results.xml`, Coverage-Vorabpruefung (`scripts/sonar_coverage_preflight.py`, begruendete Mehrdeutigkeiten in `config/sonar_coverage_mehrdeutig.json`), begrenzte Wiederholung nur bei Infrastrukturfehlern (`scripts/sonar_ce_einordnung.py`), Quality Gate bleibt verbindlich. Begruendung aller Ausschluesse: `docs/quality-assurance/sonar-ausschluesse.md`. Offen: coverage relative_files, Sonar-Architekturmodell.

## STEUER-WAVE-C-REVIEW-20261205 — zur Abnahme, Codex

Follow-up zu PR #279/#280: Manuelle Nachweiserfassung validiert die Referenz vor dem Schreiben.
Die §-13b-Auswahl ohne fachliche Voraussetzungen ergibt Pruefbedarf, auch in Freitextpositionen.
Regressionsfaelle in `tests/test_steuerfindung.py` und `tests/test_steuerfindung_beleg.py`; PostgreSQL-Nachweis
ueber PR-CI, wenn der gemeinsame Pruefstand nicht erreichbar ist. Keine Aenderung historischer Belege.
Die doppelte Wiedervorlage bei Folgebelegen und der Einfuhr-Hinweis sind getrennte Folgepunkte.

## MIGRATIONS-DRIFT-GATE-20261206 — zur Abnahme, Claude Code

Migrations- und Schema-Drift-Gate (Nutzerauftrag 06.12.): `check_migration_safety.py` (destruktive Schritte nur begruendet, gemergte Migrationen unveraenderlich), `check_migration_roundtrip.py` (neue Migrationen zurueck/hoch auf frischer DB), `generate_schema_constraints.py` (Regel-Schnappschuss `docs/admin/schema-constraints.json`, CI-Check auf dem rein migrierten Stand, Drift-Bericht gegen gewachsene DB). CI-Schritte in quality-gate.yml, Register in vor_push und Impact-Map. Fibu-Integrationstest `tests/test_fibu_integration.py`; dabei behoben: Steuerjournal zeigte bei normal gebuchten Belegen keinen Beleg (`reference` statt `document_number`). Dev-DB migriert (Sicherung, Dublettenpruefung, Drift-Reparatur), Branchenvorlage in `testmandant-agrar` uebernommen. Beschreibung `docs/quality-assurance/migrations-drift-gate.md`.
- 2026-12-07 Claude: ZM-Entgeltaenderungen (UStAE 18a.4) getrennt von Berichtigungen (18a.5, Monatsfrist) - Branch claude/zm-entgeltaenderung-20261207, Faelle 13-15.
- 2026-12-07 Claude: D3e-Haertung nach Code-Review (Auswahlfelder strikt, Gegenbeleg-Kette, bewegte Lieferung, Einkauf vorlaeufig, VIES aller Beteiligten, Freigabesperre bei Klaerung) - Branch claude/d3e-haertung-20261207.
- 2026-12-07 Claude: ZM-Randfaelle nach Review (Nachberechnung positiv, Aenderungszeitpunkt, § 108 AO, Berichtigung nach Entgeltaenderung) - Branch claude/zm-randfaelle-20261207.
- 2026-12-07 Claude: D3e-Randfaelle nach zweitem Review (Einheiten, kumulierte Teilverkaeufe, VIES-Nachweis zum Stichtag, Positivliste Rechnungsstatus) - Branch claude/d3e-randfaelle-20261207.
- 2026-12-07 Claude: Fristen konservativ (bundesweit, regional nur mit Freigabe, Wiedervorlage), ZM-Nullsummen und Export Erst-/Berichtigungsmeldung - Branch claude/fristen-zm-export-20261207.
- 2026-12-07 Claude: E-Rechnung EN 16931 aus der Steuerentscheidung (AE/VATEX-EU-AE Dreieck, K, G), KoSIT-Validator im Quality Gate - Branch claude/en16931-dreieck-20261207.
- 2026-12-07 Claude: Sonar-Gate main (Zuverlaessigkeit D): 11 Altbefunde behoben - async_sessionmaker in 7 CRM-Diensten, Row-Zugriff Zahlungslauf, Sortierung Tour-Fracht - Branch claude/sonar-main-zuverlaessigkeit-20261207.
- 2026-12-07 Claude: Anzahlungen und Kz 41/42 (Fall 19) - Anzahlungsrechnung/Schlussrechnung, freigegebener Anzahlungsschluessel als Vorschlag - Branch claude/anzahlungen-kz42-20261207.
- 2026-12-07 Claude: ZUGFeRD-PDF/A-3 repariert (factur-x 3, eingebettete Schriften, OutputIntent) und Mustang/veraPDF im Quality Gate - Branch claude/zugferd-pdfa-mustang-20261207.
- 2026-12-07 Claude: Anzahlungsverrechnung bei der Schlussrechnung (Buchung + OP) und BT-113/BT-115/BT-25 in der E-Rechnung - Branch claude/anzahlung-verrechnung-20261207.
- 2026-12-07 Claude: Alte Einkaufs-Zahlungslaufwege entfernt (Entscheidung 07.12.), /payment-runs mit ISO-20022-Schemapruefung des pain.001 - Branch claude/zahlungslauf-altwege-20261207.
- 2026-12-07 Claude: Zahlungen in der Fibu (Zahlungseingang Bank an Forderung, Zahlungslauf Verbindlichkeit an Bank, Skonto als Klaerung) - Branch claude/zahlungen-fibu-20261207.
- 2026-12-07 Claude: E2E-Test der Steuer-/Belegkette (Dreieck mit Anzahlung, KoSIT, Fibu, Zahlung, ZM, UStVA, Periodenabschluss) - Branch claude/e2e-steuerkette-20261207.
- 2026-12-07 Claude: Z1 kanonische Partner-Bankverbindung mit Vier-Augen-Freigabe, Zahlungslauf nur an freigegebene IBAN - Branch claude/partner-bankverbindung-20261207.
- 2026-12-07 Claude: Bestands- und Gap-Analyse Zahlungsverkehr (docs/specs/finanz/zahlungsverkehr-bestand-gap.md) - Branch claude/zahlungsverkehr-gap-20261207.
- 2026-12-07 Claude: Z3 Bankabgleich bucht (Bank an Forderung / Verbindlichkeit an Bank, Zahlungslauf-Bestaetigung Geldtransit an Bank, zweiter Abgleichsweg delegiert) - Branch claude/bankabgleich-bucht-20261207.
- 2026-12-08 Claude: Z2a OP-Schreiber ohne Buchung - Skonto-Auszifferung und Zahlungsmeldungen ueber den Zahlungseingangsweg, Storno mit Gegenbuchung - Branch claude/z2-op-schreiber-20261208.
- 2026-12-08 Claude: Z2b OP-Anlage ohne Buchung - Dauerauftrag als Rechnungsentwurf, Strecke/WF-Trigger/Memo-Verrechnung ohne OP, Ratsche - Branch claude/z2b-op-anlage-20261208.
- 2026-12-08 Claude: Z2d-1 WE/RE - Streckenlieferung bucht Wareneinsatz an WE/RE (Docflow Direktlieferung), Bewertungshierarchie, Liste geliefert/nicht berechnet, Produktivmarke, ADR Entwicklungsphase - Branch claude/z2d-we-re-20261208.
- 2026-12-08 Claude: Z2d-2 Eingangsrechnung verrechnet WE/RE (WE/RE + Differenz Aufwand an Kreditor), Verrechnungstabelle, Storno, Rechnung vor Lieferung, Position korrigieren - Branch claude/z2d2-we-re-verrechnung-20261208.
- 2026-12-08 Claude: Z2d-3a Belegmaske - Streckenlieferung bestaetigen statt einlagern, Sammelrechnung (Wareneingang uebernehmen), Preis/Menge laut Rechnung; Docflow-Adapter store/confirm - Branch claude/z2d3-strecke-docflow-20261208.
- 2026-12-08 Claude: Gemeinsamer Pruefstand - scripts/pruefstand.py (status/sync/run, fremde Migrationen aus Git, Neuaufbau nur valeo_probe), gemeinsame Sperre, Hook nutzt sync; Baseline-Gate: Migrationen keine Nachfolgemodule - Branch claude/pruefstand-sync-20261208.
- 2026-12-08 Claude: Z2d-3b alte Streckenstruktur entfernt (Tabelle, Router, Screen, Seiten), buchungslose Strecken-OPs per Folgemigration mit Produktivmarke, Strecke-Menue auf Docflow und WE/RE - Branch claude/z2d3b-strecke-altstruktur-20261208.
- 2026-12-08 Claude: Pruefstand-Werkzeug holt fremde Migrationen in aktueller Fassung (Branch-Spitzen vor log -S; Rueckweg-Korrekturen wurden verfehlt) - Branch claude/pruefstand-quelle-20261208.
- 2026-12-08 Claude: Z2d-4 Streckenvorgang (Auftrag -> Streckenbestellung) und Rohertrag je Vorgang (erwartet/vorlaeufig/endgueltig), Studio-Liste - Branch claude/z2d4-streckenvorgang-20261208.
- 2026-12-09 Claude: Z2c-1 Mengenabzug mit Schlussabrechnung zur Lieferung (Kopfbaustein lieferabschluss, Restmenge WE/RE an Wareneinsatz, Abzugsgrund je Verrechnung) - Branch claude/z2c-schlussabrechnung-20261208.
- 2026-12-09 Claude: Abrechnungsmodell A-D Schritt 1+2 - Kategorie/Behandlung je Ernteposition, physischer Schwund als eigene Warenbewegung, Docflow-Kommando Qualitaetsabrechnung uebernehmen (B Menge, C Preis, D eigene Positionen) mit REST-Zugang, Rohertrag je Vorgang je Behandlung - Branch claude/abrechnung-kategorien-20261208.
- 2026-12-10 Claude: ERS ueber Docflow Schnitt 1 - Erntefreigabe: Gutschrift = Warenwert mit Warenposition (B in dt, Preis je t, Nachweis-Hash), Steuer der Ware nur auf den Warenwert; Leistungen D als sales_invoice-Entwurf mit Leistungsartikel/Verkaufs-Steuerschluessel aus dem Stamm; Fracht = Leistung an den Landwirt - Branch claude/ers-docflow-20261210.
- 2026-12-10 Claude: ERS ueber Docflow Schnitt 2 - Aufrechnung Kreditor/Debitor (app/finance/aufrechnung.py) automatisch beim Buchen der Leistungsrechnung, Storno oeffnet beide Posten, Zahlungslauf haelt Ernte-Gutschrift bis zur gebuchten Leistungsrechnung zurueck - Branch claude/ers-docflow-20261210.
- 2026-12-15 Claude: ERS ueber Docflow Schnitt 3 - die Erntefreigabe stellt die Gutschrift als DocFlow-Beleg aus und bucht sie in ihrer Transaktion (anlegen, freigeben, buchen; `harvest_acceptances.invoice_id` = Beleg-Kopf; Pflichttexte Gutschrift/§ 24/§ 19, Druck als "Gutschrift"; Steuerkontext der Steuerfindung an der Warenposition, Vorsteuerschluessel gueltig am Lieferdatum). Widerspruch, Vorsteuerkorrektur, Beanstandung und Klaerung als Fachaktionen der Belegmaske auf `domain_docflow.gutschrift_einwaende`; offener Einwand sperrt Zahlungsvorschlag und Zahlungslauf. Dublettenpruefung der Gutschrift nur ueber die Ernteannahme. Altweg `self_billing_invoices` wird nicht mehr geschrieben, Abbau in eigenem PR; E-Rechnung 389 folgt (PR 1c) - Branch claude/gutschrift-einwaende-docflow-20261215. Belegmasken 1.34.0.
- 2026-12-15 Claude: ERS ueber Docflow PR 1c - E-Rechnung 389 der Gutschrift: Verkaeufer = Landwirt (Anschrift, Steuernummer BT-32 bzw. USt-IdNr., Kontakt, IBAN, Lieferantennummer als BT-29 wegen BR-CO-26), Kaeufer = Mandant; § 24 als Hinweis (BT-22), § 19 als Kategorie E mit Befreiungsgrund; Hinweis "Gutschrift". Vom KoSIT-Validator (XRechnung 3.0.2) angenommen; fehlende Stammangaben werden angefordert. Aktion E-Rechnung an der gebuchten Gutschrift (`gutschrift.erechnung`) - Branch claude/gutschrift-erechnung-20261215. Belegmasken 1.35.0.
- 2026-12-10 Claude: Standardartikel als Vorschlag bei der Ersteinrichtung (app/services/standardartikel.py, 21 Vorschlaege in 5 Gruppen, an-/abwaehlbar, vor Uebernahme aenderbar), Standardrolle am Artikel als fester Bezug der Ernteabrechnung - Branch claude/standardartikel-vorschlaege-20261210.
- 2026-12-10 Claude: Standardrollen nach ueberarbeiteter Vorgabe (Rahmen statt Sortiment) - 13 Dienstleistungsrollen (Fracht, Maut, Energie, Siloblasen, Trocknung, Reinigung, Lagergeld, Verwiegung, Umschlag, Labor, Mahlen, Mischen, Verpackung), Vorschlag uebernehmen oder vorhandenen Artikel zuordnen, Maske admin-suite/standardartikel im Ersteinrichtungs-Assistenten, Sammelaktionen in NativeListPage - Branch claude/standardrollen-maske-20261210.
- 2026-12-10 Claude: Artikel -> Warengruppe als mandantengebundener Fremdschluessel (articles.warengruppe_id, eindeutige Bestandszuordnung, Klaerliste; Freitext bleibt Kontierungsgruppe) - Branch claude/warengruppe-fk-20261210, gestapelt auf #332.
- 2026-12-10 Claude: Warengruppen-Branchenprofil Agrarhandel (11 Hauptgruppen, 164 Gruppen, versioniert/optional/idempotent, Schritt Warengruppen im Ersteinrichtungs-Assistenten; Standardrollen in ihre Dienstleistungsgruppe) - Branch claude/branchenprofil-warengruppen-20261210, gestapelt auf #334.
- 2026-12-10 Claude: Artikelmodell Agrarhandel - Wettbewerbs-/Gap-Analyse mit Quellen (AMIC, Business Central) und ADR 'Rahmen statt Sortiment' (docs/specs/stammdaten/, docs/adr/adr-artikelmodell-20261210.md) - Branch claude/artikelmodell-analyse-20261210.
- 2026-12-10 Claude: CI-Reparatur - langgraph-sdk 0.4.16 wechselt auf meteorjson, langgraph-checkpoint-sqlite importiert orjson undeklariert; langgraph-sdk==0.4.15 und orjson==3.11.7 fest - Branch claude/ci-orjson-pin-20261210.
- 2026-12-10 Claude: LangGraph-Zwischenstaende in PostgreSQL statt SQLite (domain_shared.agent_workflow_zwischenstaende, RLS); Bestellvorschlag-Freigabe wird in den Stand geschrieben; langgraph-checkpoint-sqlite entfaellt - Branch claude/workflow-zwischenstand-pg-20261210.
- 2026-12-11 Claude: Mengeneinheitengruppe am Artikel (articles.mengeneinheitengruppe_id, FK im Mandanten), Vorschlag je Warengruppe (warengruppen.mengeneinheitengruppe_id) aus dem Branchenprofil 2026.2 (7 Gruppen nach Spec 1.1 inkl. Saatgut nach EH, Grundeinheit eh), Kalkulationspreisbezug aus der Gruppe oder abweichend am Artikel; Freitext einheit_preiseinheit abgeloest - Spec preisbezug-saatguteinheiten PR 1, Branch claude/mengeneinheitengruppe-artikel-20261211, gestapelt auf #337.

## M0-DOC-SNAPSHOT-FF-20261212 — zur Abnahme, Codex

Dateibesitz: scripts/publish_docs_snapshot.sh, scripts/docs_snapshot_push.py, tests/test_docs_snapshot_push.py. GH013 bei abweichender Bot-Historie beheben. Nur die generierte Seite darf abweichen. Gleichzeitige Updates müssen geschützt bleiben. Sechs Tests mit lokaler Git-Historie und isoliertem Transport sowie Ruff grün. #343 ist in main (Merge 093122d). Der spätere Metrik-Folge-PR #342 ist in main (Merge f3d344c). Der letzte manuelle Doc-Drift-Lauf #25 vom 12.12.2026, 19:21 CET lag vor dem Merge von #343 und schlug fehl. Ein erneuter Lauf auf aktuellem main und der daraus entstehende Bot-PR sind noch nicht belegt; die verfügbare Browser-Sitzung ist nicht bei GitHub angemeldet und die GitHub-Schnittstelle bietet keinen Workflow-Dispatch.

## M4-VK05-KONTROLLLISTE-20261213 — zur Abnahme, Codex

Offener Teil aus VK-05 nach #344. Besitz: Kontrollliste in app/services/o2c_chain_service.py, tests/test_vk05_auswahl.py und dieser Eintrag. Kundengrenze, Währungstrennung, Einzelpositionen und Mengen je Einheit vor Probedruck prüfen. Rein lesend.

Stand 13.12.2026 auf main f3d344c. PostgreSQL-Job 150840085270 auf 32e0745 bestätigt alle sechs O2C-Tests einschließlich beider VK-05-Fälle. invoice_preview liest je Kunde, Filiale und Zeitraum genau einmal, erhält Quellversionen und trennt Restmengen je Währung und Einheit. Doppelte Positionen, Kundenwechsel, fehlende Einheiten/Währungen und unplausible Restmengen brechen die Vorschau ab. 20 VK-05- und 32 Saatguttests lokal grün, Ruff grün. Ohne lokalen PostgreSQL-Prüfstand bleibt die DB-Prüfung bei CI. Nächster Schritt: geschützte Verkaufsroute mit Berechtigungs- und Mandantentest, danach Maske und Probedruck. P1 bleibt offen, vor Buchung unter Sperre neu prüfen.

\#340 liegt auf #338, dessen Migration ist noch zu prüfen. #341, #342, #343 und #344 sind in main. Doc Drift Report nach #343 auf main auslösen und Bot-PR belegen, sobald der Workflow-Start verfügbar ist.

Parallel liefert #345 den PDF-Probedruck mit eigener Rechteprüfung. Vor der Anbindung an die Maske beide Pfade auf dieselben Berechtigungen und Positionsgrenzen prüfen. Die Kontrollliste ist eine interne Datenaufbereitung ohne externe Route.

## M4-VK05-LIEFERSCHEINAUSWAHL-20261212 — zur Abnahme, Codex

Ziel: lesende Auswahl ausgelieferter, noch fakturierbarer Positionen im bestehenden O2C-Dienst. Besitz: app/services/o2c_chain_service.py, tests/test_o2c_kette_docflow.py, tests/test_vk05_auswahl.py und Abnahmeblatt Verkauf mit generierter Übersicht. Abnahme: Zeitraum, Niederlassung, Kunde, Mandant, Teilrechnung, Storno und Direktrechnung. Keine Buchung oder neue Route. Live-Nachweis über PostgreSQL-CI.

Stand 12.12.2026 auf main 8ab9bea nach #341. Die Auswahl nutzt das Belegdatum in Betriebszeit und den Status completed (Auslieferung). Geschäftstage mit 23/25 Stunden, Eingabegrenzen und Parameterbindung lokal geprüft. Zehn neue Unit-Tests, 65 Regressionstests und acht Abnahmeblätter grün. Der O2C-Test verwendet einen eigenen Kunden, die vorhandene Transaktion und require_db ohne fest hinterlegte Zugangsdaten. Kein lokaler Prüfstand. In der PR-CI beide test_vk05_* in tests/test_o2c_kette_docflow.py mit Fixture k auf Ausführung prüfen. Danach geschützte Auswahl in der Verkaufsmaske und Probedruck vorbereiten. P1 bleibt offen, keine Buchungsfreigabe.

## M4-VK05-PRUEFREGELN-20261213 — zur Abnahme, Codex

Offener Abgleich nach #345 und #346. Besitz: app/services/o2c_chain_service.py, app/core/vk05_kontrolldruck.py und tests/test_vk05_auswahl.py. Beide Ausgaben verlangen dieselben Rechte vor der Auswahl und prüfen identische Mengen- und Positionsgrenzen. Keine Buchung, Migration oder externe Route.

Stand 13.12.2026 auf main 73fc2b8 nach #345 und #346. Beide Ausgaben verlangen vor der Abfrage Leserecht für Lieferungen und Bearbeitungsrecht für Rechnungen. Die gemeinsame Prüfung weist doppelte Positions-IDs auch über Lieferscheine hinweg, fehlende Artikel und widersprüchliche Mengen zurück. 61 VK-05- und 32 Saatguttests lokal grün, darunter 22 neue Fälle. Ruff grün. Kein lokaler PostgreSQL-Prüfstand, vor_push stoppt vor DB-Zugriff. Nächster Schritt für P1 ist die API mit Benutzer und Mandant aus der Anmeldung, danach Masken- und Browserabnahme. Keine Reservierung, vor Übernahme Mengen unter Sperre neu prüfen.

\#338 enthält #340. Vor Übernahme den Umgang mit nicht zuordenbaren Freitexten vor DROP COLUMN einheit_preiseinheit klären. Der manuelle Doc Drift Report nach #343 und der Bot-PR bleiben unbelegt.

## M0-PREISEINHEIT-VORPRUEFUNG-20261213 — zur Abnahme, Codex

Offener Verlustnachweis vor #338. Besitz: scripts/sql/preiseinheit_vorpruefung.sql, tests/test_preiseinheit_vorpruefung.py und docs/agent-ops/handshakes/codex-preiseinheit-vorpruefung.md. Nur Zählwerte für einen Mandanten, inklusive unbekannter und mehrdeutiger Treffer. Kein Eingriff in den fremden Zweig, keine Migration oder Datenänderung.

Stand 13.12.2026 auf main 51a6af2 nach #347. [Übergabe zur Prüfung](../handshakes/codex-preiseinheit-vorpruefung.md). Aliasregeln mit dem ausgewerteten SQL von #338 bei f327e5a abgeglichen. Berichts- und Testabfrage syntaktisch als ein SELECT geprüft. 94 lokale Unit-Tests einschließlich VK-05 und Saatgut sowie Ruff grün. Kein lokaler Prüfstand. Nächster Schritt ist der PostgreSQL-Nachweis im PR mit bericht(require_db), danach die getrennte Bestandsprüfung vor einer Entscheidung über #338. Keine Daten erhoben und keine Migration freigegeben. VK-05 bleibt für API und Maske offen.

## M4-VK05-API-20261213 — zur Abnahme, Codex

Offener API-Teil aus VK-05. Besitz: app/api/v1/endpoints/o2c_chain.py, tests/test_vk05_api.py, CRM-API-Doku, VK-05-Abnahmeblatt, Impact-Notiz und abgeleitete Register. Lesende Kontrollliste und PDF mit geprüfter Identität und Mandant. Keine Migration und keine Buchung.

Stand 13.12.2026 auf main c3a00ef nach #348. [API-Übergabe](../handoffs/vk05-api-20261213-impact-note.md). Zwei POST-Abfragen für Vorschau und PDF, beide ohne Buchung. Rechnungsrolle am Router und zusätzliche Belegprüfung im Dienst. 22 HTTP-Tests mit simulierten Claims und DB-Sitzung, insgesamt 116 lokale Unit-Tests grün. Ruff, Rollenprüfung, acht Abnahmeblätter, Architekturabgleich und OpenAPI grün. ADR-Navigation nachgeneriert und separat grün geprüft. vor_push stoppte mangels TEST_DATABASE_URL. PostgreSQL und Quality Gate in PR-CI prüfen. Weiter mit der Verkaufsmaske samt Browsernachweis und unverbindlichem Probedruck. VK-05 bleibt P1.

\#348 wurde nach neun grünen Workflows übernommen. [PostgreSQL-Job](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/49061305383/job/150913298341) bestätigt test_aliase_mehrdeutigkeit_und_mandantengrenze mit bericht(require_db) und synthetischen Werten. Keine Bestandsprüfung. Vor #338 bei f327e5a Schutz der verwertbaren Stammdaten und Prüfung der Produktivmarke vor DROP COLUMN entsprechend ADR vom 08.12. klären. Der Bot-PR nach #343 ist weiter offen.

## M0-VK05-ADR-349-20261213 — zur Abnahme, Codex

Offen aus Docs Governance in #349, Job 150947167121. Besitz: docs/adr/adr-vk05-kontrolle-20261213.md und dieser Eintrag. Status, Datum und Abschnitte nach bestehendem Governance-Vertrag prüfen. Keine Änderung der Gates.

Die vier Fehler des Governance-Jobs wurden lokal reproduziert. Status bleibt Proposed, Datum und Abschnitte sind jetzt maschinenlesbar. Alle fünf Dokumentationsprüfungen und der datenbankfreie Preflight für die Nachlieferung bestanden. vor_push ohne TEST_DATABASE_URL gestoppt. Nächster Schritt ist der neue CI-Lauf für #349 vor Übernahme in main. Browserabnahme bleibt offen.

## M4-VK05-ZIELVERSION-20261213 — zur Abnahme, Codex

Ziel: Die bereits im HTTP-Vertrag vorhandene expected_version bei der Übernahme weiterer Lieferscheine bis zum gesperrten Zielbeleg durchreichen und veraltete Maskenstände vor dem Schreiben ablehnen. Besitz: app/services/docflow_service.py, app/api/v1/endpoints/docflow.py, tests/test_vk05_quellsperre.py, VK-05-Handshake und dieser Eintrag. Abnahme: Wiederholung bleibt idempotent; aktuelle Zielversion übernimmt; abweichende Zielversion stoppt vor Quellabfrage und Positionen. Keine Migration und keine Buchungsfreigabe.


Stand 13.12.2026 auf main 5e3a446: expected_version wird vom HTTP-Endpunkt an DocflowService durchgereicht und nach der Zielsperre geprüft. Veraltete Zielversion stoppt vor Quellabfrage und Positionslesen; idempotente Wiederholung bleibt unverändert. Zwei neue Unit-Verträge sowie die drei PostgreSQL-Parallelfälle sind für CI eingereicht. Lokal kein Prüfstand und kein Windows-Arbeitsbereich. Nächster Schritt: PR-CI einschließlich vollständigem Backend und PostgreSQL auswerten, danach angemeldeter Browserlauf und bediente Mehrfachauswahl.

## M4-VK05-AUSWAHLVERTRAG-20261214 — zur Abnahme, Codex

Ziel: Vor der spaeteren atomaren Entwurfserstellung eine ausdrueckliche Auswahl aus Lieferschein-ID und erwarteter Version erneut gegen Mandant, Kunde, Niederlassung, Zeitraum und Waehrung pruefen. Besitz: `app/api/v1/endpoints/o2c_chain.py`, `app/services/o2c_chain_service.py`, `tests/test_vk05_auswahlvertrag.py`, `packages/frontend-web/src/components/sales/InvoiceControl.tsx`, zugehoeriger Komponententest, eigener Handoff und dieser Eintrag. Abnahme: leere, doppelte, fehlende oder veraltete Auswahl sowie gemischte Waehrungen stoppen; eine gueltige Auswahl liefert nur die aktuelle Restmenge der ausgewaehlten Lieferungen. Keine Reservierung, Buchung, Migration oder neue Datenbank.

Stand 14.12.2026: `POST /sales/o2c/invoice-selection` prueft interne Kennungen und Versionen gegen denselben Filter und liefert genau eine Waehrungsgruppe. Die Maske sendet nur ausgewaehlte Kennungen und angezeigte Versionen und verwirft den Pruefstatus bei jeder Aenderung. 98 DB-freie VK-05-Regressionstests (zusaetzlich 3 PostgreSQL-Faelle abgewählt), 11 Komponententests, Ruff und fokussierte Typpruefung gruen; OpenAPI nachgeneriert. Agent-Handbuch und alle DB-freien Preflight-Checks gruen. [Handoff](../handshakes/codex-vk05-auswahlvertrag-20261214.md). Die atomare Entwurfserstellung bleibt ein eigenes Schreibpaket mit erneuter Pruefung unter Sperre.

BELEGEINSTIEG-L3-20261214 (Claude, Branch claude/belegeinstieg-vorbelegung-20261214, Vorgabe 14.12.2026 Belegeinstieg wie L3), Schritt 1 Backend: Ein neuer Beleg nur mit Partner hat den Kopf vorbelegt - Entwurfsname vom System (keine Entwurfsbezeichnung im Anlageformular), Niederlassung 0, Vertreter aus dem Kundenstamm (neue Spalte `business_partners.vertreter_nr` mit Fremdschluessel auf `crm_vertreter`), Bediener-Kuerzel aus der Anmeldung (Systemfeld), Standard-Lieferanschrift als Abladestelle, Liefertermin = Geschaeftsdatum (Lieferschein). Schritt 2 im selben PR: Anlageformular ordnet sich ueber `creation.layout` - oben der Partner, sofort die Positionen, danach "Weitere Angaben" (vorbelegter Kopf, Ausnahmen); Systemfelder erscheinen nicht. Artikelauswahl mit `?partner=`: Artikel aus frueheren Belegen des Partners zuerst, ohne Eingabe nur diese (L3 "nur Kunden-Artikel"). Belegmasken 1.29.0.

BELEGNUMMER-RESERVIERUNG-20261214 (Claude, Branch claude/belegnummer-reservierung-20261214, Nutzervorgabe 02.12.2026): Die Anlagemaske reserviert beim Oeffnen die naechste Belegnummer (`POST /belege/{art}/nummer-reservieren`, dieselbe Person: dieselbe Nummer, 24 h) und zeigt sie; die Anlage bindet sie an den Entwurf, die Freigabe behaelt sie. Geloeschte Entwuerfe und abgelaufene Reservierungen gehen in den Pool und werden vor dem Zaehler vergeben (lueckenlos). Tabelle `domain_docflow.number_reservations`, Dienst `app/services/beleg_nummernreservierung.py`; Umwandlung vergibt die Nummer des offenen Folgebelegs aus demselben Kreis. Belegmasken 1.30.0.

MARGE-ANGEBOT-AUFTRAG-20261214 (Claude, Branch claude/marge-angebot-auftrag-20261214, Spec preisbezug-saatguteinheiten Regel 4): Register Marge in Angebot und Auftrag (vorhandener Margenweg, ohne Recht Hinweiszeile); Einkaufspreis in Artikel-Lesewegen, Lieferanten-EK, Positionskontext, Scan und Listenexport nur mit Sicht auf EK und Marge (`hat_marge_sicht`); ohne Sicht ueberschreibt das Speichern den EK nicht. Belegmasken 1.31.0.
SAATGUT-EH-20261214 (Claude, Branch claude/saatgut-eh-20261214, Spec preisbezug-saatguteinheiten PR 4): Kornzahl je EH und Kornbezug am Artikel (nur Bestand in EH, beide oder keiner), TKG/Keimfaehigkeit/Netto je EH an der Charge (`inventory_lots`, optional Saatgutpartie), Abbild `document_items.saatgut` (EH, kg/dt ergaenzend, garantiert keimfaehige Koerner, Partie) ab Buchung festgeschrieben; Dienst `app/services/saatgut_position.py`, Abnahmetests 3-8 und 10-13.


WEITERE-ANGABEN-ZUGEKLAPPT-20261214 (Claude, Branch claude/weitere-angaben-zugeklappt-20261214, Vorgabe Belegeinstieg wie L3): Anlageformular der Belege zeigt "Weitere Angaben" zugeklappt (`creation.layout.tabs[].collapsed`, SectionPageRenderer mit aria-expanded); Sprung per Anker, Alt+n oder Feldfehler klappt den Abschnitt auf. Belegmasken 1.32.0.

SAATGUTBERATUNG-20261214 (Claude, Branch claude/saatgutberatung-20261214, Spec preisbezug-saatguteinheiten PR 5): EH/ha aus Aussaatstaerke und Deklaration, Bedarf je Flaeche auf Verkaufseinheiten gerundet, Kosten/ha, Gewicht/ha nur mit Partiewerten; Dienst `app/services/saatgutberatung.py`, Weg `/api/v1/saatgutberatung/{artikel}`, Register in der Artikelmaske; Abnahmetest 9.

ARTIKEL-REDUNDANZEN-20261214 (Claude, Branch claude/artikel-redundanzen-20261214, Spec preisbezug-saatguteinheiten PR 6): `articles.einheit_typ/einheit_faktor/gebinde_*`, `domain_shared.artikel_verpackungen` (Weg, zwei Masken, Seiten, API-Client) und `domain_inventory.article_units` entfernt; Verpackungsstufen leben in den Gebinde-Mengeneinheiten. Migration haelt an, wenn doch Werte stehen.
SAATGUT-SICHTBAR-20261214 (Claude, Branch claude/saatgut-sichtbar-20261214, Befund der Abnahme 14.12.): Positionen der Belegmaske fuehren `gewicht_kg` aus dem Saatgutabbild (ohne Partie leer), Docflow-Position liefert `saatgut`; Saatgutberatung belegt ohne genannte Partie die juengste Charge mit Partiewerten vor und nennt sie; Knopf "Neu anlegen" am Suchfeld bricht nicht mehr um. Belegmasken 1.33.0.

RUN-SKILL-ABNAHME-20261214 (Claude, Branch claude/run-skill-abnahme-20261214): Projekt-Skill `.claude/skills/run-valeo-abnahme` - Abnahme am laufenden System gegen valeo_probe mit ersetzter Anmeldung (Rollen im unsignierten Token, auch bei Masken-Delegation), Seed je Mandant, Browser-Treiber mit Bildschirmfotos und /api-Fehlern je Schritt.

BELEG-ENTWURF-OEFFNEN-20261215 (Claude, Branch claude/entwurf-oeffnen-20261215): Belegeinstieg wie L3 - in der Anlagemaske jeder DocFlow-Belegart Belegnummer eingeben und den gespeicherten Entwurf derselben Belegart oeffnen (`GET /api/v1/belege/{belegart}/entwurf?nummer=`, nur Entwuerfe des Mandanten, Bearbeitungsrecht). Ersetzt den Rest aus dem geschlossenen #362; die Reservierung selbst kam mit #366.
ERS-ALTWEG-ABBAU-20261215 (Claude, Branch `claude/ers-altweg-abbau-20261215`, Plan 15.12. Paket 1 PR 2): Altweg der Gutschrift entfernt - `domain_finance.self_billing_invoices`, `dispute_records`, `harvest_acceptances.advance_invoice_id` (Migration `ers_altweg_abbau_20261215`, Rueckweg vollstaendig); Endpunkte `/agrar/self-billing`, `self_billing_service`/`_repo`/`vat_service`/`xrechnung_drafthorse`, `self_billing_buchung`, `_book_self_billing_credit_note`; Platzhaltermasken `agrar/self-billing`, `agrar/rechnungen-erstellen`, `agrar/annahme-abrechnung`. Gutschrift, Einwand und E-Rechnung 389 laufen nur noch ueber den DocFlow-Beleg (#376/#377); Steuerprofil-Tests (tax_profile_service) bleiben.

ARTIKEL-MERKMALE-EINORT-20261215 (Claude, Branch claude/artikel-merkmale-einort-20261215, Plan 15.12. Paket 2.1): Chargenpflicht nur in `chargenpflicht`, Bio nur in `bio_kennzeichnung` (Werte der Zweitspalten per ODER uebernommen, `chargen_nr_erforderlich`/`bioware` entfernt); alternative EAN nur in `alt_ean_code` (Scan findet sie jetzt), das nur von `create_all` angelegte `article_alternative_eans` samt Modell entfernt. Offen im Paket: Sperre, Lieferant am Artikel, `barcode` als dritter EAN-Ort.

ARTIKEL-SPERRE-EIN-DIENST-20261215 (Claude, gleicher Branch, Plan 15.12. Paket 2.1): zwei Sperr-Engines (Zustand `artikel_sperren` ueber /compliance/artikel-sperre, Audit ueber /compliance/artikel/{id}/sperre) zu einem Dienst `app/services/compliance_artikel_sperre.py` zusammengefuehrt - Zustand und Geschichte in einer Transaktion, Akteur aus dem Token; beide Wegfamilien fuehren hinein. Wirkung neu: Belegauswahl bietet gesperrte Artikel nicht an, Vorbelegung lehnt sie mit Grund ab. `is_active` bleibt Auslauf, keine Sperre. `compliance_sperre_audit_service` entfernt.

ARTIKEL-LIEFERANT-EINORT-20261215 (Claude, gleicher Branch, Plan 15.12. Paket 2.1): Lieferant nur noch in `article_suppliers`; `supplier_number`/`lieferantennummer`/`lieferanten_artikelnummer` am Artikel entfernt (nur DEMO-Nummern ohne Partnerbezug). Bestellvorschlag/Ereignis lesen den bevorzugten Lieferanten (`bevorzugte_lieferanten`), AB-Erfassung nur noch die Lieferanten-Art.-Nr. des Lieferanten; Volltext-Trigger liest statt der Lieferanten-Art.-Nr. die alternative EAN. Paket 2.1 damit bis auf `barcode` (dritter EAN-Ort, 73 Stellen) erledigt.
KONTENFINDUNGSGRUPPE-20261215 (Claude, Branch `claude/kontenfindungsgruppe-20261215`, Plan 15.12. Paket 2.2): funktionale Gruppen je Gruppenart (`domain_shared.funktionale_gruppen`, `domain_inventory.artikel_funktionale_gruppen`, je Gruppenart eine Gruppe am Artikel, Gruppenart per zusammengesetztem Fremdschluessel gesichert, RLS je Befehl). Kontierung liest die Kontenfindungsgruppe statt des Freitexts `articles.warengruppe`: Agrar-Kontierungsregeln (Freigabe nur fuer angelegte Gruppen, Belegzeilen, Lagerabgang), Lagerkonten der Bestandsbewertung, Kontenzuordnung der Lagerbewegung, WE/RE-Strecke; Lagerkontenzuordnung nimmt nur angelegte Gruppen. Werteuebernahme aus dem Freitext (Systemmandant: 120 Zuordnungen). Artikelmaske: Feld Kontenfindungsgruppe; Pflegeliste `einkauf/funktionale-gruppen`; Standardartikel bekommen die Gruppe Dienstleistungen. Offen: weitere Freitextleser (Waage-Artikelgruppen, Ernteannahme-Preisfallback) und Spalte `warengruppe` selbst.

ARTIKEL-KENNUNGEN-20261215 (Claude, Branch `claude/artikel-kennungen-20261215`, ADR artikelvarianten-katalogquellen-20261215 Schritt A1, vor K2 gezogen: die PSM-Fristen brauchen die BVL-Kennnummer am Artikel): `domain_inventory.artikel_kennungen` (GTIN je Verpackung, Herstellernummer, BVL-Kennnummer, STV-Zahlencode, Sonstige; Aussteller, Gueltigkeit; RLS je Befehl). GTIN-Pruefziffer in Dienst und Datenbank (`domain_inventory.gtin_gueltig`), eine GTIN je Mandant genau einem Artikel, hoechstens eine Haupt-GTIN, Kennungen werden beendet statt geloescht. `articles.ean_code`, `alt_ean_code`, `barcode` uebernommen (ungueltige Pruefziffer als sonstige: Entwicklungsdatenbank 10 von 12) und entfernt; Volltext-Trigger ohne sie. `Article.ean_code` liest die Haupt-GTIN; Anlage mit `ean_code` legt sie als Kennung an. Eine Codesuche `artikel_zu_code` fuer Scanner (statt vier Spalten mit stillem Rueckfall), Artikelsuche, Portal-Shop, Repository. Artikelmaske: Register Kennungen, Aktionen Kennung anlegen/beenden; Wege `/api/v1/articles/{id}/kennungen`.

A3-EINHEITEN-UMRECHNUNG-ROLLEN-20261216 (Claude, Branch `claude/a3-einheiten-umrechnung-rollen-20261216`, ADR artikelvarianten-katalogquellen Schritt A3, Punkte 9 und 12): Mengeneinheitengruppe mit Abrechnungs-, Verpackungs- und Transporteinheit. `artikel_gebindefaktoren` mit `gueltig_ab`/`gueltig_bis` (Bestand ab 2000-01-01, Ueberlappung per EXCLUDE gist verhindert); `setze_artikelfaktoren(gueltig_ab=)` beendet den offenen Zeitraum am Vortag, `berechne_position`/`StammUmrechnung` rechnen zum Stichtag, `schreibe_preisbezug` und `einstand_der_position` zum Belegdatum (Berliner Kalendertag). Faktor- und Rollenaenderungen ins Artikelprotokoll. `domain_inventory.artikel_rollen` (handelsware, rohstoff, produktionsartikel, dienstleistung, leergut_pfand; vorbelegt Handelsware fuer Lagerartikel), Wege `GET/PUT /api/v1/articles/{id}/rollen`, Register Rollen und Aktion Rollen setzen in der Artikelmaske. Offen: A3b `article_batches` in `inventory_lots`.
ADR-NACHTRAG-RECHTE-HERSTELLER-20261216 (Claude, Branch `claude/adr-rechteklaerung-hersteller-20261216`): ADR artikelvarianten-katalogquellen Punkte 27-32 - Rechteklaerungs-Register (Status open_data/permission_required/permission_requested/permission_granted/contract_required/restricted/revoked, Einzelrechte je Datensatz, Anfragen mit Wiedervorlage, Nachweise im DMS, Software- getrennt von Datenlizenz), Quellenkennzeichnung, Versionserkennung, Herstellerkatalog-Framework (K3), Artikel-Pflichtdokumente als Belegbeilage (D1), Datenminimierung bei BSA-UPOV-Dateien. Rechtelage fortgeschrieben: BVL-Nutzungsbedingungen v1.0 gelesen (open_data), BSA NLI/PBR laut GovData-Metadaten amtliches Werk (open_data). Neue Folge A3, R1, K3, K4, K5, D1, A4, S1, K6.
PSM-FRISTEN-TRENNEN-20261216 (Claude, Branch `claude/psm-fristen-trennen-20261216`, fachliche Nachpruefung K2): Zulassungsende, Abverkaufsfrist und Aufbrauchfrist getrennt - die Aufbrauchfrist (Anwender) sperrt nie, sie steht als Anwenderhinweis in der Meldung. Massgeblich ist der Tag der Abgabe: eine Rechnungsposition aus einer freigegebenen Lieferscheinposition prueft zum Lieferdatum (`abgabe_aus`), eine nachtraegliche Rechnung ueber eine rechtmaessige Lieferung sperrt also nicht; Direktrechnung und Bon zum Belegdatum. Luecke geschlossen: per Umwandlung entstehende Folgebelege (offen ohne Freigabe) liefen an der Pruefung vorbei, `DocflowService.convert` prueft jetzt ebenfalls. Nach BVL-PSM-API-Erlaeuterungen (Maerz 2024): UTC-Zeitangaben als Berliner Kalendertag (vorher einen Tag zu frueh), erneute Zulassung (neue Generation der Kenn-Nummer) ist Hinweis statt Klaerfall/Sperre.

K4C-SORTENEIGENSCHAFTEN-20261216 (Claude, Branch `claude/k4c-sorteneigenschaften-20261216`, ADR artikelvarianten-katalogquellen Schritt K4, Punkte 24, 27, Teil c): Quellenpruefung 16.12. mit dem Nutzer - STV-Vertragssortenliste (Gebuehren) und EU-Sortenkatalog (nur Identitaet) bringen ohne agronomische Eigenschaften wenig; CPVO Variety Finder hat reCAPTCHA und wird nicht automatisiert. Nutzbar: Beschreibende Sortenliste des BSA (Noten 1-9, bundesweit) und LWK-Landessortenversuche (regional). Umsetzung: `app/services/katalog/pdf_spalten.py` (Spaltenleser fuer PDF-Tabellen mit gedrehten Koepfen, Ligaturen je Zeichen gedreht, Abschnitte ueber Seiten), `provider_bsl.py` (Quelle `bsa_sorten`, neueste `bsl_<gruppe>_<jahr>.pdf` je Gruppe `BSA_BSL_GRUPPEN`, Eintragstyp `sorteneigenschaft` je Art/Nutzung und Sorte, erste Uebersicht gewinnt, Jahresspalten und `-` entfallen), Migration `sorteneigenschaften_20261216` (Eintragstyp, Fundstelle; Rechtestatus unveraendert - Freischaltung erst nach dokumentierter Rechteklaerung), `sorten.eigenschaften` (Bezeichnung + Gattung/Art), GET `/stammdaten/sorten/{id}/eigenschaften`, Register "Sorteneigenschaften" in `agrar/saatgut/sorte`. `provider_lwk_lsv.py` (Quelle `lwk_sortenempfehlung`, je Kultur-Thema `LWK_LSV_THEMEN` der neueste Bericht und dessen PDF-Anlagen; Tabelle "Eigenschaften der Sorten": Empfehlung je Standortgruppe x/P mit ( ) und [ ], Noten +/o/-, Vorspalten Resistenz/Reife/eingetragen seit/Vertrieb/Vermehrungsflaeche ueber die Lage der aufrechten Koepfe; Kultur -> botanische Art); Register zeigt Region Deutschland/Niedersachsen. Probe gegen echte Dateien (nur Scratchpad): BSL Getreide 2026 1755 Sorten, Median 10 Merkmale; LSV Wintergerste 2025 23 Sorten, Zeile fuer Zeile wie im PDF. Tests nur mit synthetischem PDF (reportlab).

K4B-SORTE-REFERENZ-20261216 (Claude, Branch `claude/k4b-sorte-referenz-20261216`, ADR artikelvarianten-katalogquellen Schritt K4, Punkte 24, 30, 32, Teil b): Migration `sorte_referenz_20261216` - `domain_shared.agrar_sorten` bekommt BSA-Kennung (je Mandant eindeutig), BSA-Nr., UPOV-Code, Art botanisch, EU-Katalogkennung, STV-Zahlencode, Sortenschutzart (EU/D), Schutzinhaber (Unternehmen, ohne Anschrift), BSA-Status/-Ende/-Stand und Katalogeintrag; neue Tabelle `agrar_sorten_gebuehren` (Lizenz- und Nachbaugebuehr EUR/dt, USt, Quelle je Sorte und Wirtschaftsjahr `JJJJ/JJ`, FK (sorte_id, tenant_id), RLS je Befehl). `app/services/katalog/sorten.py`: `sorte_uebernehmen` (Zulassung legt an oder schreibt fort, verknuepft eine gleichnamige Sorte ohne Kennung; Reifezahl/Qualitaetsgruppe/Zuechter bleiben Mandantenpflege; Sortenschutz setzt Schutzart D und Inhaber an der uebernommenen Sorte), `gebuehr_setzen`/`gebuehr_am` (Wirtschaftsjahr ab 1. Juli). Wege: POST `/stammdaten/katalog/eintraege/{id}/actions/sorte-uebernehmen` (AGRAR), GET/POST `/stammdaten/sorten/gebuehren`, GET `/stammdaten/sorten/{id}/gebuehr-am`. Masken: Zeilenaktion in Katalogeintraege, Liste `einkauf/katalog-sortengebuehren`. Offen: Lizenz ohne Doppelzaehlung in Beleg/Nachbau (Gebuehr im Saatgutpreis enthalten vs. gesondert), STV/EU/LWK-Provider synthetisch.

K4A-BSA-PROVIDER-20261216 (Claude, Branch `claude/k4a-bsa-provider-20261216`, ADR artikelvarianten-katalogquellen Schritt K4, Punkte 24, 27, 32, Teil a): `app/services/katalog/provider_bsa_upov.py` - Bundessortenamt Sortenzulassung (`NLI.sgml`) und Sortenschutz (`PBR.sgml`) im UPOV-Format als Abruf-Provider (`import_lauf.PROVIDER`), Latin-1, CRLF oder LF, Download gestreamt mit Grenze 64 MB, Stand = Last-Modified. Datenminimierung Punkt 32: `<731>` Zuechter, `<740>` Vertreter mit Anschrift, `<300>/<310>` Auslandsanmeldungen werden beim Lesen verworfen; Antragsteller/Erhalter/Inhaber ohne Anschrift. Status aus `610` (eingetragen), `665` (geplantes Ende) und `666` (WDR zurueckgezogen, SUR verzichtet, EXP abgelaufen, REJ abgelehnt, DEL geloescht). Testdatei synthetisch (`tests/fixtures/katalog/bsa_nli_synthetisch.sgml`, `-text` in .gitattributes fuer Latin-1/CRLF byte-genau); echte BSA-Dateien bleiben ausserhalb des Repos. Offen K4b: Sorte als Referenz in `agrar_sorten` (BSA-/EU-Kennung, STV-Code, Schutzinhaber, Sortenschutzart), Gebuehren je Wirtschaftsjahr, Lizenz ohne Doppelzaehlung; STV/EU/LWK-Provider synthetisch.

K5A-BINAERDATEI-MASKE-20261216 (Claude, Branch `claude/k5a-binaerdatei-20261216`, ADR artikelvarianten-katalogquellen Schritt K5, Teil a): Dateifeldvertrag der Masken um `encoding: base64` fuer Dokumente erweitert (`.pdf`, `.xlsx`, bis 10 MiB; Browser prueft Endung und Dateisignatur `%PDF-`/`PK\x03\x04` und sendet Base64 ohne Praefix; Backend-Vertrag `studio_file_content_contracts.py` paritaetisch). Katalogdateien: Zeilenaktion "Excel importieren" (`actions/import-dokument`, strenges Base64, 422 bei Fehler), Textimport nur noch fuer CSV/JSON/XML sichtbar. Grundlage fuer K5b (PDF-Datenblaetter und Preislisten per KI als Vorschlag). Mitrepariert (Vorgabe 16.12.: entdeckte Fehler sofort beheben): doppelt dekodiertes UTF-8 in 14 Backenddateien (Fehlertexte, OpenAPI), Testdatei in cp1252, drei BOM, `compat_schemas.py` auf die genutzten Modelle reduziert (tote Kopien mit undefinierten Namen), zwei tote Doppel-Builder in `screen_definitions_listen.py`, verschluckte Ausnahme in den Abschluss-Checklisten protokolliert, unbenutzte und spaete Importe bereinigt.

K5B-PDF-KATALOG-20261216 (Claude, Branch `claude/k5b-pdf-katalog-20261216`, ADR artikelvarianten-katalogquellen Schritt K5, Teil b, Punkte 21, 30): Katalogdateien im Format `pdf` (Migration `katalog_pdf_20261216`, Downgrade bricht bei vorhandenen PDF-Quellen ab statt Importprotokolle zu loeschen). Lesart `tabelle` (Standard): pdfplumber-Tabellen aller Seiten, Kopfzeile wie Excel, wiederholte Koepfe der Folgeseiten entfallen - ohne KI. Lesart `ki`: Seitentext (max. 60 Seiten/60.000 Zeichen) an das LLM-Gateway des Mandanten; erfragt werden nur die Spalten der Feldzuordnung, weitere Antwortfelder verworfen; Systemprompt behandelt den Dokumenttext als Daten, nie als Anweisung; Saetze tragen `ki_vorschlag`, die Uebernahme in Artikel bleibt Entscheidung im Abgleich. Ohne eingerichtetes Gateway klare Meldung statt Lauf. Maske Katalogdateien: Format PDF, Zeilenaktion "PDF importieren" (Base64-Dateifeld aus K5a). Tests synthetisch (reportlab), Sprachmodell durch Ersatz-Gateway. Mitrepariert: "Test & Lint" wartete hoechstens 60 min auf den Qualitaets-Gate-Lauf, der 53-62 min dauert (#403 am 16.12. mit TimeoutError rot) - Wartezeit `consume_backend_evidence.py` 75 min, Jobgrenze 100 min.
D1-PFLICHTDOKUMENTE-20261217 (Claude, Branch `claude/d1-pflichtdokumente-20261217`, ADR artikelvarianten-katalogquellen Schritt D1, Punkt 31): Pflichtdokumente je Artikel (SDB, Gebrauchsanleitung, Kennzeichnung, Anwendungsbestimmungen, Gefahrgut) unveraendert als PDF in `domain_inventory.artikel_pflichtdokumente` (Pruefsumme, Groesse, PDF-Signatur und Unveraenderlichkeit per Datenbankregel/Trigger; neue Fassung beendet die laufende), Register und Aktionen in der Artikelmaske, Beilage beim Belegversand je Datei einmal nach Belegdatum und Belegart, Sperre ueber 20 MB.
A4A-PSM-STAMM-20261217 (Claude, Branch `claude/a4a-psm-stamm-20261217`, ADR artikelvarianten-katalogquellen Schritt A4, Teil a, Punkt 33): regulatorischer PSM-Stamm `domain_agrar.psm_datenstaende`/`psm_saetze` je Mandant; Import aller BVL-Tabellen ohne Personenbezug (OpenAPI der PSM-API am 17.12. abgeglichen, `adresse`/`antrag`/`staerkung`/`zusatzstoff` ausgelassen) als Datenstand, Aenderung schliesst die alte Fassung (Trigger verbietet Ueberschreiben), Lesen zum Stichtag, wirkstoffgleiche Mittel, REST `/stammdaten/psm-stamm`. Echte Abrufe nur bei freigeschalteter Quelle `bvl_psm`.
A4B-PSM-MASKEN-20261217 (Claude, Branch `claude/a4b-psm-masken-20261217`, ADR artikelvarianten-katalogquellen Schritt A4, Teil b-1, Punkt 33): Liste `agrar/psm-liste` und Maske `agrar/psm` lesen den PSM-Stamm statt des Live-Abrufs (`/stammdaten/psm-stamm/mittel`, `/kopf`, Register Anwendungen/Wirkstoffe/Kennzeichnung); Maske nur lesend (NUR_LESEN: amtlicher Referenzbestand), Listenaktion "Daten vom BVL uebernehmen".
A4B2-PARALLELSTAMM-20261217 (Claude, Branch `claude/a4b2-parallelstamm-20261217`, ADR artikelvarianten-katalogquellen Schritt A4, Teil b-2): Migration `agrar_parallelstamm_ohne_preise_20261217` entfernt Preise/Waehrung/Mindestabnahme/Bestaende aus `agrar_saatgut` (8 Spalten) und `agrar_psm` (4); ORM, Schemas, BVL-Client, Kennzahlen (`stock_summary`) und Saatgutliste nachgezogen.
P1-PSM-SACHKUNDE-20261217 (Claude, Branch `claude/p1-psm-sachkunde-20261217`, Auftrag 17.12.2026, Paragraf 23 Abs. 1 PflSchG): Register `domain_agrar.psm_sachkundenachweise` je Kunde (Kundenakte, Wiedervorlage 3 Jahre) und `psm_abgabepruefungen` je Beleg; Freigabe von Lieferschein/Bon/Rechnung sperrt Profi-Mittel ohne Nachweis; Belegaktion "Sachkunde-Vorlage erfassen" (`psm.sachkunde_vorlage`); ersetzt `ops_sachkunde_register`, Listen lesen `/stammdaten/psm-sachkunde`.
A4C-ANALYSE-ZUR-CHARGE-20261217 (Claude, Branch `claude/a4c-analyse-zur-charge-20261217`, ADR artikelvarianten-katalogquellen Punkt 14): `articles.analyse_*` (leer) entfallen samt Schema, Maske, Export, Rationsvorschlag (Rohasche fiel auf Schadex zurueck); Istwerte an der Charge (`quality_lot_profiles`) und im Qualitaetsprotokoll.
ABNAHME-PSM-20261221 (Claude, Branch `claude/abnahme-psm-20261221`): Sichtabnahme ST-08, gemergt (#468). Behoben: Kommando `psm.sachkunde_vorlage` fehlte im DocFlow-Adapter (`docflow-command-adapter.ts`, eine Zeile in `schema.ts`; Vertragstest fuer alle Belegkommandos), Abverkaufsfrist ohne Katalogeintrag sperrt, "Letzte Dokumente" merkt Belege mit Nummer und Partner (`UniversalNativeDetailPage.tsx`). Codex-Zweig semantic-field-size aendert `schema.ts` an anderer Stelle. Beobachtung fuer Codex: Klick auf Register "Wirkstoffe" markiert danach "Anwendungen" als aktiv (Abschnittsseite `agrar/psm`).

INTEGRATION-CODEX-20261221 (Claude): #462 (30b412d9f), #464 samt #463 (009cde916), #460 (c444123b9) und #459 (f3657507b) in `main`. Sonar-Abdeckung #459 von 75,7 auf 98,2 Prozent, kein Gate gesenkt, kein Workboard-Eintrag verloren. Lokale Vorschau auf f3657507b, Datenbank auf saatgut_lizenzabrechnung_20261217. Aufteilung und Hinweise: `docs/agent-ops/handshakes/claude-integration-codex-20261221.md`. Dabei gefunden: Artikelroute zeigte negativen Bestand als 0 (40 Artikel der gewachsenen DB), jetzt der gebuchte Wert.

ABNAHME-STAMMDATEN-20261221 (Claude, Branch `claude/abnahme-stammdaten-20261221`): Sichtabnahme ST-03/04/05/12 am laufenden System. Behoben: Detailrouten ohne ID (artikel, charge, Einsatzaufgabe; Ratsche `navigation-detailrouten.test.ts`), Artikelliste 500 bei Artikel ohne Preis/Kategorie, Portal-Shop ohne Artikel ohne Preis, Ladehinweis statt "Keine Eintraege", Kopfkennzahlen aus dem Datensatz, Breite der Aktionsspalte, Feldtyp `checkbox` -> `boolean`. Offen: Altrouten fibu/sachkonto/:id, personal/stundenzettel/:id, vertrag/:id zeigen eine Liste ohne ID (kein Verweis in der Oberflaeche); ST-08 mit Daten.

S1C-LIZENZABRECHNUNG-20261217 (Claude, Branch `claude/s1c-lizenzabrechnung-20261217`, ADR artikelvarianten-katalogquellen Punkt 26): Lizenzabrechnung fuer Z-Saatgut je Sorte und Wirtschaftsjahr (`app/services/saatgut_lizenzabrechnung.py`, `/api/v1/saatgut/lizenzabrechnung`, Liste `agrar/saatgut/lizenzabrechnung`). Menge aus der SaatAufzV-Aufzeichnung (S1a, ohne Storno, kg aus Saatgutabbild oder Einheit kg/dt/t), Satz aus `agrar_sorten_gebuehren` (EUR/dt). Festschreiben nur abgelaufener Wirtschaftsjahre mit bestaetigter Zahl; `agrar_saatgut_lizenzen` neu geschnitten (Sorte statt alter Saatgutstamm, EUR/dt, Menge, Quelle; Trigger: festgeschrieben bleibt, nur Zahlung einmal; bezahlte nicht loeschbar). Ungenutztes ORM-Modell/Schemas `SaatgutLizenz` entfernt. Ohne Personenbezug (Summe je Sorte).

S1B-SAATGUTPARTIE-ANERKENNUNG-20261217 (Claude, Branch `claude/s1b-saatgutpartie-anerkennung-20261217`, ADR artikelvarianten-katalogquellen Punkt 26): Saatgutpartien ohne Speicher-Rueckfall (`app/services/saatgut_partien.py`; vorher meldete die Anlage bei DB-Fehler 201 und die Liste las Partien aller Mandanten aus dem Prozessspeicher). Migration `saatgut_partie_anerkennung_20261217`: Status- und Kategorienliste, Prozent-/Mengenpruefung, Partienummer je Mandant eindeutig, Anerkennung = Nummer + Datum; Trigger: erteilte Anerkennung bleibt, anerkannte Partie nicht loeschbar. Anerkennung einmalig, nie in der Zukunft; danach nur VERKAUFT/GESPERRT. Liste `agrar/saatzucht-partien-liste` mit Anlage, Laborwerten und Anerkennung.

K6-GS1-GDSN-20261221 (Claude, Branch `claude/k6-gs1-gdsn-20261221`, ADR artikelvarianten-katalogquellen Punkt 20): `app/services/katalog/provider_gs1_gdsn.py` liest GDSN Catalogue Item Notifications (GTIN je GLN und Zielmarkt, Verpackungsstufen, Nettoinhalt, Auslistung); Ansprechpartner werden nie gelesen. Quelle bleibt `contract_required`, echte Laeufe gesperrt; Tests nur synthetisch. Offen: Mitgliedsvertrag, Uebertragungsweg des Datenpools (heute HTTPS-Abruf mit Token, kein AS2).

S1A-SAATAUFZV-20261217 (Claude, Branch `claude/s1a-saataufzv-20261217`, ADR artikelvarianten-katalogquellen Punkt 26): Aufzeichnungen nach Paragraf 1 SaatAufzV aus freigegebenen Belegen (`app/services/saatgut_aufzeichnungen.py`, `/api/v1/saatgut/aufzeichnungen`, Liste `agrar/saatgut/aufzeichnungen` mit CSV); Referenzmerkmale Sorte/Zulassung gegen Register geprueft.

K3C-LIEFERANTENPREISE-20261216 (Claude, Branch `claude/k3c-lieferantenpreise-20261216`, ADR artikelvarianten-katalogquellen Schritt K3, Punkte 22, 28, 30, Teil c): `katalog_dateiquellen.partner_id` (Lieferant, nur Preisdateien; FK auf business_partners). `app/services/katalog/lieferantenpreise.py`: Preisvorschau je Eintrag gegen `domain_inventory.article_suppliers` - Zuordnung ueber Lieferanten-Artikelnummer, sonst GTIN (dann neue Kondition); Aktionen aendern, neu, gleich, hinweis (kein Artikel, Fremdwaehrung, Staffelpreis, kuenftiger Preis erst ab seinem Tag, doppelte Zuordnung). Uebernahme je Preisliste nur mit bestaetigter Zahl, Rolle Stammdaten und Margensicht (`MARGE_LESEN`); alter Preis im Aenderungsprotokoll (`einkaufspreis.<partner>`, Quelle katalog); Kondition traegt Herkunft (`preis_quelle`, Stand, Eintrag, Bearbeiter, Zeitpunkt). Echte Preise nur bei freigeschalteter Quelle. Dateiquellen-Liste zeigt Lieferant und Zahl offener Preisaenderungen (ohne Preise). Wege `GET /stammdaten/katalog/lieferantenpreise`, `POST /stammdaten/katalog/dateiquellen/{id}/actions/preise-uebernehmen`; Maske `einkauf/katalog-lieferantenpreise`. Offen: Benachrichtigung, Staffelpreise, BMEcat/DATANORM, Excel-Upload in der Maske, Neuanlage als Variante.

K3B-KATALOG-ABGLEICH-20261216 (Claude, Branch `claude/k3b-katalog-abgleich-20261216`, ADR artikelvarianten-katalogquellen Schritt K3, Punkte 21, 22, 28, 30, Teil b): `app/services/katalog/abgleich.py`. Dublettenpruefung je Katalogeintrag ueber `artikel_kennungen` (GTIN, BVL-Kennnummer, STV-Code, Herstellernummer: *eindeutig*), normalisierte Bezeichnung (*moeglich*) und Feldherkunft (*zugeordnet*). Aenderungsvorschau je Zielfeld (`merkmal.<schluessel>`, `kennung.<typ>`, `feld.name`/`feld.description`) mit Aktion setzen, vorschlag, vorrang, gleich, hinweis; Uebernahme nur mit der bestaetigten Zahl der Aenderungen (wie Vorlage anwenden). `domain_inventory.artikel_feldherkunft` (Quelle, Dateiquelle, Eintrag, externe Nummer, Stand, Wert, synthetisch) - ein Katalog schreibt ein Feld nur fort, solange es noch den uebernommenen Wert hat; feldbezogener Vorrang (BVL Zulassung, BSA Sortenidentitaet, Hersteller Gebinde/Produktmerkmale). `domain_inventory.artikel_aenderungsvorschlaege` = Pruefkorb des Katalogs fuer kaufmaennische und von Hand gepflegte Felder sowie Kennnummernwechsel; abgelehnte Werte kommen nicht wieder. Gesperrte Quelle: keine Uebernahme echter Eintraege. Preise nicht im Abgleich (K3c). Wege `/api/v1/stammdaten/katalog/abgleich`, `/eintraege/{id}/kandidaten|vorschau|actions/uebernehmen`, `/aenderungsvorschlaege` (+ uebernehmen/ablehnen); Masken `einkauf/katalog-abgleich`, `einkauf/katalog-aenderungsvorschlaege`.

K3A-KATALOG-DATEIQUELLEN-20261216 (Claude, Branch `claude/k3a-katalog-dateiquellen-20261216`, ADR artikelvarianten-katalogquellen Schritt K3, Punkte 29-30, Teil a): `domain_shared.katalog_dateiquellen` je Mandant (Registerquelle mit Dateizugriff, Format csv/xlsx/json/xml, Eintragstyp, Feldzuordnung Zielfeld -> Spalte/JSON-Pfad/XML-Element, Leseeinstellungen, Wirtschaftsjahr JJJJ/JJ, Saison, Intervall, Benachrichtigung; RLS je Befehl). Generischer `DateiProvider` (`app/services/katalog/datei_provider.py`): typisierte Zielfelder fuer Saatgut, PSM, Produkt, Preis plus `merkmal:<name>` fuer weitere Warenarten ohne neue Tabellen; deutsche Zahlen, Datumsformate, GTIN-Pruefziffer; nur zugeordnete Felder (Datenminimierung); fehlerhafte Zeilen mit Zeilennummer, Lauf bricht nicht ab; leere Datei ist Fehlerlauf (meldet nie den ganzen Bestand als entfallen); XML ueber defusedxml. Versionserkennung (Punkt 29): Lauf mit gleicher Datei-SHA-256 bzw. gleichem Stand und gleichen Rohdaten endet `unveraendert` und schreibt nichts - gilt auch fuer BVL. Katalogeintraege und Laeufe tragen die Dateiquelle; eindeutig je Dateiquelle (`UNIQUE NULLS NOT DISTINCT`), zwei Hersteller duerfen dieselbe Nummer fuehren. Wege `/api/v1/stammdaten/katalog/dateiquellen` (Liste, Zielfelder, Anlegen, Aendern, Probelesen, Import multipart, Import als Text fuer die Maske); Maske `einkauf/katalog-dateiquellen`; Importlaeufe mit Datei und fehlerhaften Zeilen. Echter Import nur mit Freischaltung (Mandantenquelle: bestaetigtes Nutzungsrecht). Tests nur synthetisch. Offen: K3b Dubletten/Vorschau/Uebernahme mit Feldherkunft und -prioritaet, K3c Preislisten, Benachrichtigung, PDF/HTML/KI-Extraktion, BMEcat/DATANORM, Excel-Upload in der Maske.

A3B-CHARGEN-IN-LOTS-20261216 (Claude, Branch `claude/a3b-chargen-in-lots-20261216`, ADR artikelvarianten-katalogquellen Schritt A3, Punkt 14; auf R1 gestapelt): `domain_inventory.article_batches` in `inventory_lots` uebernommen (Chargennummer, MHD als Berliner Kalendertag, Menge als Anfangs- und Restmenge, Einheit des Artikels, Herkunft `article_batches`) und entfernt; Pruefstand und Entwicklungsdatenbank hatten 0 Zeilen, keine Funktion/Sicht liest sie. ORM `ArticleBatch` und SQL-Rueckfall in `database.py` entfernt. `GET /api/v1/articles/batches` liest `inventory_lots` (gleiche Antwortform), MHD-Abschreibung mindert die Restmenge der Charge und setzt sie `ABGELAUFEN` in derselben Transaktion wie die Korrektur (vorher `except` ohne Rollback - tote Transaktion). Altwege `POST /api/v1/lager/einlagerung` und `/lager/auslagerung` (compat) entfernt: ohne Aufrufer, auf frischem Schema nie lauffaehig (`previous_stock` NOT NULL), an der Bestandsbuchung vorbei; die Masken `lager/einlagerung`/`lager/auslagerung` lesen `/lager/bestaende`. Seed-Skript schreibt `inventory_lots`.

R1-RECHTEKLAERUNG-20261216 (Claude, Branch `claude/r1-rechteklaerung-20261216`, ADR artikelvarianten-katalogquellen Schritt R1, Punkte 27-28; auf A3 gestapelt): `katalog_quellen` mit Rechtestatus (`open_data`, `permission_required`, `permission_requested`, `permission_granted`, `contract_required`, `restricted`, `revoked`), Einzelrechten automatisierter Abruf, Verarbeitung (auch KI), Veraenderung und Kennung der Datenlizenz (nie die Softwarelizenz). Je Datensatz eine Quelle: Bundessortenamt Sortenzulassung (`NLI.sgml`) und Sortenschutz (`PBR.sgml`) als amtliches Werk `open_data` (GovData `officialWork`, gelesen 16.12.2026; Zuechter `<731>`/Vertreter `<740>` werden nicht gespeichert); Beschreibende Sortenliste, STV, LWK zustimmungspflichtig, GS1 vertragspflichtig. Freischaltbar nur `open_data`/`permission_granted` mit kommerziell, Speicherung und Abruf `ja` (Dienst und Trigger); `revoked`/`restricted` beenden alle Freischaltungen (Trigger, mandantenuebergreifend) und `ist_freigeschaltet` prueft den Status mit. `katalog_rechteanfragen` (Adressat = Organisation) vorbereitet -> versendet (Wiedervorlage Standard 4 Wochen, Quelle -> `permission_requested`) -> erteilt (Nachweis in `domain_ops.ops_dokumente` Pflicht, Quelle -> `permission_granted` mit erteilten Rechten) oder abgelehnt (-> `restricted`). Quellenangabe (Punkt 28) an jedem Katalogeintrag: Wortlaut mit Jahr und Datenstand, Abrufdatum, Lizenz, Veraenderungshinweis. Wege `PUT /stammdaten/katalog/quellen/{q}/rechte`, `/stammdaten/katalog/rechteanfragen` (+ actions versendet/beantworten), schreibend nur admin; Maske `einkauf/katalog-rechteanfragen`, Katalogquellen mit Rechtestatus-Spalten und Aktion Rechtelage setzen. Versand der Anfragen bleibt beim Betreiber. Offen: Quellenangabe in Exporten der Artikelherkunft (mit K3), Versionserkennung ueber den STAND-Endpunkt (BVL-Provider liest ihn schon; Lauf ohne Aenderung bei gleichem Stand ueberspringen mit K3).

PSM-FRISTEN-20261215 (Claude, Branch `claude/psm-fristen-20261215`, ADR artikelvarianten-katalogquellen-20261215 Schritt K2, Punkt 23): BVL-Provider liest zusaetzlich `/mittel_abgelaufen/` (Aufbrauchfrist, nur noch abgelaufene Mittel). `domain_shared.psm_fristen` je Mandant und Kennnummer: Abverkaufsfrist, Aufbrauchfrist, Widerruf aus Bescheid (Fundstelle Pflicht) oder Erfassung. `app/services/psm_fristen.py`: Stufe ok / hinweis (60 Tage vor Fristende, in der Abverkaufsfrist) / klaerfall (abgelaufen ohne Abverkaufsfrist, Kennnummer nicht im Katalog; sperrt nicht) / sperre (Abverkaufsfrist abgelaufen, Widerruf ohne Abverkaufsfrist). Die Freigabe von Auftrag, Lieferschein, Rechnung und Bon sperrt bei `sperre`; Angebot nur Hinweis; Gutschrift/Retoure ungeprueft. Masken `einkauf/psm-fristen` (Frist erfassen) und `einkauf/psm-faellig` (Arbeitsliste); Wege `/api/v1/stammdaten/psm-fristen/*` inkl. Belegpruefung. Offen: Hinweis im Belegkopf (ProcessBand-Blocker), BVL-Widerrufsliste als eigener Provider, Ablosung `agrar_psm` (A4).

ARTIKELVORLAGEN-VARIANTEN-20261215 (Claude, Branch `claude/artikelvorlagen-varianten-20261215`, ADR artikelvarianten-katalogquellen-20261215 Schritt A2a, Punkte 1-6 und 15): `merkmal_definitionen` (typisiert, Merkmalsart), `artikel_vorlagen` je Warengruppe mit `vorlage_merkmale` (fest/vorbelegt/je_variante) und `vorlage_vorbelegungen`; Variante = `articles.vorlage_id` + `identitaet_schluessel` (je Vorlage eindeutig, keine kartesische Erzeugung); `artikel_merkmalwerte` mit Herkunft; `artikel_aenderungen` nur anfuegen (Trigger). Vorlage anwenden nur mit Zahl der Aenderungen aus der Vorschau. Masken `lager/merkmale`, `lager/artikelvorlagen`, `lager/artikelvorlagen-vorschau`; Artikelmaske Register Merkmale und Aenderungen. Offen (A2b): `document_items.article_id` und Merkmal-Abbild im Beleg; Protokoll fuer Kennungen/Umrechnungen und das allgemeine Artikel-Bearbeiten.

BELEG-ARTIKEL-ID-20261215 (Claude, Branch `claude/beleg-artikel-id-20261215`, ADR artikelvarianten-katalogquellen-20261215 Schritt A2b, Punkt 13): `document_items.article_id` (FK auf articles, ON DELETE RESTRICT) und `artikel_abbild` (Vorlage + Merkmalwerte bei Erfassung); ein Trigger loest beides bei Anlage und Artikelwechsel fuer alle Schreibwege auf, nach Buchung festgeschrieben (`trg_zz_artikel_abbild_sperre`). Bestand per Artikelnummer nachgetragen. Lesemodell `DocflowItemOut` fuehrt beides. Offen: Lagerbewegungen auf die ID, Pflicht der ID fuer Artikelzeilen (heute erlaubt Docflow Nummern ohne Stammartikel).
KATALOG-REGISTER-BVL-20261215 (Claude, Branch `claude/katalog-register-bvl-20261215`, ADR artikelvarianten-katalogquellen-20261215 Schritt K1): Datenquellen- und Lizenzregister `domain_shared.katalog_quellen` (global, Klasse D, Rechtelage vom 15.12.2026: BVL PSM-API ja/ja mit Pflicht-Quellenangabe; STV ungeklaert; Bundessortenamt und LWK nein - Zustimmung einholen; EU-Sortenportal CC BY 4.0, Drittrechte ungeklaert; Hersteller- und Lieferantenlisten nur als Mandantenquelle mit bestaetigtem Nutzungsrecht; GS1 lizenzpflichtig). Freischaltung je Mandant (`katalog_quellen_freigaben`, nur Plattformverwaltung, Trigger erzwingt geklaerte Rechte), protokollierte Importlaeufe mit SHA-256 der Rohdaten und Zaehlern neu/geaendert/unveraendert/entfallen (`katalog_importlaeufe`; echter Lauf nur mit Freischaltung, ebenfalls per Trigger), Katalogeintraege als Referenzdaten (`katalog_eintraege`, RLS je Befehl, nie automatisch Handelsartikel). Provider-Schnittstelle `app/services/katalog/provider.py`, BVL-Provider mit ORDS-Blaettern und Datenstand; Tests nur mit synthetischen Daten (`tests/fixtures/katalog/bvl_psm_synthetisch.json`, Kennnummern SYN...). Wege `/api/v1/stammdaten/katalog/*`; Listenmasken `einkauf/katalogquellen` (Freischalten/Aufheben nur admin, Importieren), `einkauf/katalog-importlaeufe`, `einkauf/katalog-eintraege`. Offen: Abnahme ST-07/ST-08 nach Merge von #385; K2 PSM-Fristen.
KUNDENSUCHE-VERTRETER-ORT-20261215 (Claude, Branch `claude/kundensuche-vertreter-ort-20261215`, Plan 15.12. Paket 3): Partnersuche im Belegeinstieg auch nach PLZ (Praefix), Ort und Vertreter; Treffer nennen PLZ/Ort und bei Vertretertreffer den Vertreter; Indizes `ix_business_partners_tenant_plz`/`_ort` (EXPLAIN-Test). Dreiecksgeschaeft und abweichende Lieferadresse nur auf Anforderung: Steuerfindung gibt bei moeglichem Dreiecksgeschaeft (§ 25b UStG, drei EU-Staaten) einen Hinweis im Belegkopf, nie eine Sperre.

WORKBOARD-AUFRAEUMEN-20261215 (Claude, Plan 15.12. Paket 4.2): 50 Eintraege „in Arbeit/reserviert“ mit Claim vor dem 15.11.2026 und ohne Commit auf main seither auf „offen (Reservierung aufgehoben 15.12.2026)“ gesetzt, je mit Rueckgabevermerk und dem vorherigen Status. „Zur Abnahme“-Eintraege bleiben unberuehrt (Abnahme durch den Nutzer); Eintraege ohne Datum in der ID und Claims ab 15.11. ebenfalls.

ABNAHME-CODEX-20261215 (Claude, Plan 15.12. Paket 4.1, Skill run-valeo-abnahme gegen valeo_probe auf main a501d3ab2, Mandant `abnahme`):
- **VK-05 Sammelfakturierung - abgenommen.** Knopf auf allen drei Einstiegen (`sales/rechnungen-liste`, `sales/rechnungen`, `verkauf/rechnungen`), ohne Rechnungsrecht (nur SALES_LESEN) ausgeblendet. Kundensuche trifft, zwei ausgelieferte Lieferscheine (EH) erscheinen mit Mengen, Auswahl und erneute Pruefung melden „1 Lieferschein ausgewaehlt · 3,000 EH“, Probedruck liefert `mengenkontrolle.pdf` (%PDF). Nur ausgelieferte Lieferscheine (`completed`) zaehlen - freigegebene, nicht ausgelieferte zeigen korrekt „Keine offenen Lieferpositionen“.
- **M4-CRM-INFOKARTE - abgenommen.** Kachel „Info-Karte“ unter CRM & Aussendienst oeffnet die HTTPS-Karte in neuem Tab (`target=_blank`, `rel=noopener noreferrer`), Startseite bleibt.
- **M4-CRM-POI-IMPORT - abgenommen (Parser).** 24/24 Parserfaelle gruen; Oberflaeche bleibt M4-CRM-POI-OSM.
- **M2-EINKAUF-FACHVERTRAEGE - abgenommen.** Kette Bestellung > Wareneingang > Eingangsrechnung angelegt; `einkauf/wareneingangsabgleich` zeigt die Bestellung, „Pruefdetails anzeigen“ mit bestellt/geliefert/offen 10/10/0 EH und Abweichung 0, „Abgleich speichern“ mit Toleranzen 2/1 % schreibt `procurement_match_results` (Meldung „Abgeglichen“).
- **M1-DOCFLOW-POSTGRES-NACHWEIS - abgenommen.** `test_beleg_reste_docflow`, `test_drei_wege_abgleich_docflow`, `test_beleg_erechnung`: 21 passed, 0 skipped.
- **M2-LAGER-FACHVERTRAEGE - bleibt zur Abnahme.** Liste und Anlageformular `lager/umlagerung` gerendert ohne API-Fehler; Buchung nicht moeglich, weil der Abnahme-Mandant keine Lager hat (Seed-Luecke). Hinweis: Umlagerungsnummer wird von Hand erfasst statt reserviert (Vorgabe 02.12.).
- **M2-VERKAUF-FACHVERTRAEGE - Befund (Behebung PR #383).** `verkauf/dauerauftraege` oeffnet nur das Anlageformular; es gibt weder eine Dauerauftragsliste noch eine Route `verkauf/dauerauftraege/:id` (Not Found) - ein angelegter Dauerauftrag ist in der Oberflaeche nicht wieder auffindbar, die Aktion „Deaktivieren“ nicht erreichbar. Systemweit haben 33 von 40 `createStammNativeDetailPage`-Seiten keine `:id`-Route; je Seite pruefen, ob ein anderer Weg den Datensatz oeffnet.
- **Seed-Luecke:** Pickliste aus Lieferschein ohne Lagerplatzbestand erzeugt Zeilen ohne `bin_id`; die Bestaetigung ueberspringt sie still und meldet IN_PROGRESS (Erfolg ohne Wirkung, kein Fehler).

DAUERAUFTRAEGE-LISTE-20261215 (Claude, Branch `claude/dauerauftraege-liste-20261215`, Befund aus ABNAHME-CODEX-20261215): Listenmaske `verkauf/dauerauftraege-liste` mit eigener Frontend-Route, Detailroute `verkauf/dauerauftraege/:id`; Ratsche `tests/test_masken_routenziele.py` haelt 41 tote Anlage-/Zeilenziele und 28 Listenmasken ohne Frontend-Route als nur sinkenden Altbestand. Laufzeit: Liste -> Vollansicht -> Deaktivieren mit Begruendung wirkt. Abnahme-Skill: Pflichtkopf-Mandant ueberschrieben.
ACTIONS-BUMPS-20261215 (Claude, Branch `claude/actions-bumps-20261215`, Plan 15.12. Paket 4.3): Dependabot #256-#259 gebuendelt - actions/checkout 4->7, actions/setup-node 4->7, azure/setup-helm 3/4->5, github/codeql-action/upload-sarif 3->4 in allen aktiven Workflows. Einzel-PRs scheiterten an der Docs/Code-Sync-Pruefung (Workflowaenderung ohne Workboardzeile), #258 hatte Konflikte. Folge: `zap-scan.yml` lief erstmals und scheiterte am Issue-Anlegen (Resource not accessible by integration, 0 FAIL) - `allow_issue_writing: false` in #382; dafuer neuer Schritt: alle Befunde in die Job-Zusammenfassung, Medium/High bricht den Job ab (vorher brach der Scan nie ab). zaproxy/action-baseline 0.12.0 -> 0.15.0 (0.12 lud sein Artefakt ueber die abgeschaltete upload-artifact-Fassung hoch: "artifact name zap_scan is not valid").
ADR-ARTIKELVARIANTEN-KATALOGQUELLEN-20261215 (Claude, Branch `claude/adr-artikelvarianten-20261215`, Plan 15.12. Pakete 2.3/2.4, Nutzerentscheidung 15.12.): ADR `docs/adr/adr-artikelvarianten-katalogquellen-20261215.md` (Vorlage/Variante in der vorhandenen Artikeltabelle, Kennungen, Einheiten je Zweck, Datenquellen-/Lizenzregister, Provider BVL/STV/BSA/EU/LWK/Hersteller/Lieferanten/KI/GS1), Abnahmeblatt `stammdaten-artikel`, Fahrplan Strang B. Naechste Schritte K1 (Register + BVL-Provider) und folgende in eigener Bahn.

VITE-646-DOCKER-SPIEGEL-20261216 (Claude, Branch `claude/vite-646-20261216`): vite 6.4.6 gegen GHSA-p4f5-76q4-ffq7 (kritisch, Codeausfuehrung ueber den Entwicklungsserver; Override und Mindestversionen, Lockfile). Docker-Build-Smoke in `quality-gate.yml`: Basis-Images ueber den Spiegel `mirror.gcr.io` (Docker Hub bleibt Rueckfall), drei Build-Versuche mit Wartezeit - der anonyme Docker-Hub-Abruf der geteilten Runner endete am 16.12. zweimal in Folge mit 429, im dritten Lauf fielen alle Containerjobs. Deshalb systemweit: Service-Container (postgres, redis, nats; 19 Stellen) direkt von `mirror.gcr.io/library/...`, gemeinsame Aktion `.github/actions/docker-hub-spiegel` (Daemon-Spiegel) in 16 Jobs mit docker build/run/compose/Scannern, Buildx-Jobs mit `buildkitd-config-inline` (Spiegel fuer docker.io). Docker Hub bleibt Rueckfall.

## M0-ARCHIV-20261218 — zur CI-Abnahme, Codex

18 Abschnitte ins [Archiv](../archive/workboard-abgeschlossen-2026-12-18.md) verschoben. Volltextvergleich und relative Links geprüft. Nächster Schritt ist der Abgleich der offenen Meilenstein-IDs.

## M0-ABSCHNITT-20261218 — zur CI-Abnahme, Codex

Besitz: agent_workboard_supervisor.py, zugehöriger Test und Übergabe. Ziel: keine Übernahme fremder Claims oder Prüfkommandos über Abschnittsgrenzen.

## M4-GEOJSON-WEBGL-20261218 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. GeoJSON mit Nullkoordinaten, Dateiaustausch und erneuter Zustimmung im Browser prüfen.

## M4-POI-RASTER-20261218 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. Opt-in-Test echter OSM-Antworten mit synthetischen Punkten.

## M4-POI-DIALOG-20261218 — zur CI-Abnahme, Codex

Besitz: CRM-Info-Karte im LaunchpadBoard-Test und eigene Übergabe. Lokale Daten beim erneuten Öffnen prüfen.

## M4-PICK-MENGEN-20261218 — zur CI-Abnahme, Codex

Besitz: Mengenprüfung in confirm_pick_list, test_wms_pick_link, RLS-Matrix und Übergabe. Ungültige Mengen vor Bestandsbewegungen abweisen.

## M4-PICK-DOCFLOW-20261218 — zur CI-Abnahme, Codex

Besitz: test_lieferschein_pickliste_docflow und Übergabe. Übermenge nach Teilbuchung abdecken.

## M4-TRANSFER-DB-20261219 — zur CI-Abnahme, Codex

Besitz: PostgreSQL-Transferfälle im bestehenden Lager-Fixture von test_lieferschein_pickliste_docflow und Übergabe.

## M4-WMS-MHD-20261219 — zur CI-Abnahme, Codex

Besitz: MHD-Validierung in warehouse_wms.py, eigener Test und Übergabe. Ungültige Datumsangaben vor der Verarbeitung ablehnen.

## M4-FEFO-DB-20261219 — zur CI-Abnahme, Codex

Besitz: FEFO-Regressionen mit mehreren Chargen im PostgreSQL-Lagertest, Übergabe.

## M4-FEFO-ABLAUF-20261219 — zur CI-Abnahme, Codex

Besitz: FEFO-Vorschlag und offene Restmenge in WarehouseService, WMS-Tests, PostgreSQL-Test und Übergabe.

## M4-PICK-MHD-20261219 — zur CI-Abnahme, Codex

Besitz: MHD vor Pickbestätigung in WarehouseService, WMS- und PostgreSQL-Test, Übergabe.

## M4-LOT-ATOMIC-20261219 — zur CI-Abnahme, Codex

Besitz: FEFO-Buchung im inventory_lot_trace_service, SPEC-P1-08-Test und Übergabe. Keine Teilbuchung bei Unterdeckung.

## M4-LOT-HOLD-DB-20261219 — zur CI-Abnahme, Codex

Besitz: PostgreSQL-Sperrtest in test_lieferschein_pickliste_docflow.py und Übergabe. Abhängig von #443.

## M4-LOT-DB-20261219 — zur CI-Abnahme, Codex

Besitz: PostgreSQL-Regression für inventory_lots im Lager-Fixture und Übergabe. FEFO, Unterdeckung und Journal prüfen.

## M4-LOT-SPERRE-20261219 — zur CI-Abnahme, Codex

Besitz: Chargendienst und SPEC-P1-08-Test plus Übergabe. Sperren und Mengenpräzision vor Entnahme prüfen.

## M4-LOT-INPUT-20261219 — zur CI-Abnahme, Codex

Besitz: Chargendienst, zugehörige Eingabe und Tests. Eröffnungsmenge vor Journal und Bestand prüfen.

## M4-LOT-HTTP-20261219 — zur CI-Abnahme, Codex

Besitz: HTTP-Regression für Chargeneingang und Entnahme, Übergabe.

## M4-LOT-503-20261219 — zur CI-Abnahme, Codex

Besitz: drei Chargenrouten in inventory_operations, HTTP-Tests und Übergabe. Technische Fehler ohne interne Details zurückgeben.

## M4-LOT-503-FOLLOWUP-20261220 — zur CI-Abnahme, Codex

Besitz: PR #448, gemeinsame Chargenmeldung sowie Inventurdifferenz und Storno in inventory_operations, HTTP-Tests und Übergabe.

## M4-LOT-CONTRACT-20261220 — zur CI-Abnahme, Codex

Besitz: #448, fünf 503-Antworten in inventory_operations, OpenAPI-Snapshot, HTTP-Tests, Inventur-Mandantenfilter und Übergabe.

## M4-COUNT-TENANT-20261220 — zur CI-Abnahme, Codex

Besitz: PostgreSQL-Mandantentest in test_inventory_count_sheet_postgres.py und Übergabe.

## M4-COUNT-BALANCE-20261220 — zur CI-Abnahme, Codex

Besitz: inventory_count_close_service, Inventur- und Stornotests, Übergabe. Artikelbestand mit Journal abgleichen.

## M4-COUNT-UNIT-20261220 — zur CI-Abnahme, Codex

Besitz: inventory_counts, inventory_count_close_service, InventoryService und zugehörige Inventurtests. Artikel-Einheit für beide Wege.

## M4-COUNT-UNIT-PROOF-20261220 — zur CI-Abnahme, Codex

Besitz: #451, Buchungsfixture und Prüffälle für Einheit und Zählblattrevision.

## M4-COUNT-LINE-UNIT-20261220 — zur CI-Abnahme, Codex

Besitz: Positionsantworten inventory_counts, OpenAPI, HTTP-Tests und Übergabe. Lagereinheit bei Erfassung bereitstellen.

## M4-COUNT-VIEW-20261220 — zur CI-Abnahme, Codex

Besitz: #452, Inventur-Lesedialog, Maskenprüfung und Testdaten in test_dom_inv_004.py.

## M4-COUNT-MAP-20261220 — zur CI-Abnahme, Codex

Besitz: #452, MCP-Aktionsregister und Prüfung des Inventur-Lesedialogs.

## M4-COUNT-PATCH-20261220 — zur CI-Abnahme, Codex

Besitz: #452 Inventurposition PATCH und generierte Lagerabnahme.

## CRM-POI-ALL-20261220 — in main #453, Codex

Besitz: POI-Vorschau und Komponententest, alle Ebenen gemeinsam schalten.

## M4-COUNT-DIALOG-20261220 — in main #454, Codex

Besitz: native-read-view.test.tsx, Inventurmengen und Lagereinheiten im Lesedialog.

## M4-COUNT-RECEIPT-20261221 — in main #455, Codex

Teil von MCP-INVENTUR-COUNT-RELEASE-20261107. Besitz: inventur-nebenlaeufe.tsx und Seitentest, Zähllistenbestätigung.

## M4-POI-LAYER-BROWSER-20261221 — in main #456, Codex

Besitz: check-poi-webgl.mjs, Sammelauswahl und erneute Kartenfreigabe.

## M0-SERVICE-AUDIT-TIMEOUT-20261221 — in main #457, Codex

Besitz: scripts/audit_service_dependencies.py und dessen Skripttest, PyPI-Zeitlimit.

## M2-ONE-SCROLL-20261221 — gemergt (#459, f3657507b), Codex

P0 Scrollvertrag, UniversalMaskRenderer, Compiler, Tabellen und Browser-Audit.
K6a = #481. K6b (Zweig `claude/kasse-k6b-20261222`, auf K6a gestapelt): Kundenanzeige als zweites Fenster (pos/customer-display, BroadcastChannel je Mandant), Schublade nur mit Bargeld ueber den Bondrucker, Belegnummer des Kartenterminals am Bon.

Kasse Scanner und Handbuchbilder (Zweig `claude/kasse-handbuch-bilder-20261222`, 22.12.): Handscanner liest Strichcode (EAN/UPC/GTIN-14), GS1-Datenmatrix/GS1-128 und QR-Code (GS1 Digital Link) an der Kasse und beim Anlegen einer Artikelkennung (`app/services/scancode.py`); Charge aus dem Code an die Position; GTIN eindeutig ueber alle Laengen. Bilder K6 (Gutschein, Kundenanzeige, Terminal-Beleg) im Handbuch pos-kasse.md v4.4.0.

## Zweite Sichtung: Nachweis je Abschnitt von Hand

Diese Abschnitte nannten keinen PR oder Zweig; Claude hat den Nachweis einzeln in main gesucht und unter jedem Abschnitt vermerkt.

## M4-CRM-POI-VORSCHAU-20261217 — zur CI-Abnahme (32 Tests grün, [Übergabe](../handshakes/codex-poi-vorschau-20261217.md)), Codex

Besitz: neue PoiPreview-Komponente im Studio, zugehöriger Test und Übergabe. Abnahme: lokale Dateiauswahl, Bilanz, schaltbare Ebenen und sichere Detailanzeige ohne Netzabruf.

Nachweis (Abnahme 22.12.2026): PR #417.

## M4-CRM-KML-20261217 — zur CI-Abnahme (27 Parserfälle grün, siehe [Übergabe](../handshakes/codex-kml-20261217.md)), Codex

Besitz: POI-Parser, Parser-Test und eigene Übergabe. KML Data und SchemaData lokal erhalten. Abnahme durch Tests für doppelte Schlüssel, leere Werte und isolierte Punkte ohne Netzabruf.

Nachweis (Abnahme 22.12.2026): PR #416 (KML-Zusatzfelder, SchemaData in poi-import.ts).

## M0-HYBRID-INTELLIGENCE-20261216 — zur Abnahme

**Owner:** ChatGPT (Dokumentation, 16.12.2026). **Ziel:** Zweisprachige öffentliche Positionierung mit nachvollziehbaren Nachweisen, ohne Produktreife oder Freigabestatus zu überzeichnen. **Dateibesitz:** Root-README, docs/project-context/hybrid-enterprise-intelligence.md, dieser Workboard-Eintrag. **Abnahme:** Links zu ADR-086 und datierten Nachweisen, synthetischer Demo-Fall mit negativen Kontrollfällen, menschliche Freigabe bei Pflichtfreigaben, keine Code-/DB-/Runtime-Änderung. Branch: `docs/hybrid-intelligence-sponsoring-20261216`; Review über PR.

Stand 16.12.2026: README DE/EN und [Innovationsprofil](../../project-context/hybrid-enterprise-intelligence.md) erstellt; ADR-086 als normative Grenze verlinkt, Diagramm, Demo-Abnahmeplan und negative Kontrollfälle dokumentiert. Keine laufenden Systeme geändert. Keine neue Testausführung, Screenshots oder Ressourcenmessung; diese bleiben offene Evidenz. Sponsoring-Aufruf auf Wunsch des Projektinhabers entfernt (21.12.2026).

Nachweis (Abnahme 22.12.2026): PR #406.

## BELEG-052-ALTSPEICHER-DROP-S5-20261117 — zur Abnahme, Claude Code (M1)

Owner: Claude Code. Stand: in Arbeit; PR nach Merge von S4. Meilenstein: M1 laut docs/roadmap/fahrplan-verkaufsprodukt.md.
Ziel: DocFlow ist der einzige Belegspeicher. Migration beleg_altspeicher_entfernen_20261117 entfernt die Sichten domain_crm.sales_orders/_items und die Tabellen der alten Speicher (Lieferschein, Quittung, Rechnung, Gutschrift, Bestellung, Auftrags-Ursprungsdaten) - Inhalt laut Nutzerentscheidung 10.11.2026 Testdaten; haelt an bei gebuchten Altrechnungen/-gutschriften bestehender Mandanten. Rueckweg legt die Speicher leer wieder an (DDL per pg_dump aus frischer DB, beleg_altspeicher_entfernen_20261117.sql).
Mit entfernt: ORM-Modelle (sales_invoice_models, EinkaufBestellung/-Position), Freigabe-Subjekte sales_credit_note und finance_sales_invoice (ohne Aufrufer), Demo-Seeds Verkauf/Logistik, Tabellenzuordnung, Tabellenkatalog (707 -> 696), Indizes in … (gekuerzt; Volltext unter BELEG-052-ALTSPEICHER-DROP-S5-20261117 in [archive/workboard-bis-2026-11-23.md](../archive/workboard-bis-2026-11-23.md))

Nachweis (Abnahme 22.12.2026): PR #157.

## M3-KASSENABSCHLUSS-EIN-WEG-20261119 — zur Abnahme, Claude Code (M3, Codex-Pause)

Owner: Claude Code (Kasse ist sonst Codex' Bahn, FIN-CONTROL-001; Codex ruht 19.-22.11.2026). Meilenstein M3 (echter Kassen-/Tagesabschluss).
Ein Weg: POST /pos/tagesabschluss (fiskalischer Abschluss, Buchung ueber den Buchungsdienst) schreibt jetzt auch den Stand des Kassentags in domain_pos.pos_tagesabschluesse (Z-Bon zeigte nach echtem Abschluss "offen").
Entfernt: POST /kasse/tagesabschluss (meldete "gebucht" ohne Buchung), pos_tagesabschluss_actions (ueberdeckter POST, Statuswechsel, simulierte TSE-Signatur SIM-SIG) samt Dienst, UAT-Skript, Tests, Coverage-Baselines; ungenutzter Frontend-Hook useKasseTagesabschlussSubmit.
Offen: Maskenaktion "Tagesabschluss buchen" in kasse/tagesabschluss; Umsatzsteuer je Satz (nach S5-Merge, Migration vat_breakdown).

Nachweis (Abnahme 22.12.2026): abgeloest durch KASSE-NEUAUFBAU K4 (PR #474, Kassentag mit Z-Bon).

## M5-AGENTEN-SCHREIBFREIGABE-GESCHLOSSEN-20261124 — zur Abnahme, Claude Code (M5)
Meilenstein: M5 (Nutzerentscheid 24.11.2026). config/mcp_erp_tools.yaml: agent_write_phase entwicklung entfernt - Agenten schreiben nur ueber ausdruecklich je Aktion freigegebene write_capabilities (Default Deny); Ratsche test_entwicklungsfreigabe_ist_geschlossen. Geheimnis-Inventar und Rotationsplan ohne Werte: docs/security/geheimnis-inventar-rotationsplan.md. Offen beim Nutzer: Umgebungen ausser lokal, .env.example-Literale, Freigabe der produktiven Rotation.

Nachweis (Abnahme 22.12.2026): PR #199.

## M4-KONSOLIDIERUNG-BESTANDSVORTRAG-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Bestandsvortrag (inventory_auxiliary_service._apply, opening_balance) ueber InventoryService.process_stock_movement: Artikelbestand als Delta wie das Journal statt absolut gesetzt (bei zwei Lagern zeigte der Artikel nur die letzte Zeile, 12 statt 42), Buchungsschluessel bestandsvortrag:<batch>:<zeile>. Dienst akzeptiert opening_balance als vorzeichenbehaftete Art. Ratsche: inventory_auxiliary_service 1->0.

Nachweis (Abnahme 22.12.2026): PR #206.

## M6-SPIEGEL-UEBERNAHME-20261125 — zur Abnahme, Claude Code (M6)
Meilenstein: M6 Spiegelbetrieb L3 (Nutzerauftrag 25.11.2026). Auf der vorhandenen Adapterstrecke (legacy_adapter_*): Profil l3_spiegel, Uebernahme freigegebener Batches in die Fachtabellen mit Quellreferenz (spiegel_quellreferenzen, Pruefsumme -> idempotent) und fortgeschriebenem Protokoll (spiegel_protokoll) samt Differenzbericht; erste Objektart Artikel. Unbekannte Bezuege und Fremdbestand = Fehlerzeilen, kein Raten. Plan, L3-Tabellen je Objektart (WWS_*), Abnahmekriterien, Blocker: docs/migration/m6-spiegelbetrieb-l3.md. Dateibesitz: app/services/spiegel_uebernahme.py, alembic spiegel_quellreferenz_20261125, tests/test_spiegel_uebernahme.py.

Nachweis (Abnahme 22.12.2026): PRs #212 ff., spiegel_uebernahme.py auf main.

## M6-SPIEGEL-UEBERNAHME-20261125 — zur Abnahme, Claude Code (M6)
Meilenstein: M6 Spiegelbetrieb L3 (Nutzerauftrag 25.11.2026). Auf der vorhandenen Adapterstrecke (legacy_adapter_*): Profil l3_spiegel, Uebernahme freigegebener Batches in die Fachtabellen mit Quellreferenz (spiegel_quellreferenzen, Pruefsumme -> idempotent) und fortgeschriebenem Protokoll (spiegel_protokoll) samt Differenzbericht; erste Objektart Artikel. Unbekannte Bezuege und Fremdbestand = Fehlerzeilen, kein Raten. Plan, L3-Tabellen je Objektart (WWS_*), Abnahmekriterien, Blocker: docs/migration/m6-spiegelbetrieb-l3.md. Dateibesitz: app/services/spiegel_uebernahme.py, alembic spiegel_quellreferenz_20261125, tests/test_spiegel_uebernahme.py.

Nachweis (Abnahme 22.12.2026): PRs #212 ff., spiegel_uebernahme.py auf main.

## AUFBEWAHRUNG-GELTENDES-RECHT-20261125 — zur Abnahme, Claude Code (M7/M5)
Nutzerauftrag 25.11.2026: Aufbewahrungspflichten nach geltendem Recht. gobd_retention.py einzige Quelle (BEG IV: Belege/Rechnungen 8 J., Buecher 10, Briefe/Vertraege 6, Lieferschein bis Rechnung, PSM 3, DueV 7, Fristbeginn Kalenderjahresende, Ablaufhemmung). Finance-Router, Standardrichtlinien (Migration aufbewahrung_geltendes_recht_20261125), Governance, Personalakte angeglichen; Ratsche tests/test_aufbewahrungsfristen_recht.py.

Nachweis (Abnahme 22.12.2026): PR #211.

## M8-MANDANTENANTRAG-20261126 — zur Abnahme, Claude Code (M8)
Mandanten-Selbstanlage mit Freigabe durch eine Person: domain_shared.mandantenantraege (global, Klasse D; DB-Check Freigeber <> Antragsteller; eine offene Anfrage je Domain), Dienst app/services/mandantenantrag.py (nur gepruefte Personen, keine Agenten/technischen Konten; Freigabe legt ueber TenantLifecycleService.create an, verlangt platform:tenants:manage), Wege /tenants/antraege. Offen: Registrierungsmaske, Bestaetigungsmail, Lizenz je neuem Mandanten.

Nachweis (Abnahme 22.12.2026): PR #240.

## BELEGMASKE-SUCHBEGRIFF-20261202 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026 (Belegmaske, Schritt 1 von 4): gesucht wird systemweit nach Suchbegriff, gefuehrt am Geschaeftspartner (`business_partners.matchcode`). Vorschlag bei der Anlage: Person "Nachname Vorname", Gesellschaft "Name Rechtsform" (`app/core/suchbegriff.py`); ein gesetzter Suchbegriff bleibt und ist aenderbar. Migration `suchbegriff_suchschluessel_20261202`: fehlende Suchbegriffe nachgetragen, generierte Spalte `suchschluessel` (klein, Umlaute aufgeloest) an Partnern und Artikeln mit Praefix-Index `(tenant_id, suchschluessel text_pattern_ops)`, Nummern-Praefix- und Trigramm-Indizes fuer Lieferanten/Kunden. Belegsuche `search_partners` ueber drei indizierte Teilabfragen, Anzeige "Suchbegriff · Nr · Name"; Plan-Test prueft den Index-Bereich (`tests/test_suchbegriff.py`). Folgt: Suchdialog mit Neuanlage und Ruecksprung, Nummernreservierung, Belegauswahl ueber das Nummernfeld.

Nachweis (Abnahme 22.12.2026): PR #265.

## BELEGMASKE-KOPFAUSWAHL-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 03.12.2026: Felder, die eine Auswahl sein muessen, sind keine Freitexte mehr. Im Belegkopf sind Zahlungsbedingung, Niederlassung, Kostenstelle und Lager jetzt Auswahl aus dem Stamm (`/belege/{art}/kopfauswahl/{baustein}/{feld}`, Vorschlaege beim Anklicken, Nummer-Praefix zuerst, nur aktive Saetze); gespeichert wird die fachliche Nummer. Versandart und Incoterm (Incoterms 2020) sind feste Listen. Beim Speichern prueft der Server jeden Auswahlwert gegen den Stamm des Mandanten (`app/services/beleg_kopfauswahl.py`, eingebunden in Anlegen und Aendern) und fuellt aus der Zahlungsbedingung Skonto, Faelligkeit (Belegdatum + Nettotage) und den Zahlungstext - abweichend Erfasstes bleibt, der Zahlungstext ist nur lesbar und geht in die E-Rechnung. Belegmasken 1.18.0. Tests: `tests/test_beleg_kopfauswahl.py`, `tests/test_docflow_kopfbausteine.py`.

Nachweis (Abnahme 22.12.2026): PR #268.

## BELEGMASKE-POSITIONSAUSWAHL-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 03.12.2026, Fortsetzung von BELEGMASKE-KOPFAUSWAHL: Auch die Felder der Belegposition sind Auswahl statt Freitext (`/belege/{art}/positionsauswahl/{feld}`, `app/services/beleg_positionsauswahl.py`). Charge = Chargen des Artikels der Zeile mit Bestand, ungesperrt, FEFO (MHD und Bestand im Eintrag); Einheit = Einheit des Artikels zuerst, dann die Mengeneinheiten des Mandanten; Steuerschluessel = aktive Schluessel des Mandanten; Kontrakt = offene Kontrakte des Geschaeftspartners; Lager = aktive Lager. Die Tabelle setzt `{article_number}` und `{partner}` aus Zeile bzw. Beleg in den Suchweg ein und nennt, was fehlt ("Erst den Artikel waehlen"). Neu: der Lagerplatz wird je Position gespeichert (`document_items.metadata.lagerplatz`, ohne Migration), beim Speichern gegen die aktiven Lager geprueft, in Folgebelege uebernommen, im Belegvertrag (`Belegposition.lagerplatz`) und in der Positionsliste gezeigt und aus der Artikelwahl vorbelegt. Belegmasken 1.19.0. Tests: `tests/test_beleg_positionsauswahl.py`, `positions-vorbelegung.test.tsx`.

Nachweis (Abnahme 22.12.2026): beleg_positionsauswahl.py auf main (Commit 7ffac9ffe).

## BELEGMASKE-BEARBEITEN-STAND-20261203 — zur Abnahme, Claude Code

Fortsetzung der Nutzervorgabe 03.12.2026. Der Dialog "Beleg bearbeiten" startet jetzt mit dem gespeicherten Stand: `GET /docflow/{id}` liefert die Kopfbausteine (`bausteine`) und je Position Kontrakt und Lager; `docflow-edit-input.ts` belegt die Kopffelder (`<baustein>__<feld>`, nur die der Dialog fuehrt) und die Positionsfelder `contract_ref`/`lagerplatz` vor. Vorher startete der Kopf leer - ein einzelnes geaendertes Feld ersetzte den ganzen Baustein und loeschte dessen uebrige Felder -, und Kontrakt und Lager der Positionen gingen beim Speichern verloren. Waehrung ist Auswahl aus einer festen ISO-Liste (`belegvertrag.WAEHRUNGEN`), Anlegen und Aendern lehnen andere Codes ab. Belegmasken 1.20.0. Tests: `tests/test_beleg_bearbeiten_stand.py`, `docflow-edit-input.test.ts`.

Nachweis (Abnahme 22.12.2026): PR #270.

## BELEGKOPF-WAEHRUNG-NIEDERLASSUNG-20261203 — zur Abnahme, Claude Code

Nutzervorgaben 03.12.2026. (1) Waehrung: Standardwaehrung des Mandanten (`tenants.settings.standardwaehrung`, `GET/PUT /finance/waehrung/standard`, Vorgabe EUR); neuer Beleg ohne Angabe nimmt die Waehrung des Geschaeftspartners, sonst die Standardwaehrung. Amtliche Kurse in `domain_erp.exchange_rates` (`app/services/waehrungskurse.py`): BMF-Umsatzsteuer-Umrechnungskurse je Monat (§ 16 Abs. 6 UStG, BMF-Datenportal CSV, Datenlizenz Deutschland 2.0) und EZB-Referenzkurse je Tag (EZB-Daten-API); Abruf `POST /finance/waehrung/kurse/abrufen`. Bei der Freigabe haelt der Beleg Kurs (Monat der Leistung; ohne BMF-Kurs EZB-Tageskurs), Quelle und Netto/Steuer/Brutto in EUR fest (Systembaustein `umrechnung`, `app/services/beleg_umrechnung.py`); Rechnungen/Gutschriften ohne Kurs werden nicht freigegeben. Druck zeigt Steuer und Brutto in EUR mit Kurs und Quelle, E-Rechnung BT-6/BT-111 plus Hinweis. (2) Niederlassung: Nummer bestimmt die Art (`app/core/niederlassungen.py`): 0 Hauptgeschaeftsstelle (Standard), 1-9 Geschaeftsstellen, 10 Strecke, 11 Vorkaeufe, 12-15 Lieferantenlager, 16-19 Bank/Warenterminboerse. Migration `niederlassungen_standard_20261203` legt 0/10/11 je Mandant an; Beleg ohne Angabe = 0; Auswahl im Kopf mit Ort, nach Nummer. Niederlassungsliste mit Art/Ort und "Niederlassung anlegen". Offen: Maske Systemeinstellungen (Seite hat keine registrierte Definition), Preisumrechnung bei der Artikelwahl, Steuerfindung aus dem Partnerstamm (EU/Drittland/§13b/§24 - Konten und UStVA-Kennzahlen mit dem Nutzer klaeren). Belegmasken 1.21.0.

Nachweis (Abnahme 22.12.2026): PR #271.

## WAEHRUNG-STEUERART-EINSTELLUNGEN-20261203 — zur Abnahme, Claude Code

Fortsetzung der Nutzervorgaben 03.12.2026. (1) Preisvorschlag bei der Artikelwahl wird mit dem EZB-Tageskurs in die Belegwaehrung umgerechnet (Stammpreis/Kaskade in EUR, letzter Einkaufspreis in der Waehrung seines Belegs); der Kurs steht als Hinweis unter der Zeile, ohne Kurs kein Preis mit Grund. (2) Maske Systemeinstellungen (`einstellungen/system`, vorher ohne registrierte Definition): Standardwaehrung, Stand der BMF-/EZB-Kurse, Kursliste, Aktionen "Standardwaehrung festlegen" und "Amtliche Kurse abrufen". (3) Steuerart des Geschaeftspartners als Auswahl (`app/core/steuerarten.py`: Inland, Landwirt pauschalierend § 24, Landwirt optierend, EU-Unternehmer, EU ohne USt-IdNr., Drittland, § 13b); Kundenakte-Aktion "Steuerangaben" schreibt Steuerart/USt-IdNr./Steuernummer an den Geschaeftspartner, EU-Unternehmer und § 13b verlangen die USt-IdNr. Offen: Steuerschluessel aus der Steuerart ableiten (Konten/UStVA-Kennzahlen mit Nutzer klaeren), VIES-Pruefung der USt-IdNr.

Nachweis (Abnahme 22.12.2026): screen_definitions_einstellungen.py auf main.

## STEUER-WAVE-A1-20261203 — zur Abnahme, Claude Code

Verbindliche Steuer-Vorgabe des Nutzers vom 03.12.2026 abgelegt (`docs/specs/steuer/steuerfindung-vorgabe-20261203.md`), Repository-Audit als Ist-Soll (`docs/specs/steuer/ist-soll-20261203.md`), Grundentscheidungen als ADR (`docs/adr/adr-steuerfindung-20261203.md`). Korrekturen, die der Vorgabe widersprachen: (1) Fremdwaehrung - der EZB-Tageskurs ist kein Steuerkurs mehr; fehlt der BMF-Monatskurs, wird die Rechnung nicht gesperrt (Verhaeltnismaessigkeit, Nutzer 03.12.), sondern vorlaeufig freigegeben und nach dem Kursabruf abgeglichen und protokolliert (`beleg_umrechnung.abgleichen`). (2) Die Partner-Steuerart "§ 13b" entfaellt - Reverse Charge haengt am Tatbestand. (3) `app/finance/tax_resolver.py` entfernt (leitete Steuerfreiheit aus dem Land der Anschrift ab; ungenutzt). Naechster Schritt Wave A2: zentrale Steuerfindung mit versionierten Kategorien und Saetzen.

Nachweis (Abnahme 22.12.2026): PR #273.

## STEUER-WAVE-D2-20261204 — zur Abnahme, Claude Code

Freigegebene Steuerzuordnungen wirken (Vorgabe 03.12.2026 Abschn. 10): Freigabe prueft Konten im Kontenplan und legt den genannten Steuerschluessel an bzw. prueft einen vorhandenen auf Widerspruch; Belegpositionen ohne gewaehlten Schluessel bekommen den der freigegebenen Zuordnung, gewaehlte bleiben (Hinweis bei Abweichung). Tests: `tests/test_steuerzuordnungen.py`; 784 Beleg-/DocFlow-Tests gruen.

Nachweis (Abnahme 22.12.2026): Commit cedffb0ec, tests/test_steuerzuordnungen.py auf main.

## STEUER-WAVE-D3A-20261204 — zur Abnahme, Claude Code

UStVA nach freigegebenen Steuerzuordnungen (`app/finance/steuerfindung/voranmeldung.py`): je Monat die gueltige Fassung, Reverse Charge und ig. Erwerb doppelt (Kz 46/47, 84/85 + 67; 89/93 + 61), Konto zaehlt einmal, mehrdeutige Konten als Klaerung, Bemessung in vollen Euro ausgewiesen, Satzpruefung. Ohne Freigabe nur Hinweis - Anmeldung bleibt beim Steuerschluessel-Weg. Steuerjournal je Buchung mit Kennzahl und Beleg. Wege `GET /vat-return/vorberechnung-zuordnungen`, `GET /vat-return/steuerjournal`. Ist-Soll und Wellenplan D3-D7: `docs/specs/steuer/finanzbuchhaltung-ist-soll-20261204.md`. Tests: `tests/test_steuer_voranmeldung.py`.

Nachweis (Abnahme 22.12.2026): PR #283.

## FINANZ-WAVE-D4A-KONTENPLAN-VORLAGE-20261204 — zur Abnahme, Claude Code

Entscheidungen Nutzer 04.12.: (1) mandantenunabhaengige, versionierte Branchenvorlage "Agrarhandel und Agrargenossenschaften", Uebernahme nur ausdruecklich und berechtigt, Entwurf nur in Testmandanten (`tenants.settings.testmandant`), bestehende Konten nie ueberschreiben; (2) saldenabhaengiger Ausweis fuer freigegebene Wechselkonten unter Saldierungsverbot § 246 Abs. 2 HGB (D4b); (3) BWA-Zuordnung eigene versionierte Tabelle, nicht belegte Zuordnungen als Entwurf (D5). Umsetzung: Migration `kontenplan_vorlage_20261204` (`kontenrahmen_vorlagen`/`_konten` ohne Mandant, `konto_berichtszuordnungen` mit `wechselkonto`, `kontenplan_uebernahmen` als Protokoll nur Lesen/Anfuegen), `app/finance/kontenplan_vorlage.py`, Wege `/finance/kontenplan-vorlagen/*`, Betreiberwerkzeug `scripts/kontenplan_vorlage_import.py` (nur ausserhalb des Repos, nur Zahlen). Beschreibung `docs/specs/steuer/kontenplan-vorlage-20261204.md`. Datenlage: privater Probelauf L3 Bilanz-Zuordnungen 895 Zeilen (849 geprueft, 45 offen, 1 Konflikt); BWA-Kontenzuordnung fehlt. Offen: Testimport in einen Testmandanten nach Merge, Bilanz mit Wechselkonten (D4b), BWA-Mapping (D5), Studio-Maske.

Nachweis (Abnahme 22.12.2026): PR #284.

## FINANZ-WAVE-D4B-BILANZAUSWEIS-20261205 — zur Abnahme, Claude Code

Vorgabe #285 (VALEO AGRAR, uebernommen nach `docs/specs/steuer/valeo-agrar-architektur.md`). `app/finance/bilanzausweis.py` erweitert den Jahresabschluss: Ausweis je Berichtscode nach freigegebener Zuordnung - fest, Wechselkonto (Soll aktiv/Haben passiv/Null nichts), Sammelkonto brutto je Personenkonto (kein Netto, § 246 Abs. 2 HGB). Klaerungen (ohne Zuordnung, unpassender Code, Buchung ohne Personenkonto, Ungleichgewicht) machen die Bilanz nicht abschlussfaehig; Periodenabschluss zum Geschaeftsjahresende gesperrt (auch mit force), nur fuer Mandanten mit freigegebenen Berichtszuordnungen. Leseweg `GET /financial-reports/balance-sheet/ausweis`. Tests `tests/test_bilanzausweis.py` (Bilanzgleichheit, kreditorischer Debitor brutto, Wechsel Soll/Haben/Null, Klaerungen, Abschlusssperre). Offen: Restlaufzeiten, Waehrung, Gueltigkeitsueberlappung als DB-Regel, Nicht-Owner-RLS-Test.

Nachweis (Abnahme 22.12.2026): PR #288.

## FINANZ-WAVE-D4C-BERICHTSENGINE-20261205 — zur Abnahme, Claude Code

Berichts-Engine nach Vorgabe D4c (Migration `berichtsschemata_20261205`: Schemata, Zeilen, Selektoren, unveraenderliche Laeufe, RLS je Befehl). `app/finance/berichtsengine.py`: Formeln mit eigenem Parser (kein eval), Zyklus-/Verweispruefung, Ueberschneidungs- und Doppelzaehlungspruefung, nicht zugeordnete Erfolgskonten als Klaerung, Abstimmung mit der SuSa, Drilldown je Zeile, Versionen und Freigabe. BWA-Entwurf Agrarhandel (neutral, SKR03-Bereiche, kein L3-Original), CSV-Import fuer spaetere L3-BWA-Zuordnungen. Wege `/finance/berichtsschemata/*`. Beschreibung `docs/specs/steuer/berichtsengine-20261205.md`. Tests `tests/test_berichtsengine.py`. Offen: Sparten-Dimensionen (D4d), Studio-Maske, Vorjahresvergleich.

Nachweis (Abnahme 22.12.2026): PR #289.

## STEUER-WAVE-D3D-VORSTEUERKORREKTUR-20261206 — zur Abnahme, Claude Code

Vorsteuerkorrektur nach Widerspruch gegen eine Gutschrift (§ 14 Abs. 2 Satz 3 UStG): `vorsteuer_korrigieren` in `app/finance/steuerfindung/gutschrift.py` bucht im Voranmeldungszeitraum des Widerspruchs (ex nunc, BFH XI R 41/20; Abschn. 14.3 Abs. 4 UStAE; BFH XI R 25/11) genau die von der Gutschriftbuchung abgezogene Vorsteuer zurueck (Vorsteuerkonto Haben, fachlich gewaehltes Gegenkonto Soll - Pflichtangabe, nicht geraten); Gutschrift und ihre Buchung unveraendert; `vorsteuer_korrektur` -> erledigt, Bezug in `vorsteuer_korrektur_journal_id` (Migration `gutschrift_vorsteuerkorrektur_20261206`). Weg `POST /self-billing/{id}/vorsteuerkorrektur` (Finance). Die UStVA (beide Wege) liest die Korrektur ueber die Kontensalden. Tests `tests/test_gutschrift_vorsteuerkorrektur.py`.

Nachweis (Abnahme 22.12.2026): PR #295.

## FINANZ-D3C-FOLGE-ZM-DREIECK-20261206 — zur Abnahme, Claude Code

Fachliche Entscheidung 06.12. dokumentiert (`docs/specs/steuer/zusammenfassende-meldung-d3c.md`): ZM-Meldemonat beim Dreiecksgeschaeft = Ausfuehrungsmonat (bleibt), Vorausrechnung bei EU-Lieferung = Klaerung, Regressionstests Monats-/Jahreswechsel und spaete Rechnung. Abgleich zeigt Luecken (Kz 42, Rechnungshinweise § 14a Abs. 7, Entgeltaenderung) -> Folgewave D3e.

Nachweis (Abnahme 22.12.2026): PR #299.

## STEUER-D3E-DREIECKSGESCHAEFT-20261206 — zur Abnahme, Claude Code

§ 25b UStG als rollenbezogener Steuerfall der zentralen Steuerfindung (Vorgabe 06.12.): Belegbaustein `dreiecksgeschaeft` (Rolle, verwendete USt-IdNrn., Transport, Gegenbeleg), Pruefung in `app/finance/steuerfindung/dreieck.py` (fehlend/verletzt = Klaerung), Kategorien INTERMEDIARY_SALE/PURCHASE und FINAL_CUSTOMER, Zuordnungsentwuerfe Kz 42/69/66, Rechnungssperre ohne Pflichtangaben § 14a Abs. 7, ZM-Meldeart aus der Entscheidung. Spec `docs/specs/steuer/dreiecksgeschaeft-d3e.md`. Offen: Entgeltaenderungen, Anzahlungen, EN 16931.

Nachweis (Abnahme 22.12.2026): PR #300.

## FINANZ-WAVE-D5-ROHERTRAG-20261206 — zur Abnahme, Claude Code

Rohertragsrechnung nach ueblicher Definition (Nutzerentscheidung 06.12.): `app/finance/rohertrag.py` ueber ein Rohertragsprofil (Berichtsschema Typ intern: VK, EK, BEST, optional WE), Stichtagsbestaende im Geschaeftsjahr, laufende Bestandsfuehrung mit Inventurdifferenz statt Doppelzaehlung, Sparte nur bei laufender Bestandsfuehrung. Vorlage `rohertrag-agrar` (Entwurf), Weg `GET /finance/berichtsschemata/{id}/rohertrag`. Tests `tests/test_rohertrag.py` (Beispiel aus dem Auftrag: 1.000.000 / 850.000 / 200.000 / 250.000 -> Rohertrag 200.000, 20,0 %).

Nachweis (Abnahme 22.12.2026): PR #298.

## M4-VK05-QUELLSPERRE-RLS-20261213 — zur Abnahme, Codex

Offener Befund im Browser-Vorlauf auf valeo_probe mit valeo_agent. Besitz: tests/test_vk05_quellsperre.py und dieser Eintrag. Ziel: den eigenen synthetischen Mandanten für beide Sitzungen einschließlich Aufbau und Aufräumen setzen. Abnahme: alle drei Sperrfälle mit aktiver Zeilensicherheit. Keine Rollen-, Schema- oder Produktionsänderung.

Stand 13.12.2026: Der eigene UUID-Mandant wird jeder neuen Testverbindung als app.tenant_id mitgegeben. Auf valeo_probe (Revision mengeneinheitengruppe_artikel_20261211) mit valeo_agent und aktiver RLS alle 95 VK-05-Tests bestanden, darunter Nummer, Kennung und Umwandlung mit nachgewiesener Blockierung. Ruff grün. Keine Migration.

Nachweis (Abnahme 22.12.2026): PR #353.

## M2-PICK-20261218 — zur CI-Abnahme, Codex

Besitz: WarehouseService.confirm_pick_list, WMS- und DocFlow-Tests, generierte RLS-Matrix und Übergabe. Fehlenden Lagerplatz vor Buchung ablehnen und Positionen an Mandant und Pickliste binden.

Nachweis (Abnahme 22.12.2026): PR #426.

## M0-STATUSLISTE-20261218 — zur CI-Abnahme, Codex

Besitz: Workboard-Supervisor, Tests und Übergabe. Statuszusätze nur in der Liste auswerten, ohne Claims zu erweitern.

Nachweis (Abnahme 22.12.2026): Statuszusaetze in agent_workboard_supervisor.py auf main.

## M0-ZAP-FULL-20261218 — zur CI-Abnahme, Codex

Besitz: Full-Scan-Berichtsprüfung in security-scan.yml, eigener Test und Übergabe. Leere oder unvollständige Berichte blockieren.

Nachweis (Abnahme 22.12.2026): PR #434.

## M4-WMS-TRANSFER-20261219 — zur CI-Abnahme, Codex

Besitz: WarehouseService.transfer_bin_to_bin, WMS-Test und Übergabe. Beide Bewegungen gemeinsam buchen oder zurückrollen.

Nachweis (Abnahme 22.12.2026): PR #435.

## CRM-POI-INVALID-20261219 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. Fehlerhaften Dateiwechsel im Browser prüfen.

Nachweis (Abnahme 22.12.2026): PR #445.

## M4-COUNT-COMPAT-20261220 — zur CI-Abnahme, Codex

Besitz: Mandantengrenze der drei Inventurmethoden im InventoryCompatService und zugehörige Tests.

Nachweis (Abnahme 22.12.2026): Mandantengrenze in inventory_compat_service.py auf main.
