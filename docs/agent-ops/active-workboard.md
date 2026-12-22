---
title: Active Workboard
type: reference
audience: [agent, entwickler]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-11
version: 3.3.0
description: Aktives Arbeits-Board fuer laufende und abgeschlossene Slices — kanonisches Format mit Von/Owner/Stand/Ziel/Dateibesitz/Abnahme-Feldern.
---

# Active Workboard
## M0-CRM-AI-LIGHTGBM-CVE-20261222 — zur CI-Abnahme, Codex

Releaseblocker aus Service Security: `lightgbm==4.6.0` ist von CVE-2026-92786 / GHSA-fhjh-xqqj-cjf5 betroffen; der Scanner nennt keine Fixversion. Die Repository-Suche findet keinen LightGBM-Import, und der bestehende Slice SERVICE-CRM-AI-HF-UNUSED-20260915 dokumentiert LightGBM bereits als ungenutzt. Claude hat den Akutfix parallel in #474 mit Commit 2e407445 integriert. Dieses Paket dupliziert die Entfernung nicht; Ziel ist der unabhängige Nichtimport-/Nichtpin-Vertrag ohne Ignore oder Gate-Ausnahme. Dateibesitz: `services/crm-ai/requirements.txt`, neuer fokussierter Vertragstest, eigener Slice und Handshake sowie nur dieser Workboard-Abschnitt. Keine Datenbank-, Migrations-, Laufzeit- oder Produktivschaltung. Abnahme: Import-/Pin-Prüfung, Service-Abhängigkeitsaudit, fokussierte Tests und vollständige PR-CI. Main-Nachweis: Pin durch #474/2e407445 entfernt. Hier implementiert: AST-Vertrag gegen erneuten Import und Manifest-Vertrag gegen erneuten Pin; keine Ignore-Entscheidung.

## M0-PILLOW-EVIDENCE-HARDENING-20261222 — zur CI-Abnahme, Codex

Nachzug zu #481/#482 ohne Akutkorrektur zu duplizieren. Besitz: `scripts/security_dependency_gate.py`, zugehöriger Test, Pillow-Entscheidungen in `config/security/dependency-decisions.json`, ausschließlich der Python-Audit-Artefaktblock in `.github/workflows/quality-gate.yml`, eigener Slice/Handoff und dieser Abschnitt. Ziel: Root-, crm-ai- und crm-analytics-Manifeste sowie Control-Code per SHA-256 an die befristeten Entscheidungen binden; jede Änderung invalidiert die Freigabe. Rohbericht und Entscheidung im Quality Gate erhalten. Keine Dependency-, Servicecode-, Datenbank-, Migrations-, Container- oder Produktivänderung.

## KASSE-NEUAUFBAU-20261221 — in Arbeit, Claude

Nutzerauftrag 21.12.2026. [ADR](../adr/adr-kasse-neuaufbau-20261221.md) mit den Schritten K1 bis K6. K1 (Zweig `claude/kasse-k1-20261221`): Verkaufsdienst und API. Dateibesitz: `app/services/pos_verkauf.py`, `app/api/v1/endpoints/pos_verkauf.py`, `app/services/fiscalization/`, `tests/test_pos_verkauf.py`; in K2 `components/mask-builder/specialized/pos/` und ein Eintrag in `specialized/registry.ts`. K1 gemergt (#471). K2 (Zweig `claude/kasse-k2-20261221`): Verkaufsmaske `pos/terminal` mit Spezialbaustein `pos_workbench`. Hinweis an Codex: je ein Listeneintrag in `mask-builder/schema.ts` und `UniversalMaskRenderer.tsx` (neuer Bausteintyp); Compiler, Renderplan, Feldgrößen und Dichte bleiben unberührt. `components/GlobalButtonHandler.tsx` ist entfernt: Der globale Klick-Abfang fing jeden Knopf mit „drucken“, „export“ oder „löschen“ im Text ab, bevor dessen eigene Funktion lief. K2 = #472. K3 (Zweig `claude/kasse-k3-20261221`, auf K2 gestapelt): Rückgabe und Storno zum Originalbon (`app/services/pos_ruecknahme.py`, `specialized/pos/ruecknahme.tsx`), Listen `pos/retoure` und `pos/suspended-sales` mit echten Daten; `/pos/retoure`, die alten Wege für pausierte Verkäufe, `pos_compat_service.py` und `lib/api/pos.ts` entfernt. `Breadcrumbs.tsx`: Menüpunkte heißen in der Brotkrume wie im Menü. K3 = #473. K4 (Zweig `claude/kasse-k4-20261221`, auf K3 gestapelt): Kassentag mit Anfangsbestand, Einlage, Entnahme, Kassensturz und Z-Bon (`app/services/pos_kassentag.py`, `app/api/v1/endpoints/pos_kassentag.py`, `specialized/pos/kassentag.tsx`, Migration `pos_kassentag_20261221`); alter Tagesabschluss in `compat.py` und `kasse_tagesabschluss.py` entfernt; Listen `kasse/tagesabschluss`, `pos/tagesabschluss-enhanced`, `pos/tse-journal`, `fibu/kassenbuch-liste` mit echten Daten. K4 = #474. K5 (Zweig `claude/kasse-k5-20261221`, auf K4 gestapelt): TSE-Ausfall ohne Verkaufsstopp (`fiscalization/service.py`: Zustand `AUSFALL`, Ausfallzeiträume `domain_pos.pos_tse_ausfaelle`), Notbetrieb ohne Netz (`specialized/pos/notbetrieb.tsx`, `notbon-warteschlange.ts`), Nachbuchen `POST /pos/notbons` mit Klärliste `pos/klaerfaelle` (`app/services/pos_notbetrieb.py`, `app/api/v1/endpoints/pos_notbetrieb.py`, Tabelle `domain_pos.pos_klaerfaelle`, Migration `pos_notbetrieb_20261221`); `/pos/checkout` (`pos_retoure.py`) und `lib/services/pos-offline-queue.ts` entfernt. K5 = #479. K6a (Zweig `claude/kasse-k6a-20261222`, auf K5 gestapelt): Gutscheine verkaufen (eigener TSE-Vorgang `GUTSCHEIN`) und als Zahlart einlösen (`app/services/pos_gutschein.py`, `app/api/v1/endpoints/pos_gutscheine.py`, `specialized/pos/gutschein.tsx`, Tabellen `domain_pos.pos_gutscheine`/`pos_gutschein_bewegungen`, Migration `pos_gutscheine_20261222`); `FiscalLine.gutschein` (Satz `NULL`, eigene Schlüssel im Brutto je Satz); Stumpf `domain_erp.gift_cards` und Brücke `/pos/gift-cards` entfernt, Liste `pos/gift-cards` auf das Gutscheinkonto.

## M2-SEMANTISCHE-FELDGROESSEN-20261221 — gemergt (#467, 7f032aae4), Codex

Meilenstein M2. Ziel: Die im Forschungsbericht definierten semantischen Feldgrößen `micro` bis `full` und `adaptive` als typisierten ScreenDefinition-Vertrag durch Compiler und UniversalMaskRenderer führen. Dateibesitz: `schema.ts`, Renderplan-Feldabbildung, `FastFormRenderer`, eigene Feldgrößen-CSS, der eng begrenzte Chromium-Schritt in `e2e-critical.yml`, die fehlenden Maskenpfade der Architecture-Impact-Map, das vom Preflight verlangte generierte Belegvertrag-Schema und fokussierte Frontendtests sowie zugehörige Dokumentation. Abnahme: unbekannte Größen stoppen in der Validierung, Compiler erhält die Größe, Desktop begrenzt kurze Fachfelder ohne Eingabelängenbegrenzung und kleine Viewports fallen auf volle verfügbare Breite zurück. Keine Maskenmigration, Datenbank-, Laufzeit- oder Containeränderung. Claudes PR #465 bleibt unberührt.

Stand 21.12.2026: 30 fokussierte Vitest-Fälle, TypeScript und ESLint grün. Architecture-Impact vollständig gemappt, alle neun DB-freien Generatorchecks grün. Der lokale Chromium-Download ist in der Cloud gesperrt; deshalb ist die Geometrieprüfung als blockierender Schritt der PR-CI verdrahtet und noch nicht als bestanden gewertet.

## M2-ERGONOMIE-DICHTE-20261221 — gemergt (#460, c444123b9), Codex

Forschungsbericht, density.css und Dichteprüfung. Scrollvertrag separat in #459.

## M4-POI-ISSUES-20261221 — zur CI-Abnahme, Codex

Codex: poi-preview.tsx und Test. Claude: lokaler Rebuild und Saatgut #414, S1b, S1c. Kein gemeinsamer Prüfstand. [Handshake](handshakes/codex-claude-poi-20261221.md)

## M0-FEUCHTE-20261218 — zur CI-Abnahme, Codex

Besitz: test_rls_domain_inventory.py und Übergabe. Kollision im Mandantenvererbungstest ausschließen.

## M4-KML-ZAHLEN-20261218 — zur CI-Abnahme, Codex

Besitz: POI-Parser, Koordinatentests und Übergabe. KML-Zahlen mit fremden Zahlensystemen nicht als Standorte übernehmen.

## M4-CRM-WEBGL-20261218 — PR 420 in main 62cd5514e, Codex

Besitz: isolierter Browser-Test im Frontend, poi-map.tsx samt Test und Übergabe. Ziel: Karte mit echten MapLibre-Modulen, synthetischen Punkten und lokal beantworteten Rasteranfragen prüfen.

## M4-CRM-OSM-20261217 — PR 418 in main 40849d39, WebGL über PR 420 integriert (47 Tests grün, [Übergabe](handshakes/codex-poi-osm-20261217.md)), Codex

Besitz: LaunchpadBoard, PoiPreview, neue POI-Karte, Tests und Übergabe. Abnahme: CRM-Dialog neben externer Karte, OSM nur auf Wunsch, schaltbare lokale Punkte ohne Weitergabe von Attributen.

## M0-GESCHAEFTSTAG-20261218 — PR 419 mit 10 grünen Prüfungen in main (c547ec483), main-CI läuft, Codex

Besitz: tests/test_psm_sachkunde.py und tests/test_artikel_pflichtdokumente.py, eigene Übergabe. Ziel: UTC-Tageswechsel ohne Änderung der produktiven Validierungen prüfen.

## M4-CRM-POI-VORSCHAU-20261217 — zur CI-Abnahme (32 Tests grün, [Übergabe](handshakes/codex-poi-vorschau-20261217.md)), Codex

Besitz: neue PoiPreview-Komponente im Studio, zugehöriger Test und Übergabe. Abnahme: lokale Dateiauswahl, Bilanz, schaltbare Ebenen und sichere Detailanzeige ohne Netzabruf.


## M4-CRM-KML-20261217 — zur CI-Abnahme (27 Parserfälle grün, siehe [Übergabe](handshakes/codex-kml-20261217.md)), Codex

Besitz: POI-Parser, Parser-Test und eigene Übergabe. KML Data und SchemaData lokal erhalten. Abnahme durch Tests für doppelte Schlüssel, leere Werte und isolierte Punkte ohne Netzabruf.

## M4-CRM-POI-ATTRIBUTE-20261217 — zur Abnahme (PR #415, 25 Parserfälle grün), Codex

Teilpaket des offenen OSM-Auftrags. Besitz: lib/maps/poi-import.ts, zugehöriger Parser-Test und eigene Übergabe. Ziel: GeoJSON-Eigenschaften für die spätere Importvorschau verlustfrei erhalten. Abnahme: verschachtelte Werte, Null, Zahlen und kollidierende Namen bleiben erhalten; keine Änderung von Koordinaten oder Quellobjekten. KML-ExtendedData und Kartenoberfläche bleiben separat offen. Kein Echtdatenimport.

## M4-POI-UNMOUNT-20261218 — zur CI-Abnahme, Codex

Besitz: POI-Vorschau, Komponententest und Übergabe. Nach Schließen ausstehende Dateiinhalte nicht parsen.

## M4-POI-LAUNCH-20261218 — zur CI-Abnahme, Codex

Besitz: Einstieg des WebGL-Tests über die CRM-Kachel und Übergabe.

## M0-HYBRID-INTELLIGENCE-20261216 — zur Abnahme

**Owner:** ChatGPT (Dokumentation, 16.12.2026). **Ziel:** Zweisprachige öffentliche Positionierung mit nachvollziehbaren Nachweisen, ohne Produktreife oder Freigabestatus zu überzeichnen. **Dateibesitz:** Root-README, docs/project-context/hybrid-enterprise-intelligence.md, dieser Workboard-Eintrag. **Abnahme:** Links zu ADR-086 und datierten Nachweisen, synthetischer Demo-Fall mit negativen Kontrollfällen, menschliche Freigabe bei Pflichtfreigaben, keine Code-/DB-/Runtime-Änderung. Branch: `docs/hybrid-intelligence-sponsoring-20261216`; Review über PR.

Stand 16.12.2026: README DE/EN und [Innovationsprofil](../project-context/hybrid-enterprise-intelligence.md) erstellt; ADR-086 als normative Grenze verlinkt, Diagramm, Demo-Abnahmeplan und negative Kontrollfälle dokumentiert. Keine laufenden Systeme geändert. Keine neue Testausführung, Screenshots oder Ressourcenmessung; diese bleiben offene Evidenz. Sponsoring-Aufruf auf Wunsch des Projektinhabers entfernt (21.12.2026).

## M4-CRM-INFOKARTE-20261214 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Nutzerauftrag 14.12.2026: Kachel Info-Karte unter CRM & Außendienst mit der geteilten Karte Futtermittelbetriebe PLZ 26 verbinden. Besitz: Launchpad-Konfiguration, LaunchpadBoard, Karten-Link-Helfer, zugehörige Navigationstests und eigener Handoff. Abnahme: Kachel und App-Suche öffnen die explizite HTTPS-Karte sicher in einem neuen Tab. Folgepaket: POI-Ebenen auf OpenStreetMap mit nachvollziehbarem KML-/GeoJSON-Import; Google My Maps ist die Quelle, kein OSM-Datenfeed. Keine Kundenkoordinaten übertragen, keine automatische Übernahme ungeprüfter Registerdaten von 2018.

Stand 14.12.2026: Kachel, App-Katalog und Suche öffnen die aufgelöste Kartenadresse. 23 Navigationstests, Typprüfung, ESLint, Agent-Handbuch und sieben Masken-/Katalogchecks grün. vor_push stoppt ohne TEST_DATABASE_URL. [Übergabe und offenes OSM-Folgepaket](handshakes/codex-crm-info-karte-20261214.md). PR 359 nach zehn grünen Workflows als 50cf259 in main übernommen; main-CI läuft. PR 340 ist im Zielzweig von 338, PR 341 bis 343 sind in main. Doc-Drift-Neustart mangels Dispatch-Funktion weiterhin offen.

## M4-CRM-POI-OSM — offen

Ziel: alle eigenen POI-Ebenen auf der OSM-Basiskarte mit einzeln schaltbaren Ebenen und sicherer Importvorschau darstellen. Vorher Datenquelle KML/KMZ oder GeoJSON gegen vorhandene Kartenbausteine prüfen. Abnahme: Ebenenanzahl und Punktanzahl stimmen mit Import überein, fehlerhafte Koordinaten werden ausgewiesen, keine stillen Datenverluste und keine Übertragung von Kunden-POIs an OSM. Details in der Info-Karten-Übergabe.

## M4-CRM-POI-IMPORT-20261214 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Teilpaket aus M4-CRM-POI-OSM. Besitz: `packages/frontend-web/src/lib/maps/poi-import.ts`, eigener Parser-Test und Import-Übergabe sowie dieser Eintrag. Ziel: KML-Ordner und GeoJSON-Punkte für eine lokale Vorschau in getrennte Ebenen überführen. Abnahme: Koordinatengrenzen, leere Werte, beschädigte Dateien und externe XML-Verweise stoppen oder werden gezählt ausgewiesen; keine stillen Punktverluste. Keine Netzwerkabfrage, Persistenz oder CRM-Zuordnung. Die Oberfläche bleibt separat offen. KMZ benötigt vorerst einen entpackten KML-Export.

Stand 14.12.2026: Parser erhält getrennte KML-Ordner einschließlich leerer und gleichnamiger Ebenen sowie verschachtelte Pfade. GeoJSON gruppiert über properties.layer. Akzeptierte und abgewiesene Datensätze werden gezählt; ungültige Koordinaten und nicht unterstützte Geometrien erhalten Positionsnummer und Fehlergrund. DTD, externe NetworkLinks, übergroße Dateien und übertiefe Ordner werden abgewiesen. [Import-Übergabe](handshakes/codex-crm-poi-import-20261214.md). 24 synthetische Parserfälle, strenge Typprüfung und ESLint grün. Keine Echtdaten importiert; OSM-Oberfläche und fachliche Abnahme bleiben offen.

## M2-LAGER-FACHVERTRAEGE-20261204 — zur Abnahme, Codex

Zweig `codex/m2-lager-fachvertraege-20261204`. Dateibesitz umfasst Aktionsverträge der Lager-Masken und ihre fokussierten Tests. Abnahme durch Claude nach Übergabe. Keine Prüfstandsmigration.

Kontrolllauf und vorläufige Bewertung nutzen ihre deklarierten Kommandos. Fremdware respektiert den Abbruch im Eingabefluss. 31 Frontend-Tests bestanden. [Übergabe](handshakes/codex-lager-fachvertraege-20261204.md)

Nachlieferung LG-05: Eigene Studio-Liste für Anlage, Positionsansicht und Buchung. PostgreSQL-Verträge decken Anlage, Schreibwirkung, Wiederholung und parallele Buchung ab. Die Browserabnahme bleibt offen.

Uebernahme Claude Code 04.12.: auf main nachgezogen, CLI-Register (`mask:lager/umlagerung:positionen`) ergaenzt; Backend-Vertraege gegen den Pruefstand gruen (7, inkl. paralleler Buchung), Frontend 40 gruen, Typpruefung gruen.
## M2-VERKAUF-FACHVERTRAEGE-20261204 — zur Abnahme, Codex

Zweig `codex/m2-verkauf-fachvertraege-20261204`. Dateibesitz umfasst den Aktionsvertrag für Dauerauftragsstammdaten sowie die O2C-Leseprojektion und Maskenanbindung für offene Auftragspositionen.

Daueraufträge zeigen die fachliche Nummer und werden mit Bestätigung und Begründung deaktiviert. Die Liste offener Auftragspositionen zeigt Lieferrestmengen aus DocFlow und öffnet den Auftrag. [Übergabe](handshakes/codex-verkauf-fachvertraege-20261204.md)

## M2-FACHVERTRAEGE-20261203 — in Arbeit, Codex (M2)

Dateibesitz im lokalen Zweig `codex/m2-fachvertraege-20261203`: Kontaktpflege, bestehende Formulare für Einwilligung, Postfachanmeldung und Versand, zugehörige Tests und Register. Basis ist der gemergte Stand von PR #264. Vor einem gemeinsamen PostgreSQL-Lauf oder der Übernahme konkurrierender Änderungen erfolgt die Abstimmung über den Handshake.

Kontaktpflege nutzt den bestehenden Teil-PUT und bestätigt die konkrete Kontakt-ID aus der verschachtelten Antwort. Bewerbungs-Einwilligung, Postfachanmeldung, Versandprofil, Lieferavis, Frachtstaffelposition, Lieferscheinauflösung, Tourhinweise und Fahrerexport sind an vorhandene Bedienwege gebunden. Der Fahrerexport verwendet die gefilterte Liste und deklarierte Spalten.

Die Frachtprobe fragt Spediteur, Entfernung, Gewicht und beide Postleitzahlen ab und ruft die vorhandene lesende Simulation mit diesen Angaben auf. Der Frontend-Test prüft den Versand der Eingaben und dass das Öffnen des Dialogs noch keine Berechnung startet.

Fachlich offen bleiben Fahrzeugdruck, Druckereinrichtung und Unfallanzeige (Platzhalter-Endpunkte ohne Wirkung), verfügbaren Fahrer öffnen (Detailroute zeigt nur die Liste). Individuelle Artikelnummern haben jetzt einen mandantengebundenen Teil-PATCH für Bezeichnung und Gültigkeit. Kontakt- und Aktionsverträge sind vor der Abnahme im Browser mit berechtigten und unberechtigten Konten zu prüfen.

> M0-Bereinigung 23.11.2026: Hier stehen nur offene Eintraege (offen, reserviert, in Arbeit, zur Abnahme), jeder mit Meilenstein-ID nach docs/roadmap/fahrplan-verkaufsprodukt.md. Abgeschlossene und Altabschnitte ohne Status stehen woertlich in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md). Statuswoerter: offen, reserviert, in Arbeit, zur Abnahme, abgeschlossen, verworfen. Abgeschlossenes wandert beim naechsten Aufraeumen ins Archiv.

## ARCH-IMPACT-PREFLIGHT-WIRE — zur Abnahme, Cursor Cloud Agent

Meilenstein: M0 / Architecture OS Qualitaet.
**Owner:** Cursor Cloud Agent (bc-e746f00c). **Stand:** zur Abnahme 2026-11-29 (Europe/Berlin). Status `abgeschlossen` erst nach Merge; kein Self-Merge.
**Ziel:** `vor_push` druckt den Impact-Preflight vor dem Pruefstand-Zwang; Fail-safe auf alle Register; selektive Register nur mit `VOR_PUSH_SELECTIVE_REGISTERS=1` (Standard aus); AGENTS-Anti-Loop-Absatz; Protocol After.
**Abnahme:** `tests/test_vor_push.py` 45 passed, `tests/test_architecture_impact_preflight.py` 26 passed, `tests/test_architecture_impact_map.py` 25 passed, ohne Postgres. Smoke ohne `TEST_DATABASE_URL`: Impact-Druck, danach SystemExit wegen fehlendem Pruefstand (Exit 1).
**Handoff:** `drucke_impact_preflight` sitzt nach dem Konfliktmarker-Check und vor `_pruefstand_umgebung`. Selektive Register bleiben aus, bis `VOR_PUSH_SELECTIVE_REGISTERS` exakt `1` ist. `unmapped_structural`, unbekannte Register-IDs und Map-Fehler pruefen alle `REGISTER`. Die CLI-Datei ist unveraendert; der Import ist lazy. AGENTS-Anti-Loop liegt in diesem Slice.
**Dateibesitz:** `scripts/vor_push.py`, `tests/test_vor_push.py`, `AGENTS.md` (Absatz), `docs/architecture/agents/architecture-protocol.md`, `docs/architecture/agents/architecture-os-rollout-prompt.md`, `docs/architecture/quality-gates/architecture-drift-checks.md`, Wire-Abschnitt in `docs/architecture/quality-gates/architecture-impact-preflight.md`, `docs/agent-ops/slices/ARCH-IMPACT-PREFLIGHT-WIRE.yaml`, Workboard-Zeile.
**Nicht:** Generator-Umbau, Evidence-Vertrag, CLOUD-AGENT-PG-DISPATCH, CLI-Neufassung, externes Hook-Home, Auftrag C, Selective default-on. MAP-Eintrag bleibt unveraendert.
**Blocked_by:** ARCH-IMPACT-PREFLIGHT-CLI — erfuellt, PR #239 ist auf main.

## M3-M7-ABNAHMESIMULATION — reserviert, Codex

Meilensteine M3 bis M7. Owner: Codex. Dateibesitz: Abnahme-Skill, assessornahe Simulation und Szenariobericht. Abnahme: synthetische Praxisfaelle mit Gegenproben; externe Freigaben bleiben separat.

### M6-SPIEGEL-NULLBETRAG — zur Abnahme, Codex

Dateibesitz: Betragsnormalisierung im Spiegel-Belegabgleich. Abnahme: Numerische Null bleibt ein Vergleichswert. Fehlende Beträge bleiben leer.

Die Gegenprobe aus der Abnahmesimulation hat einen L3-Nullbetrag gegen 42,00 im VALEO-Beleg verglichen und die erwartete Abweichung geliefert. Numerische und textuelle Null werden gleich normalisiert. Geprüft wurde mit simuliertem Datenzugriff.


