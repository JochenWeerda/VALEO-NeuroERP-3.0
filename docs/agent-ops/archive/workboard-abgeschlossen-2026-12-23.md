---
title: Workboard-Archiv vom 23.12.2026
type: reference
audience: [agent, entwickler]
owner: Claude Code
status: archiviert
last_reviewed: 2026-12-23
version: 1.0.0
description: 25 Abschnitte aus dem aktiven Workboard, deren Ziel nachweislich in main gemergt ist.
---

# Abgeschlossene Arbeiten bis 23.12.2026

Abgleich durch Claude am 23.12.2026 (Nutzerauftrag: auch fremde Eintraege aendern, wenn vorteilhaft). Jeder Abschnitt nennt im Kopf
den gemergten PR, der sein Ziel umsetzt, oder eine abgeschlossene Slice-YAML. Der Wortlaut ist unveraendert; nur der Status im Kopf
ist nachgezogen. Nicht archiviert wurden Abschnitte, deren genannter PR nur Kontext ist (etwa #147 und #237).

## M0-CRM-AI-LIGHTGBM-CVE-20261222 — gemergt (#480), Codex

Releaseblocker aus Service Security: `lightgbm==4.6.0` ist von CVE-2026-92786 / GHSA-fhjh-xqqj-cjf5 betroffen; der Scanner nennt keine Fixversion. Die Repository-Suche findet keinen LightGBM-Import, und der bestehende Slice SERVICE-CRM-AI-HF-UNUSED-20260915 dokumentiert LightGBM bereits als ungenutzt. Claude hat den Akutfix parallel in #474 mit Commit 2e407445 integriert. Dieses Paket dupliziert die Entfernung nicht; Ziel ist der unabhängige Nichtimport-/Nichtpin-Vertrag ohne Ignore oder Gate-Ausnahme. Dateibesitz: `services/crm-ai/requirements.txt`, neuer fokussierter Vertragstest, eigener Slice und Handshake sowie nur dieser Workboard-Abschnitt. Keine Datenbank-, Migrations-, Laufzeit- oder Produktivschaltung. Abnahme: Import-/Pin-Prüfung, Service-Abhängigkeitsaudit, fokussierte Tests und vollständige PR-CI. Main-Nachweis: Pin durch #474/2e407445 entfernt. Hier implementiert: AST-Vertrag gegen erneuten Import und Manifest-Vertrag gegen erneuten Pin; keine Ignore-Entscheidung.

## M0-PILLOW-EVIDENCE-HARDENING-20261222 — gemergt (#484), Codex

Nachzug zu #481/#482 ohne Akutkorrektur zu duplizieren. Besitz: `scripts/security_dependency_gate.py`, zugehöriger Test, Pillow-Entscheidungen in `config/security/dependency-decisions.json`, ausschließlich der Python-Audit-Artefaktblock in `.github/workflows/quality-gate.yml`, eigener Slice/Handoff und dieser Abschnitt. Ziel: Root-, crm-ai- und crm-analytics-Manifeste sowie Control-Code per SHA-256 an die befristeten Entscheidungen binden; jede Änderung invalidiert die Freigabe. Rohbericht und Entscheidung im Quality Gate erhalten. Keine Dependency-, Servicecode-, Datenbank-, Migrations-, Container- oder Produktivänderung.

## KASSE-NEUAUFBAU-20261221 — abgeschlossen 22.12.2026 (K1 #471 bis K6b #482, Scanner #485), Claude

Abschluss 22.12.2026: K1 bis K6 und der Handscanner sind in main (a3539050c); die lokale Vorschau läuft auf diesem Stand. Offen bleiben nur die Freigabekriterien beim Nutzer: echte TSE, Bondrucker und Abnahme der Kartenzahlung (Geldtransit 1360/1460) durch den Steuerberater. Die Pillow-Ausnahme im Security-Gate läuft am 21.01.2027 ab.

Nutzerauftrag 21.12.2026. [ADR](../adr/adr-kasse-neuaufbau-20261221.md) mit den Schritten K1 bis K6. K1 (Zweig `claude/kasse-k1-20261221`): Verkaufsdienst und API. Dateibesitz: `app/services/pos_verkauf.py`, `app/api/v1/endpoints/pos_verkauf.py`, `app/services/fiscalization/`, `tests/test_pos_verkauf.py`; in K2 `components/mask-builder/specialized/pos/` und ein Eintrag in `specialized/registry.ts`. K1 gemergt (#471). K2 (Zweig `claude/kasse-k2-20261221`): Verkaufsmaske `pos/terminal` mit Spezialbaustein `pos_workbench`. Hinweis an Codex: je ein Listeneintrag in `mask-builder/schema.ts` und `UniversalMaskRenderer.tsx` (neuer Bausteintyp); Compiler, Renderplan, Feldgrößen und Dichte bleiben unberührt. `components/GlobalButtonHandler.tsx` ist entfernt: Der globale Klick-Abfang fing jeden Knopf mit „drucken“, „export“ oder „löschen“ im Text ab, bevor dessen eigene Funktion lief. K2 = #472. K3 (Zweig `claude/kasse-k3-20261221`, auf K2 gestapelt): Rückgabe und Storno zum Originalbon (`app/services/pos_ruecknahme.py`, `specialized/pos/ruecknahme.tsx`), Listen `pos/retoure` und `pos/suspended-sales` mit echten Daten; `/pos/retoure`, die alten Wege für pausierte Verkäufe, `pos_compat_service.py` und `lib/api/pos.ts` entfernt. `Breadcrumbs.tsx`: Menüpunkte heißen in der Brotkrume wie im Menü. K3 = #473. K4 (Zweig `claude/kasse-k4-20261221`, auf K3 gestapelt): Kassentag mit Anfangsbestand, Einlage, Entnahme, Kassensturz und Z-Bon (`app/services/pos_kassentag.py`, `app/api/v1/endpoints/pos_kassentag.py`, `specialized/pos/kassentag.tsx`, Migration `pos_kassentag_20261221`); alter Tagesabschluss in `compat.py` und `kasse_tagesabschluss.py` entfernt; Listen `kasse/tagesabschluss`, `pos/tagesabschluss-enhanced`, `pos/tse-journal`, `fibu/kassenbuch-liste` mit echten Daten. K4 = #474. K5 (Zweig `claude/kasse-k5-20261221`, auf K4 gestapelt): TSE-Ausfall ohne Verkaufsstopp (`fiscalization/service.py`: Zustand `AUSFALL`, Ausfallzeiträume `domain_pos.pos_tse_ausfaelle`), Notbetrieb ohne Netz (`specialized/pos/notbetrieb.tsx`, `notbon-warteschlange.ts`), Nachbuchen `POST /pos/notbons` mit Klärliste `pos/klaerfaelle` (`app/services/pos_notbetrieb.py`, `app/api/v1/endpoints/pos_notbetrieb.py`, Tabelle `domain_pos.pos_klaerfaelle`, Migration `pos_notbetrieb_20261221`); `/pos/checkout` (`pos_retoure.py`) und `lib/services/pos-offline-queue.ts` entfernt. K5 = #479. K6a (Zweig `claude/kasse-k6a-20261222`, auf K5 gestapelt): Gutscheine verkaufen (eigener TSE-Vorgang `GUTSCHEIN`) und als Zahlart einlösen (`app/services/pos_gutschein.py`, `app/api/v1/endpoints/pos_gutscheine.py`, `specialized/pos/gutschein.tsx`, Tabellen `domain_pos.pos_gutscheine`/`pos_gutschein_bewegungen`, Migration `pos_gutscheine_20261222`); `FiscalLine.gutschein` (Satz `NULL`, eigene Schlüssel im Brutto je Satz); Stumpf `domain_erp.gift_cards` und Brücke `/pos/gift-cards` entfernt, Liste `pos/gift-cards` auf das Gutscheinkonto.

## M2-LAYOUT-HINTS — gemergt (#470), Codex Cloud

Offener Folgeauftrag aus #467. Besitz: Renderplan-Helfer, Compiler, FastFormRenderer, Meridian-Prüfung, eigene Tests und Übergabe. Abnahme: optionale automatische Breiten und Gruppen, stabile Layoutvorschläge, unveränderte Standardmaske, Geometrie im Browser. Risiko: kurze Felder mit Bedienicons. Keine DB oder lokale Laufzeit. [Übergabe](handshakes/codex-layout-hints-20261221.md)

## BUSINESS-TIME-RATCHET-20260930 — abgeschlossen (Slice-YAML; Abgleich 23.12.2026)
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

## L3-JOURNAL-SOURCE-20260910 — abgeschlossen (Slice-YAML; Abgleich 23.12.2026)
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

## VVVO-FAELLIGKEIT-20261105 — gemergt (#112; Abgleich 23.12.2026), Codex Lead

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Folgeslice im eigenen VVVO-Zweig: Faelligkeitsliste muss ueberfaellige und heute/bis Stichtag faellige eigene Eintraege sowie offene Eintraege ohne Prueftermin zeigen. NULL bedeutet Klaerungsbedarf, keine behauptete erfolgte Pruefung. Mandantenfilter bleibt fuer die gesamte ODER-Gruppe verbindlich; Stichtag aus business_today statt Serverdatum. Dateibesitz: list_faellige_vvvo_pruefungen im vorhandenen Service, zugehoeriger PostgreSQL-TEMP-Test, abgesenkte Business-Time-Baseline und eigene QA/Handshake. Abnahme: Grenzen 0/30 Tage, NULL, Ueberfaelligkeit, Fremdmandant und Gegenprobe; keine neue API/Maske/Migration.

VVVO-FAELLIGKEIT Recherche-Nachtrag: Nutzer fragt nach Einsatzpflicht der VVVO-Nummer. Besitz zusaetzlich eigene Fachnotiz docs/quality-assurance/vvvo-nummer-fachgrundlagen-20261105.md. Primaerquellen ViehVerkV §26, QS Futtermittelwirtschaft 2026 §4.20.1, Niedersaechsische … (gekuerzt; Volltext unter VVVO-FAELLIGKEIT-20261105 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-ROHWARE-TENANT-20261115 — gemergt (#145; Abgleich 23.12.2026), Codex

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

## CUSTOMER-MASTER-COMPLETENESS-20261117 — gemergt (#153; Abgleich 23.12.2026), Codex Lead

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

## CUSTOMER-COMMUNITY-ISOLATION-20261117 — gemergt (#163; Abgleich 23.12.2026), Codex Lead
Ziel: bestaetigte mandantenuebergreifende Leser/Schreiber bei Partner-Gemeinschaftsmitgliedern schliessen: Community bleibt gemeinsamer Katalog, Mitglied muss eigenem Partner und URL-Community entsprechen; globale Katalogpflege mit vorhandener Adminrolle absichern. Besitzer profile_backend: app/services/business_partner_service.py nur Community-Mitglieder, app/api/v1/endpoints/business_partners.py nur Community-Katalog-/Mitgliedswege und entfallender globaler Partnerpruefer; neue kleine Hilfsmodule/Tests falls erforderlich, Quell-Godfile darf nicht wachsen. Lead besitzt QA/Handshakes/Inventare. Kein neues Tabellenmodell/DDL/DB/Container, gemeinsamer Probe nur abgestimmt und rollbackisoliert. PR153-CI laeuft unveraendert auf cd2644b92; neuer Sicherheits-Slice separat, kein Abbruch laufender gruener Nachweise.

CUSTOMER-COMMUNITY Zwischenabnahme: 9 Unit+1 PostgreSQL-Vertrag als valeo_agent
mit zwei Mandanten gruen; fremde Mitgliederdaten und falsche URL-Community
abgewiesen, erlaubte Wirkung nachgewiesen, alleszurueckgerollt. Angrenzende49
Partner-/Profil-/HTTP-Vertraege plus3 Metadatenvertraege gruen. Endpoint2704LOC,
Baseline nurgesenkt. Expliziter Kunden-Agentenvertrag kennzeichnet neue Bank-/
Steuer-/Kontakt-/Datenschutzfelder sensibel; keine Rechte durch Tool-Sichtbarkeit.
Quell- und Rechtekorrektur lokal fertig, generierte Artefakte/Integration folgen.

## M0-CONSOLIDATED-CI-20261123 — gemergt (#163; Abgleich 23.12.2026), Codex Lead
Ziel: aktualisierten Kundenstamm-PR160 mit eigenem Mandanten-/Vor-Push-/Effect-Schutz konsolidieren, engen Integrationsdiff pruefen, einen PR-CI-Nachlauf starten. Dateibesitz: eigene Integrationscommits, QA/Handshake/Workboard; Claudes PR161 unveraendert. Keine DB-Wartung, keine doppelten Volltests. Abnahme: finaler Head im PR nachvollziehbar, CI-Ergebnis ehrlich je Gate, keine roten Checks umgehen.

M0 konsolidiert23.11: PR160-Head9b27b57d9 integriert,36 gezielte Tests gruen, keine fachliche Aenderung im Integrationsdiff. Effect ist Ursache der neuen Dependency-Rotlaeufe; Backend-Evidence bleibt absichtlich an erfolgreiches Gesamtgate gebunden. QA m0-consolidated-ci-20261123; neuer PR-Nachlauf folgt, keine Gesamtfreigabe.

## M0-PR163-SONAR — gemergt (#163; Abgleich 23.12.2026), Codex Lead
Sonar auf dfabfb63c: 75,6 Prozent neue Coverage und Wartbarkeit B. Besitz: Community-Routen/Tests, gezielte weitere Befunde und OpenAPI. Kanalzweig bleibt getrennt; keine Gate-Absenkung.

PR163-Sonar: 14 nicht abgedeckte neue Zeilen in Community-Routen ermittelt. Sechs HTTP-Fehlerfaelle und vertrauenswuerdige Mandantweitergabe neu getestet. 16 gezielte Tests bestanden. Fehlercodes dokumentiert, doppelte Meldung zentralisiert, Testassertionen getrennt, OpenAPI und Studio-Artefakte erzeugt. Gatebewertung auf neuem Head offen.

PR163 auf main 602394bd9 nachgezogen. Abdeckung war im Nachlauf gruen; einziger offener Sonar-Befund S1192 zum Filterhinweis im Maskenbatch zentralisiert. 43 gezielte Tests und Godfile-Pruefung gruen; OpenAPI und Studio-/Handbuch-Artefakte synchron. Neue Gesamt-CI und Review offen.

## M2-NAVIGATION-CONTRACTS — gemergt (#178; Abgleich 23.12.2026), Codex Lead
Besitz: reine vorhandene DMS- und Duengemittel-Navigationen in den kanonischen Maskendefinitionen und deren erzeugte Register. Nur bereits verdrahtete UI-Aktionen deklarieren; Funktionsumfang und Ratschenabnahme pruefen.

M2-NAVIGATION-CONTRACTS: DMS-Vorschau und Artikelnavigation sowie Duengemittel-Quellbeleg als bestehende lokale Effekte deklariert. Inventar auf Basis 602394bd9 gruen: genau drei undeclarierte Eintraege entfallen, 292 -> 289. Andere Listen unveraendert. Studio-Katalog synchron; kein neuer Serverbefehl. Browserabnahme offen.
M2-NAVIGATION-CONTRACTS: Besitz erweitert auf vorhandene Quellspruenge in Dokumentenruecklauf, Produktionsleitstand, Chargenbearbeitung, Inventurnebenlaeufen, Fremdware und Rechnungstapel.

M2-NAVIGATION-CONTRACTS: sieben vorhandene Quellspruenge deklariert, Inventar gruen 289 -> 282. Uebrige Ratschen unveraendert. GitHub-/Browserabnahme offen. PR163 inzwischen konfliktbehaftet und Sonar weiterhin rot; separat an aktuellen main-Stand angleichen.

## M2-HARVEST-INSPECT — gemergt (#179; Abgleich 23.12.2026), Codex Lead
Besitz: inspect_rule in der Ernte-Regeldefinition und generierte Register. Vorhandene Zeilenauswahl als lokale Aktion freistellen und Ratsche pruefen.

M2-HARVEST-INSPECT: vorhandene Regelwahl als lokale Aktion load_row deklariert. Sie verwendet bereits geladene Regelzeilen und denselben Handler wie die Zeilenauswahl. Zwei Fachvertraege gruen, Inventar 18 -> 17 nicht verfuegbare Aktionen, uebrige Ratschen unveraendert. Browserabnahme offen.

## M0-I18NEXT-GHSA-6JCC-20261123 — gemergt (#183; Abgleich 23.12.2026), Cursor (M0)
Meilenstein: M0 (main ohne rote Laeufe). Owner: Cursor.
Befund: Advisory GHSA-6jcc-5g8w-32mx (i18next deepExtend, DoS, moderate, veroeffentlicht 23.11.2026 20:53 UTC) sperrt den Node-Dependency-Gate aller PRs (i18next 25.5.3, behoben ab 26.3.4).
Ziel: Herstellerfix statt Backport (ADR-080): i18next auf ^26.3.4 im Frontend, Lockfile; react-i18next 16 erlaubt i18next >= 25.10.9. Code nutzt keine in 26.0.0 entfernte Option (initImmediate, interpolation.format, simplifyPluralSuffix).
Dateibesitz: packages/frontend-web/package.json (nur i18next), pnpm-lock.yaml, QA docs/quality-assurance/i18next-ghsa-6jcc-20261123.md.
Abnahme: Dependency Scan, Python and Node Dependency Audit, Frontend-Tests und -Build gruen.

main 4859a973d integriert. Dessen i18next-Aufloesung 26.7.2 uebernommen; Frozen-Lockfile-Installation und echter Sprachwechseltest gruen.

Review PR 179: Rollenzuordnung aus dem Endpunkt erzeugt (admin erforderlich), HTTP prueft jetzt menschliche Identitaet entsprechend CLI und Studio. 10 HTTP-Tests, 17 Frontend-Rollentests sowie 11 Registrierungs- und OpenAPI-Vertraege bestanden. GitHub-Pflichtreview braucht eine berechtigte Kennung ausserhalb der PR-Autorenschaft.

## M0-E2E-FULL-UAT-20261123 — gemergt (#182; Abgleich 23.12.2026), Cursor (M0)
Meilenstein: M0 (main ohne rote Laeufe). Owner: Cursor. Abgegrenzter Teil aus M0-CI-GESAMTBASIS-20261115 (Codex); Sonar-Abdeckung und Runtime API Sweep bleiben bei Codex. Handshake: docs/agent-ops/handshakes/cursor-an-codex-m0-e2e-full-uat-20261123.md.
Befund (Lauf 45156197226, main bbe18fb8f): alle 21 roten @full-Tests (CRM 360 16, Zahlungsabgleich 3, POS-Fiskalisierung 2) stehen auf der SSO-Anmeldeseite. .github/workflows/e2e-full.yml startet weder Test-Keycloak noch Postgres/Redis, installiert keine Python-Abhaengigkeiten und migriert nicht; seit dem Wegfall des Dev-Tokens (12.10.2026) ist der Lauf deshalb unangemeldet. Workflow rot seit mindestens 09.11.2026.
Ziel: Full-UAT-Workflow wie e2e-critical.yml mit echter Anmeldung (scripts/ci/e2e_keycloak.sh), Datenbank und Backend; Browser-Specs mit echter Sitzung; danach echte Fachfehler einzeln beheben. Keine Gates senken, keine Tests entschaerfen oder ueberspringen.
Dateibesitz: .github/workflows/e2e-full.yml, playwright.config.ts (nur Projekt full), playwright.anmeldung.mjs (Browser-Sitzung als storageState), .gitignore (nur playwright/.auth/), playwright-tests/helpers/anmeldung.ts, playwright-tests/specs/crm/crm360-*.spec.ts, playwright-tests/specs/finance/payment-matching.spec.ts, playwright-tests/specs/pos/fiscalization-admin.spec.ts, QA docs/quality-assurance/m0-e2e-full-uat-20261123.md.
Abnahme: workflow_dispatch von e2e-full.yml auf dem Branch gruen; danach naechtlicher Lauf auf main gruen.
Stand 23.11.2026: Anmeldung und Stack laufen (Lauf 45173550757). Restliche Fehlschlaege pruefen Funktionen der Altmasken, die in den Studio-Masken fehlen. Nutzerentscheid 23.11.2026: Specs auf die heutigen Masken umschreiben; Tests fuer fehlende Funktionen bleiben als test.fixme mit Luecken-ID stehen und werden mit Schliessen der Luecke wieder scharf. Zahlungsabgleich: Import und Saldenvergleich echt geprueft, Zuordnung -> M3-BANK-ZUORDNUNG-UI. POS: Tagesabschluss -> M3-KASSENABSCHLUSS-EIN-WEG-20261119 (offen: Maskenaktion). CRM: crm360-model-based und crm360-revenue-handover (gemockte KIM-API gegen das entfallene Cockpit #crm-main-viewport) ersetzt durch crm360-kundenakte.spec.ts gegen den echten Stack (Neuanlage, Register, Bearbeiten, Aktivitaet samt Pflichtfeldfehler); fehlende Cockpit-Funktionen -> M4-CRM-KUNDENAKTE-PARITAET. Zusaetzlicher Dateibesitz: playwright-tests/specs/crm/crm360-*.ts, playwright-tests/helpers/interactionGuard.ts (nur expectCrm360RoundTrip entfernt).
Fachfehler aus Lauf 45281437646 behoben: Sprungnavigation der durchgehenden Belegseite (SectionPageRenderer) landete zu frueh, weil auf dem Weg nachgeladene Abschnitte das Ziel verschoben (Kundenakte: Klick auf "Praesente" endet bei "Historie"). Das Ziel bleibt nach dem Sprung JUMP_PIN_MS lang angeheftet und wird bei Hoehenaenderung nachgefuehrt; eigenes Scrollen (Rad, Touch, Zeiger, Scrolltasten) loest es. Dateibesitz zusaetzlich: packages/frontend-web/src/components/mask-builder/renderers/SectionPageRenderer.tsx, packages/frontend-web/src/__tests__/components/mask-builder/section-page.test.tsx. Befund 422 bei Aktivitaet anlegen -> Codex (CRM-ACTIVITY-CANONICAL-20261029, Handshake-Nachtrag).
Stand 23.11.2026 abends: workflow_dispatch-Lauf 45285135642 auf d8963888a gruen (9 bestanden, 15 test.fixme mit Luecken-ID, 0 rot). Offen: Merge von PR #182, danach naechtlicher Lauf auf main. Nach Merge #183 (i18next) Branch auf aktuellen main gebracht.

## M3-BANK-ZUORDNUNG-UI-20261123 — gemergt (#241; Abgleich 23.12.2026), Codex, P1 (M3, Bahn Fibu)

Dateibesitz: Bank-Workbench, ScreenDefinition, generierte Verträge und Bankabgleich-Browserfälle. Die manuelle Bestätigung nutzt die vorhandene transaktionale Zahlungszuordnung.

Dateibesitz erweitert auf die lesende Vorschlagsabfrage in `payment_matching.py` und ihre gezielten Tests. Vorschläge müssen dieselbe Zahlungsrichtung, Währung und Betragsgrenze wie die Bestätigung einhalten. Der automatische Buchungsweg behält seine Regeln.

Die Workbench verwendet stabile Bankzeilen-IDs, lädt Vorschläge lesend und bestätigt die Zuordnung über den Zahlungsabgleich. Die Auto-Match-Quote verwendet die Herkunft aus dem Buchungsprotokoll. Browserabnahme mit echtem offenem Posten steht aus.
Befund aus M0-E2E-FULL-UAT: finance/bank-abgleich (bank-surface.tsx) kann Kontoauszuege importieren und Salden vergleichen, bietet aber weder manuelle Zuordnung einer Bankzeile zu einem offenen Posten noch Zuordnungsvorschlaege noch Abgleichkennzahlen. Das Backend hat /api/v1/finance/auto-matching/match und /match/{line_id}/apply. Abnahme: die drei test.fixme in playwright-tests/specs/finance/payment-matching.spec.ts sind scharf und gruen.

## STAMM-GEBINDE-STAMM-BELEG-20261124 — gemergt (#191; Abgleich 23.12.2026), Claude Code (M4)
Meilenstein: M4 (Mengeneinheiten nach a.eins, Schnitt 2b-1, gestapelt auf PR #186 und #187). Gebindefelder und LVS-Relevanz 0/1/2 am Mengeneinheiten-Stamm, Stufenfaktoren (domain_shared.artikel_gebindefaktoren, RLS je Befehl) mit serverseitiger Pflegepruefung, unveraenderliches Berechnungsabbild je Belegposition (document_items.gebinde_berechnung, Trigger), app/services/gebinde_aufloesung.py als einziger Rechenweg mit Stammdaten. Offen 2b-2: LVS-Buchungsverantwortung mit persistenter Idempotenz, Masken, Belegfluesse (Verwiegung, Teillieferung, Retoure, Storno).
## M4-BESTANDSBUCHUNG-KONSOLIDIERUNG-20261124 — gemergt (#194, #200, #201, #205; Abgleich 23.12.2026), Claude Code (M4)
Meilenstein: M4 (LVS-Zielarchitektur, Nutzerentscheid 24.11.2026). Analyse: 13 Stellen schreiben am Buchungsdienst InventoryService.process_stock_movement vorbei ins Bestandsjournal, neun davon ohne Artikelbestand. Zielbild und Reihenfolge docs/design/bestandsbuchung-wege-konsolidierung.md; Ratsche tests/test_bestandsjournal_schreiber_ratsche.py (Baseline nur senken). Naechste Schritte: Dienst um Buchungsschluessel erweitern, Wege umstellen, LVS 2 buchend.

## M4-BESTANDSBUCHUNG-KONSOLIDIERUNG-20261124 — gemergt (#194, #200, #201, #205; Abgleich 23.12.2026), Claude Code (M4)
Meilenstein: M4 (LVS-Zielarchitektur, Nutzerentscheid 24.11.2026). Analyse: 13 Stellen schreiben am Buchungsdienst InventoryService.process_stock_movement vorbei ins Bestandsjournal, neun davon ohne Artikelbestand. Zielbild und Reihenfolge docs/design/bestandsbuchung-wege-konsolidierung.md; Ratsche tests/test_bestandsjournal_schreiber_ratsche.py (Baseline nur senken). Naechste Schritte: Dienst um Buchungsschluessel erweitern, Wege umstellen, LVS 2 buchend.

## SELF-BILLING-ATOMIC-M3-KONSOLIDIERUNG — gemergt (#232; Abgleich 23.12.2026), Cursor Cloud (Claim-Owner)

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

## ACTIONS-BUMPS-20261222 — gemergt (#488), Claude

Dependabot #475-#478 gebuendelt (Plan 15.12. Paket 4): codecov/codecov-action 3/5 -> 7, SonarSource/sonarqube-scan-action 6 -> 9, actions/cache 4 -> 6, docker/metadata-action 5 -> 6. Genutzte Eingaben (`args`, `files`, `flags`, `name`, Umgebungsvariablen) gelten unveraendert. Einzel-PRs scheiterten an der Docs/Code-Sync-Pruefung (Workflowaenderung ohne Workboardzeile).

## TSE-FISKALY-SANDBOX-20261222 — gemergt (#493, 23.12.); Sandbox-Abnahme wartet auf die Secrets FISKALY_API_KEY/FISKALY_API_SECRET, Claude (M6)

Nutzerauftrag 22.12.2026: fiskaly SIGN DE v2 als erster Referenzprovider. Vorhandene Provider-Schicht `app/services/fiscalization` wiederverwendet; fiskaly vertragsgemaess (tx_revision, CASH/NON_CASH, Betraege mit zwei Stellen, Token-Ablauf), TEST/LIVE strikt getrennt (`FISKALY_ENV`, Gegenpruefung `_env`), in Produktion nur LIVE, Konfigurationsfehler sind kein Ausfall, Testbelege gekennzeichnet und nie gebucht, Zertifikatsueberwachung, TSE-Export mit TAR-Pruefung, TSS-Einrichtung (LIVE nur mit Freigabe), Sandbox-E2E mit Workflow `fiskaly-sandbox` (Secrets). Altweg `/admin/pos/tse/*` entfernt. Offen: Sandbox-Zugang des Nutzers (hub.fiskaly.com) als GitHub Secrets, DSFinV-K-Validierung (TSE-04). [Doku](../architecture/pos-fiscalization-providers.md)

## KASSE-GELDTRANSIT-GT01-04-20261223 — erledigt (#496 Kern, #497 Maske, 23.12.), Claude (M3)

ADR-FIN-CASH-001 GT-01 bis GT-04: Bargeld zwischen Kasse und Bank je Vorgang mit Transitreferenz `GT-…` (Bewegung, Buchungszeile des Tagesabschlusses). Neue Tabelle `domain_pos.pos_transit_abgleiche` (nur fortgeschrieben, RLS), Dienst `app/services/pos_geldtransit.py`, Fibu-Wege `GET /finance/geldtransit/offen` und `POST /finance/geldtransit/{referenz}/bestaetigen` (Bank gegen Geldtransit zum Buchungstag der Bank; Bankzeile genau einmal; Teilbetraege). Tests `tests/test_pos_geldtransit.py` (8). Maske `finance/geldtransit` (Studio-Liste, Zeilenaktion „Mit Bankzeile bestätigen“; ohne Angabe die eine Bankzeile mit der Referenz) nachgezogen 23.12.

## KASSE-KARTENVERRECHNUNG-FIBU03-20261223 — erledigt (PR #495 gemergt 23.12.), Claude (M3)

ADR-FIN-CASH-001 FIBU-03: Kartenzahlungen des Tagesabschlusses auf eigenes Verrechnungskonto SKR03 1361 / SKR04 1461 statt Geldtransit (Bargeldtransit bleibt 1360/1460). Migration `pos_kartenverrechnung_20261223` legt das Konto je Mandant mit Kontenrahmen an, Gebuchtes bleibt. Ersteinrichtung SKR03 fuehrt 1361. Offen: Ausgleich ueber die Acquirer-Gutschrift im Bankabgleich, Nummer mit der Buchhaltung abstimmen (ABN-01).

Im selben Zweig: GOBD-02 Verfahrensdokumentation Kasse (`docs/compliance/verfahrensdokumentation-kasse.md`), Tests BON-01 (Paragraf 6 KassenSichV) und BON-03 (Nachdruck bucht nichts), Kassenmeldung nach Paragraf 146a Abs. 4 AO (`GET /pos/fiscalization/kassenmeldung`, `app/services/fiscalization/meldung.py`), BON-04 Druckfehler, BON-02 E-Beleg mit Zustimmung (`POST /pos/verkauf/{id}/ebeleg`, Migration `pos_ebelege_20261223`).
