---
title: Workboard-Archiv vom 18.12.2026
type: reference
audience: [agent, entwickler]
owner: Codex
status: archiviert
last_reviewed: 2026-12-18
version: 1.0.0
description: 18 abgeschlossene oder abgenommene Abschnitte aus dem aktiven Workboard.
---

# Abgeschlossene Arbeiten vom November und Dezember 2026

## M2-EINKAUF-FACHVERTRAEGE-20261204 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Zweig `codex/m2-einkauf-fachvertraege-20261204`. Dateibesitz umfasst Aktionsverträge für Einkaufsangebot und Anlieferavis sowie ihre Tests und Register. Abnahme durch Claude nach Übergabe. Steuer, Fibu und laufende Belegkopf-Waves sind außerhalb des Claims.

Detailmasken und Listen verwenden dieselben Statuskommandos. 6 Backend- und 14 Frontend-Tests bestanden. [Übergabe](../handshakes/codex-einkauf-fachvertraege-20261204.md)

Nachlieferung zum Referenz-Audit. Der gespeicherte Drei-Wege-Abgleich übernimmt Belegbezug und Urheber serverseitig. Die Studio-Maske zeigt die Prüfdetails zur ausgewählten Bestellung und speichert das Ergebnis mit den eingegebenen Toleranzen. Browserabnahme und dauerhaftes Abbild mehrerer Teilbelege bleiben offen.

Uebernahme Claude Code 05.12.: auf main nachgezogen (konfliktfrei), Projektionen und Ratschen unveraendert gruen; Backend gegen den Pruefstand 213 gruen (Drei-Wege-Abgleich, Feldparitaet, Listenkommandos), Frontend 13 gruen, Typpruefung und ESLint gruen.
## M1-DOCFLOW-POSTGRES-NACHWEIS — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Owner: Codex. M1-Fachreste (Bestellversand, Drei-Wege-Abgleich und Beleg-E-Rechnung) im strikten PostgreSQL-Lauf pruefen. Dateibesitz: die drei zugehoerigen Testsuiten, Slice-YAML und dieser Eintrag. Abnahme: Auswahl mit needs_live_db, echte Transaktionspruefungen, kein stiller Fallback.

Die drei Suiten verwenden die gemeinsame `require_db`-Fixture. PostgreSQL-Abnahme 29.11. (Claude): Prüfstand `valeo_probe` von `mandantenantrag_20261126` (ungemergt, wt-m6t) zurückgerollt und auf main-Kopf `self_billing_m3_konsolidierung_20261127` gehoben; die drei Suiten dort 13 passed, 0 skipped, 0 deselected.

## ARCH-IMPACT-PREFLIGHT-MAP — abgeschlossen (PR #234 gemergt 29.11.), Cursor Cloud Agent

Meilenstein: M0 / Architecture OS Qualitaet (Generator-Drift-Praevention).
**Owner:** Cursor Cloud Agent (bc-bf6a9f4b). **Stand:** in Arbeit 2026-11-27 (Europe/Berlin).
**Ziel:** deklarative Impact-Map + Matcher. Pfadlisten werden auf Architekturvertraege und Generatorpflichten abgebildet; Ausgabe deterministisch aus der Map.
**Dateibesitz (exklusiv):** `config/architecture-impact-map.yaml`, `scripts/architecture_impact_map.py`, `tests/test_architecture_impact_map.py`, `tests/fixtures/architecture_impact/**`, `docs/architecture/quality-gates/architecture-impact-preflight.md`, `docs/agent-ops/slices/ARCH-IMPACT-PREFLIGHT-MAP.yaml`, Workboard-Zeile.
**Nicht anfassen:** CLI (`architecture_impact_preflight.py`), `vor_push.py`, Generatoren (`generate_*.py` / `rls_*.py` / `check_all_doc_generators.sh`), `AGENTS.md`, `architecture-index.yaml`, Process Kernel, PR-232-Fachcode.
**Abnahme:** zehn Pflichtklassen inkl. PR-232-Refs R1b/R2b/R3b/R4a/R5; Schema-Validierung; Fixtures gruen ohne DB; Quality-Gate-Doku.
**Blocked_by:** — (P1). **Gibt frei:** ARCH-IMPACT-PREFLIGHT-CLI.

## ARCH-IMPACT-PREFLIGHT-CLI — abgeschlossen (PR #239 gemergt 29.11.), Cursor Cloud Agent