## PREISE-OHNE-SCHEINWERTE-20261104 — lokal abgenommen, Codex

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex (Slice Preisquellen). **Stand:** reserviert 2026-11-04. **Ziel:** Historie und Kundenpreis nur aus fachlich passenden Quellen oder mit ausdruecklichem 404 liefern. **Dateibesitz:** ausschliesslich die zwei Preis-Endpunkte in `mask_frontend_bridges.py`, zugehoerige Tests und eigene QA; Workboard-Integration durch Lead. **Abnahme:** keine erfundenen Preise, Kunden oder Daten; Mandanten-/Auth-Vertrag unveraendert; negative Vertragstests ohne DB-Abfragen. **Stand:** Implementierung und HTTP-/OpenAPI-Vertragstest mit produktivem Fehlerhandler geprueft (1 passed, Exit 0, ohne DB); generierte Projektionen synchronisiert; alle Doc-Generator-Checks, Pagination, Godfile, SQL-Fstrings und fuenf Feldvertraege gruen; Doc-Drift 0. **Ergebnis:** Beide Wege liefern 404 ohne erfundene Daten und ohne DB-Abfrage. Tagespreishistorie und Kundenvereinbarungen erfordern Artikel bzw. Kunde und … (gekuerzt; Volltext unter PREISE-OHNE-SCHEINWERTE-20261104 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADAPTIVE-WORKSPACE-20261022 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Cursor Grok (Phase-1 Lead)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Cursor Grok. **Stand:** reserviert 2026-10-22. **Ziel:** Adaptive Workspace Framework INNERHALB von VALEO, Phase 1 — zentrale Registry fuer Module/Views/typisierte Fachaktionen/User-Context; Command Center (Strg+K) auf berechtigte Fachaktionen; deterministische Priorisierung (KI nur leerer Hook); Pin/Fixieren der Startseite. **Dateibesitz (exklusiv):** `packages/frontend-web/src/workspace/**`, `packages/frontend-web/src/app/navigation/**`, Command-Palette-Mapping (`command-palette-model.ts` / `CommandPalette.tsx`), `docs/architecture/adaptive-workspace-framework.md`, Slice-YAML, Workboard, eigene Tests. **Nicht anfassen:** Inbox/Documents/CaptureScreenHost; Touren/Dispo/Fuhrpark-Godfiles; `mcp_execution_service.py` / `mask_action_runtime_service.py` / NATS-Core; Geschwister-Docs `adaptive-workspace-inbox.md`, `-disposition.md`, `-events-mcp.md`, `-erpclow-lessons.md`; Codex … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-20261022 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## UIX-MASKENFAMILIEN-TAXONOMIE-20261022 — offen (Plan), Cursor Composer

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** — (Status `offen`, nicht reserviert). **Stand:** Planartefakt 2026-10-22. **Ziel:** Beleg-Vererbungsprinzip systemweit auf Ein-/Ausgabemasken: Kategorien Beleg/Stamm/Liste/Worklist/Ausnahme, Parent-Vertraege, reale Cluster aus Inventar (941 Routen / ~61 runtime_wired / ~120 legacy / ~760 hand_built) und ScreenDefinitions, Roadmap P0–P3. **Artefakt:** `docs/architecture/uix/maskenfamilien-taxonomie.md`; Slice-YAML `docs/agent-ops/slices/UIX-MASKENFAMILIEN-TAXONOMIE-20261022.yaml`; Handshake `docs/agent-ops/handshakes/maskenfamilien-taxonomie-20261022.md`. **Nicht anfassen:** Beleg-Slice `UIX-BELEG-FAMILIE-VERERBUNG-20261022` (bleibt separat offen); STUDIO-BELEG-THEME / STUDIO-MODEL / CI-GRUEN; Touren/Training/Bestellvorschlag; keine Page-Migration. **Abnahme:** Taxonomie + Roadmap + Handshake; keine Implementierungspflicht.

## UIX-BELEG-FAMILIE-VERERBUNG-20261022 — offen (Plan), Cursor Composer

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** — (Status `offen`, nicht reserviert). **Stand:** Planartefakt 2026-10-22. **Ziel:** Eingehende/ausgehende Belegfolgen als Parent/Child-Familie einer Maske planen (Taxonomie, Vererbungsmodell ScreenDefinition/Studio, Mapping ~9–14 Einstiege, Migrationsreihenfolge, Abgrenzung Studio-Import vs Runtime). **Artefakt:** `docs/architecture/uix/beleg-maskenfamilie-vererbung.md`; Slice-YAML `docs/agent-ops/slices/UIX-BELEG-FAMILIE-VERERBUNG-20261022.yaml`; Querverweis in `docs/design/beleg-studio-variantenmatrix.md`. Systemweite Erweiterung: `docs/architecture/uix/maskenfamilien-taxonomie.md`. **Nicht anfassen:** STUDIO-BELEG-THEME / STUDIO-MODEL / `screen_definitions_beleg.py` / `document_screen_versions.json` ohne Codex-Handshake; Bestellung-Create/Listen-WIP nicht ueberschreiben. **Abnahme dieses Plan-Slices:** Doku vollstaendig; keine Implementierungspflicht.

## MASK-STUDIO-ROLLOUT-20261020 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Claude Code“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Stand:** in Arbeit 2026-10-20. **Nutzerziel:** alle Masken Studio-kompatibel (Nutzerentscheid 19.10.: nur Studio-generierte Masken). **Ziel:** handgebaute (477) und Altmuster-Routen (102) in ScreenDefinitions ueberfuehren, in Wellen nach Familien, Reihenfolge Landhandel-Kern -> Finanzen -> CRM/Personal/Admin; vorher je Bereich Altlasten sichten (verwaist/Scheinseite -> entfernen statt umbauen). Laufzeit-Aktivierung nativer Masken aus dem Studio bleibt unveraendert (Sicherheitsentscheidung der Studio-Slices, eigene Nutzerentscheidung). **Dateibesitz je Welle:** betroffene Seiten unter `packages/frontend-web/src/pages/`, ihre Aliase/Routengruppen, neue ScreenDefinitions/Builder, eigene Tests, Ratsche und generierte Projektionen. Masken mit aktivem fremdem Claim werden uebersprungen. **Welle 0 erledigt:** sechs Scheinseiten/acht Routen entfernt (Ratsche 483->477, … (gekuerzt; Volltext unter MASK-STUDIO-ROLLOUT-20261020 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MASK-CLI-20261019 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Claude Code“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Stand:** reserviert 2026-10-19. **Nutzerauftrag:** CLI fuer Maskenaktionen (Folge aus MASK-STUDIO-INVENTAR). **Ziel:** Kommandozeile `python -m valeo_cli` als reiner Client derselben Fachkommandos wie Maske und MCP: Aktionsvertrag live aus `GET /api/v1/masks/{id}/screen-definition` (mandantengenau), Request wie useActionRuntime (Pfadparameter, Eingabefelder, `_mode`/`_auditReason`/`_idempotencyKey`), Bestaetigung/Pflichtgrund/Agentensperre wie ActionRuntime; Rechte und Mandant ausschliesslich serverseitig. Anmeldung per OAuth Device Authorization Grant (Mensch meldet sich im Browser an, SSO/MFA/Passkey), alternativ Token aus Umgebung fuer Automatisierung; keine Passwoerter in der CLI. Nicht unterstuetzte Wege (commandBinding-Adapter docflow/harvest, inputFlow humanForm, Aktionen ohne Endpunkt) werden mit Grund abgewiesen und zaehlen in der Ratsche weiter als … (gekuerzt; Volltext unter MASK-CLI-20261019 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## AUDIT-IDENTITY-INTEGRITY-20261019 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Nutzerauftrag:** Vier im Review zu7dbc168df bestaetigte Restbefunde schliessen. **Dateibesitz:** app/core/akteur.py nur unverkuerzte Kennung und FK-gebundene tenant-/providergebundene Nutzeraufloesung; app/infrastructure/models/__init__.py ausschliesslich AuditLog-FK-Metadaten an frisches Migrationsschema angleichen; sales_delivery_notes.py ausschliesslich Attestierungszuordnung/Identitaetsprovenienz; app/core/fibu_audit.py erforderliche Auditfehler/Transaktionsgrenze und schrittweise zugehoerige Aufrufer nach expliziter Erweiterung; eigene SQL-/Negativtests, QA/Workboard. **Abnahme:** Providerkennung ungleich lokaler PK, Fremdmandant/fehlende Zuordnung gesperrt statt system, SQL-Fehler kein stiller Fallback, Auditkennung unverkuerzt, keine fingierte atomare Gesamtfreigabe fuer unveraenderte Aufrufer. Bestehender valeo_probe und eigene Rollbackdaten, keine neue … (gekuerzt; Volltext unter AUDIT-IDENTITY-INTEGRITY-20261019 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-MIGRATION-ENGINE-20261020 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerentscheid: Funktionsmigration, automatische Verdrahtung und erforderliche
Schema-/Tabellengenerierung werden funktionale Bestandteile des vorhandenen
Studios. Owner Codex. Erster Lieferumfang: typisierter serverseitiger
Migrationsplan, kataloggebundene automatische Bindung und additive versionierte
Alembic-Artefakte, Zugriff ueber vorhandene Studio-API und CLI. Dateibesitz neue
app/services/studio_migration.py, app/api/v1/schemas/studio_migration.py,
studio_drafts.py ausschliesslich neuer Planweg/Kataloghinweis, valeo_cli/studio.py
nur Planbefehl, eigene Tests, Architekturprefix, betroffene generierte
API-/Inventar-/Handbuchprojektionen und Platform-Doku. Keine fremden
MASK-STUDIO-ROLLOUT-Seiten/Builder. Abnahme: unregistrierte Commands/URLs,
mehrdeutige Bindungen, SQL-/Namensinjektion und ueberschriebene Identitaetsfelder
sperren; Artefakt-/Definitionshash bindet Freigabeplan; … (gekuerzt; Volltext unter STUDIO-MIGRATION-ENGINE-20261020 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-GENERATED-ENTITIES-20261021 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: allgemeine CRUD-/Tabellengenerierung und Fachkettenabnahme.
Eigener Gesamtclaim STUDIO-MIGRATION-ENGINE wird fortgesetzt. Besitz neuer
studio_entity_contracts/compiler/commands sowie eigener Tests; bestehender
Migrationscompiler nur notwendige gemeinsame Schemagenerierung, eigene CLI-
Unterbefehle und Studio-Authoringroute nur Anschluss. Keine fremden Fuhrpark-
oder Maskenseiten. Gemeinsamer Vertrag generiert typisierte Domaincommands,
Schemaartefakt, ScreenDefinition und Kanalspezifikationen. Ausschliesslich neue
Studio-Stammdatentabellen; Fachbuchungen, Zahlungen und Bestaende bleiben in
registrierten Fachcommands. Rollen aus bestehendem Bereichsmodell, Mandant aus
verifizierter Identitaet, Idempotenz/Version/Audit transaktional. Keine freie
SQL-Ausfuehrung oder Aktivierung durch MCP. Bestehende Register statt zweiter
Rechteverwaltung; ungepruefte Writes bleiben … (gekuerzt; Volltext unter STUDIO-GENERATED-ENTITIES-20261021 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-ENTITY-RELEASE-20261021 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Gesamtziel: Studio voll funktionsfaehig, alle Masken ueber CLI mit belastbarem
Qualitaetsnachweis migrieren. Naechster Integrationsslice: eigenes
studio.entity.v1-Freigabeprofil fuer registrierte generierte Stammdaten.
Besitz: neues studio_entity_simulation.py, studio_release.py nur Profilauswahl/
Nachweispruefung; studio_process_simulation.py nur Artefaktbindung; Entitycompiler
nur Profil-/Registrierungsprojektion, Commandrouter/-service nur gemeinsamer
Bereitstellungscheck. Eigene Unit-/SQL-/Freigabetests und generierte Projektionen.
Kein pauschales Oeffnen von grain.v1, keine fremden Fachmasken oder Gateabsenkung.
Simulation: vorhandener valeo_probe, echte Domaincommands und zurueckgerollte
synthetische Daten/Outbox; kein neuer Container/DB/Reset. Testtabellen nur eigene
eindeutig bezeichnete Artefakte, kontrollierte eigene Bereinigung.
Abnahme: serverseitige Registrierung und … (gekuerzt; Volltext unter STUDIO-ENTITY-RELEASE-20261021 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-MODEL-20261015 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Stand:** in Arbeit 2026-10-15. **Ziel:** Optionales echtes Sprachmodell fuer kataloggebundene Anforderungsinterpretation, ohne unkontingentierte Agentenaufrufe. **Dateibesitz:** llm_gateway.py nur additive metered response; neue studio_semantic_model.py; Erweiterungen im eigenen Semantic-Dialog/API/UI-Claim und eigene Tests/Doku. config/architecture-domain-prefixes.yaml nur neue Studio-Servicezuordnung, generierte eigene Architektur-/Service-/OpenAPI-Projektionen. **Abnahme:** vorhandenes Modellgateway und Kontingentnebenbuch wiederverwenden; vor Aufruf reservieren; verifizierter Budgeteigentuemer/Mandant, begrenzte Eingabe/Ausgabe; kein Wiederholungs-Doppellauf; fehlende Nutzungsdaten/unklare Fehler behalten Reservierung, keine erfundenen Tokenwerte. Modellvorschlag serverseitig strikt auf Vertrag und erlaubte Felder beschraenken. **Risiko:** Positive … (gekuerzt; Volltext unter STUDIO-MODEL-20261015 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-SEMANTIC-20261015 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Stand:** in Arbeit 2026-10-15. **Ziel:** Nutzerplan fuer dialogfaehiges Studio verbindlich integrieren; anschliessend fachsprachliche Getreideannahme ohne erfundene Datenbindungen ueber bestehende Meridian-Engine nachweisen. **Dateibesitz:** neue docs/architecture/studio-semantic-standard.md, eigener Governance-/QA-/Workboard-Abschnitt; spaetere Codeintegration nur nach erweitertem Dateiclaim. **Abnahme dieser ersten Etappe:** STUDIO-SEMANTIC-001, fuenf Phasen und pruefbare Referenzszenarien dokumentiert; CI-Nachlauf der Baselinesenkung exakt berichtet. **Risiken:** vier Vorlagen sind kein Agentendialog; Berechnungsvorschau ist kein Freigabenachweis. Gesamt-CI und develop-Identitaetssperre bleiben sichtbar. Keine neue DB/Container, kein fremder CI-Dateibesitz.

**Zwischenergebnis:** STUDIO-SEMANTIC-001 uebernommen und Governance verknuepft; CI-Nachlauf der … (gekuerzt; Volltext unter STUDIO-SEMANTIC-20261015 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-GRUEN-20261014 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex (uebernommen)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Zwischenstand 1:** 87 Testdateien von der Produktions-App mit abgeschafftem Dev-Token auf die Test-App `app.main` bzw. ausdrueckliche Testgrenze (`tests/testgrenze.py`: `ersetze_bearer`, `ALLE_FACHROLLEN`) umgestellt — darunter 28, die CI wegen fehlendem Identity-Provider still uebersprungen hat. **Gefunden und behoben:** `ap_memo_booking` ohne Mandant (Regression aus ALTBELEG-QUARANTAENE: Memo-Buchung scheiterte); `token_type == "dev"`-Sonderwege in `rbac`/`security`/Lagerpruefung entfernt (gaben Admin-Rechte bzw. liessen jede Pruefung aus), Lagerpruefung auf Fachrollen `LAGER_*`, totes `app/core/inventory_permissions.py` entfernt; Etikettendruck gab rohes SQL samt Parametern an den Client. Offen fuer Codex: `test_posting_services` (Self-Billing-Eingangssteuer, aktiver Slice SELF-BILLING-ATOMIC).

**Zwischenstand 2:** UAT-Vertrag getrennt (ohne Anmeldung → main:app, Fachpruefungen → … (gekuerzt; Volltext unter CI-GRUEN-20261014 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-WRITE-CANONICAL-ENFORCEMENT — offen

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** offen. **Ziel:** Separaten MCP-ERP-Ausfuehrungsdienst und Command-/Capability-/Superglue-Pfade gemaess MCP-WRITE-001 bis 015 inventarisieren und durchsetzen; keine Schreibfreischaltung ohne versionierte Domain-Commands und Agentenrollen-Nachweise. **Dateibesitz:** vor Umsetzung separat claimen. **Abnahme:** Mandant/Rechte/Idempotenz/Version/Freigabe/Transaktion/Audit/Outbox sowie Gleichwertigkeit der Adapter.

## LOGIN-VARIANTS-20261013 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber: Anmeldeprozess in allen Varianten testen, real im Browser mit Screenshots. **Ziel:** nachvollziehbare Testmatrix fuer Providerlogin, PKCE/Callback, Token-/Mandanten-/Rollenbindung, Refresh, Logout, Widerruf, MFA-/Kennwortablauf und Dienste. **Dateibesitz:** lib/auth.test.ts nur neue Varianten, gegebenenfalls Authquellen innerhalb bestehender Elternclaims; eigene QA/Handbuch samt ausschliesslich echten synthetischen Screenshots; eigene Provider-Testfixture-/Pruefskripte. **Abnahme:** automatische Verträge und reale Browsernachweise getrennt; kein fingierter Erfolg, keine persönlichen Kennungen/Passwörter/OTP in Git oder Screenshots; persönliche MFA bleibt vertagt, Kennwortänderung im Browser erforderlichenfalls Benutzerhandoff. Vorhandener Prüfstand, keine DB/Container/Reset. Provider-Testdaten nur eigene synthetische Kennungen, … (gekuerzt; Volltext unter LOGIN-VARIANTS-20261013 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-ADMIN-HANDBUCH-20261012 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber: Testanmeldung, Mandanten-/Administrator-/Nutzer-/Agentenverwaltung mit Handbuch-Screenshots und hierarchischen Kontingenten. **Ziel:** echte Verwaltungswege, Loeschschutz ab erster Buchung, Sperre statt Loeschen, kontingentgebundene Unterdelegation und nachvollziehbares Verbrauchsnebenbuch. **Dateibesitz:** app/api/v1/endpoints/tenants.py, neues app/services/tenant_lifecycle_service.py; neue identity_quota-Module und eigene Tests; neue native Verwaltungs-ScreenDefinitions in eigenem Modul samt eng begrenzter Registry-Anbindung, neue thin-wrapper Routen (kein fremdes Maskenstyling); docs/benutzerhandbuch/identity-administration.md samt ausschliesslich synthetischen Screenshots, eigene QA/Workboard/ADR083-Ergaenzung. Bestehender IDENTITY-CONTROL-Claim behaelt Provider/User-/Agent-API und deren Integration. **Abnahme:** … (gekuerzt; Volltext unter IDENTITY-ADMIN-HANDBUCH-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-INTEGRATION-REST-20261012 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „rest bitte auch noch umsetzen“. **Ziel:** offene Sitzungs-, Agenten-, Freigabe- und Ressourcenvertraege in vorhandene Wege integrieren. **Dateibesitz:** app/auth/oidc.py und dependencies.py nur zentrale verifizierte Identitaet; operator_agent.py samt operator_agent_service.py und agent_proposal_repository.py/model/schemas nur Tokenurheber, Inhaltsbindung, Idempotenz und Ausfuehrungsgrenze; frontend hooks/useAuth.ts, lib/api-client.ts und axios.ts nur Authkonfiguration/Refresh/Logout, ProtectedRoute.tsx nur OIDC-Bypass-Hunk (fremdes Styling erhalten); config/architecture-domain-prefixes.yaml nur neue eigene Identitaetsmodule; eigene Tests/QA/ADR und Plattform-Domainpack. Elternclaim IDENTITY-CONTROL behaelt Sessionmodule, Neuro-Broker/Gateway und lib/auth.ts. **Abnahme:** kein frei gelieferter Urheber/Rolle, kein dev/HS-Fallback, … (gekuerzt; Volltext unter IDENTITY-INTEGRATION-REST-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-CONTROL-20261012 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „Rest auch noch umsetzen“. **Ziel:** ERP-Providerbetrieb, administratives Mandantenprofil, Sitzungswiderruf, Agentenmandate, inhaltsgebundene Freigaben und atomare Ressourcenbegrenzung an vorhandenen Ausfuehrungswegen integrieren.
**Dateibesitz:** config/keycloak/realm-export.json, realm-staging.json und neues user-profile.json; neuer scripts/provision_identity_provider.py; app/core/config.py nur Identitaets-/Sitzungs-/Limitfelder; neue core-Identitaetsmodule und identity_management-Endpoint samt API-Registrierung; main.py/core/security.py/deps_oidc.py nur gemeinsame Enforcement-/Streaming-Anbindung; services/neuro_tool_broker.py, neuro_tool_execution.py und llm_gateway.py nur Autorisierung/Budget; frontend lib/auth.ts nur vorhandene Anmeldung/Logout (kein fremdes Masken-WIP); neue Tests/QA/Proposed ADR/Runbook/Domainpack/Inventare … (gekuerzt; Volltext unter IDENTITY-CONTROL-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-ARCHITECTURE-IMPLEMENTATION-20261012 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „setze den Architekturentwurf um“. **Ziel:** vorhandene OIDC-Validierung verbindlich machen, Default-/Dev-/HS-Identitaetsumgehung entfernen; HTTP und WebSockets denselben geprueften Mandanten verwenden lassen. Bestandteil der Umsetzung, kein Gesamtabschluss der Sitzungs-/Agentenarchitektur.
**Dateibesitz:** docs/architecture/security/central-identity-agent-management-proposal.md fuer Umsetzungslieferstand; eigener QA-/Workboard-Plan. Ausfuehrender Code bekommt weiterhin abgegrenzte Unterclaims.
**Abnahme:** echte RSA-Token, fehlende Claims/Signatur/Dev/HS abweisen; fremde Header/Querywerte vor Fachzugriff, nicht-API-Routen ebenfalls authentifizieren; Querytoken nur SSE/WS. WS-Kontext nicht frei waehlen und nach Ablauf keine Fachwirkung. Bestehende Nachbarvertraege und explizite Callback-Vertraege pruefen. Keine … (gekuerzt; Volltext unter IDENTITY-ARCHITECTURE-IMPLEMENTATION-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SYSTEM-TENANT-BOUNDARY-20261012 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „dann schliesse diese Sicherheitsluecke systemweit“. **Ziel:** verbindlicher verifizierter Mandantenkontext vor allen geschuetzten API-Fachzugriffen; kein permissiver Missing-Claim-/Dev-/Headerfallback. Zentrale Path-/Query-/Body-Bindung und Inventar aller Umgehungsflaechen, schrittweise echte zwei-Mandanten-Abnahme. Breite Rollen und explizite Shared-Data-Policies bleiben getrennte Rechte.
**Dateibesitz:** main.py nur Bearer-/Mandantenmiddleware und abschliessende Routebindung; app/auth/tenant.py zentraler vorhandener Claimvertrag; app/core/tenant.py und app/auth/deps.py/deps_oidc.py nur Wiederverwendung verifizierter Requestidentitaet; neues zentrales Route-Binding-Modul und Tests/QA/Proposed ADR/Workboard. Bank-/SEPA-Folgeobjekte und WebSocket-/MCP-Kontext nach eigenem abgegrenztem Unterclaim. Keine … (gekuerzt; Volltext unter SYSTEM-TENANT-BOUNDARY-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## FINANCE-BANK-ACTIONS-TOKEN-CONTEXT-20261012 — offen

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Von:** Codex, Rollenschnitt FINANCE-BANK-ACTIONS-ROLES-20261012. **Ziel:** Bank-/Finanzaktionsmandant an verifizierte Tokenmitgliedschaft binden; eigene SEPA-/Raten-/Mahn-default-Fallbacks entfernen, Mahnstufenoperator aus Token, Folgeobjekte fuer denselben Kontext pruefen. **Dateibesitz:** vor Claim Bank-/Finanzaktions- und Serviceverbraucher klaeren; keine Uebernahme von Claudes aktivem Kontenplan-Praxis-/Tokenclaim. **Abnahme:** echte Tokens/Providerkonfiguration, zwei Mandanten, fremde Header/Referenzen ohne Fachwrite/Datenabfluss, Rechte/Widerruf und atomarer Urheber/Auditvertrag; Tests im bestehenden gemeinsamen Pruefstand, keine neue DB/Container/Reset. **Risiko:** bestehende Finanzrollen verwenden legacy JWT-Deps, WhatsApp verifizierte OIDC-Deps; zentralen bestehenden Vertrag konsolidieren, keine weitere Auth-Parallelpipeline. **Lieferung bisher:** nur … (gekuerzt; Volltext unter FINANCE-BANK-ACTIONS-TOKEN-CONTEXT-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## WHATSAPP-EMERGENCY-ALLOCATION-20261012 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** seltene Last-minute-Ausnahme auf kanonischer Auftrags-/Dispositionsebene: freigegebene Kammerumverteilung, akzeptierte Ersatz-Teilmenge und Restmengen beider Kunden; originalen Wunsch und operative Abweichung trennen. **Dateibesitz:** vor Claim Verbraucher-/Schemaabgleich, kein paralleles Auftragsmodell. **Abnahme:** Mengenbilanz/richtige Artikel-/Chargen; menschliche Dispositions- und belegte Ersatzfreigabe; zwei autorisierte Kunden ohne gegenseitigen Datenauszug; konkurrierende Allokation/Replay/Rollback/Ruecknahme ohne Doppelbindung; Folgetermin nur bei Verfuegbarkeit, Ausnahme nicht als normale Mengen-/Sortenpraeferenz lernen. **Risiken:** Kammer-/Kesselvertrag fuer Bestelleingang nicht nachgewiesen, Rations-Einzelfutterassistenz keine Freigabe fuer Kraftfuttermischung oder Transport. **Abhaengigkeiten:** INBOX-TRUST, ORDER-HISTORY, DELIVERY-PLANNING; … (gekuerzt; Volltext unter WHATSAPP-EMERGENCY-ALLOCATION-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## KONTENPLAN-VERIFIED-SHARED-POLICY-20261012 — offen

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Von:** Codex, Hinweis und Codeabgleich zu Claudes fbc4aedb6. **Befund:** Kontenplan-Query-/Rumpfumgehung repariert; get_tenant_id aus app/core/tenant.py nimmt weiterhin X-Tenant-ID mit Default statt verifizierter Tokenbindung. _konto erlaubt system auch fuer Aendern/Deaktivieren; gemeinsame Lesbarkeit und allgemeine Pflege sind unterschiedliche Rechte. Keine Gegenreparatur in fremdem Slice vorgenommen. **Ziel:** bestehende verifizierte Guards und explizite Pflegepolicy fuer gemeinsamen Rahmen konsolidieren. **Abnahme:** fremder Header mit echtem Token abgewiesen, system fuer erlaubte Leser sichtbar, fehlende gemeinsame Pflegerechte ohne globale Mutation, zwei echte Mandanten. **Risiko:** bestehende Kontenplan- und Benutzer-/Maskenvertraege vorher pruefen; eigener Claim/Dateibesitz noetig. Kein Reset/neue Testdatenbank.

## WHATSAPP-INBOX-TRUST-20261011 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** Eingangsrechte, mandantengepruefte Kunden-/Artikelreferenzen, Tokenurheber und atomarer Eingangs-/Korrektur-Replay vor Historienlernen. **Dateigrenzen vor Claim:** whatsapp_intake Endpoint/Service, passende Tests und eigener Doku-Nachweis. **Abnahme:** zwei echte Mandanten, fremde Referenzen, kein Default-/Headerbypass, konkurrierender Replay, Original/Korrektur nachvollziehbar. **Risiko:** bestehender globaler Kundenlookup. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-ORDER-HISTORY-20261011 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** kanonische Silo-/Gebinde-/Einheitenvertraege und begrenzte autorisierte Auftragsgeschichte. **Abnahme:** Verbraucher-/Schemaabgleich; Artikelvarianten/Lieferstellen getrennt, keine zweite JSON-Auftragshistorie. **Abhaengigkeit:** INBOX-TRUST; eigene Dateigrenzen/Claim vor Umsetzung. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-LEARNING-ENGINE-20261011 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** heuristisch lernende feldbezogene Vorschlaege, Kalibrierung und menschliche Korrektur; keine starre Letztauftrag-Kopie. **Abnahme:** zeitlich getrennte Bewertungsdaten, verbesserter Folgefall nach Korrektur, Cold Start/Ambiguitaet, explizite Angaben erhalten, kein Feedback-Replay/Trainingsleck. **Abhaengigkeit:** INBOX-TRUST und ORDER-HISTORY; eigene Dateigrenzen/Claim. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-DELIVERY-PLANNING-20261011 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** aktuelle Verfuegbarkeit und feste woechentliche Stueckguttour, Alternativen und persistente Kundeninformation bei fehlendem Folgetag. **Abnahme:** Kapazitaet/Annahmeschluss/Feiertag/Wochenwechsel/ausdruecklicher Wunsch; kein Termin ohne Quelle, keine doppelte Meldung. **Risiko:** Browser-Versand bleibt eigener offener Claim; eigene Dateigrenzen/Claim. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-WEB-INTEGRATION-20261011 — offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** Browsertransport gemaess docs/workflows/whatsapp-web-computer-use.md implementieren; Meta-/Simulatorwege nach Verbraucheranalyse konsolidieren. **Abnahme:** verifizierte Konto-/Mandantenbindung; dauerhafte idempotente Eingangs-/Versandnachweise; echte Negativ- und Wiederanlauftests; autorisierter Browser-Testversand mit benanntem Empfaenger. **Risiken:** vorhandener Header-/Default-Mandant im Webhook, fluechtige Outbox, paralleler Bestellsimulator. Vor Umsetzung eigene Dateigrenzen/Claim festlegen.

## QUALITY-GATE-MASK-CONTRACT-20261011 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Sechs echte CI-Regressionsbefunde aus Run 38124045945 schliessen: Fuhrpark-Aktionsberechtigungen, konkurrierende Personal-Stubs und pruefbare neue Personal-Commandvertraege.
**Dateibesitz:** fokussierte Hunks app/core/screen_definitions_capture.py; tests/test_bewerbermanagement_ordnung_vertrag.py, test_bewerbung_erklaerung_fassung_vertrag.py, test_personal_bewerbungen_roles.py, test_mask_input_flow_contracts.py; eigener QA-/Workboard-/Meridian-Doku-Block und daraus nachweislich driftende Generatorartefakte.
**Abnahme:** native Readiness und Command-Inventar streng gruen; neue Personal-Commands tatsaechlich gegen Rollenmatrix vor DB-Zugriff pruefen, keine pauschale Modell-/Routenausnahme. Vollsuite 17296 gruen/6 rot als Ausgangsnachweis. Keine DB/Container/Reset, keine Gate-Abschwaechung, fremde Hunkbereiche schuetzen.

**Zwischenabnahme / … (gekuerzt; Volltext unter QUALITY-GATE-MASK-CONTRACT-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-SONAR-BACKEND-20261011 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Echte verbliebene Sonar-Backendbefunde beheben: Newsletter-Log-Injection, Freigeber-Parameterueberschreibung, unerreichbarer Kulturreturn und redundante Mengenbedingungen.
**Dateibesitz:** app/api/v1/endpoints/compat.py, ap_invoices.py, agrar_wetter.py, inventory_operations.py; modules/einkauf/services/bestellvorschlag_service.py; neue fokussierte Tests, eigene QA/Doku-Hunks und committed Generatorartefakte bei messbarem Drift.
**Abnahme:** echte Verhaltenspruefungen ohne DB/SMTP-Nachrichten, Code-/API-Vertraege unveraendert, keine Gate-Ausnahme. XML-Namensraeume und Masken-Passwortfeld sind gesondert zu bewertende Scannerbefunde, nicht blind umzuschreiben. Fremdes WIP schuetzen; Gesamt-Sonar-Abnahme weiter offen.

**Zwischenabnahme:** Fuenf Backend-Befunde korrigiert; fuenf echte Verhaltensvertraege gruen, gemeinsam mit staged MCP-Vertraegen … (gekuerzt; Volltext unter QUALITY-GATE-SONAR-BACKEND-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-CATALOG-SYNC-20261011 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Durch MCP-Drift verdeckten physischen Katalogdrift schliessen: committed Fuhrpark-Migration fuegt tenant_id auf vier Tabellen hinzu; committed Katalog fuehrt diese Spalten noch nicht.
**Dateibesitz:** docs/admin/table-catalog.json und .md ausschliesslich im isolierten Lieferindex, eigene QA-Doku, eigener Workboard-Block. Fremde Arbeitsfassungen beider Katalogdateien bleiben byteweise erhalten.
**Abnahme:** Katalog aus realem frischen GitHub-Job nach committed Migration, kanonische Darstellung/Lineage vergleichen, Quality Gate erneut vollstaendig. Keine lokale Migration/Reset/DB-/Containeranlage; bestehende CI-Job-Datenbank.

**Abnahme:** Echte CI-Ernte 38122841810: 670 Tabellen unveraendert, genau vier additive tenant_id-Spalten, sieben Code-Verbraucherzuordnungen korrigiert. Keine PK/FK-Aenderung, keine fehlende Lineage. JSON/Markdown … (gekuerzt; Volltext unter QUALITY-GATE-CATALOG-SYNC-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-MCP-DRIFT-20261011 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Quality Gate MCP-Referenzdrift aus Run 38121252132 beheben und Wiederholung durch staged Registry-/Referenzvertrag verhindern.
**Dateibesitz:** scripts/generate_mcp_tool_reference.py, scripts/run-staged-checks.cjs, docs/schnittstellen/mcp-tools.md, neuer fokussierter Generator-Test, eigene QA-Doku, eigener Workboard-Block und README-CI-Nachweis. **Abnahme:** Generatorsequenz aus isoliertem committed Lieferstand, staged Drift-Negativtests, GitHub Quality Gate auf Ergebniscommit erfolgreich; main push/develop Sync.
**Risiken:** Fremdes WIP nicht integrieren; Tests ohne neue DB/Container. Weitere durch den ersten Abbruch verdeckte Fehler bei Auftreten im Gate ebenfalls diagnostizieren.

**Zwischenabnahme:** Referenz aus committed Registry auf 56 Tools regeneriert; sieben staged Drift-Vertraege bestanden. GitHub-Folgeabnahme nach Ergebnis-Push; … (gekuerzt; Volltext unter QUALITY-GATE-MCP-DRIFT-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-RUN-REPAIR-20261005 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex (Chat 01a0f3fc)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**FUHRPARK-PUBLISH-NORMALIZATION-20261009 (reserviert):** Owner Codex-01a0f3fc. Abschlusskontrolle: private Index-Publikation hat Windows-CRLF in eigenen Textartefakten erhalten und dadurch grosse rein formale Diffs erzeugt. Ausschliesslich33 eigene Lieferdateien plus eigenen Folgefix auf kanonische LF normalisieren, byteweise Gleichheit nach Zeilenendnormalisierung beweisen. Keine Fachcodeaenderung, keine fremden Arbeitsdateien/Staging, keine DB/Container;581 Tests bleiben semantisch identisch.

**FUHRPARK-CI-CONSUMERS-20261009 (abgeschlossen):** Owner Codex-01a0f3fc. Zwoelf bestehende Fuhrpark-Vertiefungsvertraege auf eigene rollback-isolierte Probe-Fahrzeuge und verifizierte Testclaims umgestellt; keine fremden Entwicklungsdaten/Seed-Skips. Drei fehlende Slice-Pflichtfelder im roten GitHub-DocsGovernance ergaenzt; lokaler Check genau1 Slice gruen. Isoliert final581 Tests ohne Skip … (gekuerzt; Volltext unter CI-RUN-REPAIR-20261005 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## BANK-RECONCILIATION-PROOF-20261001 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex (Chat 01a0f3fc)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex-01a0f3fc. **Ziel:** Gespeicherte mandantengebundene GL-Konto-ID
statt verlorenem gl_account_number; Saldenvergleich mit Konto-/Tenantbindung,
expliziter Datenvollstaendigkeit und ohne verschluckte Lesefehler.
**Dateibesitz:** bank_accounts.py, bank_reconciliation.py, finance_actions.py nur
Bank-Run, zugehoerige Schemas, zentrale Bank-TS-Vertraege/Optionshooks,
eigene Bank-GL-Migration und Tests/QA/ADR/Slice; bank-abgleich.tsx nur
Vertragsintegration, bank-stamm/bankkonten-stamm nur GL-Vertrag; eigene
Workboard/Gaps/Finance-API-Abschnitte und abgegrenzte OpenAPI-Vertragshunks.
**Abnahme:** Fremdkonto/-tenant 404; SQL-Fehler sichtbar; CSV ohne Banksaldo
kein erfolgreicher Saldenbeleg; fehlender GL-Link/Journalnachweis ungeklärt;
PARTIAL/Unknown-Zaehler und Dezimalwerte typisiert; reale PostgreSQL-Vertraege.
**Risiken:** Fremde EUDR-Migrationen aktiv: keine gemeinsame … (gekuerzt; Volltext unter BANK-RECONCILIATION-PROOF-20261001 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## OPENAPI-DRIFT-REFRESH-20260930 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Den vom Quality-Gate belegten OpenAPI-Drift aus einem sauberen HEAD
regenerieren, ohne parallele CRM-/Meridian-Routen aus dem Arbeitsbaum zu
veroeffentlichen.
**Dateibesitz:** `docs/schnittstellen/openapi.json`, eigene Slice-/QA-Doku und
dieser Abschnitt.
**Abnahme:** Generator-Check bytegenau gruen; Pfadzahl dokumentiert; Doku-Gates
gruen; keine fremden Arbeitsbaumdateien im Commit.
**Risiken:** Jeder spaetere Router-Commit muss die Spezifikation erneut
regenerieren; der Workflow bleibt bewusst read-only und fail-closed.

## BUSINESS-TIME-RATCHET-20260930 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Neue direkte Ableitungen fachlicher Tageswerte aus Host- oder UTC-Zeit
systemweit verhindern. Ein AST-basiertes Ratchet-Gate misst den vorhandenen
Altbestand unter `app/`, blockiert neue oder verschobene Verstoesse und zwingt
bei Abbau zur abgesenkten Baseline.
**Dateibesitz:** `scripts/check_business_time_usage.py`,
`config/business_time_usage_baseline.json`,
`tests/test_business_time_usage_gate.py`, `.github/workflows/quality-gate.yml`
(nur neuer Gate-Schritt), eigene Slice-/QA-Doku, BUSINESS-TIME-Abschnitt in
Open-Gaps und dieser Abschnitt.
**Abnahme:** Direkte `date.today()`- sowie `datetime.now/utcnow().date()`-Muster
werden aliasfest erkannt; der Bestand ist exakt inventarisiert; neue, verschobene
oder wieder eingefuehrte Verstoesse lassen das Gate fehlschlagen; Abbau verlangt
eine kleinere Baseline; Unit-Tests, Gate und Doku-Gates sind gruen.
**Risiken:** Der Bestand … (gekuerzt; Volltext unter BUSINESS-TIME-RATCHET-20260930 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## HOME-UIX-ANWENDER-BEDIENWEGE — Touch, Sprache, Agent 2026-09-17, Cursor

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Stand:** in Arbeit 2026-09-29, Code auf main (`e7aa92913`). BWA, Bilanz, GuV und Lastschriften:
Arbeit zuerst, Theater nur Desktop, 44 px. CSV-Export der Bilanz ohne Global-Intercept.
Sprache findet BWA-Auswertung / GuV-Rechnung / Lastschriften-Debitoren / Bilanz.
Ablage: Export umgeht den Global-Intercept, Folgezeile nur Desktop.
KIM, Auftrag, Rechnung und Lieferschein: size=sm weg, Schaltflaechen 44 px, Struktur bleibt Claude.
Register-Tabs zentral `min-h-touch`. ELSTER und Bankabgleich: Arbeit zuerst, Theater nur Desktop.
Sprache findet elster-online und bankabgleich.
`sales.invoice.propose` speichert einen ausstehenden Rechnungsvorschlag und bucht nicht.
Naechste: weitere MCP-Schreibadapter.

**Ziel:** Produktive Einstiege per Finger, Stimme und ehrlichem Agent-Vertrag
bedienbar machen; Lücken dokumentieren statt Dynamics-MCP vortäuschen.

**Dateibesitz:** `TopBar.tsx`, … (gekuerzt; Volltext unter HOME-UIX-ANWENDER-BEDIENWEGE in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## FSX-ARTIKEL-IMPORT - reserviert 2026-09-15

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Ziel:** Kanonisches XML-Zwischenformat fuer den
Artikelstamm aus Lieferantenangeboten — fuenf getrennte Ebenen
(Artikel → Variante → Lieferantenartikel → Gebinde → Kondition), Preisbasis mit
Menge und Einheit, Gebinde und Logistikeinheit strikt getrennt, unklare
Quellwerte als `sourceValue` erhalten.
**Dateibesitz:** `docs/design/artikel-import-format.md`, Schema-Datei,
`app/services/article_import.py`, Tests, Slice, dieser Abschnitt.
**Abgrenzung:** **kein** Schreiben in `domain_inventory.articles` in diesem
Slice. Erst Format, Parser und Pruefung; die Uebernahme in den Stammsatz ist ein
eigener Schritt mit eigener Abnahme.
**Abnahme:** Das Beispiel GENO-Saaten/WWH Hycard laeuft durch; „BKH" bekommt
keine gedeutete Bedeutung; 49 x 25 kg = 1225 kg wird geprueft statt geglaubt;
Preis ohne Preisbasis wird abgewiesen.

## FSX-MENGENMODELL - reserviert 2026-09-15

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Ziel:** Positionsbezogenes n:m-Mengenmodell (K5) mit
Einheiten- und Gebindesystem des Agrarhandels — dt als Standardgroesse, PSM-Pack
mit rollenabhaengiger Aufloesung.
**Dateibesitz:** neues `docs/design/agrar-mengen-gebinde-modell.md`, Modell und
Migration fuer die Positionszuordnung, zugehoerige Tests, Slice, dieser Abschnitt.
**Abgrenzung:** kein Eingriff in bestehende Belegmasken oder in
`docflow_source_proposals`. Erst Recherche und Modell, dann Code.
**Abnahme:** Einheiten belegt recherchiert (Quellen genannt); dt als
Standardgroesse; Pack-Aufloesung und -Sperre modelliert; Split/Merge auf
Positionsebene mit Restmengenfuehrung.

## FSX-LS-KONSOLIDIERUNG - reserviert 2026-09-15

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Ziel:** Die dritte, aeltere `capture-then-resolve`-Umsetzung
in `pages/verkauf/lieferschein-erfassung.tsx` auf `document-flow-spine.ts`
zurueckfuehren — eigener Slice, weil sie den Speicherpfad einer produktiven
Maske beruehrt.
**Dateibesitz:** `pages/verkauf/lieferschein-erfassung.tsx` (nur der
Workflow-Abschnitt), zugehoerige Tests, `docs/agent-ops/slices/FSX-LS-KONSOLIDIERUNG.yaml`,
dieser Abschnitt.
**Abgrenzung:** kein Eingriff in die Belegerfassung selbst (Positionen, Mengen,
Speichern). Nur die Verknuepfung danach.
**Abnahme:** bestehende Lieferschein-Tests unveraendert gruen; Verhalten der
Verknuepfung identisch; keine dritte Entscheidungslogik mehr im Repo.

## RESTFEHLER-20260911 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** User-Auftrag „alle restlichen Fehler beheben" nach SPEC-P0-05.
**Owner:** Cursor Auto. **Stand:** in arbeit 2026-09-11.
**Ziel:** Den roten Restbestand aus Vollsuite und CI-Gates an der Ursache
schliessen — keine Schwellensenkung, keine Testentschaerfung.
**Dateibesitz:** dieser Abschnitt, Slice-YAML `RESTFEHLER-20260911`,
`services/ai/requirements.txt`, `app/core/business_time.py`,
`app/services/feed_inventory_link_service.py`,
`app/api/v1/endpoints/produktion_mischfutter.py`,
`app/api/v1/endpoints/logistik_frachtbriefe.py`,
`app/services/sales_posting_service.py`,
`app/services/harvest_acceptance_service.py` (nur Datumsfallback),
`app/services/procurement_service.py` (nur Datumsfallback),
`app/services/ap_invoice_kernel_posting.py` (nur Datumsfallback),
`app/services/agrar_settlement_service.py` (nur Datumsfallback),
`app/services/settlement_drying_service.py` (nur … (gekuerzt; Volltext unter RESTFEHLER-20260911 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## DESIGN-STATUS-COLORS-020 - in Arbeit

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Welle 6 aus DESIGN-STATUS-COLORS-019, User-Auftrag „Rest nach Best
Practice abschliessen, weniger ist mehr". **Owner:** Claude Code.
**Stand:** wieder aufgenommen 2026-09-14 — der User hat die Zurueckstellung
aufgehoben. Regel und Messung unten gelten unveraendert: **Rueckbau statt
Umfaerben**. Vorgeschichte: am selben Tag zurueckgestellt, der damals bereits
angewandte Codemod war vollstaendig zurueckgenommen worden (119 Dateien).
**Dateibesitz:** `docs/agent-ops/slices/DESIGN-STATUS-COLORS-020.yaml`, dieser
Abschnitt, Dateien unter `packages/frontend-web/src` mit rohen Palettenklassen.

**Leitbild (SAP Fiori, Semantic Colors):** Die semantischen Farben sind fuer
**Zustand und Kritikalitaet** reserviert. Ikonen im Inhaltsbereich **erben die
Textfarbe**; farbig werden sie nur als Statusanzeige. Farbe darf nie der
einzige Traeger einer Information sein.

**Der Befund widerspricht … (gekuerzt; Volltext unter DESIGN-STATUS-COLORS-020 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## DESIGN-STATUS-COLORS-018 - in arbeit

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Welle 4 aus DESIGN-STATUS-COLORS-017. **Owner:** Claude Code.
**Stand:** in arbeit 2026-09-13, geclaimt durch Claude Code.
**Ziel:** Den Restbestand roher Palette-Statusfarben schliessen — Hinweisboxen,
sonstige getoente Flaechen, Ikonflaechen und die zurueckgestellten Tabellen.
**Dateibesitz:** `docs/agent-ops/slices/DESIGN-STATUS-COLORS-018.yaml`, dieser
Abschnitt, `components/ui/callout.tsx` (neu), `components/ui/alert.tsx` und
Dateien unter `packages/frontend-web/src` mit rohen Status-Flaechenklassen.
**Abgrenzung:** RESTFEHLER-20260911 (Cursor) haelt `lib/api/produktion.ts` und
`pages/produktion/mischfutter-produktion.tsx` im geteilten Arbeitsbaum — beide
fasse ich nicht an, solange der Slice laeuft.
**Abnahme:** Callout vorhanden und variantengleich mit Alert, Bloecke auf 0 bzw.
begruendet ausgenommen, `tsc --noEmit` exit 0, Vitest identisch zur Baseline.

**Messung … (gekuerzt; Volltext unter DESIGN-STATUS-COLORS-018 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## DESIGN-STATUS-COLORS-015 - in arbeit

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Aufgeschobener Sweep aus dem Frontend-Design-Audit, aufgenommen waehrend
der Wartezeit auf den Dependency-Graph-Refresh in SECURITY-ARCHIVE-DEPS-20260910.
**Owner:** Claude Code. **Stand:** in arbeit 2026-09-10.
**Ziel:** Rohe Palette-Statusfarben durch die theme-bewussten Utilities
`text-status-success|warning|error|info` ersetzen (Welle 1: eindeutige Faelle).
**Dateibesitz:** `docs/agent-ops/slices/DESIGN-STATUS-COLORS-015.yaml`, dieser
Abschnitt und ausschliesslich Dateien unter `packages/frontend-web/src` mit
rohen Status-Textklassen ohne `bg-`/`border-`-Begleiter.
**Abgrenzung:** Codex' Arbeitsstand umfasst `package.json`-Manifeste,
`docker-compose.yml`, Inventardokumente und Meridian-Builder/Runtime — **keine
einzige Datei unter `packages/frontend-web/src`**. Vor dem Commit erneut geprueft.
**Abnahme:** Welle-1-Vorkommen auf 0, TypeScript und Vitest gruen,
Badge-Tripel … (gekuerzt; Volltext unter DESIGN-STATUS-COLORS-015 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## L3-JOURNAL-SOURCE-20260910 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** User-Auftrag zur Parallelaufgabe fuer Claude Code.
**Owner:** Claude Code.
**Stand:** in arbeit 2026-09-10, geclaimt durch Claude Code.

**Ziel:** HTTP 500 bei `GET /api/v1/journal-entries/` an der Ursache beheben:
der Lesevertrag lehnt vorhandene fachliche `source`-Werte ab.

**Dateibesitz:** `app/api/v1/schemas/finance.py`, falls erforderlich
`app/api/v1/endpoints/journal_entries.py`, neue fokussierte Journal-Source-Tests,
dieser Abschnitt, eigene Slice-YAML und eigener Abnahmebericht. Bestehende
Buchungsservices, historische Migrationen und Buchungsdaten nur lesen.
Weitere Dateien erst nach Abstimmung ueber diesen Abschnitt.

**Abnahme:** Reale Journal-Liste HTTP 200; vorhandene Herkunft unveraendert
sichtbar; Regressionen fuer fachliche Quellen und weiterhin ungueltige
Schreibeingaben; vorhandene Journal-Tests gruen; isolierter Commit + Push.

**Risiken:** Keine historische … (gekuerzt; Volltext unter L3-JOURNAL-SOURCE-20260910 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADDRESS-VALUE-OBJECT — kanonisches Adressmodell (P2-Fundament)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — kanonisches Adress-Value-Object `app/core/address.py` (Alias-Normalisierung country/countryCode/plz/zip/ort/…, Freitext- und JSON-String-Parsing, Geo lat/lon), bidirektionale Adapter (flach↔VO, JSONB↔VO), 21 Unit-Tests; ADR-038; erste Adoption in customer_service.py (Ad-hoc-Alias-Handling ersetzt). Nicht-brechend: Bestandsspeicherformen bleiben, Migration schrittweise ueber Adapter (Plan im ADR).
**Ziel:** Adressmodell-Vereinheitlichung (vom User angestossen) — eine kanonische Repraesentation statt flach-vs-JSONB-Divergenz.
**Dateibesitz:** `app/core/address.py`, `tests/test_address_value_object.py`, `docs/adr/adr-038-address-value-object.md`, `app/services/customer_service.py`, `mkdocs.yml`.
**Abnahme:** VO-Tests + customer-Tests gruen; ADR-Nav aktuell; Doku-Drift 0.

## A7-RESPONSE-MODEL-TYPING — API-Vertragshaertung + PII-Praevention

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — 55 untypisierte Routen mit response_model versehen (66->14, 99,6%), CI-Schwelle 80->20 gezogen; OpenAPI-Spec regeneriert. PII-Praevention: scripts/check_no_pii_data.py (Muster+Inhalt) in pre-commit + CI-Path-Guard, Art.-33-Meldeentwurf entfernt (Vorfall vom Verantwortlichen als nicht meldepflichtig eingestuft). SQL-S608-Review abgeschlossen (artifacts/appsec-s608-review.md): 121 Stellen musterbelegt sicher (Identifier aus Literalen/festen Listen/Pydantic-Whitelist, Werte gebunden).
**Ziel:** SPEC-P1-06 (response_model-Gate absenken) + SPEC-P0-04-Praevention (kein erneuter Lead-Daten-Push).
**Dateibesitz:** `app/api/v1/endpoints/*.py`, `.github/workflows/quality-gate.yml`, `scripts/check_no_pii_data.py`, `scripts/run-staged-checks.cjs`, `.pii-guard-allow.txt`, `docs/schnittstellen/openapi.json`.
**Abnahme:** … (gekuerzt; Volltext unter A7-RESPONSE-MODEL-TYPING in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## AUDIT-1/2/5 — ISO-27001-/SOC-2-Readiness + Audit-Orchestrator

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — `config/audit/iso27001-annex-a-matrix.yaml` (93/93 Controls: 33 conform, 12 minor, 48 external_gate, 0 offener major) und `config/audit/soc2-tsc-matrix.yaml` (CC1-CC9/A1/C1/PI1) angelegt; SOC-2-Profil in `simulate_external_assessors.py`; `scripts/check_audit_matrices.py` (fail-closed Vollstaendigkeits-/Konsistenzcheck) und `scripts/aggregate_audit_dashboard.py` (Ampel je Standard, external_gates nie als bestanden) neu; Orchestrator-Workflow `.github/workflows/audit-simulation.yml` (nightly + Release-Tag).
**Ziel:** AUDIT-1 (ISO Annex-A-SoA 93/93 mit Verdikt), AUDIT-2 (SOC-2-TSC-Matrix + Profil), AUDIT-5 (maschinenlesbares Dashboard). LLM-/Agenten-Zugriffe als eigenes Risiko erfasst.
**Dateibesitz:** `config/audit/*.yaml`, `scripts/check_audit_matrices.py`, `scripts/aggregate_audit_dashboard.py`, … (gekuerzt; Volltext unter AUDIT-1/2/5 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SPEC-P0-04-PII-REMEDIATION — Repo-Hygiene & PII-Bereinigung

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Codex
**Owner:** Codex
**Stand:** reserviert 2026-07-02 — Fortsetzung der bereits begonnenen PII-/Repo-Hygiene-Remediation auf Branch `fix/pii-remediation`.
**Ziel:** SPEC-P0-04 aus dem Production-Readiness-Audit abschliessen: PII-/Tmp-/Build-Artefakte entfernen, `.gitignore` haerten, gitleaks-Baseline auditieren, History-Purge-Plan und DSB-Bewertung dokumentieren.
**Dateibesitz:** `.gitignore`, `.gitleaks-baseline.json`, `scripts/purge_pii_history.sh`, `artifacts/pii-remediation-report.md`, `docs/project-context/open-gaps-and-known-issues.md`, `docs/agent-ops/slices/SPEC-P0-04-PII-REMEDIATION.yaml`, `docs/agent-ops/active-workboard.md`.
**Abnahme:** Arbeitsbaum enthaelt keine getrackten PII-/Tmp-/Build-Artefakte aus SPEC-P0-04; Scan-Ergebnisse und DSB-Bewertung liegen in `artifacts/pii-remediation-report.md`; History-Purge-Plan ist dokumentiert; Slice-Verify und relevante … (gekuerzt; Volltext unter SPEC-P0-04-PII-REMEDIATION in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## UIX-047 — AP-Freigabe CommandEndpoint + Bestätigungsdialog-Fortsetzung

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Cursor Agent
**Owner:** Cursor Agent
**Stand:** in arbeit 2026-07-01 — `freigeben` für `finance/ap-invoice` mit Stub-Endpoint `/api/v1/finance/ap/invoices/{entity_id}/actions/freigeben` verdrahtet; folgt auf UIX-046 (neue_bestellung, mahnen, AlertDialog).
**Ziel:** Weitere gestubte Actions schrittweise auf `commandEndpoint` umstellen — AP-Freigabe als nächster P2-Kandidat mit `requiresConfirmation`.
**Dateibesitz:** `app/api/v1/endpoints/ap_invoices.py`, `app/core/screen_definitions.py`, `tests/test_uix046_048_command_endpoints_safety.py`.
**Abnahme:** pytest UIX-046/048-Suite grün inkl. freigeben-Contract-Tests.

## STUDIO-BELEG-THEME-20261016 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Nutzerauftrag:** Gemeinsame Belegmasken mit versionierten Varianten vollstaendig Studio-faehig machen; Themeuebernahme und Lesbarkeit einschliesslich Dunkelansicht pruefen. **Dateibesitz:** additive Belegvarianten-Vertraege und deren Anbindung an bestehende Studio-Definitionen; gezielte zentrale Theme-Kontrastvertraege und E2E-Abnahme, eigene Doku. Bestehende Claims CI-SOURCE-REPAIR und STUDIO-NATIVE-BASELINES bleiben bei Codex. **Abnahme:** reproduzierbare Basis-/Variantenbindung, keine Freigabeumgehung; globale Themes statt Masken-Sonderfarben, nachgewiesene Text-/Bedienelementkontraste und reale Screenshots. Keine neuen DB/Container. Fremde Arbeitskopien bleiben geschuetzt.

**STUDIO-BELEG-THEME Teilabnahme Kontext:** Nutzerhinweis umgesetzt: Ernte-Abrechnungssteuerung nur im ausdruecklichen Fachzugang harvestControls=1; keine permanente Zeile im allgemeinen … (gekuerzt; Volltext unter STUDIO-BELEG-THEME-20261016 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MIGRATION-PARITY-REPAIR-20261022 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Nachgewiesene Funktionsverluste und falsche Runtime-/Freigabezaehlung aus abgeschlossenen Cursor-Batches korrigieren. **Besitz:** DATEV-ScreenDefinition (eigener gezielter Builder statt generischer Nebenbuchliste), zentraler deklarativer Download-/Formularvertrag und zugehoerige Renderer/Compiler; Masken-Routen-Inventar und made_by_studio_gates ausschliesslich Nachweisstrenge fuer Legacy-Wrapper; neue gezielte Regressionen, QA/Workboard und betroffene generierte Projektionen. Adaptive Workspace, Touren/Training/Bestellvorschlag und fremde WIP bleiben unberuehrt. Keine neue DB/Container, keine pauschalen Reverts oder erfundenen Freigaben. **Abnahme:** echter DATEV-Transport mit Typauswahl/CSV/Fehler/Download, Wrapper allein ergibt nie Runtimefreigabe, Feld-/Transportparitaet und aktuelle Tests. Isolierte HEAD-Ansicht artifacts/migration-repair-source; alte … (gekuerzt; Volltext unter MIGRATION-PARITY-REPAIR-20261022 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MIGRATION-CI-REPAIR-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Bestaetigte PR38-CI-Regressionsursachen schliessen, keine Test-/Baseline-Abschwaechung. **Dateibesitz:** screen_definitions.py samt Registrierung und Agentenmetadaten; TanStack-Routengenerator/geschlossener Suchparametervertrag; generierte Nachweise, betroffene Slice-YAML nur CI-Metadaten, eigene QA/Handshake. Abhaengigkeiten zuerst offiziell verifizieren. **Abnahme:** bestehende795 Masken-Sicherheitsfaelle, frisch generierte Routentypen und Generatorchecks; Folge-CI. **Risiken:** aktive Workspace-Quelldateien bleiben fremdem Claim vorbehalten; keine neue DB/Container/Reset.

**MIGRATION-CI-REPAIR Erweiterung:** doc_drift_report.py nur echte transitive Importerreichbarkeit pruefen (positive und negative Regressionen, keine Suffix-Ausnahme fuer Legacy); requirements.txt nur offiziell bestaetigte Updates GitPython3.2.1/Black26.10.1 und zusammenpassende … (gekuerzt; Volltext unter MIGRATION-CI-REPAIR-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SECURITY-PATCHES-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Drei offiziell bestaetigte neue Sicherheitsluecken ohne die unvollstaendige Maskenmigration auf main schliessen. **Dateibesitz:** requirements.txt nur GitPython/Black/kohaerente OpenTelemetry-Gruppe; neuer isolierter OTel-Kompatibilitaetstest und QA, eigener Workboard-Absatz. **Abnahme:** frische Gesamtaufloesung155 Pakete ohne bekannte Schwachstellen; echte HTTP-/SQL-Spans ohne externe Uebertragung. Keine neue DB, kein Container, kein Reset; bestehende Rollen- und Mandantenvertraege unveraendert.

**SECURITY-PATCHES-20261023 abgeschlossen:** Drei bestaetigte Advisory-Korrekturen als kohaerente Versionsgruppe. Frische155er-Gesamtaufloesung auditiert ohne bekannte Schwachstellen; echter HTTP-/SQL-Trace-Kompatibilitaetstest gruen. Keine Ausnahme, keine Datenbank-/Docker-Ressource. QA docs/quality-assurance/security-patches-20261023.md. Keine Aktivierung der … (gekuerzt; Volltext unter SECURITY-PATCHES-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## RUNTIME-SOURCE-SYNC-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** laufende lokale Frontend-/Backendfassung mit nachgewiesenem Code synchronisieren. **Besitz:** lokales Frontendbuild/Neuerstellen ohne andereServices; gezielte Wiederanbindung belegter bereitscommitteter Dokumenten-Sicherheitsvertraege in app/documents/repository.py (aktueller Rootdiff entfernt ausschliesslich Exceptions, insert-only, Zeilensperre, Tenantunveraenderlichkeit und generische Fehlerlogs; keine neueFunktion). VorherigeArbeitskopie lokalgesichert. Keine blindenFremdreverts, keinDBreset. Backendimportpreflight vorNeustart; regulaererSchema-Vorlauf separat. QA local-frontend-refresh-20261023.md.

**RUNTIME-SOURCE-SYNC Zwischenstand:** Frontend auf3000 ersetzt, Image9dc7e71d9f4f healthy/HTTP200, neueStartflaeche real sichtbar. Vier Backendimport-Vertragsbrueche und belegte Auth-/Dokument-Rechteruecknahmen gezielt auf veroeffentlichten Stand synchronisiert, Inbox-Mount … (gekuerzt; Volltext unter RUNTIME-SOURCE-SYNC-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CANONICAL-BINDINGS-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: reale falsche Stamm-API-/Feldbindungen und OpenAPI-Pfadtemplateabgleich zentral korrigieren. Besitz: app/core/screen_definitions_stamm.py ausschliesslich Hausbank, Mengeneinheit, individuelleArtikelnummer, Anlage; app/services/made_by_studio_gates.py nur OpenAPI-Routenmatching; jeweils eigene gezielte Regressionstests und QA. Aenderungen in gepruefter PR38-Ansicht, Root nur nach Diffpruefung synchronisieren. Bestehende Domainrouter/Rechte bleiben fuehrend, keine Ersatzendpunkte oder fingierte Migrationsfreigabe. Fachliche Editvertraege nur bei vorhandenem autorisierten Domaincommand; fehlende Paritaet sichtbar lassen. Kein DB/Container/Reset, keine fremden Workspace-Dateien.

**STUDIO-CANONICAL-BINDINGS API-Erweiterung:** Zwei echte Detail-Lesevertraege fehlen bisher vollstaendig. Besitz eng um GET in bestehenden artikel_mengeneinheiten.py und individuelle_artikelnummern.py … (gekuerzt; Volltext unter STUDIO-CANONICAL-BINDINGS-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CLOSURE-PARALLEL-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerklarstellung: Commit/Push bleiben freigegeben; die angehaengte NoCommit-Notiz war keine neue Nutzervorgabe. Ziel bleibt vollstaendige Studio-Funktion und CLI-Migration aller Masken mit echter Fachparitaet.

- API-CONTRACTS, delegierter Owner api_contracts:22 offene Datenquellenvertraege; Besitz betroffene bestehende Domainrouter sowie ScreenDefinition-Builderdateien stamm/capture/batch13/batch15 nur fuer die22 konkret gemeldeten Bindungen. Asset-Projektion mit folgendem Slice abstimmen. Vorhandene Fachmodelle/Rollen/Commands fuehrend, kein erfundenes Mapping und kein paralleles CRUD.
- RUNTIME-EVIDENCE, delegierter Owner runtime_closure:54 konkret gemeldete Runtimewege; Besitz betroffene Frontend-Seiteneinstiege und zentrale Runtime-Evidenzanalyse samt eigenen Tests. Keine generischen Legacy-Wrapper/unsichtbaren Runtime-Alibis, kein Verlust bestehender Fachfunktionen. Gesperrte … (gekuerzt; Volltext unter STUDIO-CLOSURE-PARALLEL-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADAPTIVE-WORKSPACE-REVIEW-20261023 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: acht ausdruecklich benannte Root-Dateien pruefen (Framework/Events-Doku, Agrar-/SSE-Tests, live-signals, Workspaceevents, QualityAPI undRepository). Besitz nur neuer QA-Bericht und eigene Reproduktionsartefakte; keine fremden produktiven Workspacequellen aendern. Abnahme: belegte Befunde priorisieren, Tests gegen Root ausfuehren, bestehenden valeo_probe nur eigeneTestzeilen/keinReset. Studio-Slices bleiben eigenstaendige laufende Integration; Subagenten durch Nutzungslimit gestoppt, uncommittete Ergebnisse bewahren.

**ADAPTIVE-WORKSPACE-REVIEW Ergebnis:** Pruefung abgeschlossen,9 Befunde offen (5P1/4P2).76Unit+3echtePG+4Frontendfaelle bestanden; eigeneReproducer bestaetigen405,Nullwertverlust,SSEvorCommit,Retryverlust undNATS-Umschlagbruch. Keine derachtQuellenkorrigiert, keinReset/neueDB. QA adaptive-workspace-review-20261023.md; … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-REVIEW-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADAPTIVE-WORKSPACE-CLOSURE-20261024 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: sieben restliche Reviewbefunde AW-R01/02/03/04/05/06/09 schliessen. Besitzer api_contracts: QualityAPI, QualityRepo, benoetigte Servicevertraege und eigene Tests fuer Tokenurheber, Pflichttenant/Parent, atomare Finalisierung/Updates und echten Listen-GET. Besitzer runtime_closure: live-signals.ts und eigene Wiederverbindungs-/Queue-/Auth-Tests. Lead: Outbox/NATS/IntegrationEvent und Workspace-Umschlag nur fuer Commitgrenze und tatsaechlichen Tenanttransport, eigene Serializer-/Rollbacktests, Integrationsartefakte/Doku/Commit/Push. Fremde Vorarbeiten erhalten; keine konkurrierende Bearbeitung derselben Abschnitte, Finalize-Outboxparameter mit API-Owner abstimmen. Keine neueDB/Container/Reset. Bestehender valeo_probe nur nach Status und eigene Daten/Rollbacks. Ziel: sieben belegte Befunde mit negativen und positiven Vertragen; keine fingierte … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-CLOSURE-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PR38-CI-FOLLOWUP-20261024 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nachlauf auf7bc7e37fa: CI rot in Migration/Backend/Frontend und Dependencysecurity. Enger Besitz: api_contracts diagnostiziert und repariert fehlende Alembic-Vorgaenger und frisches Schema-/Inventardrift; entity_projection uebertraegt bereits abgenommene Securityfixes aus PR39 nach exaktem Quellenvergleich, keine Paketpauschalupdates; runtime_closure diagnostiziert echte Frontendregressionen und veraltete Strukturtests, entfernt keine fachliche Abnahme. Lead integriert, testet und aktualisiert Artefakte/QA/GitHub. Alle Edits in repair-view; Root nur nach Diffreview. Keine neueDB/Container/Reset, kein Tabellenkatalog aus unvollstaendiger lokaler DB. Vorhandene restliche Studioarbeit bewahren.


**PR38-CI-FOLLOWUP Migrationsmeilenstein:** Fehlende dms_inbox_tenant_20261022 wiederhergestellt; Singlehead und Syntax geprueft,437 Migrationsdateien inhaltlich identisch zum separat abgenommenen … (gekuerzt; Volltext unter PR38-CI-FOLLOWUP-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PENDING-INTEGRATION-20261024 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
### NATIVE-DETAIL-ROUTE-PARITY-20261027 - reserviert, native_batch_contracts

Ziel: 19 historische Detailmasken-Routen gegen kanonische ScreenDefinitions und getrennte Anlage-/Entity-Vertraege pruefen; 17 nachgewiesene falsche oder unregistrierte Bindungen gezielt reparieren. Besitz nur der betroffenen Page-Wrapper, drei eigene Routenvertragstests, eigene Builder-Fixtures/Paritaets- und Mounttests sowie QA. Abnahme: bestehende Fach-/Create-Wege bleiben erhalten; mindestens zwei echte geroutete Mounts fuer Entity und Create; keine pauschale Native-Freigabe fuer fachlich offene Routen. Risiken: Customer-360 ist moeglicherweise Cockpit statt editierbare Detailmaske; fachlich unpassende Ersatzdefinitionen nicht umetikettieren. Keine Backend-, RLS-, Inbox-, Vite-, DB- oder Migrationsaenderung; nur private View.

Nutzerauftrag: alle uebrigen offenen Aenderungen commit-/pushfaehig … (gekuerzt; Volltext unter PENDING-INTEGRATION-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CRM-ACTIVITIES-RUNTIME-20261029 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Aktivitätenliste funktional über Studio bedienen, ohne Suche, Status-/Typfilter, Meine Aktivitäten, Kalenderauswahl, Kennzahlen, CSV, Neu- und Detailnavigation zu verlieren.
**Dateibesitz:** `app/core/screen_definitions_listen.py` nur Aktivitätenbuilder; `app/services/studio_list_contracts.py`; neuer gemeinsamer Listenpreset-Service; `app/services/mask_table_query.py`; `app/api/v1/schemas/mask_data_contracts.py`; Query-Adapter in `mask_screen_definition.py`; `app/api/v1/schemas/crm.py` nur Activity-Leseprojektion; zentrale Frontend-Schema-/RenderPlan-/Listenruntime-/Preset-Renderer; `pages/crm/aktivitaeten.tsx`; CLI-Datenleseoptionen; eigene gezielte Tests/Fixtures; abgeleitete Vertragsartefakte und CRM-/QA-/Handoff-Dokumentation. Andere Builder/Schreibwege bleiben unverändert.
**Vertrag:** Vordefinierte Auswahlfilter werden serverseitig aus registrierten Metadaten auf den … (gekuerzt; Volltext unter STUDIO-CRM-ACTIVITIES-RUNTIME-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CRM-ACTIVITY-CANONICAL-20261029 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: Vereinheitlichung autonom nach Best Practice uebernehmen. Fuehrendes bereits beschlossenes Modell ist domain_crm.activities (Migration mandant_finanz_crm_20261007); keine neue Parallelquelle. Besitz: activities.py/API-Activity-Schemas; app/crm/router.py nur Aktivitaeten-CRUD/Timeline/Export; Activity-Infrastrukturmodell; neuer gemeinsamer CRM-Aktivitaetenservice/Commandvertrag; CRM-360 und MCP-Adapter nur Aktivitaetenanlage; neuer additiver Alembic-Schritt/gezielte Pruefstandabnahme; betroffene Listen-/Objektdefinitionen und CRM-Frontend-Service/Seiten; enge Tests, Generatoren, Architekturentscheidung und Doku. Der lesende Inventaragent bearbeitet keine Dateien. Die drei Nebensammlungen muessen echt gespeichert und atomar veraendert werden; Mandant/Urheber ausschliesslich verifiziert, Versionsschutz/Idempotenz/Audit/Outbox fuer Writes. Vorhandene Fremddaten nicht still … (gekuerzt; Volltext unter CRM-ACTIVITY-CANONICAL-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-RUNTIME46-CLOSURE-20261029 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: verbleibende46Runtimepunkte funktional schliessen; vorhandene Migrationen und Nachweise wiederverwenden. Keine reine Marker-/Wrappermigration. Pflicht: bestehende Bedienwege, Rollen/Mandant, Fehlerzustand, Fachaktionen und Datenparitaet; echte Aliase nur nach belegter kanonischer Zielbindung stilllegen. Lead besitzt Integration/Artefakte/Gates/CI/SQLfenster, neue gemeinsame Verträge ausser unten und Statusdoku.

**Unterclaim WORKFLOWS, runtime_workflows:** neun pages/workflow/flow-spine-*.tsx ohne Studioseite; app/core/screen_definitions_domain_batch15.py nur neun flowSpineBuilder; components/workflow/FlowSpineWorkspace.tsx nur echte Aufteilung bestehender Funktion; neue FlowSpine-Runtime/Renderer. Zentraler Besitz schema.ts, render-plan/types.ts/schema-compiler.ts, useUniversalMaskRuntime, UniversalMaskRenderer und UniversalNativeCockpitPage ausschliesslich … (gekuerzt; Volltext unter STUDIO-RUNTIME46-CLOSURE-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-RUNTIME46-RESUME-20261030 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Fortsetzung des ausdruecklichen Nutzerauftrags aus PR90. Isolierter Checkout auf 662dfaed; gemischte Root-/Indexaenderungen bleiben unangetastet. Besitz: bereits begonnene Runtime46-Vertraege, Angebots-/Lieferlisten-Dateiimport/Druck/Arbeitsfokus, Annahme/Waage-Spezialrenderer und eng notwendige Mandanten-/Referenzschutzkorrekturen; Tests, Generatorprojektionen und Statusdoku. Bestehende Unterclaims werden im Nutzerauftrag fortgesetzt, keine doppelte Neuentwicklung. Teilung: Lead gemeinsame Integration/Backend/Sicherheit/Tests/Git; sales_integration NativeListPage/Listenbedienung samt eigenen UI-Tests; intake_integration spezialisierte Annahme-/Waagenoberflaechen, feste Definitionen und Seiten. Kein fremder aktiver Workspacebesitz, keine neue DB/Container/Reset. Altzeilen ohne belegten Mandanten bleiben NULL und gesperrt. Abschluss erst mit benannten Testbelegen; strukturelle Gates und … (gekuerzt; Volltext unter STUDIO-RUNTIME46-RESUME-20261030 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-UMBAU-RUNTIME46 — offen (Nutzerentscheidung 02.11.2026: Weg 2)

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Der Codex-Stand ca50c46f7 ("runtime46") brachte Seiten an der Studio-Regel vorbei. Sie stehen seit
CI-DAUERROT-20261102 als dokumentierte Altlast in config/mask_studio_ratchet.json und werden in einem
eigenen Auftrag zu Studio-Masken umgebaut (danach Ratsche wieder senken).
Handgebaute Routen (20): admin/control-center, admin/webhooks, annahme/abrechnung, annahme/lkw-registrierung,
annahme/qualitaets-check, annahme/warteschlange, einkauf/lieferschein-erfassung, finance/bank-abgleich,
finance/dunning, finance/mahnlauf, finance/mahnwesen, lager/materialfluss, mahnwesen/mahnlauf,
studio/workspace-composition-preview, verkauf/kunde/:id, verkauf/kunde/neu, verkauf/kunden-stamm/:id,
waage, waage/neu, waage/wiegungen.
Altmuster-Routen (5): admin/control-center/agent-ops, admin/control-center/superglue, admin/screen-studio,
annahme/rohware, einkauf/bestellungen/neu.
Nicht deklarierte … (gekuerzt; Volltext unter STUDIO-UMBAU-RUNTIME46 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PSM-ZULASSUNGEN-20261104 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: PSM-Zulassungen ueber mandantengebundenen echten PSM-Leseweg und native Studio-Liste; ersetztes Register nur nach sicherer Datenpruefung entfernen.
Dateibesitz: PSM-Projektion und Schema, betroffene Studio-Definitionen und UI-Verbraucher, zugehoerige Migration, gezielte Tests sowie QA/Meridian-Doku. Integration nach Batch 8/9 durch Lead.
Abnahme: typisierter Feldvertrag, Mandant aus Anmeldung, keine erfundenen Werte, native Maske, Entfernung der ersetzten Tabelle ohne CASCADE, gezielte Tests und Generatoren im koordinierten Fenster.
Risiken: Verbraucher vor Tabellenentfernung vollstaendig pruefen; ungemergte Migration ausschliesslich transaktional pruefen; keine neue Testdatenbank.


PSM-ZULASSUNGEN Zwischenstand: lokale PSM-Projektion und native Liste vorbereitet. Der Ablaufzaehler betrachtet alle Seiten in der Betriebszeitzone. Nach vorrangiger Nutzerentscheidung vom 04.11.2026 … (gekuerzt; Volltext unter PSM-ZULASSUNGEN-20261104 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## GESAMTINTEGRATION-20261105 — lokal abgenommen, Codex Lead

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: die vollstaendig gruenen PR-Staende 104/106/108/110/111/112 in einem eigenen pruefbaren Integrationszweig zusammenfuehren. Basis PSM 2a43fd5dc einschliesslich der Tabellenstilllegungen; zusaetzlich Omnibox 29c5e8ea0, Preis 059c7e744 und VVVO d991345d7. Besitz: Konfliktaufloesung dieser eigenen Slices, generierte Projektionen, gemeinsame gezielte Pruefung und eigener QA/Handshake. Keine fremden Hauptbaumdateien uebernehmen, keine Live-Migration oder Rechtevergabe. Abnahme: gemeinsame Verträge, Artefaktabgleich und Gesamt-CI; Branch-Schutz bleibt aktiv, reguläre Review erforderlich.

## CODEX-ROLLOUT-INTEGRATION-20261104 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: Nutzerauftrag aus codex-uebergabe-20261104 umsetzen. Zuerst PR #102 mit gruenen
Pruefungen integrieren, main nach develop; danach #103 auf main nachziehen, Generatoren
und CI pruefen, integrieren und main erneut nach develop. Anschliessend A bis F der
Uebergabe fachlich schliessen, ohne bestehende Nachweise erneut zu implementieren.
Dateibesitz dieses Integrationsclaims: eigener Worktree artifacts/rollout-integration-20261104,
Integrationsnachweise und dieser Workboard-Anhang; kein fremder Hauptbaum-Dateibesitz.
Abnahme: Commit-genaue CI-Nachweise, keine abgeschwaechten Tests, keine neue Testdatenbank,
keine ungemergte Migration auf dem Pruefstand gestempelt. Fachslices werden vor Umsetzung
separat mit Dateien und Abnahme reserviert. Stand: #102 Security/Frontend/Smoke gruen,
Backend und Test & Lint laufen; #103 basiert noch auf #102. A/B/C/E/F im Code bestaetigt offen.

## VVVO-MANDANTENFILTER-20261105 — lokal abgenommen, Codex Lead

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: VVVO-Pruefung und Sachkunde-Status nur per ID und Mandant lesen; das VVVO-Update eigenstaendig mandantenfiltern und Erfolg nur bei tatsaechlich aktualisierter Zeile melden. Fremde und unbekannte IDs antworten gleich. Dateibesitz: app/services/compliance_vvvo_sachkunde_service.py, eigener PostgreSQL-TEMP-Verhaltenstest, QA/Handshake und dieser Anhang im Branch codex/vvvo-mandantenfilter-20261105. Abnahme: eigene Aenderung, fremde/fehlende ID, unveraenderte Fremddaten und simuliertes Umhaengen zwischen Lesen/Schreiben; bestehende Service-Tests. Keine Registerzusammenfuehrung, Rollenfreigabe, produktive Migration oder neue DB. Pruefstand valeo_probe nach Statuspruefung, nur eigene TEMP-Daten mit Rollback; dies beweist SQL-Praedikate, keine JWT-/RLS-Gesamtfreigabe.

Abnahme VVVO-MANDANTENFILTER: 21 Tests bestanden, Gegenprobe alter Service 3 gezielt rot/1 gruen. Eigene TEMP-Daten … (gekuerzt; Volltext unter VVVO-MANDANTENFILTER-20261105 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## VVVO-FAELLIGKEIT-20261105 — lokal abgenommen, Codex Lead

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Folgeslice im eigenen VVVO-Zweig: Faelligkeitsliste muss ueberfaellige und heute/bis Stichtag faellige eigene Eintraege sowie offene Eintraege ohne Prueftermin zeigen. NULL bedeutet Klaerungsbedarf, keine behauptete erfolgte Pruefung. Mandantenfilter bleibt fuer die gesamte ODER-Gruppe verbindlich; Stichtag aus business_today statt Serverdatum. Dateibesitz: list_faellige_vvvo_pruefungen im vorhandenen Service, zugehoeriger PostgreSQL-TEMP-Test, abgesenkte Business-Time-Baseline und eigene QA/Handshake. Abnahme: Grenzen 0/30 Tage, NULL, Ueberfaelligkeit, Fremdmandant und Gegenprobe; keine neue API/Maske/Migration.

VVVO-FAELLIGKEIT Recherche-Nachtrag: Nutzer fragt nach Einsatzpflicht der VVVO-Nummer. Besitz zusaetzlich eigene Fachnotiz docs/quality-assurance/vvvo-nummer-fachgrundlagen-20261105.md. Primaerquellen ViehVerkV §26, QS Futtermittelwirtschaft 2026 §4.20.1, Niedersaechsische … (gekuerzt; Volltext unter VVVO-FAELLIGKEIT-20261105 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-WEBHOOKS-NATIVE-20261105 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: restliche Masken auf Studio-made, fehlende Funktionen zentral im Designer ergaenzen, CLI/MCP nutzen. Erste Familie Webhooks: echte native Worklist statt Intake-Spezialhost; Anlage, Suche, Abmeldung, Zustellprotokoll und Rollen-/Mandantengrenzen erhalten. Zentrale neue Deklaration readView fuer rein lesende zeilenbezogene Tabellen im Dialog; kein seitenspezifisches Formular. Lead besitzt schema.ts, NativeListPage, neuen zentralen Renderer/Frontendtests, Admin-Builder/Webhook-Seite, Ratschen und Generatoren/QA. Unterclaim readView-Vertrag besitzt nur neue enge Backendvalidierung samt Anbindung in studio_validation.py, CLI-Leseadapter und eigene Tests; keine anderen Dateien oder DB. Agentenwrites bleiben ausdruecklich gesperrt. Abnahme: gleicher GET fuer UI/CLI/MCP, keine Identitaets-/Fremd-URLs, stale Antworten verwerfen, Aktionenrechte vor Aufruf, Geheimnis als Passwort, … (gekuerzt; Volltext unter STUDIO-WEBHOOKS-NATIVE-20261105 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-ROW-COMMANDS-20261107 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Vier Zeilenaktionen mit lokalem Command im MCP-Inventar korrekt und sicher einordnen; CI-Vertrag wiederherstellen ohne abgesenkte Gates. **Dateibesitz:** Generator `scripts/generate_mcp_mask_action_map.py`, belegte fachliche Adapter falls erforderlich, zugehörige Tests, generierte Projektionen, eigene QA/Handshake und dieser Workboard-Eintrag. **Abnahme:** reale Ausführbarkeit und Rechte belegt, Generator- und Vertragstests grün. **Risiko:** `command` allein garantiert keinen MCP-Endpunkt. Keine DB oder Container.

MCP-ROW-COMMANDS-20261107 Erweiterung: HR-Subslice besitzt `app/api/v1/endpoints/training.py`, neuen HR-Fachservice, drei HR-UI-Seiten und zugehörige Tests; Lead des Slices integriert `screen_definitions_capture.py` und Projektionen. Versand: `app/api/v1/endpoints/versandprofile.py`, kanonischer Versandservice, Versand-UI/Tests. Bestehender `valeo_probe` nur nach … (gekuerzt; Volltext unter MCP-ROW-COMMANDS-20261107 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-ROW-CLI-20261107 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent mailbox_replay“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz valeo_cli/cli.py, support.py, gezielte neue CLI-Vertragstests und QA. Ziel volle CLI-Paritaet der vier Zeilencommands: versionierte Eingaben, Idempotenzschluessel bei ungewissem Ausgang erhalten, keine Identitaets-/Mandantenoverrides, bestehende Rollen/Agentenfreigabe beachten. Zentrale Register und ScreenDefinitions verbleiben beim MCP-ROW-COMMANDS-Owner. Keine DB.

## MCP-INVENTUR-COUNT-RELEASE-20261107 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent inventory_count_sheet“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Inventur-Zählblatt aus bestehender Maskenaktion nur über einen gemeinsamen, versionierten und sicher freigegebenen Fachcommand für UI, REST, CLI und MCP bereitstellen. **Dateibesitz:** zugehörige Inventur-Nebenlauf-Services/Endpoints, `packages/frontend-web/src/pages/lager/inventur-nebenlaeufe.tsx`, passende Tests und eigene QA; zentrale ScreenDefinition, MCP-Registry und Projektionen beim Lead des Slices. **Abnahme:** Mandant/Rollen, atomarer Audit/Outbox, akteur-/payloadgebundene Wiederholung und Kanalparität geprüft; keine DDL oder neue Datenbank, geteilter Prüfstand nur nach Slotkoordination. **Risiko:** bisheriger UI- und Command-Weg unterscheiden sich; bestehender Replayvertrag bindet weder Akteur noch Payload.

## RESPONSE-CONTRACTS-HR-VERSAND-20261107 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent row_response_contracts“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz training.py und versandprofile.py, enge Antwortmodell-/Routentests und eigene QA. Acht untypisierte Routen mit realen Antwortvertraegen absichern, keine Gateausnahmen. OpenAPI-Regeneration beim Lead. Keine DB.

## ROW-SERVICE-DOMAIN-MAPPING-20261107 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz architecture-domain-prefixes.yaml und erzeugter architecture-index.yaml. Neue Dienste command_idempotency→platform, hr_row_delete_commands→hr, versandprofil_commands→logistics im kanonischen Mapping ergaenzen; Vollstaendigkeitsgate unveraendert.

STUDIO-CHANNEL-RELEASE-20261107 Abnahme: Default-Deny bleibt erhalten; explizite Deploymentrollen werden ueber gemeinsamen Binding-Helper in bestehende MCP-Capabilities projiziert. Capability-Test und signierter HTTP/CLI/MCP-SQL-Kanaltest je 1 passed; Scope, Rolle, Confirmation, Tenant, Forgery, Version und Replay geprueft. Probe nach Rollback ohne fremde Sitzungen und Revision ruestlisten_tabelle_20261103 unveraendert. QA studio-channel-release-20261107.md.

## KATALOG-LINEAGE-20261108 — offen (Reservierung aufgehoben 15.12.2026)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent row_response_contracts“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz docs/admin/table-catalog.json und .md, eigene QA. CI-Artefakt13589076577 aus Lauf42410114687/Job128516616359/Head525d3b212 uebernehmen; physische Gleichheit31Schemata/700Tabellen belegt, ausschliesslichLineage. KeineDB/Migration, keineGateaufweichung.

## STUDIO-TEST-LISTEN-FINAL-20261113 — teilweise abgeschlossen, Codex Subagent test_migration_lists

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: groessere Listen-Testgruppe auf echte Studio-Runtime umstellen: neun Agrar-Dateien, betrieb/listen-uix und mask-listen-family-nav. Besitz diese Testdateien, neue gemeinsame Listenverhaltenstests/Fixtures, tests/test_frontend_native_list_fixtures.py und QA studio-test-listen-final-20261113.md. Enge bestaetigte Routingkorrektur packages/frontend-web/src/pages/zertifikate/liste.tsx erlaubt; app/core/screen_definitions_listen.py nur nach erneut belegtem Ziel und Lead-Abstimmung. Keine erfundene Kulturdetailroute. Abnahme: fachliche Navigation/Suche/Export/Aktionen/Rechte, echte Renderer und passende Schema-Fixtures; kein Quelltext-Mimikry und keine Funktionsluecke wegloeschen. Bestehende echte Funktionsluecken separat benennen, erforderliche Erweiterung Lead melden.
AI-Harness: Fachvertrag je Liste aus vorhandenen Wegen und bisherigen gueltigen Erwartungen; Architektur gemeinsame … (gekuerzt; Volltext unter STUDIO-TEST-LISTEN-FINAL-20261113 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-PYTHON-OTEL-20261114 — lokal abgenommen, Codex Subagent ci_dependency_audit

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: aktuelles pip-audit blockiert opentelemetry-api1.45.1 (CVE-2026-126360/GHSA-mf5v-w3w3-f6cg), Herstellerfix1.45.2. Besitz direkte Root-Requirements und nur erforderliche gekoppelte OTel-Pins/zugehoerige Constraints, gezielter Security-Vertrag und QA. Kein Ignore oder Gatebypass. Abnahme: Primaeradvisory und kompatible SDK-/Exporter-Kette, Aufloesung/Imports, ReDoS-Negativ- und validerTrace-Vertrag, aktueller Audit. Keine DB/Container.
AI-Harness: Fach-/Securityvertrag sichere TraceContext-Verarbeitung auch MCP-Metadaten; Architektur bestehende OTel-Instrumentierung, keine Paralleltelemetrie; Daten synthetische Tracewerte; Tests begrenzt auf betroffene Pakete plus Audit; Betrieb keine Vollbuilds/DB; Doku QA/Workboard/Handshake. Externes Gate: Security-Scan auf exaktem Commit.

## CI-STUDIO-PROJEKTIONEN-20261114 — lokal abgenommen, Codex Subagent test_migration_lists

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: drei konkrete rote Backend-Gates auf Main eb42a87fc korrigieren: screen_action_catalog (796/797), screen_list_routes Drift, test_identitaet_je_belegmaske fehlende neue Sortenmaske. Besitz services/ki-usability/app/data/screen_mask_actions.json, config/screen_list_routes.generated.json und tests/test_meridian_beleg_systemweit.py ausschliesslich kanonischer Identitaetseintrag agrar/saatgut/sorte=name. Keine Altlastbaseline erhoehen. Generatoren unveraendert ausser nachweislichem Fehler; passende Generator-/Identitaetstests gezielt ausfuehren.
AI-Harness: Fachvertrag reale Identitaet und aktuelle Kataloge; Architektur vorhandene Generatoren; Daten keine DB; Tests keine PG-/Devtoken-Testfaelle ausfuehren, nur reine Identitaets-/Katalogvertraege; Security keine Freigabe-/Scopeaenderung; Betrieb keine DB/Container/Builds; Doku QA und Lead-Handoff. Externes Gate: CI-Nachlauf, keine … (gekuerzt; Volltext unter CI-STUDIO-PROJEKTIONEN-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ACTION-MATRIX-NACHWEIS-20261114 — lokal abgenommen, Codex Subagent test_migration_workflows

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: Nutzerbefund action-matrix-report.md (32 Gaps/38 Aktionen) ehrlich integrieren: zwei green/vier partial sind nur YAML-Status, ohne Aktions-ID/Testfall/Run/SHA-Verknuepfung und mit schwachen/veralteten Tests. Besitz scripts/generate_action_matrix_report.py, generierter Bericht, neue gezielte Generatorvertraege und QA action-matrix-audit-20261114.md. Bestehende acht YAML-Gaps nicht gruenfaerben, keine API-/Browserabnahme vortaeuschen. Abnahme: deklarierte Statuszahlen deutlich von verifiziertem Laufnachweis trennen; Tags/Dateiexistenz duerfen kein bestandenes Ergebnis erzeugen. Nachweisbedarf/konkrete alte-Routen-/Fehlerakzeptanzbefunde dokumentieren; fehlerhafte/duplizierte/ungueltige Matrixeintraege nicht still als gruen behandeln. --check bleibt hart.
AI-Harness: Fachvertrag Nachweis fachlicher Wirkung statt Navigation/503; Architektur bestehende Matrix und Evidencekette, kein … (gekuerzt; Volltext unter ACTION-MATRIX-NACHWEIS-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-134-NACHLAUF-20261114 — lokal abgenommen, Codex Subagent ci_dependency_audit

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: konkrete roten Jobs von PR134/e733d8828 beheben (Backend, Frontend, Scanner-Reproduktion). Besitz zunaechst Analyse exakter Logs, danach nur durch Lead zugewiesene eindeutig betroffene Dateien, eigene Tests/QA. Keine Gates/Schwellen senken oder pauschale Wiederholung; bestandene Security-Audits erhalten. Abnahme gezielte Regression und exakter CI-Nachlauf. Keine DB/Container pro Test. Workboard/Integration Lead.

## STUDIO-TEILMENGEN-20261114 — lokal abgenommen, Codex Lead

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: bestehende DocFlow-Teilumwandlung sicher in der gemeinsamen Studio-Belegmaske bedienbar machen; Versions-/Idempotenz-/Rollen-/Mandantenvertrag erhalten. Dateibesitz app/core/beleg_maske_parent.py, app/services/docflow_belegaktionen.py und nur erforderliche vorhandene Docflow-Adapter/Schema/Runtimekomponenten nach Istpruefung, gezielte Tests, QA/Handbuch/Generatorprojektionen. Keine eigene Fachlogik oder neue Tabellen; kanonische DocflowConvertRequest verwenden. Abnahme: explizite Positionsmengen, negative Mengen/ueber Rest/fremde Position abgewiesen, keine unbeabsichtigte Volluebernahme, sichere Wiederholung und fachlicher Readback. Annahme: bestehende API-Umwandlung bleibt einziger Domain-Command; Browser-/OIDC-Nachweis separat bis real erbracht. Doku/Open-Gaps/Handshakes nachziehen.

CI-134-NACHLAUF Ergebnis: Security-Summary e733d8828 erfolgreich. Vollsuite nur ein echter … (gekuerzt; Volltext unter STUDIO-TEILMENGEN-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PROBE-DATENRECHTE-20261114 — lokal abgenommen, Codex Subagent test_migration_workflows

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: bestehende technische Datenrechte nach Schemaaufbau gezielt anwenden koennen, ohne clusterweite Rollen, Passwoerter, BYPASSRLS, Eigentum oder fremde Schemata zu veraendern. Besitz scripts/provision_db_roles.py, eigene enge Unit-/CLI-Vertraege und QA. Bestehende DML-/USAGE-Politik zentral wiederverwenden; explizite Schema-/Datrollenliste, Default Plan/optional Rollback, unbekannte/reservierte Namen ablehnen. Wartungsanwendung durch Lead ausschliesslich auf bestehendem valeo_probe nach Status-/Nutzungskontrolle, keine neue DB/Container, kein Reset/Tabellen-DDL. Nicht fuer Produktionsdaten verwenden.

## DOCFLOW-TEILMENGEN-SQL-20261114 — lokal abgenommen, Codex Lead

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: echte PostgreSQL-Wirkung der Studio-Teilumwandlung nachweisen: Optionsabruf, Vorschau, 4 aus10, Readback/Rest6, Replay, Versions-/Uebermengen-/Fremdpositions-/Mandantenfehler, keine Doppelwirkung. Besitz neue gezielte PostgreSQL-Testdatei, QA/Handshake/Open-Gaps und Workboard. Vorhandenen valeo_probe nur als valeo_agent nutzen, eigene synthetische Datensaetze in aeusserer Transaktion mit Savepoints und Rollback; keine Datenbankkopie, keine dauerhaften Testdaten, keine Migration/Reset. Fachkommandos und reale Rollen-/Tenantgrenzen beibehalten; SQL-/API-Abnahme getrennt von noch fehlender Browser-/OIDC-Abnahme ausweisen. Lokale Berechtigungsluecke nicht durch Fachtests als Superuser umgehen.

Nachlauf15.11: 82 gezielte No-DB-Consumer-/Rechte-/Improvement-Vertraege gruen, drei echte PG-Teilmengen-/Replay-/RLS-Faelle gruen ohneSkip. Pruefstand … (gekuerzt; Volltext unter DOCFLOW-TEILMENGEN-SQL-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## RLS-ALTTEST-BESTELLUNGEN-20261115 — reserviert, Codex Lead

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: genau2alteTestbestellungenmitLieferantenverweisineinenanderenMandanten blockierenregulaeresEinkauf-RLS. LesenderNachweis: 2Bestellkoepfe(Statusbestellt,Testmandant00000000-0000-0000-0000-000000000001)und3Positionen; bei11geprueftenBestell-ID-SpaltenkeineweiterenVerweise, einzigerFKzeigtvonPositionenzumKopf. AufgrundbestehenderUserfreigabeAlt-TestdatenentfernenstattMandantenzuerraten: vollstaendige lokaleSicherunggenaudieser5Zeilen, atomareUUID-/Status-/Tenant-/Referenzvorbedingungen, Reihenfolge3Positionen/2Koepfe, HashvergleichalleranderenZeilen. AbbruchbeiAbweichung, keineFremdschluessel-/RLS-/Rechteaenderung, keinpauschalerReset. NurvorhandenencrashendenBackendkurzfuerOperationsfensterstoppen/starten; keineanderenDienste/DB/Container. LeadDokumentationimInventoryOperationsnachlauf/Handshake, keinevertraulichenZeilendatennachGitHub.

INVENTORY-AISLE-DRIFT-20261115 und … (gekuerzt; Volltext unter RLS-ALTTEST-BESTELLUNGEN-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-CI-GESAMTBASIS-20261115 — reserviert, Codex Lead

Meilenstein M0 des freigegebenen Verkaufsprodukt-Fahrplans. Ziel: rote main-
Workflows Quality Gate/Sonar, CI/CD, E2E Full UAT und Runtime API Sweep konkret
auseinanderhalten und beheben. Besitz betroffene CI-/Evidenzvertraege und enge
Nachweistests, eigene QA/Handshake; Workboard-Bereinigung zunaechst nur eigene
nachweislich fertige Claims. Fremde Claude-Altclaims bleiben bei Claude. Kein
Gate senken, keine Baselineverschiebung oder Quellen aus Coverage ausblenden.
Der laufende PR137 muss erst auf dem gemeinsamen Dokumentationsstand abgenommen
werden. Weitere main-Merges bitte ueber den Integrationslead koordinieren,
damit Quellen nicht erneut waehrend einer Vollsuite fortgeschrieben werden.
Branches und einzelne Tests auf bestehenden eigenen Pruefstaenden bleiben frei.
Keine neuen Testdatenbanken/Container, keine fremden Prozesse abbrechen.

M0-CI-GESAMTBASIS-20261115 Erweiterung vor … (gekuerzt; Volltext unter M0-CI-GESAMTBASIS-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## BELEG-052-ALTSPEICHER-DROP-S5-20261117 — zur Abnahme, Claude Code (M1)

Owner: Claude Code. Stand: in Arbeit; PR nach Merge von S4. Meilenstein: M1 laut docs/roadmap/fahrplan-verkaufsprodukt.md.
Ziel: DocFlow ist der einzige Belegspeicher. Migration beleg_altspeicher_entfernen_20261117 entfernt die Sichten domain_crm.sales_orders/_items und die Tabellen der alten Speicher (Lieferschein, Quittung, Rechnung, Gutschrift, Bestellung, Auftrags-Ursprungsdaten) - Inhalt laut Nutzerentscheidung 10.11.2026 Testdaten; haelt an bei gebuchten Altrechnungen/-gutschriften bestehender Mandanten. Rueckweg legt die Speicher leer wieder an (DDL per pg_dump aus frischer DB, beleg_altspeicher_entfernen_20261117.sql).
Mit entfernt: ORM-Modelle (sales_invoice_models, EinkaufBestellung/-Position), Freigabe-Subjekte sales_credit_note und finance_sales_invoice (ohne Aufrufer), Demo-Seeds Verkauf/Logistik, Tabellenzuordnung, Tabellenkatalog (707 -> 696), Indizes in … (gekuerzt; Volltext unter BELEG-052-ALTSPEICHER-DROP-S5-20261117 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-ROHWARE-TENANT-20261115 — reserviert, Codex

Meilenstein M0/M2: vor Aktivierung der Rohware-Schemata ausschliesslich geprueften
Mandantenkontext in allen zehn Lese-/Schreibwegen durchsetzen. Aktuell optionaler
Querymandant bei Listen, payloadmandant bei Anlage und ungefilterte Einzelwege.
Dateibesitz app/api/v1/endpoints/rohware_schema.py, neuer enger Test
 tests/test_rohware_schema_tenant_contract.py, eigene QA; Lead besitzt Doku/Integration.
Keine Tabelle erfinden, keine Migration/DDL/DB/Docker, kein neuer Sicherheitskern;
bestehende Rollen und get_tenant_id nutzen. Existierende Fachregeln und berechnete
Werte erhalten; Fremdbeleg/-zeile wie nicht vorhanden, Payload kann Mandant nicht
ueberschreiben. Guards vor Lesen/Mutation, keine DB-Details in Antworten. Gegenproben
mit zwei isolierten Kontexten, verweigerten Mutationen und erhaltenem Zustand;
wo Datenbankgrenzen simuliert werden, ausdruecklich keine echte RLS-Abnahme … (gekuerzt; Volltext unter M0-ROHWARE-TENANT-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-SCHEMA-BUDGET-ROHWARE-20261115 — reserviert, Codex

Nutzerauftrag15.11: fehlende Tabellen und Routen ergaenzen. Strukturentscheidung:
Budgetplaene/-zeilen in domain_finance als tenantgebundene Tabellen einfuehren;
Konten referenzieren das fuehrende Journal domain_erp.chart_of_accounts, optionale
Kostenstellen domain_finance.kostenstellen. Rohware nutzt den vorhandenen
Stamm domain_shared.rohware_abrechnungsschemata, erweitert um Gueltigkeit,
Bearbeitungsstatus/Version und zugeordnete Formelpositionen, keinen zweiten
unabhaengigen Schema-Katalog. Vorhandene Gruppen-/Qualitaets-/Staffelverbraucher
erhalten; Gruppenzuordnung mandantensicher. Die bestehende Pfadabweichung
GET /rohware/gruppen/{gruppe_id}/schemata schliessen. Ein eigener Budget-
Positions-Leseweg nur wenn realer vorhandener Verbraucher ihn benoetigt.

Besitz Budget-Subagent: app/api/v1/endpoints/budget_planning.py, Migration
alembic/versions/budget_planning_schema_20261115.py … (gekuerzt; Volltext unter M0-SCHEMA-BUDGET-ROHWARE-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-ROHWARE-FORMEL-SAFETY-20261115 — reserviert, Codex

Vor Aktivierung neuer Tabellen gefunden: _eval_formula nutzt echtes eval mit
leerem builtins-Dict, aber ohne AST-Zugriffsbeschraenkung. Objektzugriffe bleiben
damit prinzipiell moeglich. Besitz Sicherheitsagent: neue reine begrenzte
Arithmetik app/services/rohware_formula.py, nur _eval_formula und Testrechnungs-
Eingabe-/Fehlerpfad in app/api/v1/endpoints/rohware_schema.py, neue enge
Formel-Sicherheitsvertraege und QA. Vorhandene gueltige Mathematik/Funktionen
erhalten; kein eval/compile, keine Attribute/Subscripts/Comprehensions/Lambdas/
Importe, begrenzte Formelgroesse/AST-Tiefe und nur endliche Zahlen. Ungueltige
Testrechnung darf keinen scheinbar gueltigen Gesamtpreis liefern.
Lead ersetzt zusaetzlich ausschliesslich konstante SQL-Identifier-Fstrings im
neuen Schemadienst durch gleichwertige Literalabfragen, statt Scanner-Ausnahmen
aufzunehmen. Keine … (gekuerzt; Volltext unter M0-ROHWARE-FORMEL-SAFETY-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-LOCAL-SCHEMA-ROLLOUT-20261116 — lokal abgenommen, Codex Lead; Preview-Integration offen

Ziel: abgenommenen main a5f60738a lokal bereitstellen. Besitz: bestehende
Backend-/Frontend-Container im Projekt valeo-neuro-erp, fuenf ausschliesslich
gemergte Migrationen in valeo_neuro_erp, eigene private Betriebsartefakte,
eigene QA/Handshake/Workboard. Keine fremden Dienste oder Testdatenbanken.
Abnahme: Sicherung mit validiertem Archiv, Quellen-/Rollen-/Aktivitaetspruefung,
transaktionale Rollback-Probe, kanonisches Alembic, gesunde bestehende Dienste
und lesende Auth-/Routenpruefung. Keine lokalen Fachtest-Schreibdaten und kein
Reset/Prune. Bei Fremdnutzung warten, bei Abweichung abbrechen. Quelle und alle
68 erfolgreichen PR-Pruefungen sind vor Ausfuehrung verifiziert; Review-Ausnahme
betraf nur die externe Review, kein Testgate. main/develop auf a5f60738a.

M0-LOCAL-SCHEMA-ROLLOUT-20261116 Erweiterung vor Edit: Nutzer meldet SSO Failed to fetch.
Lesend bestaetigt: … (gekuerzt; Volltext unter M0-LOCAL-SCHEMA-ROLLOUT-20261116 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## WORKSPACE-HOME-USABILITY-20261116 — lokal abgenommen, Codex Lead; GitHub-Integration offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerbefund: Start zeigt technische Diagnosen, doppelte operative Listen und
eine ueberladene Zusammenstellung. Ziel: ruhiger, rollenbezogener Einstieg
innerhalb des bestehenden Studio-/Meridian-Vertrags, keine Parallelseite.
Besitz: AdaptiveWorkspaceLayer, home-composition, AgrarChainWidget und zugehoerige
Projektionen/Tests, start-dashboard-Zusammenstellung, gemeinsame spezialisierte
Disposition-/Kompositionspraesentation und eng betroffene Tests; eigene QA,
Meridian-Doku und Handshake. Delegation nur mit getrennten Dateien.
Abnahme: keine rohen UUID-/Reasoncode-Diagnosen im Standardbild, fachliche
Navigation erhalten, operative Details bewusst oeffnen, keine Berechtigungen
erweitern oder Fehler als leere Daten tarnen. Gezielte Verhaltenstests, Typpruefung
und visuelle Hell-/Dunkelpruefung; nur ein Build zur lokalen Bereitstellung.
Keine DB-Schreibtests, neuen Container oder … (gekuerzt; Volltext unter WORKSPACE-HOME-USABILITY-20261116 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## GROUPED-APP-LAUNCHER-20261116 — lokal abgenommen, Codex Lead; GitHub-Integration offen

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerpraezisierung mit drei Bildern: Start ist primaer funktional gruppierter
App-/Masken-Launcher, kein Dashboard. Vorhandene Launchpad-Komponenten und
Navigations-/Studio-Kataloge weiterverwenden. Besitz: LaunchpadBoard,
launchpad-spaces, AdaptiveWorkspaceLayer, start-dashboard und eng betroffene
Tests/visueller Harness; eigene QA/Design-Doku/Handshake. Getrennte Delegation
Board versus Home-Integration. Abnahme: Symbolstarter nach Fachgruppen,
Direktnavigation, Suche, Personalisierung und Theme; keine Kennzahlen/Tafeln
auf dem Standardstart, bestehende operative Komposition getrennt erreichbar.
Keine Attrappen, Rechteerweiterung, neue Datenbank oder Container.

GROUPED-APP-LAUNCHER-20261116 implementiert: Nutzerbilder praezisieren Appstarter statt Dashboard. Default zeigt vorhandene Navigation als gruppierte Symbole und echte Maskenlinks mit Suche; keine operativen Dashboard-GETs. … (gekuerzt; Volltext unter GROUPED-APP-LAUNCHER-20261116 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CUSTOMER-MASTER-COMPLETENESS-20261117 — reserviert, Codex Lead

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: sichtbare Kunden-/Kundenkartenfelder gegen vorhandenes Feldregister und
Nutzerreferenz Kundenstammdaten Extraktion pruefen und vollstaendige native
Studio-Pflege mit Bank-/Zahlungs-/Steuerungsdaten wiederherstellen. Kein
Rueckbau auf handgemachte Maske, keine pauschale Freigabe interner Daten im
Kundenportal. Bestehende Modelle/Adapter nutzen, keine zweite Kundenquelle.
Besitz: betroffene kanonische CRM-ScreenDefinitions, Kundenfeldprojektionen
und deren vorhandene native Routen/Vertraege nach Inventar; eigene QA,
Feldparitaetsmatrix und Workboard/Handshake. Referenzchat/Anhang nur fuer
Feldnamen/Fachfunktionen, keine Echtdaten oder Originalscreens nach Git.
Vor Aenderungen an Persistenz/Schema Dateibesitz konkret nachtragen.
Abnahme: Bestandsfeldinventar, sichtbare/bedienbare Gruppen, echte Speicher-
und Wiederlesevertraege, Rollen-/Mandantengrenzen, passende Browserabnahme.

## RUNTIME-FIVE-503-20261117 — reserviert, Codex Lead

Ziel: fuenf noch offene Runtime503 aus M0-Nachlauf konkret zuordnen und
beheben; keine erfundenen Erfolgswerte oder gelockerten Fehler-Gates.
Zunaechst Diagnose vorhandener Nachweise ohne DB-Aenderung; Dateibesitz
vor jeweiliger Umsetzung konkretisieren. Keine neuen DB/Container.

MAIN-INTEGRATION abgeschlossen: PR151 nach vollstaendig gruener gemeinsamer
CI samt SonarCloud am 17.11.2026 nach main integriert. Main f9630be04,
Inhalt identisch zum abgenommenen Head14c2f81c5. Formale Codeowner-Sperre
mit vorhandener Nutzer-/Administratorfreigabe uebersteuert, Schutzregeln
unveraendert; keine technischen Gates umgangen. Separater main-Nachlauf
bleibt auf aktuellem Mergecommit zu beobachten.

RUNTIME-FIVE-503 Erweiterung vor Edit: runtime_503_audit besitzt ausschliesslich Dockerfile (echten Driftbericht im Backendimage verfuegbar machen), channels.py (korrekte Eingabevalidierung des … (gekuerzt; Volltext unter RUNTIME-FIVE-503-20261117 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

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
Dateibesitz: … (gekuerzt; Volltext unter M3-JOURNAL-SCHREIBER-20261119 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M3-STORNO-GEBUCHT-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3 (Integritaet Journal/Abschluss). PR #164.
Befund: FinanceTransactionService.reverse setzt das Original auf reversed und bucht die Gegenbuchung posted. Abschluss, UStVA, Bilanz/GuV/BWA, Kontenblatt, Kontenabfrage, Nebenbuch-Abstimmung (subsidiary_ledger), Bankabgleich und DATEV-Export zaehlten nur posted -> jeder Storno als negative Buchung (Entwicklungsdatenbank: drei Faelle).
Ergebnis: status IN ('posted', 'reversed') an allen Stellen; Ratsche und Datenbankprobe tests/test_journal_storno_gebucht.py.
Folgend (eigene PRs): #165 Schein-Fibu (public.offene_posten/buchungen/konten/anlagen) entfernt + Nebenbuch-Abstimmung echt; #167 Finanz-Altwege ohne Migration; #166 POS-Umsatzsteuer je Satz (auf #161).
Dateibesitz: bank_reconciliation.py, chart_of_accounts.py, financial_reports.py, subsidiary_ledger_reconciliation.py, finance/ustva.py, … (gekuerzt; Volltext unter M3-STORNO-GEBUCHT-20261123 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M3-FIBU-ALTSPEICHER-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3. PRs #165 (Schein-Fibu), #167 (Finanz-Altwege, gestapelt auf #165).
- PR #165: app/routers/fibu_router.py und public.offene_posten/buchungen/konten/anlagen entfernt (Buchen am Journal vorbei, Mahnstufe ohne Mahnung, Zahlungslauf ohne Zahlung); Nebenbuch-Abstimmung je Nebenbuch gegen Sammelkonto (SKR03 1400/1600) ueber posted+reversed; public.nebenbuch_abstimmungen erstmals per Migration mit RLS.
- PR #167: Wechselkurse, Buchungsschemata, Kostenstellen, Abschlusschecklisten, Intercompany in app/finance/router.py (Tabellen ohne Migration, DELETE Checkliste ohne Wirkung, zwei unerreichbare Wege) entfernt; fuehrend /exchange-rates, /booking-templates, /kostenrechnung, /closing-checklists. Ratsche tests/test_finance_modelle_frisch.py.
Dateibesitz: app/finance/router.py, models.py, schemas.py, steuerschluessel.py (DEBITORENKONTO), app/core/container_config.py, … (gekuerzt; Volltext unter M3-FIBU-ALTSPEICHER-20261123 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M2-FIBU-PLATZHALTERQUELLEN-20261123 — offen (M2)

Meilenstein: M2. Aus #165: Sieben Masken lasen ihre Liste aus dem entfernten Altweg /api/v1/fibu/anlagen bzw. /fibu/kreditoren, obwohl sie fachlich anderes zeigen (Bilanz und GuV zeigten Anlagen): fibu/atlas, fibu/bilanz, fibu/guv, fibu/monatswerte, fibu/sachkonto, fibu/sicherheiten, rezepte/editor. Gate C entfaellt dort ehrlich (studio_screen_versions.json); Eintraege stehen in config/mask_endpoint_altlast.json.
Ziel: Bilanz/GuV an /api/v1/financial-reports/balance-sheet bzw. /profit-loss mit passendem Berichts-Maskentyp (kein Listenmuster), Sachkonto an /chart-of-accounts, die uebrigen an ihren Fachweg anbinden oder entfernen. fibu/anlagen ist in #165 bereits an /finance/asset-accounting/assets angebunden.

## CUSTOMER-MASTER-PROFILE-UEBERNAHME-20261119 — zur Abnahme, Claude Code (M2, Codex-Pause)

Owner: Claude Code (uebernommen von Codex, PR #153, Codex ruht 19.-22.11.2026). Branch claude/uebernahme-kundenstamm-20261119.
Codex' Stand unveraendert uebernommen; dazu: main eingemergt; ADR in die Pflichtform gebracht (Status/Datum, Kontext, Entscheidung, Konsequenzen); Aktion stammdaten_pflegen als high mit Bestaetigung (Server verlangt Begruendung; aendert Bank/Steuer); Reiter-Vertrag auf die kanonischen partner_*-Gruppen; Zahlungsbedingung/Standardtour/Spediteur bis zum Lookup in unsupportedFields (keine Eingabe technischer Schluessel); USt-IdNr./EU-Betriebsnummer als fachliche Kennung freigegeben.
Mitbehoben, weil Codex' strengerer Feldvertrag (produktive OpenAPI statt Test-App) es aufdeckte: ueberdeckte GET /einkauf/anfragen(/{id}) in app/einkauf/router.py entfernt (die OpenAPI zeigte den toten untypisierten Weg).

## M2-MASKENFELDER-PRODUKTIV-20261119 — offen, Claude Code (M2)

Seit der Feldvertrag gegen die produktive OpenAPI prueft (PR #153): crm/betriebsprofil (vvvo_nr, ort, status fehlen in BetriebsProfil und in der Tabelle), crm/kontakt (position fehlt), finance/bank-stamm (Kopf liest die Nebenbuchabstimmung statt des Bankstamms). In config/mask_field_contract_altlast.json als Abweichung gefuehrt, darf nur schrumpfen. Dazu Lookups fuer Zahlungsbedingung, Standardtour, Spediteur im Kundenprofil.

## M3-KASSENABSCHLUSS-EIN-WEG-20261119 — zur Abnahme, Claude Code (M3, Codex-Pause)

Owner: Claude Code (Kasse ist sonst Codex' Bahn, FIN-CONTROL-001; Codex ruht 19.-22.11.2026). Meilenstein M3 (echter Kassen-/Tagesabschluss).
Ein Weg: POST /pos/tagesabschluss (fiskalischer Abschluss, Buchung ueber den Buchungsdienst) schreibt jetzt auch den Stand des Kassentags in domain_pos.pos_tagesabschluesse (Z-Bon zeigte nach echtem Abschluss "offen").
Entfernt: POST /kasse/tagesabschluss (meldete "gebucht" ohne Buchung), pos_tagesabschluss_actions (ueberdeckter POST, Statuswechsel, simulierte TSE-Signatur SIM-SIG) samt Dienst, UAT-Skript, Tests, Coverage-Baselines; ungenutzter Frontend-Hook useKasseTagesabschlussSubmit.
Offen: Maskenaktion "Tagesabschluss buchen" in kasse/tagesabschluss; Umsatzsteuer je Satz (nach S5-Merge, Migration vat_breakdown).

## M3-EIN-MAHNWEG-20261123 — zur Abnahme, Claude Code (M3)

Owner: Claude Code. Meilenstein: M3 ("Ein Mahnweg statt drei").
Befund: /dunning/process|run (eigene Stufen-/Gebuehrenlogik), /finance/mahnlauf/run (FinanceDunningService) und "Mahnstufe eskalieren" samt Maskenaktion open-items/{id}/actions/mahnen (eigener Verlauf domain_finance.finance_mahnstufen_audit, keine Mahnung, keine Stufe am Posten) liefen nebeneinander. Der Mahnlauf eskalierte bei jedem Lauf (zweimal am Tag = Stufe 2) und setzte ohne Mahnregeln erfundene Gebuehren 5/10/20 EUR an. POST /dunning legte Mahnungen an Regeln und Fristen vorbei an; PUT /dunning/{id}/paid zifferte den Posten ohne Zahlungsbuchung aus.
Ergebnis: FinanceDunningService.run_dunning ist der eine Weg (Auswahl Rechnung/Posten/Debitor, Stichtag, commit-Schalter); erneute Mahnung erst nach Ablauf der Frist der letzten Mahnung; hoechste Stufe mahnt nicht endlos; ohne Regeln 409; prozentuale Gebuehr und … (gekuerzt; Volltext unter M3-EIN-MAHNWEG-20261123 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))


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

## CUSTOMER-COMMUNITY-ISOLATION-20261117 — in Arbeit, Codex Lead
Ziel: bestaetigte mandantenuebergreifende Leser/Schreiber bei Partner-Gemeinschaftsmitgliedern schliessen: Community bleibt gemeinsamer Katalog, Mitglied muss eigenem Partner und URL-Community entsprechen; globale Katalogpflege mit vorhandener Adminrolle absichern. Besitzer profile_backend: app/services/business_partner_service.py nur Community-Mitglieder, app/api/v1/endpoints/business_partners.py nur Community-Katalog-/Mitgliedswege und entfallender globaler Partnerpruefer; neue kleine Hilfsmodule/Tests falls erforderlich, Quell-Godfile darf nicht wachsen. Lead besitzt QA/Handshakes/Inventare. Kein neues Tabellenmodell/DDL/DB/Container, gemeinsamer Probe nur abgestimmt und rollbackisoliert. PR153-CI laeuft unveraendert auf cd2644b92; neuer Sicherheits-Slice separat, kein Abbruch laufender gruener Nachweise.

CUSTOMER-COMMUNITY Zwischenabnahme: 9 Unit+1 PostgreSQL-Vertrag als valeo_agent
mit zwei Mandanten gruen; fremde Mitgliederdaten und falsche URL-Community
abgewiesen, erlaubte Wirkung nachgewiesen, alleszurueckgerollt. Angrenzende49
Partner-/Profil-/HTTP-Vertraege plus3 Metadatenvertraege gruen. Endpoint2704LOC,
Baseline nurgesenkt. Expliziter Kunden-Agentenvertrag kennzeichnet neue Bank-/
Steuer-/Kontakt-/Datenschutzfelder sensibel; keine Rechte durch Tool-Sichtbarkeit.
Quell- und Rechtekorrektur lokal fertig, generierte Artefakte/Integration folgen.

## M0-PROBE-SAFETY-20261123 — in Arbeit, Codex Lead
Ziel: vor_push standardmaessig lesend, explizit konfigurierte Testverbindung, Abbruch bei nicht bereitem Pruefstand vor Folgepruefungen. Keine impliziten Resets/Migrationen/Seeds/Rechtewechsel oder Klartext-Zugangsdefaults. Besitzer ci_failures_review: scripts/vor_push.py, tests/test_vor_push.py; Lead QA/Runbook/Handshakes. Effiziente Testauswahl/Blockgroesse und entfernte-Tabellen-Erkennung erhalten; Konfliktmarkierungen vor Push abweisen. Keine reale DB-Aktion bei Umsetzung/Unit-Tests; Wartung separat koordiniert.

M0-PROBE-SAFETY Dateibesitzpraezisierung23.11: Lead gleicht CLAUDE.md (Abschnitt vor jedem Push), Pruefstand-Runbook und eigene QA mit dem lesenden Vor-Push-Vertrag ab. Keine Aenderung an Claudes laufenden Worktrees oder Datenbanken.

23.11 konsolidiert: 75 gezielte Vertraege,12 ehemalige CI-/Register-/CLI-/
Studio-/Async-Vertraege und172 Referenz-Lesemodellfaelle gruen. Kein pauschaler
Gesamt-CI-Erfolg behauptet.143 Katalogattribute/141 sichtbare/99 editierbare
Profilfelder nach PR160; technische Lookups bleiben offen, Bankpflege high
und agentengesperrt. Vor-Push-Ressourcenschutz27 isolierte Tests gruen,
expliziter Volltestmodus ohne Wartung. Probe hat3 fremde agent:vor_push-
Sitzungen; keine Fachtests/DDL/Resets durch Root. Claudes PR160/161-Integration
bleibt bei Claude; eigener Zweig ergaenzt Mitgliedschafts- und Ressourcenschutz.

## M0-EFFECT-REDOS-20261123 — lokal abgenommen, Codex Lead
Befund GitHubDependabot710/GHSA-7589-6fvf-x4pw: effect3.21.3 im pnpm-Lock ueber @prisma/config6.19.0, behoben ab3.22.1. Besitzer Lead: package.json nur effect-Override, pnpm-lock.yaml nur gezielte Aufloesung, eigener enger Sicherheitsnachweis/QA/Handshake. Erst Pfad/Version/Integritaet pruefen; keine fremden node_modules, DB/Container oder generellen Paketupdates; keine Ausnahme/Schwellenlockerung.

23.11 Effect: exakt3.22.1, eingefrorener Lock-Check36 Workspaces und isolierter Integritaets-/ReDoS-Verhaltenstest bestanden. Keine DB-/Docker-/fremde Installationsaenderung. QA und Handshake effect-redos-20261123; main-Integration/Sicherheitsnachlauf offen.

## M0-CONSOLIDATED-CI-20261123 — in Arbeit, Codex Lead
Ziel: aktualisierten Kundenstamm-PR160 mit eigenem Mandanten-/Vor-Push-/Effect-Schutz konsolidieren, engen Integrationsdiff pruefen, einen PR-CI-Nachlauf starten. Dateibesitz: eigene Integrationscommits, QA/Handshake/Workboard; Claudes PR161 unveraendert. Keine DB-Wartung, keine doppelten Volltests. Abnahme: finaler Head im PR nachvollziehbar, CI-Ergebnis ehrlich je Gate, keine roten Checks umgehen.

M0 konsolidiert23.11: PR160-Head9b27b57d9 integriert,36 gezielte Tests gruen, keine fachliche Aenderung im Integrationsdiff. Effect ist Ursache der neuen Dependency-Rotlaeufe; Backend-Evidence bleibt absichtlich an erfolgreiches Gesamtgate gebunden. QA m0-consolidated-ci-20261123; neuer PR-Nachlauf folgt, keine Gesamtfreigabe.

## M0-ZAP-WORKSPACE-20261123 — in Arbeit, Codex Lead
Ziel: belegten ZAP-Arbeitsverzeichnisfehler in CI beheben (PR160 Job137506796501 Permission denied /zap/wrk/zap.yaml), ohne Gate-Absenkung. Besitzer Codex: .github/workflows/ci.yml nur ZAP-Schritte, enger Workflowvertrag, QA/Handshake. Dediziertes beschreibbares Scannerverzeichnis statt Repository-Schreibfreigabe, fehlender/ungueltiger Bericht und Scannerfehler bleiben blockierend. Keine DB/Docker-Lokalbauten; gezielte Tests ohne Dienste.

ZAP23.11: dedizierter Mount statt Checkout-Schreibfreigabe, strenger Status-/Berichtsvertrag, Bericht bei Fehler hochgeladen;12 Mock-Verhaltenstests bestanden6,95s. Keine DB/Docker-Lokaltests. QA/Handshake nachgezogen; echte neue CI-Abnahme offen.

## M5-IMAGE-DRIFT-EVIDENCE-20261123 — in Arbeit, Codex Lead
Ziel: offenen RUNTIME-FIVE-503-Imagebericht aus vollstaendigen Buildquellen erzeugen und nur JSON in produktives Backendimage uebernehmen. Besitzer Lead: Dockerfile.backend (neue leichte Berichtsstufe), Dockerfile.backend.dockerignore (Root-Regeln plus benoetigte Markdown-Doku), enger Buildquellenvertrag und Docker-Smoke-Validierung in quality-gate.yml, QA/Runbook. Keine unvollstaendige Doku, keine lokalen Artefakte/Geheimnisse kopieren, keine Gate-Absenkung. Buildkontext-Erweiterung nur backend-spezifisch; keine konkurrierenden lokalen Builds/DB-Sitzungen.

M5 Image23.11: vollstaendiger Buildquellenvergleich identisch; permanente kleine Quellketten-/Ignore-/Schema-Paketvertraege4/4 in1,77s. Docker Smoke erweitert um echte Ausschlussmarker und Bericht im Laufzeitimage. Keine lokale DB/Buildlast. QA backend-image-drift-evidence-20261123; CI-/Bereitstellungsabnahme noch offen.

## M2-SERVICE-ENTRY-SOURCE-20261123 — in Arbeit, Codex Lead
Ziel: bestaetigten Anfrage-Platzhalter der nativen Leistungsnachweisliste durch bestehenden tenantgebundenen SES-Listenvertrag samt echten Fachspalten ersetzen. Besitzer Lead: nur build_einkauf_service_entry_sheets_screen_definition in screen_definitions_domain_batch15.py, enger Definition-/Listen-/Tenantvertrag, abgeleitete Artefakte/QA. Keine Freigabe oder sichere Schreibparitaet behaupten; bestehende SES-Create/Patch-Vertragsluecken getrennt fortfuehren. Kein neues Fachmodell, keine DB/Container/Handmade-Seite; keine Aenderung an Claudes Finance/Kundenclaims.

M2-SERVICE-ENTRY Dateibesitzpraezisierung vor Edit: Lead besitzt zusaetzlich typisierten SES-Lesevertrag in compat_schemas.py und GET-Bindung in compat.py; Subagent ausschliesslich nativen Builder+neuen Verhaltenstest. Kein konkurrierender Edit an Schreibwegen. OpenAPI soll die tatsaechlichen Fachspalten statt extra=allow ohne Feldvertrag beschreiben.

Leistungsnachweis-Leseweg umgesetzt. Gezielter Vertrag prueft Statusfilter, Mandantentrennung am Repository-Aufruf, Felder und typisierte Antwort. Quelle auf 1.000 Datensaetze begrenzt. Browserabnahme und Studio-Schreibwege offen.

## M0-PR163-SONAR - reserviert, Codex Lead
Sonar auf dfabfb63c: 75,6 Prozent neue Coverage und Wartbarkeit B. Besitz: Community-Routen/Tests, gezielte weitere Befunde und OpenAPI. Kanalzweig bleibt getrennt; keine Gate-Absenkung.

PR163-Sonar: 14 nicht abgedeckte neue Zeilen in Community-Routen ermittelt. Sechs HTTP-Fehlerfaelle und vertrauenswuerdige Mandantweitergabe neu getestet. 16 gezielte Tests bestanden. Fehlercodes dokumentiert, doppelte Meldung zentralisiert, Testassertionen getrennt, OpenAPI und Studio-Artefakte erzeugt. Gatebewertung auf neuem Head offen.

PR163 auf main 602394bd9 nachgezogen. Abdeckung war im Nachlauf gruen; einziger offener Sonar-Befund S1192 zum Filterhinweis im Maskenbatch zentralisiert. 43 gezielte Tests und Godfile-Pruefung gruen; OpenAPI und Studio-/Handbuch-Artefakte synchron. Neue Gesamt-CI und Review offen.

## M2-NAVIGATION-CONTRACTS - reserviert, Codex Lead
Besitz: reine vorhandene DMS- und Duengemittel-Navigationen in den kanonischen Maskendefinitionen und deren erzeugte Register. Nur bereits verdrahtete UI-Aktionen deklarieren; Funktionsumfang und Ratschenabnahme pruefen.

M2-NAVIGATION-CONTRACTS: DMS-Vorschau und Artikelnavigation sowie Duengemittel-Quellbeleg als bestehende lokale Effekte deklariert. Inventar auf Basis 602394bd9 gruen: genau drei undeclarierte Eintraege entfallen, 292 -> 289. Andere Listen unveraendert. Studio-Katalog synchron; kein neuer Serverbefehl. Browserabnahme offen.
M2-NAVIGATION-CONTRACTS: Besitz erweitert auf vorhandene Quellspruenge in Dokumentenruecklauf, Produktionsleitstand, Chargenbearbeitung, Inventurnebenlaeufen, Fremdware und Rechnungstapel.

M2-NAVIGATION-CONTRACTS: sieben vorhandene Quellspruenge deklariert, Inventar gruen 289 -> 282. Uebrige Ratschen unveraendert. GitHub-/Browserabnahme offen. PR163 inzwischen konfliktbehaftet und Sonar weiterhin rot; separat an aktuellen main-Stand angleichen.

## M2-HARVEST-INSPECT - reserviert, Codex Lead
Besitz: inspect_rule in der Ernte-Regeldefinition und generierte Register. Vorhandene Zeilenauswahl als lokale Aktion freistellen und Ratsche pruefen.

M2-HARVEST-INSPECT: vorhandene Regelwahl als lokale Aktion load_row deklariert. Sie verwendet bereits geladene Regelzeilen und denselben Handler wie die Zeilenauswahl. Zwei Fachvertraege gruen, Inventar 18 -> 17 nicht verfuegbare Aktionen, uebrige Ratschen unveraendert. Browserabnahme offen.

## M2-TOUR-NAVIGATION - reserviert, Codex

Ziel: Disposition und Beladung als bestehende lokale Navigation deklarieren. Dateibesitz: Tour-Definition und daraus erzeugte Inventare. Abnahme: beide Zielrouten und genaue Ratschen-Differenz. Browsernachweis offen.

M2-TOUR-NAVIGATION umgesetzt: Dispo-Arbeitsraum und Beladung verwenden den vorhandenen Browser-Handler. Python-Definition, Frontend-Fallback und Versionenkatalog sind synchron. Mit der Regelinspektion sinken die nicht verfuegbaren Aktionen von 18 auf 15. Browserabnahme offen.

## M2-FEED-NAVIGATION - reserviert, Codex

Ziel: drei bestehende Navigationen der Fuetterungsberatung deklarieren. Dateibesitz: ScreenDefinitions der Fuetterungsberatung und erzeugter Versionskatalog. Abnahme: vorhandene Zielrouten, unveraenderte Rollen und Inventar.

M2-FEED-NAVIGATION umgesetzt: Bestandsliste und mobile Fuetterungsdokumentation sind in drei Aktionen als Browser-Navigation deklariert. Zielrouten und vorhandene Handler abgeglichen. Geprueft: Studio-Inventar 292 -> 289 auf diesem Zweig, 15 nicht verfuegbare Aktionen. Browserabnahme offen.

## M2-LOCAL-PRINT - reserviert, Codex

Ziel: vorhandenen Browserdruck fuer Fuetterungsplan, Fremdware, Inventur und Abfrage-Center deklarieren. Dateibesitz: ScreenDefinitions und erzeugte Inventare. Abnahme: Handlerabgleich und Studio-Ratsche.

M2-LOCAL-PRINT umgesetzt. Alle vier UI-Handler oeffnen den Browserdruck; es entsteht kein Server-Command. Studio-Ratsche 289 -> 285 undeklarierte Aktionen. Versionskatalog synchron, Katalog der Agentenwerkzeuge unveraendert. Die vorherige Fuetterungsnavigation ist mit sieben Definitionstests abgenommen.

## M2-WORKSPACE-PRODUCTION-NAV - reserviert, Codex

Ziel: bestehende Navigation zur Druckmaske und zum zuletzt geoeffneten Dokument deklarieren. Dateibesitz: zugehoerige ScreenDefinitions. Abnahme: Handler, Zielroute, Inventar.

M2-WORKSPACE-PRODUCTION-NAV umgesetzt. Druckaktion fuehrt zur vorhandenen Druckmaske; Dokumentaktion nutzt den vorhandenen Link der eigenen Historie. Studio-Inventar 285 -> 283. Browserabnahme offen.

## M2-PRUEFKORB-NAV - reserviert, Codex

Ziel: vorhandenen Belegsprung deklarieren. Dateibesitz: Definition des Pruefkorbs und abgeleiteter Versionskatalog. Abnahme: serverseitige Belegroute, bestehender UI-Handler und Studio-Inventar.

M2-PRUEFKORB-NAV umgesetzt: Zum Beleg nutzt die serverseitig abgeleitete Belegroute. Drei gezielte Maskenvertraege bestanden, Studio-Inventar 283 -> 282 auf diesem Zweig. Browserabnahme offen.

## M2-ADMIN-BRANCHES-RUNTIME - reserviert, Codex

Befund: /admin/branches hat keinen ID-Parameter und mountet ausschliesslich MadeByStudioDetailRuntimeWire. Deshalb endet der normale Einstieg vor dem Datenabruf bei der Datensatzauswahl. Die Detaildefinition erwartet bezeichnung/status, die vorhandene mandantengebundene Branch-API liefert branch_number/name/is_active. Folgeauftrag: Listenquelle am Einstieg anbinden, Auswahl und typgerechte Details belegen. Bearbeiten erst mit passendem Feldschema, bestehender Admin-Autorisierung und einem registrierten Kommando anbinden; ein Deklarationswechsel allein behebt den Laufzeitfehler nicht.

Listeneinstieg umgesetzt: /admin/branches liest den vorhandenen mandantengebundenen Listenvertrag und zeigt Nummer, Name und Aktivstatus. Regressionstest und Studio-Inventar gruen. Die unwirksame Bearbeitungsdeklaration wurde entfernt; typisierte Detailansicht und Rollen-/Command-Anbindung der Bearbeitung sowie Browserabnahme bleiben offen.

Detailansicht umgesetzt: Aus der Niederlassungsliste zur Studio-Objektseite. Die Ansicht liest den vorhandenen mandantengebundenen Detailvertrag und zeigt Nummer, Namen, Aktivstatus und Zeitstempel. Zwei Vertragspruefungen sowie Studio-Gates A/B/C/E gruen. Bearbeitung und Browserabnahme offen.

Schreibvertrag vorbereitet: Adressen werden beim Anlegen und Aendern als echtes JSON gebunden, einschliesslich Apostroph, Boolean und null. SQLAlchemy-Bindung und bestehende Lesemaske mit vier gezielten Tests geprueft. Freigabe der Studio-Bearbeitung steht aus.

PostgreSQL-Abnahme bestanden: Auf valeo_probe (mahnstufen_verlauf_entfernen_20261123) wurden Anlegen, Aendern und erneutes Lesen einer JSONB-Adresse geprueft. Der Test legt seinen eigenen Mandantendatensatz fuer den Fremdschluessel in derselben Transaktion an und rollt beide Datensaetze zurueck. Drei Tests bestanden.

Niederlassungs-Update liefert die in derselben SQL-Anweisung geaenderte Zeile zurueck. Der Mandantenfilter bleibt Teil des Updates. Das vermeidet zwei Leseabfragen und eine konkurrierende Neulesung nach dem Commit. Drei gezielte Tests auf valeo_probe bestanden; Studio-Schreibbindung weiter offen.

Versionsschutz fuer Niederlassungen: REST liefert eine aus updated_at abgeleitete ganzzahlige Version und akzeptiert expected_version. Abgleich im mandantengebundenen UPDATE, bei veraltetem Stand 409. Bestehende PUT-Aufrufe ohne Version bleiben kompatibel. OpenAPI nachgezogen, fuenf Tests inklusive Konfliktnachweis auf valeo_probe bestanden. Die verpflichtend versionsgebundene Studio-/CLI-/MCP-Aktion bleibt offen.

Umbenennen in der Studio-Detailmaske umgesetzt. Der Admin-Endpunkt verwendet den bestehenden mandantengebundenen Versionsschutz sowie die gemeinsame Laufzeit fuer Trockenlauf, Idempotenz, Audit und Outbox. CLI-Register erzeugt; MCP klassifiziert die Aktion als gesperrt. Sechs Tests inklusive PostgreSQL-Trockenlauf, Ausfuehrung und Replay sowie Studio-Inventar gruen. Browser und MCP-Freigabe bleiben offen.

CLI-Vertrag belegt: Die Kommandozeile verwendet die echte Studio-Definition und sendet Version, Auditgrund und Idempotenzschluessel an den Umbenennungs-Endpunkt. Der Test prueft den HTTP-Aufruf gegen das Backend-Schema mit simuliertem Transport. Ein Agent wird dabei vor dem Schreibaufruf abgewiesen. Browserabnahme offen.

HTTP-Abnahme im ASGI-Test: Admin-Rolle, Pflichtversion, Idempotenz und Auditgrund geprueft. Fehlender Auditgrund wird vor der Ausfuehrung mit 422 abgewiesen; der Trockenlauf funktioniert ohne Schreibmetadaten. Sieben Tests gruen. Laufender Docker-Dienst: /api/v1/openapi.json antwortete nicht innerhalb von 30 Sekunden, Auslieferungsstand und Browserabnahme sind damit offen.

Browserabnahme konkret eingegrenzt: Lokales Backend-Image accepted-a5f60738a und Frontend-Image portal-3b750ff68 melden healthy. Die serverseitige Umbenennung fehlt im laufenden Backend nachweislich. Fuer die Sichtpruefung ist ein gemeinsam aus demselben freigegebenen Stand gebautes Frontend und Backend erforderlich. PR #179 (21cf2416f) wartet auf CI und Pflichtreview.

Frontend-Abnahme auf Komponentenebene: Umbenennen ueber echten Eingabedialog, Vorbelegung, Trockenlauf, Vorschau und Begründigung. Der Ausfuehrungsaufruf sendet nur Name, gelesene Version und Auditgrund. Ein neuer und 17 angrenzende Vitest-Faelle gruen. Reale Browserabnahme bleibt offen.

## M2-READVIEW-IMPORT - reserviert, Codex

Ziel: direkten Rueckimport des Lese-Dialogs in das Mask-Builder-Paket aufloesen. Dateibesitz: ReadViewDialog.tsx. Abnahme: bestehender Test des Lese-Dialogs.

Lese-Dialog importiert Renderer und Laufzeit direkt. 13 Vitest-Faelle bestanden. Weitere Rueckimporte und Auswirkungen auf die Rollup-Warnungen sind offen.

Folgeschritt M2-READVIEW-IMPORT: direkter Import in UniversalNativeDetailPage und UniversalNativeCockpitPage; betroffene Vitest-Mocks auf dieselben Module umstellen.
## M3-LAGERGELD-RECHNUNG-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Lagergeld als Ausgangsrechnung). Der Lagergeld-Lauf stand auf "posted" ohne Rechnung, Erloes oder offenen Posten. Neu: POST /api/v1/inventory/storage-fees/runs/{run_id}/rechnungen legt je Einlagerer einen DocFlow-Rechnungsentwurf (sales_invoice, Quelle lagergeld) mit einer Position je Lagergeld-Zeile an; Verkaufs-Steuerschluessel ausdruecklich (keine Vorgabe), wiederholbar ohne Doppel. Freigabe und Buchung ueber die Belegmaske.
Dateibesitz: app/services/lagergeld_rechnung.py, app/domains/inventory/api/storage_fees.py, tests/test_lagergeld_rechnung.py.

M2-READVIEW-IMPORT: Detail- und Cockpit-Maske verwenden direkte Modulimporte. Die 77 Mask-Builder-Testdateien sind mit 562 Tests gruen. main b881f45da integriert, beide Workboard-Eintraege erhalten, OpenAPI-Drift-Check gruen.

## M0-I18NEXT-DEPENDENCY - reserviert, Codex

Ziel: Auditbefund GHSA-6jcc-5g8w-32mx durch korrigierte i18next-Version schliessen. Dateibesitz: Frontend-Paket, pnpm-Lock und Migrationsnachweis. Abnahme: Installations- und i18n-Vertrag.

GHSA-6jcc-5g8w-32mx behoben: i18next 26.3.4 im Frontend und Lockfile. Frozen-Lockfile-Installation, produktives Node-Audit (0 Befunde), TypeScript und zehn Frontend-Tests bestanden. GitHub-Nachlauf offen.

Nachweis fuer den Major-Wechsel: Echter i18next-Laufzeittest mit Deutsch, Englisch und Spanisch inklusive Speicherung der Sprachauswahl. 19 Vitest-Faelle inklusive Bestellvorschlag und Prozessstudio bestanden.

## M0-KI-ROUTER-DUPLIKAT - reserviert, Codex

Ziel: zweiten Mount desselben KI-Usability-Routers unter /api/v1 entfernen. Dateibesitz: KI-Mount in main.py und generierte API-Doku. Abnahme: bestehende Pfade bleiben erhalten, doppelte OpenAPI-Operationen der KI entfallen.

Doppelten KI-Usability-Mount entfernt. 4.052 HTTP-Operationen behalten unveraenderte Methoden, Pfade und IDs. OpenAPI zeigt nun die Bearer-Pflicht der beiden Aktionsabfragen. Drei KI-Duplikatwarnungen entfallen, acht POS-/Reporting-/CRM-Warnungen bleiben separat offen.

## M0-POS-REPORTS-ROUTER-DUPLIKATE - reserviert, Codex

Ziel: zwei verdeckte Platzhalter fuer Zahlarten und Berichtsexport entfernen. Dateibesitz: deren Routendeklarationen und OpenAPI. Abnahme: fuehrende Handler und Pfade bleiben erhalten.

Verdeckten statischen Zahlarten-Handler und leeren Berichtsexport entfernt. OpenAPI beschreibt jetzt die bereits wirksamen Handler. Abgleich: 3.221 Pfade, unveraenderte Methoden und Operation-IDs; nur die beiden erwarteten GET-Vertraege geaendert. Sechs CRM-Duplikatwarnungen offen.

## M0-CRM-ROUTER-DUPLIKATE - reserviert, Codex

Ziel: sechs ueberschattete CRM-Registrierungen entfernen. Dateibesitz: betroffene Dekoratoren in app/crm/router.py, API-Artefakte. Abnahme: alle HTTP-Pfade und IDs bleiben erhalten, OpenAPI beschreibt die zuerst registrierten Handler.

Sechs ueberschattete CRM-Registrierungen entfernt. OpenAPI ohne Duplikatwarnungen erzeugt. 3.221 Pfade, Methoden und IDs erhalten. Das Endpoint-Inventar zur Entfernung des Reporting-Stubs nachgezogen.
## M0-I18NEXT-GHSA-6JCC-20261123 — in arbeit, Cursor (M0)
Meilenstein: M0 (main ohne rote Laeufe). Owner: Cursor.
Befund: Advisory GHSA-6jcc-5g8w-32mx (i18next deepExtend, DoS, moderate, veroeffentlicht 23.11.2026 20:53 UTC) sperrt den Node-Dependency-Gate aller PRs (i18next 25.5.3, behoben ab 26.3.4).
Ziel: Herstellerfix statt Backport (ADR-080): i18next auf ^26.3.4 im Frontend, Lockfile; react-i18next 16 erlaubt i18next >= 25.10.9. Code nutzt keine in 26.0.0 entfernte Option (initImmediate, interpolation.format, simplifyPluralSuffix).
Dateibesitz: packages/frontend-web/package.json (nur i18next), pnpm-lock.yaml, QA docs/quality-assurance/i18next-ghsa-6jcc-20261123.md.
Abnahme: Dependency Scan, Python and Node Dependency Audit, Frontend-Tests und -Build gruen.

main 4859a973d integriert. Dessen i18next-Aufloesung 26.7.2 uebernommen; Frozen-Lockfile-Installation und echter Sprachwechseltest gruen.

Review PR 179: Rollenzuordnung aus dem Endpunkt erzeugt (admin erforderlich), HTTP prueft jetzt menschliche Identitaet entsprechend CLI und Studio. 10 HTTP-Tests, 17 Frontend-Rollentests sowie 11 Registrierungs- und OpenAPI-Vertraege bestanden. GitHub-Pflichtreview braucht eine berechtigte Kennung ausserhalb der PR-Autorenschaft.

## M2-ADMIN-USERS-LIST - reserviert, Codex

Ziel: /admin/users mit der bestehenden Studio-Benutzerliste verdrahten; keine zweite fachliche Liste. Dateibesitz: beide Definitionen, Routeneinstieg und abgeleitete Artefakte. Abnahme: gleiche Spalten, Datenquelle und Listenlaufzeit.

/admin/users verwendet denselben Studio-Listenbuilder und denselben geschuetzten Lese-Endpunkt wie /admin/benutzer. Unwirksame Bearbeitungsdeklaration entfiel. Zwei Regressionstests und Studio-Gates A/B/C/E gruen; 280 undeklarierte Aktionen auf diesem Zweig. Browserabnahme offen.

## M2-ADMIN-TENANTS-LIST - reserviert, Codex

Ziel: Mandanteneinstieg als Studio-Liste ueber den kanonischen, serverseitig autorisierten Leseweg. Dateibesitz: ScreenDefinition, Einstieg und erzeugte Kataloge. Abnahme: Felder und paginierter GET-Vertrag.

Mandanteneinstieg als Studio-Liste umgesetzt. Der bestehende Lifecycle-Dienst bestimmt weiterhin den sichtbaren Verwaltungsbereich. Die Liste zeigt Name, Domain und Aktivstatus und verwendet die gemeinsame Projektion fuer Pagination. Drei Vertragspruefungen und Studio-Inventar gruen. Browserabnahme und Lifecycle-Aktionen in Studio offen.

## M0-L3-ARCHITECTURE-CI - reserviert, Codex

Ziel: Architekturindex nach aktuellen Routen abgleichen und den beschaedigten Vorspann der L3-Zuordnung entfernen. Abnahme: CI-Validatoren.

## M3-BESTANDSBEWERTUNG-BUCHUNG-20261124 — zur Abnahme, Claude Code (M3)
Meilenstein: M3 (Bestandsbewertung Schnitt 2, gestapelt auf PR #184). Bestandskorrektur, Schwund, MHD-Abschreibung und Inventurdifferenzen erzeugen einen Buchungsentwurf (draft) zum gleitenden Durchschnitt: Zugang Soll Bestand an Gegenkonto Zugang, Abgang Soll Gegenkonto Abgang an Bestand, Konten nur aus domain_einkauf.lager_kontenzuordnung (keine Ersatzkonten). Gebucht wird ueber den Freigabeweg des Hauptbuchs (APPROVAL-001). Fehlt Bewertung oder Zuordnung: Bestand operativ gebucht, Luecke gemeldet (melde_fehlende_bewertung). Fix: positive adjustment zaehlte im Durchschnitt als Abgang.
Befund: Advisory GHSA-6jcc-5g8w-32mx (i18next deepExtend, DoS, moderate, veroeffentlicht 23.11.2026 20:53 UTC) sperrte den Node-Dependency-Gate aller PRs (i18next 25.5.3, behoben ab 26.3.4).
Ergebnis: Herstellerfix (ADR-080) — i18next ^26.3.4, Lock 26.7.2; gemergt als #183 (4859a973d).

## M0-VOR-PUSH-SPERRE-20261124 — zur Abnahme, Claude Code (M0)
Meilenstein: M0. scripts/vor_push.py nimmt selbst die Pruefstand-Sperre (%TEMP%/valeo_vor_push.lock, PID-Pruefung, verwaiste Sperre wird uebernommen, Frist 45 min). Bisher sperrte nur der Claude-Code-Hook; eine Sitzung, die vor_push direkt aufrief, baute valeo_probe mitten in fremden Laeufen neu auf. Der Hook setzt VALEO_PRUEFSTAND_SPERRE=gehalten (keine Doppelsperre). Gilt damit fuer Claude, Cursor und Codex, sobald sie scripts/vor_push.py aus main nutzen.

## M0-E2E-FULL-UAT-20261123 — in arbeit, Cursor (M0)
Meilenstein: M0 (main ohne rote Laeufe). Owner: Cursor. Abgegrenzter Teil aus M0-CI-GESAMTBASIS-20261115 (Codex); Sonar-Abdeckung und Runtime API Sweep bleiben bei Codex. Handshake: docs/agent-ops/handshakes/cursor-an-codex-m0-e2e-full-uat-20261123.md.
Befund (Lauf 45156197226, main bbe18fb8f): alle 21 roten @full-Tests (CRM 360 16, Zahlungsabgleich 3, POS-Fiskalisierung 2) stehen auf der SSO-Anmeldeseite. .github/workflows/e2e-full.yml startet weder Test-Keycloak noch Postgres/Redis, installiert keine Python-Abhaengigkeiten und migriert nicht; seit dem Wegfall des Dev-Tokens (12.10.2026) ist der Lauf deshalb unangemeldet. Workflow rot seit mindestens 09.11.2026.
Ziel: Full-UAT-Workflow wie e2e-critical.yml mit echter Anmeldung (scripts/ci/e2e_keycloak.sh), Datenbank und Backend; Browser-Specs mit echter Sitzung; danach echte Fachfehler einzeln beheben. Keine Gates senken, keine Tests entschaerfen oder ueberspringen.
Dateibesitz: .github/workflows/e2e-full.yml, playwright.config.ts (nur Projekt full), playwright.anmeldung.mjs (Browser-Sitzung als storageState), .gitignore (nur playwright/.auth/), playwright-tests/helpers/anmeldung.ts, playwright-tests/specs/crm/crm360-*.spec.ts, playwright-tests/specs/finance/payment-matching.spec.ts, playwright-tests/specs/pos/fiscalization-admin.spec.ts, QA docs/quality-assurance/m0-e2e-full-uat-20261123.md.
Abnahme: workflow_dispatch von e2e-full.yml auf dem Branch gruen; danach naechtlicher Lauf auf main gruen.
Stand 23.11.2026: Anmeldung und Stack laufen (Lauf 45173550757). Restliche Fehlschlaege pruefen Funktionen der Altmasken, die in den Studio-Masken fehlen. Nutzerentscheid 23.11.2026: Specs auf die heutigen Masken umschreiben; Tests fuer fehlende Funktionen bleiben als test.fixme mit Luecken-ID stehen und werden mit Schliessen der Luecke wieder scharf. Zahlungsabgleich: Import und Saldenvergleich echt geprueft, Zuordnung -> M3-BANK-ZUORDNUNG-UI. POS: Tagesabschluss -> M3-KASSENABSCHLUSS-EIN-WEG-20261119 (offen: Maskenaktion). CRM: crm360-model-based und crm360-revenue-handover (gemockte KIM-API gegen das entfallene Cockpit #crm-main-viewport) ersetzt durch crm360-kundenakte.spec.ts gegen den echten Stack (Neuanlage, Register, Bearbeiten, Aktivitaet samt Pflichtfeldfehler); fehlende Cockpit-Funktionen -> M4-CRM-KUNDENAKTE-PARITAET. Zusaetzlicher Dateibesitz: playwright-tests/specs/crm/crm360-*.ts, playwright-tests/helpers/interactionGuard.ts (nur expectCrm360RoundTrip entfernt).
Fachfehler aus Lauf 45281437646 behoben: Sprungnavigation der durchgehenden Belegseite (SectionPageRenderer) landete zu frueh, weil auf dem Weg nachgeladene Abschnitte das Ziel verschoben (Kundenakte: Klick auf "Praesente" endet bei "Historie"). Das Ziel bleibt nach dem Sprung JUMP_PIN_MS lang angeheftet und wird bei Hoehenaenderung nachgefuehrt; eigenes Scrollen (Rad, Touch, Zeiger, Scrolltasten) loest es. Dateibesitz zusaetzlich: packages/frontend-web/src/components/mask-builder/renderers/SectionPageRenderer.tsx, packages/frontend-web/src/__tests__/components/mask-builder/section-page.test.tsx. Befund 422 bei Aktivitaet anlegen -> Codex (CRM-ACTIVITY-CANONICAL-20261029, Handshake-Nachtrag).
Stand 23.11.2026 abends: workflow_dispatch-Lauf 45285135642 auf d8963888a gruen (9 bestanden, 15 test.fixme mit Luecken-ID, 0 rot). Offen: Merge von PR #182, danach naechtlicher Lauf auf main. Nach Merge #183 (i18next) Branch auf aktuellen main gebracht.

## M3-BANK-ZUORDNUNG-UI-20261123 — in Arbeit, Codex, P1 (M3, Bahn Fibu)

Dateibesitz: Bank-Workbench, ScreenDefinition, generierte Verträge und Bankabgleich-Browserfälle. Die manuelle Bestätigung nutzt die vorhandene transaktionale Zahlungszuordnung.

Dateibesitz erweitert auf die lesende Vorschlagsabfrage in `payment_matching.py` und ihre gezielten Tests. Vorschläge müssen dieselbe Zahlungsrichtung, Währung und Betragsgrenze wie die Bestätigung einhalten. Der automatische Buchungsweg behält seine Regeln.

Die Workbench verwendet stabile Bankzeilen-IDs, lädt Vorschläge lesend und bestätigt die Zuordnung über den Zahlungsabgleich. Die Auto-Match-Quote verwendet die Herkunft aus dem Buchungsprotokoll. Browserabnahme mit echtem offenem Posten steht aus.
Befund aus M0-E2E-FULL-UAT: finance/bank-abgleich (bank-surface.tsx) kann Kontoauszuege importieren und Salden vergleichen, bietet aber weder manuelle Zuordnung einer Bankzeile zu einem offenen Posten noch Zuordnungsvorschlaege noch Abgleichkennzahlen. Das Backend hat /api/v1/finance/auto-matching/match und /match/{line_id}/apply. Abnahme: die drei test.fixme in playwright-tests/specs/finance/payment-matching.spec.ts sind scharf und gruen.

## M4-CR-P0-MANDANTENLECK-20261123 — zur Abnahme, Cursor (M4, P0)
Meilenstein: M4. Owner: Cursor. Stand: zur Abnahme; nach Merge #178 auf main `90d553658` nachgezogen (PR #188).
Quelle: docs/abnahme/domaenen/crm.md (D04) / Reifematrix 20261123 (PR #181).
P0-Luecken geschlossen: CR-01 lookup ohne tenant_id; CR-01 KIM customers ohne Mandantenfilter; CR-03 KIM-Ansprechpartner ohne Filter; CR-04 _kunde_finden Fallback public.kunden ohne Mandant; CR-11 CrmMergeService ohne tenant_id; zusaetzlich CustomerService.get_from_db_any_key Altbestand-Fallback.
Dateibesitz: app/core/public_kunden_mandant.py, app/services/business_partner_service.py (search_lookup), app/api/v1/endpoints/crm_kim.py, app/api/v1/endpoints/crm_360_sql.py, app/services/crm_merge_service.py, app/services/customer_service.py (Altbestand-Fallback), tests/test_m4_cr_p0_mandantenleck.py, QA docs/quality-assurance/m4-cr-p0-mandantenleck-20261124.md, Workboard.
Abnahme: Integrationstest gegen PostgreSQL mit Fremdmandant 404/leere Liste; eigener Mandant bleibt lesbar; CI/Review offen.
Hinweis Bahn: M4-LO-P0 (ops_fahrer/transporte, PR #190) und M4-PM-P0 (Charge/Freigabe) bleiben offen fuer Bahn Logistik bzw. Produktion.

## M4-CRM-KUNDENAKTE-PARITAET-20261123 — offen, P1 (M4, Bahn CRM)

### M4-CRM-KUNDENLISTE-AKTENROUTE — in Arbeit, Codex

Teilabnahme CR-01. Dateibesitz: ScreenDefinition der CRM-Kundenliste, ihre generierten Projektionen und der Browserfall Liste → Kundenakte. Abnahme: Eine Zeile verwendet die ID aus dem mandantengebundenen Aktenvertrag und öffnet dieselbe Akte wie der Detail-Endpunkt.

Liste und Akte verwenden denselben Kundenvertrag. Studio-Katalog und Agentenhandbuch sind regeneriert. Vor Freigabe bleibt der Browserfall offen. Bei aktivem CRM-Dienst ist außerdem zu prüfen, ob der Dienst vor der Seitenbildung nach Mandant filtert und auch lokal angelegte Kunden liefert.
Befund aus M0-E2E-FULL-UAT: Die native Kundenakte crm/customer-360 bietet Bearbeiten, Aktivitaet anlegen und die Pflege der sechs Partner-Untertabellen; die Schnellaktionen des frueheren Cockpits fehlen: Drucken, Waehlen/TAPI mit Kontaktprotokoll, Ansprechpartner-Detail, KI-Zusammenfassung, Angebot/Auftrag mit Kundenkontext anlegen, Beleg aus dem Register oeffnen (keine Zeilenroute), Sprung in finance/op-debitoren mit Kundenfilter, Lead-Register und Karte, Unterlagenablage (Register Dokumente zeigt offene Posten). Abnahme: die test.fixme in playwright-tests/specs/crm/crm360-kundenakte.spec.ts sind scharf und gruen; Teilschliessungen pro Aktion erlaubt.

main 5f5888862 integriert. Architekturindex frisch und vollstaendig (1.146 Routen, 349 Dienste, 474 Endpoint-Module). L3-YAML-Vorspann repariert; Validator meldet 8 Tabellen, 26 Zuordnungen, 0 Fehler, 0 Warnungen. CI behandelt einen Validatorfehler jetzt als Fehler. Kein L3-Datenimport durchgefuehrt.

Mandantenliste: Laufzeitvertrag mit 51 synthetischen Zeilen geprueft. Der gemeinsame Datenleser ruft beide Seiten mit skip=0 und skip=50 ab und leitet das Bearer-Token ohne Mandantenheader weiter. Der Transport war simuliert.

## M2-ADMIN-API-KEYS-LIST - reserviert, Codex

Ziel: API-Schluessel-Einstieg an die bereits autorisierte Metadatenliste anbinden. Dateibesitz: ScreenDefinition, Routeneinstieg und generierte Artefakte. Abnahme: Schema, bestehender GET und Studio-Gates.

API-Schluessel-Einstieg als Studio-Liste umgesetzt. Verwendet den geschuetzten GET fuer Schluesselmetadaten statt der Benutzer-Detailquelle. Keine Schreib- oder Exportaktion deklariert. Vertragstest und Studio-Inventar gruen; Browserabnahme offen.

CLI-Register nach Entfernung der wirkungslosen Admin-Aktionen neu erzeugt. 380 ausfuehrbare CLI-Aktionen; zwei ueberholte Eintraege aus der Statistik entfernt. CLI-, MCP- und Listenrouten-Generatoren ohne Drift.

## M0-COMMAND-MONITOR-TENANT - reserviert, Codex

Ziel: Betriebszaehler des Command Monitors auf den geprueften aktiven Mandanten begrenzen. Dateibesitz: Overview-Handler, Idempotenz-Store und zugehoeriger Vertragstest. Abnahme: lokale und Gesamtstatistik des Stores.

Command-Monitor-Overview zeigt Store-Zaehler und ausgefuehrte Kommandos des geprueften Mandanten. Der statische Capability-Katalog bleibt global. Drei Tests gruen, OpenAPI unveraendert und reproduzierbar. Weitere Monitoring-Wege sind nicht Teil dieses Nachweises.

Einzelabrufe nach Ausfuehrungs-ID und Idempotenzschluessel sind an den aktiven Mandanten gebunden. Eigene Eintraege bleiben in beiden Abrufen verfuegbar; fremde und unbekannte Eintraege liefern HTTP 404.

Der Ausfuehrungs-Endpunkt weist einen abweichenden Mandanten im Request vor dem Idempotenz-Lookup und vor der Kommandoausfuehrung mit HTTP 403 ab. Der HTTP-Vertrag prueft auch den abgewiesenen Replay nach einem Mandantenwechsel.

Abnahme: gezielter Lauf fuer Wave 17/18/85 mit 27 bestandenen und einem uebersprungenen Test. Studio-Folgebefund: /admin/command-monitor verwendet eine generische Artikel-Detaildefinition mit unwirksamer Bearbeiten-Aktion, obwohl die vorhandene Ansicht den Idempotenz-Overview liest. Die separate Definition process/background-jobs beansprucht dieselbe Browserroute, zeigt jedoch die Job-Queue. Bei der Migration getrennte fachliche Routen und einen gleichwertigen Monitor-Nachweis vorsehen.

Command-Monitor-Oberflaeche liest den JSON-Inhalt der Antwort und trennt den Abfragecache nach Mandant und Benutzer. Ein Frontend-Regressionstest prueft Datenprojektion, Mandantenwechsel und fehlende Identitaet. Die Studio-Routentrennung bleibt offen.

PR 179: Der CI-Integritaetscheck meldete den Process-Kernel-Router mit 6115 gegen 6100 Zeilen. Die fachliche Overview-Berechnung liegt jetzt im bestehenden Idempotenzmodul, HTTP-Pfad und Antwort bleiben gleich. Der Router ist auf 6092 Zeilen gesunken und der Grenzwert wurde entsprechend abgesenkt.

PostgreSQL-CI zu PR 179: Acht Fehler liefen ueber einen Test-Adapter, der execute_action direkt aufrief und die FastAPI-Mandanten-Dependency ausliess. Der gemeinsame AP-Kernel-Test mountet jetzt die echte Route und behaelt die signierten Test-Identitaeten und die transaktionale Test-DB bei.

## M0-BACKGROUND-JOBS-TENANT - reserviert, Codex

Ziel: Hintergrundjob-Daten und Statuswechsel ueber HTTP an den verifizierten Mandanten binden. Dateibesitz: Background-Job-Router, Registry und Wave-86-Vertrag. Abnahme: tenantgebundene Listen, Zaehler, Einzelabrufe und Statuswechsel; bestehende interne Aufrufer vor der Umstellung pruefen.

HTTP-Liste und Queue-Statistik, Einreihen, Entnahme, Einzelabruf, Abschluss und Fehlerstatus verwenden den geprueften Mandanten. Fremde Selektoren liefern 403, fremde Job-IDs 404. Die Wave-86-Faelle wurden um zwei Mandanten erweitert. Syntax und Diff geprueft; Testabnahme und Push stehen aus.

Studio-Folgebefund: process/background-jobs liest bisher den Metadatenknoten queue als Zeilenliste und erwartet job_type, created_at und attempts. Die mandantengebundene Listenroute liefert jobs mit job_id, typ, erstellt_am und retry_count. Die Arbeit an der eigenen Studio-Route muss diese tatsaechliche Zeilenform verwenden.

## M2-BACKGROUND-JOBS-STUDIO - reserviert, Codex

Ziel: eigene Studio-Listenroute fuer Hintergrundjobs. Dateibesitz: ScreenDefinition, Routeneinstieg und abgeleitete Kataloge. Abnahme: echte mandantengebundene Jobzeilen, keine Scheinaktionen und keine Doppelbelegung der Monitorroute.

Die Hintergrundjob-Worklist hat den eigenen Einstieg /admin/background-jobs und verwendet paginierte Jobzeilen aus dem mandantengebundenen Listenvertrag. Die wirkungslose Zeilenaktion wurde entfernt. Der bisherige Command-Monitor-Einstieg bleibt fachlich getrennt. Die Browser- und PostgreSQL-Abnahmen stehen aus.

Unbekannte Werte fuer Jobstatus oder Jobtyp liefern HTTP 422. Wave 86 deckt beide Filter ab. Vier Tests unter der gemeinsamen Pruefsperre bestanden.

## STAMM-GEBINDERECHNUNG-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Mengeneinheiten nach a.eins, Schnitt 2a, PR #187). Reiner Rechenkern app/core/gebinde_rechnung.py: Gebindetypen 0-9 (6/7 deaktiv wie in a.eins), Ergebnismenge mit Rundung, Anzahl aus effektiver Menge mit Anbruch, Faktorherkunft (speziell vor allgemein). Fehlender Faktor -> GebindeNichtRechenbar, nie geraten. Offen 2b: Gebindefelder am Stamm und Anbindung an Belegpositionen.
## STAMM-MENGENEINHEITEN-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Nutzerauftrag 24.11.2026: Mengeneinheiten nach a.eins, PR #186). Felder der Grundmengeneinheit (Nummer, Langtext, ISO-Name, DataNorm, Statistikkennzeichen, Rundung 0-4 nur nach oben bei aktiven Einheiten, Preisbezug, UN-Mengeneinheit Rec. 20), mitgelieferte Grundeinheiten, eRechnung liest den UN-Code aus dem Stamm, Maske stammdaten/mengeneinheit erweitert. Fachgrundlage docs/design/mengeneinheiten-aeins-uebernahme.md.
## STAMM-GEBINDERECHNUNG-AEINS-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Artikelstamm, Mengeneinheiten nach a.eins, Schnitt 2a, PR #187). Reiner Rechenkern app/core/gebinde_rechnung.py: Gebindetypen 0-9 (6/7 deaktiv wie in a.eins), Ergebnismenge mit Rundung, Anzahl aus effektiver Menge mit Anbruch, Faktorherkunft (speziell vor allgemein). Fehlender Faktor -> GebindeNichtRechenbar, nie geraten. Offen 2b: Gebindefelder am Stamm und Anbindung an Belegpositionen.

## STAMM-GEBINDE-STAMM-BELEG-20261124 — in arbeit, Claude Code (M4)
Meilenstein: M4 (Mengeneinheiten nach a.eins, Schnitt 2b-1, gestapelt auf PR #186 und #187). Gebindefelder und LVS-Relevanz 0/1/2 am Mengeneinheiten-Stamm, Stufenfaktoren (domain_shared.artikel_gebindefaktoren, RLS je Befehl) mit serverseitiger Pflegepruefung, unveraenderliches Berechnungsabbild je Belegposition (document_items.gebinde_berechnung, Trigger), app/services/gebinde_aufloesung.py als einziger Rechenweg mit Stammdaten. Offen 2b-2: LVS-Buchungsverantwortung mit persistenter Idempotenz, Masken, Belegfluesse (Verwiegung, Teillieferung, Retoure, Storno).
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
## M4-BESTANDSBUCHUNG-KONSOLIDIERUNG-20261124 — in arbeit, Claude Code (M4)
Meilenstein: M4 (LVS-Zielarchitektur, Nutzerentscheid 24.11.2026). Analyse: 13 Stellen schreiben am Buchungsdienst InventoryService.process_stock_movement vorbei ins Bestandsjournal, neun davon ohne Artikelbestand. Zielbild und Reihenfolge docs/design/bestandsbuchung-wege-konsolidierung.md; Ratsche tests/test_bestandsjournal_schreiber_ratsche.py (Baseline nur senken). Naechste Schritte: Dienst um Buchungsschluessel erweitern, Wege umstellen, LVS 2 buchend.

## M4-KONSOLIDIERUNG-KORREKTUR-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung Schritt 2, gestapelt auf PR #200 und #201). Bestandskorrektur/Schwund/MHD (inventory_operations.create_bestandskorrektur) bucht ueber InventoryService.process_stock_movement mit Buchungsschluessel korrektur:<id>: echter Vorher-/Nachherbestand statt 0, Unterdeckung 422. Ratsche-Baseline inventory_operations 2->1.

## M4-STORNO-BEWERTUNG-KONSISTENT-20261124 — zur Abnahme, Claude Code (M4)
Meilenstein: M4/M3 (Bestandsbuchung und Bewertung, gestapelt auf PR #202). inventory_correction_service.storno_korrektur markierte auch das Original mit storno_ref; die Bestandsbewertung las das als Storno - ein stornierter Zugang ergab Bestand -10 statt 10. Rueckverweis entfernt (storno_ref nur vorwaerts). Umstellung des Storno-Dienstes auf InventoryService folgt (Mock-Tests in test_dom_inv_004 vorher auf echte DB umstellen).
## M5-AGENTEN-SCHREIBFREIGABE-GESCHLOSSEN-20261124 — zur Abnahme, Claude Code (M5)
Meilenstein: M5 (Nutzerentscheid 24.11.2026). config/mcp_erp_tools.yaml: agent_write_phase entwicklung entfernt - Agenten schreiben nur ueber ausdruecklich je Aktion freigegebene write_capabilities (Default Deny); Ratsche test_entwicklungsfreigabe_ist_geschlossen. Geheimnis-Inventar und Rotationsplan ohne Werte: docs/security/geheimnis-inventar-rotationsplan.md. Offen beim Nutzer: Umgebungen ausser lokal, .env.example-Literale, Freigabe der produktiven Rotation.
## M4-BESTANDSBUCHUNG-KONSOLIDIERUNG-20261124 — in arbeit, Claude Code (M4)
Meilenstein: M4 (LVS-Zielarchitektur, Nutzerentscheid 24.11.2026). Analyse: 13 Stellen schreiben am Buchungsdienst InventoryService.process_stock_movement vorbei ins Bestandsjournal, neun davon ohne Artikelbestand. Zielbild und Reihenfolge docs/design/bestandsbuchung-wege-konsolidierung.md; Ratsche tests/test_bestandsjournal_schreiber_ratsche.py (Baseline nur senken). Naechste Schritte: Dienst um Buchungsschluessel erweitern, Wege umstellen, LVS 2 buchend.

## M0-JOURNALTEST-OHNE-DDL-20261125 — zur Abnahme, Claude Code (M0)
Meilenstein: M0 (main ohne haengende Laeufe). tests/test_journal_status_pflicht.py (aus PR #196) spielte die Migration auf der echten domain_erp.journal_entries zurueck und vor; ALTER TABLE wartete in der vollen CI-Suite hinter offenen Transaktionen frueherer Tests ohne Ende (#201, Backend 90 min, abgebrochen). Jetzt Einordnungslogik an einer temporaeren Kopie, lock_timeout 5 s; mit gleichzeitig offener Lesetransaktion auf der Journaltabelle gruen.

## M4-KONSOLIDIERUNG-FUTTER-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Futterproduktion (feed_inventory_link_service.book_snapshot_movements) ueber InventoryService.process_stock_movement: echter Bestandsverlauf statt 0/0, Unterdeckung abgewiesen (Freigabe 409 statt negativem Lagerbestand), Buchungsschluessel futter:<auftrag>:<ef>:<art>; Dienst nimmt source_document_type/id. Ratsche: feed_inventory_link_service 1->0.
## M4-KONSOLIDIERUNG-INVENTUR-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Inventurverbuchung (inventory_counts.post_inventory_count) ueber InventoryService.process_stock_movement mit Buchungsschluessel inventur:<zaehlung>:<zeile>: echter Bestandsverlauf statt 0/0, Artikelbestand mandantengebunden (vorher WHERE id ohne Mandant), kein Phantomlager 'INVENTUR' mehr (422). Ratsche: inventory_counts 1->0.
## M4-KONSOLIDIERUNG-BESTANDSVORTRAG-20261125 — zur Abnahme, Claude Code (M4)
Meilenstein: M4 (Konsolidierung der Bestandsbuchung). Bestandsvortrag (inventory_auxiliary_service._apply, opening_balance) ueber InventoryService.process_stock_movement: Artikelbestand als Delta wie das Journal statt absolut gesetzt (bei zwei Lagern zeigte der Artikel nur die letzte Zeile, 12 statt 42), Buchungsschluessel bestandsvortrag:<batch>:<zeile>. Dienst akzeptiert opening_balance als vorzeichenbehaftete Art. Ratsche: inventory_auxiliary_service 1->0.

## M6-SPIEGEL-UEBERNAHME-20261125 — zur Abnahme, Claude Code (M6)
Meilenstein: M6 Spiegelbetrieb L3 (Nutzerauftrag 25.11.2026). Auf der vorhandenen Adapterstrecke (legacy_adapter_*): Profil l3_spiegel, Uebernahme freigegebener Batches in die Fachtabellen mit Quellreferenz (spiegel_quellreferenzen, Pruefsumme -> idempotent) und fortgeschriebenem Protokoll (spiegel_protokoll) samt Differenzbericht; erste Objektart Artikel. Unbekannte Bezuege und Fremdbestand = Fehlerzeilen, kein Raten. Plan, L3-Tabellen je Objektart (WWS_*), Abnahmekriterien, Blocker: docs/migration/m6-spiegelbetrieb-l3.md. Dateibesitz: app/services/spiegel_uebernahme.py, alembic spiegel_quellreferenz_20261125, tests/test_spiegel_uebernahme.py.
## M5-UMGEBUNG-AGENTENMATRIX-20261125 — zur Abnahme, Claude Code (M5)
Meilenstein: M5 (Nutzerentscheid 25.11.2026). app/core/umgebung.py: VALEO_UMGEBUNG local|ci|staging|production, nicht gesetzt = production (geschlossen). Agenten schreiben autonom nur in LOCAL/CI ueber alle deklarierten Kommandowege; STAGING/PRODUCTION Freigabe je Aktion; Fachregeln der Maske gelten ueberall. docker-compose.yml setzt local. Fiskaly-Werte aus .env.example entfernt (Werte nicht ausgegeben). Bestand der Umgebungen: docs/security/umgebungen-und-agentenrechte.md (nur LOCAL und CI in Betrieb).

## M2-UEBERNAHME-CODEX-CLAIMS-FREI-20261125 — Hinweis, Claude Code (M2)
Nutzer 25.11.2026: Codex arbeitet nicht mehr, M2 uebernimmt Claude Code. Alle offenen Codex-Claims dieses Workboards (STUDIO-*, QUALITY-GATE-MASK-CONTRACT, Runtime46 u. a.) gelten als freigegeben; offene Codex-PRs (#163, #178, #179) fuehrt Claude Code weiter.

## M6-SPIEGEL-UEBERNAHME-20261125 — zur Abnahme, Claude Code (M6)
Meilenstein: M6 Spiegelbetrieb L3 (Nutzerauftrag 25.11.2026). Auf der vorhandenen Adapterstrecke (legacy_adapter_*): Profil l3_spiegel, Uebernahme freigegebener Batches in die Fachtabellen mit Quellreferenz (spiegel_quellreferenzen, Pruefsumme -> idempotent) und fortgeschriebenem Protokoll (spiegel_protokoll) samt Differenzbericht; erste Objektart Artikel. Unbekannte Bezuege und Fremdbestand = Fehlerzeilen, kein Raten. Plan, L3-Tabellen je Objektart (WWS_*), Abnahmekriterien, Blocker: docs/migration/m6-spiegelbetrieb-l3.md. Dateibesitz: app/services/spiegel_uebernahme.py, alembic spiegel_quellreferenz_20261125, tests/test_spiegel_uebernahme.py.
## M7-M8-VORARBEITEN-20261125 — zur Abnahme, Claude Code (M7/M8)
Abhaengigkeiten M7/M8 gegen M6 und Bestand: docs/roadmap/m7-m8-vorarbeiten.md. Ohne M6 startbar: Loeschkonzept, Installationsprobe, Demo-Mandant, Lizenzpruefung, Helm. Pruefpunkte Aufbewahrungsfristen (gobd_retention: Buchungsbelege 8 statt 10 Jahre seit BEG IV, PSM 3, DueV 7, Fristbeginn Kalenderjahresende) - Bestaetigung durch Steuerberater/Fachbereich offen, kein Code geaendert.

## M6-SPIEGEL-KUNDEN-20261125 — zur Abnahme, Claude Code (M6)
Objektart kunde in der Spiegeluebernahme (domain_crm.customers): Kundennummer, Name, Anschrift, USt-ID, Sperre; wiederholbar, Aenderungen mit Felddifferenz, Fremdbestand als Fehlerzeile. L3-Debitorennummer ohne Ziel bis ADR Stufe 3b - im Differenzbericht 'nicht_zugeordnet'. Dateibesitz: app/services/spiegel_uebernahme.py, tests/test_spiegel_uebernahme.py.

## M6-SPIEGEL-BESTAND-20261125 — zur Abnahme, Claude Code (M6)
Objektart bestand: erster Abzug bucht Anfangsbestand ueber InventoryService (opening_balance, Schluessel spiegel:bestand:<artikel>:<lager>); Folgeabzuege vergleichen L3-Bestand mit dem Lagersaldo aus dem Bestandsjournal (direction_sql) und melden Abweichungen, ohne zu buchen (auch bei unveraendertem L3-Inhalt). Fremdbestand ohne Quellreferenz, unbekannter Artikel/Lager = Fehlerzeile. Gestapelt auf #212.
## AUFBEWAHRUNG-GELTENDES-RECHT-20261125 — zur Abnahme, Claude Code (M7/M5)
Nutzerauftrag 25.11.2026: Aufbewahrungspflichten nach geltendem Recht. gobd_retention.py einzige Quelle (BEG IV: Belege/Rechnungen 8 J., Buecher 10, Briefe/Vertraege 6, Lieferschein bis Rechnung, PSM 3, DueV 7, Fristbeginn Kalenderjahresende, Ablaufhemmung). Finance-Router, Standardrichtlinien (Migration aufbewahrung_geltendes_recht_20261125), Governance, Personalakte angeglichen; Ratsche tests/test_aufbewahrungsfristen_recht.py.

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

## M8-MANDANTENANTRAG-20261126 — zur Abnahme, Claude Code (M8)
Mandanten-Selbstanlage mit Freigabe durch eine Person: domain_shared.mandantenantraege (global, Klasse D; DB-Check Freigeber <> Antragsteller; eine offene Anfrage je Domain), Dienst app/services/mandantenantrag.py (nur gepruefte Personen, keine Agenten/technischen Konten; Freigabe legt ueber TenantLifecycleService.create an, verlangt platform:tenants:manage), Wege /tenants/antraege. Offen: Registrierungsmaske, Bestaetigungsmail, Lizenz je neuem Mandanten.

## SELF-BILLING-ATOMIC-M3-KONSOLIDIERUNG — in Arbeit, Cursor Cloud (Claim-Owner)

Meilenstein: M3. Lead-Plan freigegeben (Agent-Store `docs/self-billing-atomic-plan.md`).
**Owner:** Cursor Cloud (User: Claude/Cursor uebernimmt; Codex nicht aktiv am Slice).
**Stand:** in Arbeit 2026-11-27; Branch `cursor/self-billing-atomic-m3-34fe`.
**Ziel:** Konsolidierung Self-Billing auf einen kreditorischen Kern (`buche_eingangsrechnung`), Multi-Parameter-Steuer, DocFlow BELEG-052 fuehrend (`purchase_invoice` + Agrar-Erweiterung `SelfBillingInvoice`), endgueltige Freigabe posted+Personenkonto+1 OP, API nur Adapter, Storno Originalkontext, Vereinbarungspflicht (`self_billing_purchase`), DB-Idempotenz.
**Dateibesitz:** `app/api/v1/endpoints/self_billing.py`, `app/services/harvest_acceptance_service.py` (Self-Billing-Buchungsweg), `modules/agrar/services/tax_profile_service.py`, `modules/agrar/services/harvest_rule_store.py` (`_accounting_context`), `modules/agrar/services/self_billing_service.py`, `modules/agrar/repositories/self_billing_repo.py`, neu `app/services/self_billing_buchung.py`, neu `app/services/self_billing_docflow.py`, Migration Self-Billing-Erweiterung, zugehoerige Tests/QA/Handshake/Workboard.
**Nicht anfassen:** fremde M3-Personenkonto-Slices ausser Nutzung von `buche_eingangsrechnung`/`personenkonto`; kein Reset Prüfstand.
**Abnahme:** P0 laut Plan; Contract + PostgreSQL-Verhaltenstests; Claude-Admin-Merge (kein Self-Merge).
**Hinweis:** Historischer Slice `SELF-BILLING-ATOMIC-20261014` bleibt abgeschlossen — kein aktiver Claim.

M3-GENO-MASKEN-20261130 (Claude, Branch claude/m3-geno-masken-20261130, ADR-087 Schnitt 8): Studio-Masken der
Ergebnisverwendung - Objektmaske genossenschaft/ergebnisverwendung (alle Laufschritte als Aktionen, ProcessBand aus den
Zustaenden, Reiter Verwendungsrechnung/Kontrollen/Mitgliederabrechnung/Protokoll) und Listen Laeufe, Satzungsprofile,
Kontenrollen, Mitglieder-Nebenbuch, Abstimmung. Neuer Maskenweg .../{jahr}/actions/{schritt} mit Trockenlauf, Audit und
Wiederholschutz (der REST-Schritt haette den Trockenlauf der Maske ausgefuehrt). Offen: Spartensaetze im Dialog,
Organrollen je Schritt; Schnitt 9 (Musterjahr, DATEV-Export, Saldenvortrag).

M3-VORSCHAU-SCHRANKE-20261130 (Claude, Branch claude/vorschau-schranke-20261130, ADR-088, Schnitt 10a): Vorschau
ohne Wirkung systemweit. Befund: 128 von 342 Maskenaktionen ignorierten _mode - CLI --modus dryRun und die
Objektmaske (ab moderate) haetten ausgefuehrt, u. a. Loeschen von Vordrucken und Sammelabrechnungen. Zentral in
app/core/vorschau.py: Schranke vor dem Fachweg (nur Wege mit MaskActionResult oder @vorschaufaehig, sonst 409
vorschau_nicht_unterstuetzt), nur lesende Transaktionen waehrend der Vorschau, Vertragstest ueber alle Maskenaktionen
gegen den Pruefstand. Gap-Analyse A-H: docs/quality-assurance/m3-gap-analyse-architekturhaertung-20261130.md.

M3-GENO-MUSTERJAHR-20261130 (Claude, Branch claude/m3-geno-musterjahr-20261130, ADR-087 Schnitt 9): Musterjahr ueber
drei Geschaeftsjahre (Gewinn mit Rueckverguetung/Dividende/KapESt, Verlust mit Deckung aus Ruecklagen und Guthaben,
Erholung mit Wiederauffuellung), Ruecklagen- und Mitgliederkapitalspiegel (GET /genossenschaft/spiegel/{jahr}/...),
DATEV-Journal mit Kontonummer und Gegenkonto statt interner IDs. Perioden-/Abschlusssperre, Wiederanlauf, paralleler
Buchungsversuch und Mandantentrennung im Musterjahrtest.

M3-GOVERNANCE-KERN-20261201 (Claude, Branch claude/m3-governance-beschluesse-20261201, ADR-089 Schnitt 11a):
Governance-Kern fuer Organe, Mandate, Sitzungen und Beschluesse (domain_shared.governance_*), Beschlussordnung als
Abschnitt governance des Satzungsprofils (Referenzsatzung §§ 19, 23, 25, 31, 33), gefasst != wirksam (Protokoll,
Zweitbestaetigung mit Vorsitzmandat, Nachtragspruefung § 48 Abs. 2 GenG), Ausfuehrung einmalig und nur mit dem
beschlossenen Inhalt. Lauf-Anbindung (11b) und Masken (11c) folgen.

## M3-GOVERNANCE-BESCHLUESSE-20261201 — zur Abnahme, Claude Code (PR #263, ADR-089 Schnitt 11a)

Governance-Kern: Organe, Mandate, Sitzungen, Beschluesse, Abstimmungen und Nachweise; gefasst ist nicht wirksam (archiviertes Protokoll, Zweitbestaetigung Vorsitz, ggf. Nachtragspruefung § 48 Abs. 2 GenG). Migration `governance_beschluesse_20261201` mit festem DDL. `scripts/check_fachrollen.py` nimmt die Teilnehmerklassen `RESOLUTION_ADMIN` und `SYSTEM_ADMIN` der Beschlussordnung ausdruecklich aus (`KEINE_FACHROLLEN`): sie sind keine Anmelderollen.

## M3-GENO-ZUFLUSS-20261130 — zur Abnahme, Claude Code (PR #262)

Dividendenzufluss nach § 44 Abs. 2 EStG: Zufluss ist der im GV-Beschluss bestimmte Auszahlungstag, sonst der Tag nach der Beschlussfassung (bisher der Beschlusstag; am Jahreswechsel das falsche Jahr fuer den Freistellungsauftrag). Beschluss nimmt `auszahlungstag`; die Mitgliederabrechnung rechnet mit `zuflusstag()`. Dazu die Production-Readiness-Gap-Analyse der eG-Finanzbuchhaltung (`docs/quality-assurance/geno-production-readiness-gap-20261130.md`) und ADR-087 (Nettozuschreibung). Keine Migration.

## STUDIO-AKTIONEN-DEKLARIERT-20261202 — zur Abnahme, Claude Code (PR #264)

Ratsche `aktionen_nicht_deklariert` 264 -> 0: tote Oeffnen-/Bearbeiten-Knoepfe entfernt, echte Wege deklariert (Maskenkommandos, Fachwege, lokale Wirkung), Seiten auf `useMaskRowCommands`. Uebernahme M2-CRM-ROLLENPOSTFACH von Codex (ruht bis ca. 06.12.). Nebenbefunde: Bearbeiter aus dem Token statt aus dem Rumpf (Klaerfall, Nachweisraum), Klaerfall-Zuordnen scheiterte mit 422. Betriebsprofil: Maske auf die Felder der Ressource, Bearbeiten ueber den Teil-PUT, VVVO-Nr. als eigene Spalte (Futtermittellieferung, Rueckruf, QS; Migration `crm_betriebsprofil_vvvo_20261202`), Kontaktname als lesbares Gegenstueck zur Kontakt-ID. Routen-Tests pruefen auch die Produktions-App main:app; Altlast `config/mask_endpoint_altlast.json` dadurch leer (6 -> 0). QA: `docs/quality-assurance/masken-aktionen-deklariert-20261202.md`.

## BELEGMASKE-SUCHBEGRIFF-20261202 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026 (Belegmaske, Schritt 1 von 4): gesucht wird systemweit nach Suchbegriff, gefuehrt am Geschaeftspartner (`business_partners.matchcode`). Vorschlag bei der Anlage: Person "Nachname Vorname", Gesellschaft "Name Rechtsform" (`app/core/suchbegriff.py`); ein gesetzter Suchbegriff bleibt und ist aenderbar. Migration `suchbegriff_suchschluessel_20261202`: fehlende Suchbegriffe nachgetragen, generierte Spalte `suchschluessel` (klein, Umlaute aufgeloest) an Partnern und Artikeln mit Praefix-Index `(tenant_id, suchschluessel text_pattern_ops)`, Nummern-Praefix- und Trigramm-Indizes fuer Lieferanten/Kunden. Belegsuche `search_partners` ueber drei indizierte Teilabfragen, Anzeige "Suchbegriff · Nr · Name"; Plan-Test prueft den Index-Bereich (`tests/test_suchbegriff.py`). Folgt: Suchdialog mit Neuanlage und Ruecksprung, Nummernreservierung, Belegauswahl ueber das Nummernfeld.

## BELEGMASKE-PARTNER-NEUANLAGE-20261202 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026 (Belegmaske, Schritt 2 von 4): Das Partnerfeld im neuen Beleg sucht schnell (150 ms Verzoegerung, bisherige Treffer bleiben beim Weitertippen stehen, Pfeiltasten/Enter/Esc ohne Maus) und bietet "Neuen Kunden/Lieferanten anlegen" an - als Knopf und bei "kein Treffer". Der Sprung merkt den Belegentwurf (sessionStorage, nur dieser Tab), die Stammanlage kehrt nach dem Speichern mit dem neuen Partner in den Beleg zurueck (`runtime/stamm-ruecksprung.ts`, nur interne Ruecksprungziele). Kunden- und Lieferantenanlage fuehren das Feld Suchbegriff (leer = Vorschlag, gehoert dem Geschaeftspartner). Tests: `stamm-ruecksprung.test.ts`, `lookup-field.test.tsx`, `native-create.test.tsx`, `tests/test_suchbegriff.py`. Artikel in der Position (03.12.): Auswahl statt Freitext (`/belege/{art}/artikel-auswahl`, Suchbegriff/Nummer/Name ueber Index), die Wahl fuellt Bezeichnung, Einheit, Steuerschluessel, Charge (FEFO) und Preis (Preiskaskade `pricing.calculate_price`, nur mit Preisrecht) vor und zeigt Lagerplatz, letzten erhaltenen und angebotenen Preis des Partners (`/artikel-vorbelegung`, `app/services/beleg_artikel.py`, Migration `beleg_artikel_indizes_20261203`); Belegmasken 1.16.0. Folgt: Lieferadresse/Abladestelle mit Ruecksprung, Kopffelder als Auswahl, Nummernreservierung, Belegauswahl ueber das Nummernfeld, Ratsche gegen freie Bezugsfelder.

## BELEGMASKE-ABLADESTELLE-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 02.12.2026: Lieferadresse und Abladestelle werden gewaehlt, nicht getippt. Neues Kopffeld `lieferung.abladestelle` (Auswahl aus den Anschriften des Geschaeftspartners, `/belege/{art}/abladestellen?partner=`): oben die zuletzt fuer diesen Artikel bzw. zuletzt ueberhaupt benutzte, dann Standard- und Lieferanschriften. Beim Speichern prueft der Server, dass die Anschrift zum Partner des Belegs gehoert, und schreibt den Adresstext (`app/services/beleg_abladestellen.py`, eingebunden in Anlegen und Aendern). "Neue Abladestelle" legt als Schnellanlage am Feld eine Lieferanschrift am Geschaeftspartner an (Stammdaten, CRM-Schreibrecht) und waehlt sie sofort - auch im Dialog "Beleg bearbeiten", ohne dessen Eingaben zu verlieren. Nebenbefund aus #266 behoben: im Dialog "Beleg bearbeiten" fehlte der Partner fuer die Positionsvorbelegung (letzte Preise); der Belegkopf liefert `partner_id`, der Dialog gibt ihn weiter (`runtime/BezugsKontext.ts`). Belegmasken 1.17.0. Tests: `tests/test_beleg_abladestellen.py`, `abladestelle.test.tsx`.

## BELEGMASKE-KOPFAUSWAHL-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 03.12.2026: Felder, die eine Auswahl sein muessen, sind keine Freitexte mehr. Im Belegkopf sind Zahlungsbedingung, Niederlassung, Kostenstelle und Lager jetzt Auswahl aus dem Stamm (`/belege/{art}/kopfauswahl/{baustein}/{feld}`, Vorschlaege beim Anklicken, Nummer-Praefix zuerst, nur aktive Saetze); gespeichert wird die fachliche Nummer. Versandart und Incoterm (Incoterms 2020) sind feste Listen. Beim Speichern prueft der Server jeden Auswahlwert gegen den Stamm des Mandanten (`app/services/beleg_kopfauswahl.py`, eingebunden in Anlegen und Aendern) und fuellt aus der Zahlungsbedingung Skonto, Faelligkeit (Belegdatum + Nettotage) und den Zahlungstext - abweichend Erfasstes bleibt, der Zahlungstext ist nur lesbar und geht in die E-Rechnung. Belegmasken 1.18.0. Tests: `tests/test_beleg_kopfauswahl.py`, `tests/test_docflow_kopfbausteine.py`.

## BELEGMASKE-POSITIONSAUSWAHL-20261203 — zur Abnahme, Claude Code

Nutzervorgabe 03.12.2026, Fortsetzung von BELEGMASKE-KOPFAUSWAHL: Auch die Felder der Belegposition sind Auswahl statt Freitext (`/belege/{art}/positionsauswahl/{feld}`, `app/services/beleg_positionsauswahl.py`). Charge = Chargen des Artikels der Zeile mit Bestand, ungesperrt, FEFO (MHD und Bestand im Eintrag); Einheit = Einheit des Artikels zuerst, dann die Mengeneinheiten des Mandanten; Steuerschluessel = aktive Schluessel des Mandanten; Kontrakt = offene Kontrakte des Geschaeftspartners; Lager = aktive Lager. Die Tabelle setzt `{article_number}` und `{partner}` aus Zeile bzw. Beleg in den Suchweg ein und nennt, was fehlt ("Erst den Artikel waehlen"). Neu: der Lagerplatz wird je Position gespeichert (`document_items.metadata.lagerplatz`, ohne Migration), beim Speichern gegen die aktiven Lager geprueft, in Folgebelege uebernommen, im Belegvertrag (`Belegposition.lagerplatz`) und in der Positionsliste gezeigt und aus der Artikelwahl vorbelegt. Belegmasken 1.19.0. Tests: `tests/test_beleg_positionsauswahl.py`, `positions-vorbelegung.test.tsx`.

## BELEGMASKE-BEARBEITEN-STAND-20261203 — zur Abnahme, Claude Code

Fortsetzung der Nutzervorgabe 03.12.2026. Der Dialog "Beleg bearbeiten" startet jetzt mit dem gespeicherten Stand: `GET /docflow/{id}` liefert die Kopfbausteine (`bausteine`) und je Position Kontrakt und Lager; `docflow-edit-input.ts` belegt die Kopffelder (`<baustein>__<feld>`, nur die der Dialog fuehrt) und die Positionsfelder `contract_ref`/`lagerplatz` vor. Vorher startete der Kopf leer - ein einzelnes geaendertes Feld ersetzte den ganzen Baustein und loeschte dessen uebrige Felder -, und Kontrakt und Lager der Positionen gingen beim Speichern verloren. Waehrung ist Auswahl aus einer festen ISO-Liste (`belegvertrag.WAEHRUNGEN`), Anlegen und Aendern lehnen andere Codes ab. Belegmasken 1.20.0. Tests: `tests/test_beleg_bearbeiten_stand.py`, `docflow-edit-input.test.ts`.

## BELEGKOPF-WAEHRUNG-NIEDERLASSUNG-20261203 — zur Abnahme, Claude Code

Nutzervorgaben 03.12.2026. (1) Waehrung: Standardwaehrung des Mandanten (`tenants.settings.standardwaehrung`, `GET/PUT /finance/waehrung/standard`, Vorgabe EUR); neuer Beleg ohne Angabe nimmt die Waehrung des Geschaeftspartners, sonst die Standardwaehrung. Amtliche Kurse in `domain_erp.exchange_rates` (`app/services/waehrungskurse.py`): BMF-Umsatzsteuer-Umrechnungskurse je Monat (§ 16 Abs. 6 UStG, BMF-Datenportal CSV, Datenlizenz Deutschland 2.0) und EZB-Referenzkurse je Tag (EZB-Daten-API); Abruf `POST /finance/waehrung/kurse/abrufen`. Bei der Freigabe haelt der Beleg Kurs (Monat der Leistung; ohne BMF-Kurs EZB-Tageskurs), Quelle und Netto/Steuer/Brutto in EUR fest (Systembaustein `umrechnung`, `app/services/beleg_umrechnung.py`); Rechnungen/Gutschriften ohne Kurs werden nicht freigegeben. Druck zeigt Steuer und Brutto in EUR mit Kurs und Quelle, E-Rechnung BT-6/BT-111 plus Hinweis. (2) Niederlassung: Nummer bestimmt die Art (`app/core/niederlassungen.py`): 0 Hauptgeschaeftsstelle (Standard), 1-9 Geschaeftsstellen, 10 Strecke, 11 Vorkaeufe, 12-15 Lieferantenlager, 16-19 Bank/Warenterminboerse. Migration `niederlassungen_standard_20261203` legt 0/10/11 je Mandant an; Beleg ohne Angabe = 0; Auswahl im Kopf mit Ort, nach Nummer. Niederlassungsliste mit Art/Ort und "Niederlassung anlegen". Offen: Maske Systemeinstellungen (Seite hat keine registrierte Definition), Preisumrechnung bei der Artikelwahl, Steuerfindung aus dem Partnerstamm (EU/Drittland/§13b/§24 - Konten und UStVA-Kennzahlen mit dem Nutzer klaeren). Belegmasken 1.21.0.

## WAEHRUNG-STEUERART-EINSTELLUNGEN-20261203 — zur Abnahme, Claude Code

Fortsetzung der Nutzervorgaben 03.12.2026. (1) Preisvorschlag bei der Artikelwahl wird mit dem EZB-Tageskurs in die Belegwaehrung umgerechnet (Stammpreis/Kaskade in EUR, letzter Einkaufspreis in der Waehrung seines Belegs); der Kurs steht als Hinweis unter der Zeile, ohne Kurs kein Preis mit Grund. (2) Maske Systemeinstellungen (`einstellungen/system`, vorher ohne registrierte Definition): Standardwaehrung, Stand der BMF-/EZB-Kurse, Kursliste, Aktionen "Standardwaehrung festlegen" und "Amtliche Kurse abrufen". (3) Steuerart des Geschaeftspartners als Auswahl (`app/core/steuerarten.py`: Inland, Landwirt pauschalierend § 24, Landwirt optierend, EU-Unternehmer, EU ohne USt-IdNr., Drittland, § 13b); Kundenakte-Aktion "Steuerangaben" schreibt Steuerart/USt-IdNr./Steuernummer an den Geschaeftspartner, EU-Unternehmer und § 13b verlangen die USt-IdNr. Offen: Steuerschluessel aus der Steuerart ableiten (Konten/UStVA-Kennzahlen mit Nutzer klaeren), VIES-Pruefung der USt-IdNr.

## STEUER-WAVE-A1-20261203 — zur Abnahme, Claude Code

Verbindliche Steuer-Vorgabe des Nutzers vom 03.12.2026 abgelegt (`docs/specs/steuer/steuerfindung-vorgabe-20261203.md`), Repository-Audit als Ist-Soll (`docs/specs/steuer/ist-soll-20261203.md`), Grundentscheidungen als ADR (`docs/adr/adr-steuerfindung-20261203.md`). Korrekturen, die der Vorgabe widersprachen: (1) Fremdwaehrung - der EZB-Tageskurs ist kein Steuerkurs mehr; fehlt der BMF-Monatskurs, wird die Rechnung nicht gesperrt (Verhaeltnismaessigkeit, Nutzer 03.12.), sondern vorlaeufig freigegeben und nach dem Kursabruf abgeglichen und protokolliert (`beleg_umrechnung.abgleichen`). (2) Die Partner-Steuerart "§ 13b" entfaellt - Reverse Charge haengt am Tatbestand. (3) `app/finance/tax_resolver.py` entfernt (leitete Steuerfreiheit aus dem Land der Anschrift ab; ungenutzt). Naechster Schritt Wave A2: zentrale Steuerfindung mit versionierten Kategorien und Saetzen.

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

## STEUER-WAVE-D2-20261204 — zur Abnahme, Claude Code

Freigegebene Steuerzuordnungen wirken (Vorgabe 03.12.2026 Abschn. 10): Freigabe prueft Konten im Kontenplan und legt den genannten Steuerschluessel an bzw. prueft einen vorhandenen auf Widerspruch; Belegpositionen ohne gewaehlten Schluessel bekommen den der freigegebenen Zuordnung, gewaehlte bleiben (Hinweis bei Abweichung). Tests: `tests/test_steuerzuordnungen.py`; 784 Beleg-/DocFlow-Tests gruen.

## SONAR-CI-HAERTUNG-20261204 — zur Abnahme, Claude Code

Anlass PR #281 (CE-Abbruch bei SonarCloud, "Too many duplication references"). Duplikat-Messung ohne deklarative Routentabellen (`route-builders/**/generated/**`, Konsistenz per check-routing-integrity.mjs), Binaerdateien aus der Analyse, `sonar.typescript.tsconfigPaths` (archivierte tsconfigs), Ersatzzeichen U+FFFD in `mask-builder-customer.json` behoben plus Kodierungspruefung, JUnit-Bericht `test-results.xml`, Coverage-Vorabpruefung (`scripts/sonar_coverage_preflight.py`, begruendete Mehrdeutigkeiten in `config/sonar_coverage_mehrdeutig.json`), begrenzte Wiederholung nur bei Infrastrukturfehlern (`scripts/sonar_ce_einordnung.py`), Quality Gate bleibt verbindlich. Begruendung aller Ausschluesse: `docs/quality-assurance/sonar-ausschluesse.md`. Offen: coverage relative_files, Sonar-Architekturmodell.

## STEUER-WAVE-D3A-20261204 — zur Abnahme, Claude Code

UStVA nach freigegebenen Steuerzuordnungen (`app/finance/steuerfindung/voranmeldung.py`): je Monat die gueltige Fassung, Reverse Charge und ig. Erwerb doppelt (Kz 46/47, 84/85 + 67; 89/93 + 61), Konto zaehlt einmal, mehrdeutige Konten als Klaerung, Bemessung in vollen Euro ausgewiesen, Satzpruefung. Ohne Freigabe nur Hinweis - Anmeldung bleibt beim Steuerschluessel-Weg. Steuerjournal je Buchung mit Kennzahl und Beleg. Wege `GET /vat-return/vorberechnung-zuordnungen`, `GET /vat-return/steuerjournal`. Ist-Soll und Wellenplan D3-D7: `docs/specs/steuer/finanzbuchhaltung-ist-soll-20261204.md`. Tests: `tests/test_steuer_voranmeldung.py`.

## FINANZ-WAVE-D4A-KONTENPLAN-VORLAGE-20261204 — zur Abnahme, Claude Code

Entscheidungen Nutzer 04.12.: (1) mandantenunabhaengige, versionierte Branchenvorlage "Agrarhandel und Agrargenossenschaften", Uebernahme nur ausdruecklich und berechtigt, Entwurf nur in Testmandanten (`tenants.settings.testmandant`), bestehende Konten nie ueberschreiben; (2) saldenabhaengiger Ausweis fuer freigegebene Wechselkonten unter Saldierungsverbot § 246 Abs. 2 HGB (D4b); (3) BWA-Zuordnung eigene versionierte Tabelle, nicht belegte Zuordnungen als Entwurf (D5). Umsetzung: Migration `kontenplan_vorlage_20261204` (`kontenrahmen_vorlagen`/`_konten` ohne Mandant, `konto_berichtszuordnungen` mit `wechselkonto`, `kontenplan_uebernahmen` als Protokoll nur Lesen/Anfuegen), `app/finance/kontenplan_vorlage.py`, Wege `/finance/kontenplan-vorlagen/*`, Betreiberwerkzeug `scripts/kontenplan_vorlage_import.py` (nur ausserhalb des Repos, nur Zahlen). Beschreibung `docs/specs/steuer/kontenplan-vorlage-20261204.md`. Datenlage: privater Probelauf L3 Bilanz-Zuordnungen 895 Zeilen (849 geprueft, 45 offen, 1 Konflikt); BWA-Kontenzuordnung fehlt. Offen: Testimport in einen Testmandanten nach Merge, Bilanz mit Wechselkonten (D4b), BWA-Mapping (D5), Studio-Maske.

## FINANZ-WAVE-D4B-BILANZAUSWEIS-20261205 — zur Abnahme, Claude Code

Vorgabe #285 (VALEO AGRAR, uebernommen nach `docs/specs/steuer/valeo-agrar-architektur.md`). `app/finance/bilanzausweis.py` erweitert den Jahresabschluss: Ausweis je Berichtscode nach freigegebener Zuordnung - fest, Wechselkonto (Soll aktiv/Haben passiv/Null nichts), Sammelkonto brutto je Personenkonto (kein Netto, § 246 Abs. 2 HGB). Klaerungen (ohne Zuordnung, unpassender Code, Buchung ohne Personenkonto, Ungleichgewicht) machen die Bilanz nicht abschlussfaehig; Periodenabschluss zum Geschaeftsjahresende gesperrt (auch mit force), nur fuer Mandanten mit freigegebenen Berichtszuordnungen. Leseweg `GET /financial-reports/balance-sheet/ausweis`. Tests `tests/test_bilanzausweis.py` (Bilanzgleichheit, kreditorischer Debitor brutto, Wechsel Soll/Haben/Null, Klaerungen, Abschlusssperre). Offen: Restlaufzeiten, Waehrung, Gueltigkeitsueberlappung als DB-Regel, Nicht-Owner-RLS-Test.
## FINANZ-WAVE-D4C-BERICHTSENGINE-20261205 — zur Abnahme, Claude Code

Berichts-Engine nach Vorgabe D4c (Migration `berichtsschemata_20261205`: Schemata, Zeilen, Selektoren, unveraenderliche Laeufe, RLS je Befehl). `app/finance/berichtsengine.py`: Formeln mit eigenem Parser (kein eval), Zyklus-/Verweispruefung, Ueberschneidungs- und Doppelzaehlungspruefung, nicht zugeordnete Erfolgskonten als Klaerung, Abstimmung mit der SuSa, Drilldown je Zeile, Versionen und Freigabe. BWA-Entwurf Agrarhandel (neutral, SKR03-Bereiche, kein L3-Original), CSV-Import fuer spaetere L3-BWA-Zuordnungen. Wege `/finance/berichtsschemata/*`. Beschreibung `docs/specs/steuer/berichtsengine-20261205.md`. Tests `tests/test_berichtsengine.py`. Offen: Sparten-Dimensionen (D4d), Studio-Maske, Vorjahresvergleich.

## D4d – AGRAR-Rollenkatalog (Codex)
Version 1 über die Kontenplan-Vorlagen-API: neun Sparten, getrennte Waren- und Dienstleistungsrollen sowie ein separat prüfpflichtiges Genossenschaftsprofil. Freigegebene Regeln mit Zeitraum, Mandantenkonto, Artikelgruppe und Belegart. DocFlow-Ausgangsrechnungen buchen die Spartenreferenz positionsweise. Die BWA kann nach der gebuchten Sparte filtern. Die DocFlow-Eingangsrechnung und bewertete Lagerabgänge verwenden dieselben Regeln. Kontraktabrufe bleiben in der vorhandenen DocFlow-Belegkette. Steuerkonten kommen weiterhin aus dem Steuerschlüssel.

## D4b/D4c – Review der Abschluss- und Berichtsfreigaben (Codex)
Fehlende Bilanzzuordnungstabelle blockiert den Abschluss. Berichte und Unterobjekte binden ihre Fremdschlüssel an den Mandanten. Import und Freigabe sperren denselben Schemakopf. Gespeicherte Läufe setzen ein freigegebenes, im gesamten Zeitraum gültiges Schema voraus und sind mit ihrem gespeicherten Ergebnis abrufbar.

## STEUER-WAVE-C-REVIEW-20261205 — zur Abnahme, Codex

Follow-up zu PR #279/#280: Manuelle Nachweiserfassung validiert die Referenz vor dem Schreiben.
Die §-13b-Auswahl ohne fachliche Voraussetzungen ergibt Pruefbedarf, auch in Freitextpositionen.
Regressionsfaelle in `tests/test_steuerfindung.py` und `tests/test_steuerfindung_beleg.py`; PostgreSQL-Nachweis
ueber PR-CI, wenn der gemeinsame Pruefstand nicht erreichbar ist. Keine Aenderung historischer Belege.
Die doppelte Wiedervorlage bei Folgebelegen und der Einfuhr-Hinweis sind getrennte Folgepunkte.

## D3b – Abstimmung der UStVA nach Steuerzuordnungen

Die Vorberechnung meldet bebuchte Steuer- und Erlöskonten aus den im Buchungsmonat gültigen Steuerschlüsseln, wenn eine freigegebene Kennzahl fehlt. Die Prüfung deckt auch im Monatsverlauf endende Schlüssel ab. Der Befund ist eine Voraussetzung für die spätere mandantenbezogene Umschaltung. Anmeldung, Freigabe und DATEV bleiben in diesem Schritt offen.

Die UStVA-Quellenfreigabe gilt je Mandant ab einem Buchungsmonat und protokolliert Bearbeiter, Begründung und Zeitpunkt. Anmeldungen speichern ihre Berechnungsquelle. Prüfung und Freigabe lesen die gespeicherte Quelle. Ein Quartal über die Umstellungsgrenze und Buchungsmonate ohne freigegebene Zuordnung werden im neuen Weg zur Klärung vorgelegt. Der XML-Download verwendet den gespeicherten Stand.

Für den DATEV-Teil fehlen weiter die Anbindung freigegebener BU-Zuordnungen und der Schutz vor doppelten Exporten. Die UStVA-Umstellung benötigt die fachliche Freigabe des Mandanten.

Der DATEV-Journalexport übernimmt freigegebene BU-Zuordnungen zum Belegdatum, sofern der gebuchte Steuerschlüssel zum Steuer- und Basiskonto passt. Die Behandlung von Automatikkonten bleibt am Kontenstamm verankert. Widersprüchliche Freigaben blockieren den Export.

Die Festschreibung erfolgt über `POST /finance/datev-journal` mit einem Abrufschlüssel. Derselbe Schlüssel liefert den gespeicherten Stapel. Neue Stapel übernehmen nur noch nicht festgeschriebene Journalbelege. Der bisherige GET-Weg ist eine lesende Vorschau. Die Stapel speichern die ausgegebene CSV und den Bearbeiter. Die fachliche Abnahme der produktiven BU-Zuordnungen bleibt offen.

## STEUER-WAVE-D3D-VORSTEUERKORREKTUR-20261206 — zur Abnahme, Claude Code

Vorsteuerkorrektur nach Widerspruch gegen eine Gutschrift (§ 14 Abs. 2 Satz 3 UStG): `vorsteuer_korrigieren` in `app/finance/steuerfindung/gutschrift.py` bucht im Voranmeldungszeitraum des Widerspruchs (ex nunc, BFH XI R 41/20; Abschn. 14.3 Abs. 4 UStAE; BFH XI R 25/11) genau die von der Gutschriftbuchung abgezogene Vorsteuer zurueck (Vorsteuerkonto Haben, fachlich gewaehltes Gegenkonto Soll - Pflichtangabe, nicht geraten); Gutschrift und ihre Buchung unveraendert; `vorsteuer_korrektur` -> erledigt, Bezug in `vorsteuer_korrektur_journal_id` (Migration `gutschrift_vorsteuerkorrektur_20261206`). Weg `POST /self-billing/{id}/vorsteuerkorrektur` (Finance). Die UStVA (beide Wege) liest die Korrektur ueber die Kontensalden. Tests `tests/test_gutschrift_vorsteuerkorrektur.py`.
## M2 Einkauf – vollständiger Nachweis gespeicherter Abgleiche

Jeder neue Drei-Wege-Abgleich speichert alle vom Server ermittelten Wareneingangs- und Rechnungs-IDs mit dem Ergebnis. Der Abruf gespeicherter Ergebnisse gibt diesen Stand zurück, auch wenn später weitere Teilbelege hinzukommen. Alte Zeilen haben einen unbekannten vollständigen Belegbestand. Eindeutige Alt-Einzelbezüge bleiben abrufbar.
## D3c – Belegnachweis für die Zusammenfassende Meldung

Die Freigabe einer als innergemeinschaftliche Lieferung beurteilten Verkaufsrechnung hält die normalisierte USt-IdNr., den Prüfstatus, das für die Steuerentscheidung verwendete Datum und die Meldeart je Position fest. Eine spätere Änderung des Geschäftspartners ändert den Belegnachweis nicht. Die Steuerhinweise und das Abweichungsprotokoll enthalten die USt-IdNr. aus diesem Nachweis nicht. Die Auswertung gebuchter Belege, weitere Meldearten und Berichtigungen folgen separat.

Die ZM-Vorschau gruppiert durch die Finanzleitung bestätigte, gebuchte Positionen nach ausländischer USt-IdNr. und Meldeart. Für die Monatszuordnung werden ein ausdrücklich bestätigtes Ausführungsdatum und das Rechnungsdatum verwendet. Die Vorschau umfasst nur bestätigte Positionen. Vollständigkeitsprüfung, endgültige Meldesnapshots und Berichtigungen bleiben offen.

Fachgrundlage: [§ 18a UStG](https://www.gesetze-im-internet.de/ustg_1980/__18a.html).

Bestätigungen, Belegberichtigungen und Meldestände werden angefügt. Der Meldestand speichert die Positionsversionen sowie die Beträge und den Vergleich zum letzten Stand des ursprünglichen Meldezeitraums. Eine unrichtige USt-IdNr. erscheint im Vergleich als Entfernung der alten Zeile und Zugang der neuen Zeile. Die Vollständigkeitsprüfung aller offenen Ausgangsfälle und eine Übermittlung an das BZSt sind offen.

## FINANZ-D3C-FOLGE-ZM-DREIECK-20261206 — zur Abnahme, Claude Code

Fachliche Entscheidung 06.12. dokumentiert (`docs/specs/steuer/zusammenfassende-meldung-d3c.md`): ZM-Meldemonat beim Dreiecksgeschaeft = Ausfuehrungsmonat (bleibt), Vorausrechnung bei EU-Lieferung = Klaerung, Regressionstests Monats-/Jahreswechsel und spaete Rechnung. Abgleich zeigt Luecken (Kz 42, Rechnungshinweise § 14a Abs. 7, Entgeltaenderung) -> Folgewave D3e.
## STEUER-D3E-DREIECKSGESCHAEFT-20261206 — zur Abnahme, Claude Code

§ 25b UStG als rollenbezogener Steuerfall der zentralen Steuerfindung (Vorgabe 06.12.): Belegbaustein `dreiecksgeschaeft` (Rolle, verwendete USt-IdNrn., Transport, Gegenbeleg), Pruefung in `app/finance/steuerfindung/dreieck.py` (fehlend/verletzt = Klaerung), Kategorien INTERMEDIARY_SALE/PURCHASE und FINAL_CUSTOMER, Zuordnungsentwuerfe Kz 42/69/66, Rechnungssperre ohne Pflichtangaben § 14a Abs. 7, ZM-Meldeart aus der Entscheidung. Spec `docs/specs/steuer/dreiecksgeschaeft-d3e.md`. Offen: Entgeltaenderungen, Anzahlungen, EN 16931.
## FINANZ-WAVE-D5-ROHERTRAG-20261206 — zur Abnahme, Claude Code

Rohertragsrechnung nach ueblicher Definition (Nutzerentscheidung 06.12.): `app/finance/rohertrag.py` ueber ein Rohertragsprofil (Berichtsschema Typ intern: VK, EK, BEST, optional WE), Stichtagsbestaende im Geschaeftsjahr, laufende Bestandsfuehrung mit Inventurdifferenz statt Doppelzaehlung, Sparte nur bei laufender Bestandsfuehrung. Vorlage `rohertrag-agrar` (Entwurf), Weg `GET /finance/berichtsschemata/{id}/rohertrag`. Tests `tests/test_rohertrag.py` (Beispiel aus dem Auftrag: 1.000.000 / 850.000 / 200.000 / 250.000 -> Rohertrag 200.000, 20,0 %).
## M4 – Mengeneinheitengruppe und Saatgut

- 2026-12-11 Claude: Mengeneinheitengruppe am Artikel (articles.mengeneinheitengruppe_id, FK im Mandanten), Vorschlag je Warengruppe (warengruppen.mengeneinheitengruppe_id) aus dem Branchenprofil 2026.2 (7 Gruppen nach Spec 1.1 inkl. Saatgut nach EH, Grundeinheit eh), Kalkulationspreisbezug aus der Gruppe oder abweichend am Artikel; Freitext einheit_preiseinheit abgeloest - Spec preisbezug-saatguteinheiten PR 1, Branch claude/mengeneinheitengruppe-artikel-20261211, gestapelt auf #337.
- 2026-12-14 Claude: Preisnormierung und Einstandspreis (Spec preisbezug-saatguteinheiten PR 2): Rechenkern app/core/preisbezug.py, Stammanbindung app/services/preisbezug_position.py, Abbild document_items.preisbezug aus allen Docflow-Schreibwegen (ab Buchung festgeschrieben), tatsaechlicher Einstand aus D-Positionen anschaffungsnebenkosten - Branch claude/preisnormierung-einstand-20261214, gestapelt auf #338.
- 2026-12-14 Claude: Margenkontrolle Backend (Spec preisbezug-saatguteinheiten PR 3): Nebenkostenvorgaben je Artikel/Warengruppe, Kalkulation des Artikels und Marge des Belegs (app/services/margenkontrolle.py, /api/v1/margenkontrolle), neue Fachrolle MARGE_LESEN - Branch claude/margenanzeige-20261214. Masken folgen.
- 2026-12-12 Codex: #340 ergänzt die Abnahmefälle für Z-Liniengetreide nach Nettogewicht und Hybrid-EH mit Keimzahlgarantie. Rechenkern separat in #341.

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

## Engineering-Metriken und Drift-Dashboard

Beide Generatoren aktualisieren ihre Doku-Seiten ueber eigene Bot-Pull-Requests. Die Engineering-Metriken liegen kanonisch unter Entwickler-Dokumentation. Die Veroeffentlichung verwendet einen normalen Push und bewahrt die Historie des Bot-Zweigs.

Die private GitHub App VALEO Doku Snapshots ist nur auf diesem Repository installiert. GitHub Actions erzeugt aus der Repository-Variable `DOCS_SNAPSHOT_APP_ID` und dem Actions-Secret `DOCS_SNAPSHOT_APP_PRIVATE_KEY` ein kurzlebiges Installationstoken mit Schreibrechten fuer Inhalte und Pull Requests. Ohne gesetzte Variable bleiben die Snapshots als Workflow-Artefakte verfuegbar. Der Standard-Workflow-Token bleibt lesend. Der Bot aktualisiert ausschliesslich die Snapshot-Zweige und ihre Pull Requests.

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

Stand 13.12.2026 auf main 51a6af2 nach #347. [Übergabe zur Prüfung](handshakes/codex-preiseinheit-vorpruefung.md). Aliasregeln mit dem ausgewerteten SQL von #338 bei f327e5a abgeglichen. Berichts- und Testabfrage syntaktisch als ein SELECT geprüft. 94 lokale Unit-Tests einschließlich VK-05 und Saatgut sowie Ruff grün. Kein lokaler Prüfstand. Nächster Schritt ist der PostgreSQL-Nachweis im PR mit bericht(require_db), danach die getrennte Bestandsprüfung vor einer Entscheidung über #338. Keine Daten erhoben und keine Migration freigegeben. VK-05 bleibt für API und Maske offen.

## M4-VK05-API-20261213 — zur Abnahme, Codex

Offener API-Teil aus VK-05. Besitz: app/api/v1/endpoints/o2c_chain.py, tests/test_vk05_api.py, CRM-API-Doku, VK-05-Abnahmeblatt, Impact-Notiz und abgeleitete Register. Lesende Kontrollliste und PDF mit geprüfter Identität und Mandant. Keine Migration und keine Buchung.

Stand 13.12.2026 auf main c3a00ef nach #348. [API-Übergabe](handoffs/vk05-api-20261213-impact-note.md). Zwei POST-Abfragen für Vorschau und PDF, beide ohne Buchung. Rechnungsrolle am Router und zusätzliche Belegprüfung im Dienst. 22 HTTP-Tests mit simulierten Claims und DB-Sitzung, insgesamt 116 lokale Unit-Tests grün. Ruff, Rollenprüfung, acht Abnahmeblätter, Architekturabgleich und OpenAPI grün. ADR-Navigation nachgeneriert und separat grün geprüft. vor_push stoppte mangels TEST_DATABASE_URL. PostgreSQL und Quality Gate in PR-CI prüfen. Weiter mit der Verkaufsmaske samt Browsernachweis und unverbindlichem Probedruck. VK-05 bleibt P1.

\#348 wurde nach neun grünen Workflows übernommen. [PostgreSQL-Job](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/49061305383/job/150913298341) bestätigt test_aliase_mehrdeutigkeit_und_mandantengrenze mit bericht(require_db) und synthetischen Werten. Keine Bestandsprüfung. Vor #338 bei f327e5a Schutz der verwertbaren Stammdaten und Prüfung der Produktivmarke vor DROP COLUMN entsprechend ADR vom 08.12. klären. Der Bot-PR nach #343 ist weiter offen.

## M0-VK05-ADR-349-20261213 — zur Abnahme, Codex

Offen aus Docs Governance in #349, Job 150947167121. Besitz: docs/adr/adr-vk05-kontrolle-20261213.md und dieser Eintrag. Status, Datum und Abschnitte nach bestehendem Governance-Vertrag prüfen. Keine Änderung der Gates.

Die vier Fehler des Governance-Jobs wurden lokal reproduziert. Status bleibt Proposed, Datum und Abschnitte sind jetzt maschinenlesbar. Alle fünf Dokumentationsprüfungen und der datenbankfreie Preflight für die Nachlieferung bestanden. vor_push ohne TEST_DATABASE_URL gestoppt. Nächster Schritt ist der neue CI-Lauf für #349 vor Übernahme in main. Browserabnahme bleibt offen.

## M4-VK05-ZIELVERSION-20261213 — zur Abnahme, Codex

Ziel: Die bereits im HTTP-Vertrag vorhandene expected_version bei der Übernahme weiterer Lieferscheine bis zum gesperrten Zielbeleg durchreichen und veraltete Maskenstände vor dem Schreiben ablehnen. Besitz: app/services/docflow_service.py, app/api/v1/endpoints/docflow.py, tests/test_vk05_quellsperre.py, VK-05-Handshake und dieser Eintrag. Abnahme: Wiederholung bleibt idempotent; aktuelle Zielversion übernimmt; abweichende Zielversion stoppt vor Quellabfrage und Positionen. Keine Migration und keine Buchungsfreigabe.


Stand 13.12.2026 auf main 5e3a446: expected_version wird vom HTTP-Endpunkt an DocflowService durchgereicht und nach der Zielsperre geprüft. Veraltete Zielversion stoppt vor Quellabfrage und Positionslesen; idempotente Wiederholung bleibt unverändert. Zwei neue Unit-Verträge sowie die drei PostgreSQL-Parallelfälle sind für CI eingereicht. Lokal kein Prüfstand und kein Windows-Arbeitsbereich. Nächster Schritt: PR-CI einschließlich vollständigem Backend und PostgreSQL auswerten, danach angemeldeter Browserlauf und bediente Mehrfachauswahl.


## M4-VK05-QUELLSPERRE-RLS-20261213 — zur Abnahme, Codex

Offener Befund im Browser-Vorlauf auf valeo_probe mit valeo_agent. Besitz: tests/test_vk05_quellsperre.py und dieser Eintrag. Ziel: den eigenen synthetischen Mandanten für beide Sitzungen einschließlich Aufbau und Aufräumen setzen. Abnahme: alle drei Sperrfälle mit aktiver Zeilensicherheit. Keine Rollen-, Schema- oder Produktionsänderung.

Stand 13.12.2026: Der eigene UUID-Mandant wird jeder neuen Testverbindung als app.tenant_id mitgegeben. Auf valeo_probe (Revision mengeneinheitengruppe_artikel_20261211) mit valeo_agent und aktiver RLS alle 95 VK-05-Tests bestanden, darunter Nummer, Kennung und Umwandlung mit nachgewiesener Blockierung. Ruff grün. Keine Migration.

## M4-VK05-AUSWAHLVERTRAG-20261214 — zur Abnahme, Codex

Ziel: Vor der spaeteren atomaren Entwurfserstellung eine ausdrueckliche Auswahl aus Lieferschein-ID und erwarteter Version erneut gegen Mandant, Kunde, Niederlassung, Zeitraum und Waehrung pruefen. Besitz: `app/api/v1/endpoints/o2c_chain.py`, `app/services/o2c_chain_service.py`, `tests/test_vk05_auswahlvertrag.py`, `packages/frontend-web/src/components/sales/InvoiceControl.tsx`, zugehoeriger Komponententest, eigener Handoff und dieser Eintrag. Abnahme: leere, doppelte, fehlende oder veraltete Auswahl sowie gemischte Waehrungen stoppen; eine gueltige Auswahl liefert nur die aktuelle Restmenge der ausgewaehlten Lieferungen. Keine Reservierung, Buchung, Migration oder neue Datenbank.

Stand 14.12.2026: `POST /sales/o2c/invoice-selection` prueft interne Kennungen und Versionen gegen denselben Filter und liefert genau eine Waehrungsgruppe. Die Maske sendet nur ausgewaehlte Kennungen und angezeigte Versionen und verwirft den Pruefstatus bei jeder Aenderung. 98 DB-freie VK-05-Regressionstests (zusaetzlich 3 PostgreSQL-Faelle abgewählt), 11 Komponententests, Ruff und fokussierte Typpruefung gruen; OpenAPI nachgeneriert. Agent-Handbuch und alle DB-freien Preflight-Checks gruen. [Handoff](handshakes/codex-vk05-auswahlvertrag-20261214.md). Die atomare Entwurfserstellung bleibt ein eigenes Schreibpaket mit erneuter Pruefung unter Sperre.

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

18 Abschnitte ins [Archiv](archive/workboard-abgeschlossen-2026-12-18.md) verschoben. Volltextvergleich und relative Links geprüft. Nächster Schritt ist der Abgleich der offenen Meilenstein-IDs.

## M0-ABSCHNITT-20261218 — zur CI-Abnahme, Codex

Besitz: agent_workboard_supervisor.py, zugehöriger Test und Übergabe. Ziel: keine Übernahme fremder Claims oder Prüfkommandos über Abschnittsgrenzen.

## M4-GEOJSON-WEBGL-20261218 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. GeoJSON mit Nullkoordinaten, Dateiaustausch und erneuter Zustimmung im Browser prüfen.

## M2-PICK-20261218 — zur CI-Abnahme, Codex

Besitz: WarehouseService.confirm_pick_list, WMS- und DocFlow-Tests, generierte RLS-Matrix und Übergabe. Fehlenden Lagerplatz vor Buchung ablehnen und Positionen an Mandant und Pickliste binden.

## M4-POI-RASTER-20261218 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. Opt-in-Test echter OSM-Antworten mit synthetischen Punkten.

## M0-STATUSLISTE-20261218 — zur CI-Abnahme, Codex

Besitz: Workboard-Supervisor, Tests und Übergabe. Statuszusätze nur in der Liste auswerten, ohne Claims zu erweitern.

## M4-POI-DIALOG-20261218 — zur CI-Abnahme, Codex

Besitz: CRM-Info-Karte im LaunchpadBoard-Test und eigene Übergabe. Lokale Daten beim erneuten Öffnen prüfen.

## M4-PICK-MENGEN-20261218 — zur CI-Abnahme, Codex

Besitz: Mengenprüfung in confirm_pick_list, test_wms_pick_link, RLS-Matrix und Übergabe. Ungültige Mengen vor Bestandsbewegungen abweisen.

## M4-PICK-DOCFLOW-20261218 — zur CI-Abnahme, Codex

Besitz: test_lieferschein_pickliste_docflow und Übergabe. Übermenge nach Teilbuchung abdecken.

## M0-ZAP-FULL-20261218 — zur CI-Abnahme, Codex

Besitz: Full-Scan-Berichtsprüfung in security-scan.yml, eigener Test und Übergabe. Leere oder unvollständige Berichte blockieren.

## M4-WMS-TRANSFER-20261219 — zur CI-Abnahme, Codex

Besitz: WarehouseService.transfer_bin_to_bin, WMS-Test und Übergabe. Beide Bewegungen gemeinsam buchen oder zurückrollen.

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

## CRM-POI-INVALID-20261219 — zur CI-Abnahme, Codex

Besitz: check-poi-webgl.mjs und Übergabe. Fehlerhaften Dateiwechsel im Browser prüfen.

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

## M4-COUNT-COMPAT-20261220 — zur CI-Abnahme, Codex

Besitz: Mandantengrenze der drei Inventurmethoden im InventoryCompatService und zugehörige Tests.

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