Meilenstein: M0 / Architecture OS Qualitaet.
**Owner:** Cursor Cloud Agent (bc-1a18d8b2). **Stand:** abgeschlossen 2026-11-29 (Europe/Berlin) — PR #239 gemergt (`5ce64bf64`, Head `9ba56119`). Kein eigener Closeout-PR.
**Ziel:** CLI `--print/--json/--check-dbfree`. Diff gegen die Merge-Basis lesen, Impact drucken oder als JSON ausgeben, nur DB-freie Checks der getroffenen Klassen ausfuehren.
**Dateibesitz (exklusiv):** `scripts/architecture_impact_preflight.py`, `tests/test_architecture_impact_preflight.py`, CLI-Abschnitt in `docs/architecture/quality-gates/architecture-impact-preflight.md`, `docs/agent-ops/slices/ARCH-IMPACT-PREFLIGHT-CLI.yaml`, Workboard-Zeile.
**Reuse:** `vor_push._geaenderte_dateien` und `_base_gueltig`, `architecture_impact_map.match_paths`. Generatoren nur als Subprocess bei `--check-dbfree`.
**Nicht anfassen:** `vor_push.py`-Wire (P3), Generator-Umbau, `AGENTS.md`-Anti-Loop, Evidence-Vertrag, CLOUD-AGENT-PG-DISPATCH, Closeout von CLOUD-AGENT-PG-SOP.
**Abnahme:** leerer Diff Exit 0; Fixture-Diff gleiche Klassen wie die Map; `--check-dbfree` rot → Exit 1; `migration-schema` mit `requires_db` ohne `generate_table_catalog`; `vor_push.REGISTER` beim CLI-Import unveraendert. Tests: `tests/test_architecture_impact_preflight.py` 26 passed, ohne Postgres.
**Handoff:** CLI liegt unter `scripts/architecture_impact_preflight.py`. DB-Pflichten werden gelistet und nicht ausgefuehrt. Timeout je Check 600s; kein automatisches `check_all`.
**Blocked_by:** ARCH-IMPACT-PREFLIGHT-MAP — erfuellt, PR #234 ist auf main. **Gibt frei:** ARCH-IMPACT-PREFLIGHT-WIRE.

## CLOUD-AGENT-PG-SOP — abgeschlossen (PR #233 gemergt 29.11.), Cursor Cloud (bc-e6058277)

Meilenstein: M0 (CI-/Agent-Betrieb).
**Owner:** Cursor Cloud `bc-e6058277-d007-5f6b-a9b0-a58684d8ce0c`. **Stand:** abgeschlossen 2026-11-29 (Europe/Berlin) — PR #233 gemergt (`ab4b2630d`). **Ergebnis:** Alternative A (CI-only Evidence) dokumentiert; SOP + Querverweise in `AGENTS.md` / Session-Checklist / Host-Runbooks; Slice-YAML + Handshake. REQUEST CHANGES (P0-Evidence, PR-Trigger, Artifact-SHA, Probe-Erkennung) in Head `68cce3daf` enthalten. **Abgrenzung unverändert:** kein Workflow-/Compose-/ENV; DISPATCH optional nach Lead-Freigabe.


## M0-I18NEXT-GHSA-6JCC-20261123 — abgeschlossen, Cursor (M0)
Meilenstein: M0 (main ohne rote Laeufe). Owner: Cursor.
Befund: Advisory GHSA-6jcc-5g8w-32mx (i18next deepExtend, DoS, moderate, veroeffentlicht 23.11.2026 20:53 UTC) sperrt den Node-Dependency-Gate aller PRs (i18next 25.5.3, behoben ab 26.3.4).
Ziel: Herstellerfix statt Backport (ADR-080): i18next auf ^26.3.4 im Frontend, Lockfile; react-i18next 16 erlaubt i18next >= 25.10.9. Code nutzt keine in 26.0.0 entfernte Option (initImmediate, interpolation.format, simplifyPluralSuffix).
Dateibesitz: packages/frontend-web/package.json (nur i18next), pnpm-lock.yaml, QA docs/quality-assurance/i18next-ghsa-6jcc-20261123.md.
Abnahme: Dependency Scan, Python and Node Dependency Audit, Frontend-Tests und -Build gruen.

## STUDIO-MADE-OPEN-ROUTES-20261125 — abgeschlossen, Cursor Cloud (PR #213)
Nutzerziel 25.11.2026 / Goal Bahn 1 (M2 Masken-Routen). **Gemergt 27.11.2026 07:39 Europe/Berlin** von JochenWeerda (Merge-Commit `aa0b8829e`, Head `e949b97be`). Inventar: `handgebaut_routen` **0**, `altmuster_routen` **0**; Migration `hand_built` **0**. Goal-Audit auf `main` 27.11.2026: `mask_studio_inventory.py --check` OK. **Nicht dieser Slice:** Gate D Live-SSO + Image-CI → Codex `STUDIO-ENTITY-RELEASE`. Handshake: `docs/agent-ops/handshakes/studio-made-open-routes-20261126.md`.

## M4-DOMAENEN-ABNAHME-BLAETTER-20261126 — abgeschlossen, Cursor Cloud (PR #225)
Meilenstein: M4. PR #225 gemergt. Goal-Audit auf `main` 27.11.2026 Europe/Berlin: `python scripts/domaenen_abnahme.py --check` → **8 Blaetter OK**. Dokumentierte Domänen-P0 geschlossen (CRM, LO-02, PM-11, PM-06); P1/P2 bleiben offen.

## M7-INSTALL-DEMO-A11Y-20261126 — abgeschlossen, Cursor Cloud (PR #226)
Meilenstein: M7 (ohne M6). PR #226 gemergt. Goal-Audit auf `main` 27.11.2026 Europe/Berlin: `docs-governance-check.cjs` OK (116 Dateien); `demo_mandant.py --anlegen/--loeschen` auf `valeo_probe` OK (synthetisch). Handshake: `docs/agent-ops/handshakes/m7-install-demo-a11y-20261126.md`. Abgrenzung: Claude-Claim `M7-M8-VORARBEITEN-20261125` unangetastet.

## M4-SAATGUT-EH-KERN-20261212 — abgeschlossen, Codex

Ziel und Dateibesitz: app/core/saatgut_einheiten.py und tests/test_saatgut_einheiten.py. Gewicht je Partie, Garantie und Gebindemengen über vorhandene Einheitenprofile prüfen. Abnahme an 25-kg-Sack, 500-kg-Big-Bag und zwei Hybridpartien. Fehlende Partiedaten lassen das Logistikgewicht offen. Gemessenes Nettogewicht je EH hat Vorrang vor der Berechnung aus TKG und gegebenenfalls Keimfähigkeit. Lokal 25 neue und 33 bestehende Tests grün, Ruff grün. Rechenkern in #341 über zehn grüne Workflows nach main übernommen (Merge 8ab9bea). Persistenz, Masken- und Belegintegration bleiben eigenständige Folgepakete.

### M0-SAATGUT-RLS-341-20261212 — zur Abnahme, Codex

Besitz im eigenen PR #341: Modulbeschreibung in app/core/saatgut_einheiten.py und dieser Abschnitt. Den falschen Lesebefund für domain_agrar.agrar_saatgut aufklären, Matrix und Lineage ohne DB sowie Rechentests prüfen. Keine Änderung an RLS, Generatoren oder Schema.

### M4-SAATGUT-QUALITAET-341-20261212 — zur Abnahme, Codex

Besitz: app/core/saatgut_einheiten.py, tests/test_saatgut_einheiten.py. Auch bei kg-Ware übergebene unplausible Qualitätsdaten ablehnen, die Umrechnung von gültigen Werten unabhängig halten. Typ und Wert des Kornbezugs prüfen.

Stand 12.12.2026 auf #341 (41b0f9d56): Das einzelne Wort im Modulkommentar traf den ORM-Klassennamen. Fachlich präzisiert, kein Tabellenzugriff und keine Änderung an den Generatoren. Ungültige TKG- und Keimfähigkeitsangaben bei Gewichtsware führen zu ValueError, ein untypisierter Kornbezug zu TypeError. Gültige Angaben ändern das Nettogewicht nicht. 32 Saatgut- und 33 Einheitenfälle isoliert grün, Ruff, SQL-, Mandanten- und DB-freier Architekturcheck einschließlich Matrix und Lineage grün. Kein TEST_DATABASE_URL, vor_push stoppt vor DB-Prüfung. Nächster Schritt: erneute PR-CI einschließlich Backend auswerten, danach Belegintegration mit #338 abstimmen. #340 ist auf dem Zweig von #338 integriert (f327e5a), die Übernahme in main steht aus.

## M4-VK05-KONTROLLDRUCK-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Besitz: app/services/o2c_chain_service.py, app/core/vk05_kontrolldruck.py, tests/test_vk05_kontrolldruck.py und Abnahmeblatt Verkauf. Ziel: lesender PDF-Probedruck der offenen Mengen pro Niederlassung und Kunde, getrennt nach Währung und Einheit. Abnahme: Rechte vor Datenzugriff, Teilmengen, Währungstrennung, sichere Textausgabe, Seitenwechsel. Keine neue Route oder Buchung.

Stand 13.12.2026: #344 in main (32e0745a4). [PostgreSQL-Lauf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/49029026957/job/150808327125) auf e8d517789: alle sechs Fälle in tests/test_o2c_kette_docflow.py bestanden, darunter test_vk05_auslieferung_teilrechnung_und_mandant und test_vk05_storno_und_direktrechnung mit k/require_db. Die drei Skips der Gesamtsuite betreffen andere Dateien.

Auf codex/vk05-kontrolle-20261213 erstellt invoice_control_pdf die unverbindliche Mengenkontrolle im Speicher. Ohne Lieferschein-Leserecht und Bearbeitungsrecht für Verkaufsrechnungen kein Datenzugriff. Fehlende Einheiten, inkonsistente Restmengen und doppelte Positionen führen zum Abbruch. Kein Rechnungsdruck, keine Buchung, keine Reservierung. 19 neue und 75 bestehende Tests lokal bestanden. Fünf Seiten mit synthetischen Mengen auf Summen, Währungstrennung, Seitenränder und Kennzeichnung geprüft. Nächster Schritt: geschützte Auswahl und PDF-Abruf als API mit Mandant aus der Anmeldung und Browsernachweis. P1 bleibt offen.

## M4-VK05-MENGENKONTROLLE-UI-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Offener Maskenteil aus VK-05, abhängig von #349. Besitz unter packages/frontend-web/src: components/sales/InvoiceControl.tsx, pages/verkauf/rechnungen-worklist.tsx, pages/sales/rechnungen-liste.tsx und __tests__/pages/belege/invoice-control.test.tsx. Lesende Vorschau und PDF mit der bestehenden Belegliste, ohne Buchung. Dazu eigener Handoff.

[Übergabe und Abnahmegrenzen](../handshakes/codex-vk05-mengenkontrolle-ui-20261213.md). Vorschau und PDF in beiden Listen. Sechs Komponententests, fokussierte Typprüfung, sieben Maskenprüfungen und zwei isolierte Chromium-Fälle mit simuliertem Transport bestanden. Erst nach #349 integrieren. Nächster Schritt ist der angemeldete Browsernachweis samt Kundenwahl. P1 bleibt offen.

## M4-VK05-KUNDENSUCHE-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Offen nach #350. Besitz unter packages/frontend-web/src: components/sales/InvoiceControl.tsx, components/mask-builder/hooks/useLookupSearch.ts und renderers/LookupField.tsx im Mask Builder sowie __tests__/pages/belege/invoice-control.test.tsx. Bestehende Beleg-Partnerauswahl für Rechnungen nutzen, alte Treffer und fremde Kontexte ausschließen. VK-05-Abnahmeblatt und Handoff aktualisieren. Keine Buchung oder API-Änderung.

Stand 13.12.2026 nach #349 und #350 auf main 1ce810a. [Übergabe](../handshakes/codex-vk05-mengenkontrolle-ui-20261213.md). DocFlow-Partnerauswahl mit isolierter Suche, Anzeige der Kundennummer und Übernahme der internen ID. Neun VK-05- und sechs Lookup-Tests sowie fokussierte Typprüfung grün. Chromium mit echtem API-Client und FastAPI-Routern bei 1280 und 390 Pixeln bestanden, Identität und DB simuliert. Sieben Maskenprüfungen einzeln grün, da der Preflight die vier geänderten Frontend-Pfade nicht klassifiziert. vor_push stoppte ohne TEST_DATABASE_URL. Nächster Schritt ist der Abgleich der zusätzlichen Routerseite sales/rechnungen-liste mit route-aliases.json und der Browsernachweis im angemeldeten System. P1 für den Sammellauf bleibt offen.

## M2-VK05-ROUTEN-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Offen laut Übergabe zur Kundensuche. Besitz für VK-05 an packages/frontend-web/src/app/route-aliases.json, tests/test_vk05_routen.py, Abnahmeblatt Verkauf mit generierter Übersicht und VK-05-Handshake. Vorhandene Rechnungslisten gegen Router und Inventar prüfen. Keine Änderung der Buchung.

Stand 13.12.2026 auf main 501dbef nach #351. [Übergabe](../handshakes/codex-vk05-mengenkontrolle-ui-20261213.md). Alle drei Einstiege abgeglichen, Router unverändert, Verkaufsinventar 49 Studio-Routen. Drei Unit-Tests, Ruff, Routing-Integrität, acht Domänenblätter und sieben Maskenprüfungen grün. Aliasregister im Impact-Preflight unklassifiziert, deshalb die sieben Prüfungen einzeln ausgeführt. vor_push stoppte ohne TEST_DATABASE_URL, PostgreSQL-Nachweis über CI offen. Nächster Schritt ist der Test der Quellsperre bei Belegnummer und paralleler Versionsänderung. VK-05 bleibt teilweise.

## M4-VK05-QUELLSPERRE-20261213 — abgeschlossen, Codex

Offen laut Übergabe nach #352. Besitz: app/services/docflow_service.py, tests/test_vk05_quellsperre.py, VK-05-Handshake und dieser Eintrag. Abnahme: Sperre der internen Lieferschein-ID auch bei Belegnummer und Versionsprüfung nach konkurrierender Änderung. Risiko: parallele Übernahme derselben Restmenge. Keine API- oder Schemaänderung und keine Sammelbuchung.

Stand 13.12.2026: #353 nach zehn grünen Workflows in main übernommen (Merge dd564ce). [Übergabe](../handshakes/codex-vk05-mengenkontrolle-ui-20261213.md). Quellabfrage mit Zeilensperre, Versionsprüfung nach Sperrerhalt. Alle sieben neuen Fälle im vollständigen Backend-Lauf grün; PostgreSQL-Lauf 755 bestanden, vollständiger Lauf 29.870 bestanden. VK-05 bleibt P1, angemeldeter Browserlauf und Sammelbuchung stehen aus.


## M0-INTEGRATIONSNACHWEIS-20261213 — abgeschlossen, Codex

Ziel: die priorisierten Integrationen #340 bis #343 und #353 gegen main, CI und Folgeaufgaben belegen. Besitz: nur dieser Workboard-Eintrag und die bereits zugehörigen Statusabschnitte im Workboard. Abnahme: Zielzweig von #340 ausdrücklich festhalten, #341 bis #343 und #353 mit Merge-Commit und Prüfstatus unterscheiden, Doc-Drift-Restblocker belegen. Keine Code-, Workflow- oder Schemaänderung.


Stand 13.12.2026: #340 wurde mit Zielzweig claude/mengeneinheitengruppe-artikel-20261211 in #338 übernommen (f327e5a), nicht in main. #338 hat zehn grüne historische Workflows, ist gegen aktuelles main jedoch nicht zusammenführbar; Bestandsprüfung und Konfliktauflösung bleiben offen. #341 ist in main (8ab9bea), #342 in main (f3d344c), #343 in main (093122d) und #353 in main (dd564ce). Der erneute Doc-Drift-Lauf nach #343 bleibt der dokumentierte M0-Blocker. Keine fremde PR ungeprüft übernommen.


## M4-VK05-LIEFERSCHEINAUSWAHL-UI-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Ziel: In der lesenden Mengenkontrolle Lieferscheine je Währungsgruppe ausdrücklich aus- und abwählen, ausgewählte Lieferungen und Mengen anzeigen und eine spätere Entwurfserstellung nur bei mindestens einer Auswahl ermöglichen. Besitz: packages/frontend-web/src/components/sales/InvoiceControl.tsx, packages/frontend-web/src/__tests__/pages/belege/invoice-control.test.tsx, VK-05-Handshake und dieser Eintrag. Abnahme: Auswahl pro Lieferschein statt pro Position, doppelte Positionen zählen einmal, Filterwechsel und neue Vorschau verwerfen alte Auswahl, keine Schreibanforderung. Keine Buchung oder API-Änderung.

Stand 13.12.2026: Implementiert sind eine Auswahl je Lieferschein, gemeinsame Markierung mehrerer Positionen, exakte Dezimalsummen je Einheit und das Zurücksetzen bei Filterwechsel oder neuer Vorschau. Der neue Komponententest prüft zwei Positionen desselben Lieferscheins, eine zweite Einheit und ausschließlich Vorschau-POSTs. Arbeitszweig codex/vk05-lieferscheinauswahl-ui-20261213; PR und CI folgen.

## M4-VK05-BROWSER-20261213 — abgenommen 15.12.2026 (Claude, laufendes System; siehe ABNAHME-CODEX-20261215)

Offen laut VK-05-Übergabe und #356. Besitz: playwright-tests/specs/verkauf/vk05-mengenkontrolle.spec.ts, eigener Browser-Handoff und dieser Eintrag. Ziel: angemeldeter Test aller drei Einstiege mit Kundensuche, Mehrfachauswahl, Probedruck und Filterwechsel. Risiko: fehlende Testkennung oder ungeeignete Prüfdaten. Keine Buchung, kein Eingriff in #356.

Stand 13.12.2026: Drei Chromium-Fälle mit isolierter Komponente und FastAPI-Testfixture bestanden. Projekt full erkennt alle drei. Echte Anmeldung und beide Listen bleiben offen. [Übergabe](../handshakes/codex-vk05-browser-20261213.md).
