---
title: Active Workboard
type: reference
audience: [agent, entwickler]
owner: Claude Code
status: aktiv
last_reviewed: 2026-12-23
version: 3.3.0
description: Aktives Arbeits-Board fuer laufende und abgeschlossene Slices — kanonisches Format mit Von/Owner/Stand/Ziel/Dateibesitz/Abnahme-Feldern.
---

# Active Workboard

## M0-PORTAL-STATUS — isoliert geprüft, Sweep offen · Codex

02.01.2027 · #668 · scripts/api_runtime_sweep.py, Sweep-Workflow, Vertragstest und Übergabe. HTTP 200 für das Portalverzeichnis nachweisen.

## M0-RUNTIME-DIRECTORY-20270101 — zur CI-Abnahme · Codex

01.01.2027 · Besitz: `.github/workflows/runtime-sweep.yml` und `tests/test_runtime_sweep_directory_contract.py`. Der Runtime-Sweep erhält in seiner flüchtigen PostgreSQL-Instanz explizit die System-Leserolle und die drei freigegebenen Portalverzeichnis-Lesequellen. Kein Produktionssystem, keine Migration außerhalb der isolierten Job-Datenbank. Abnahme: CI-Sweep meldet die Portalrouten nicht mehr wegen fehlender `SYSTEM_DATABASE_URL`/Rollenrechte als unerwarteten 503; die übrigen externen 503 bleiben separat sichtbar.

## M0-RECHECK-2 — isoliert bestanden, Integration offen · Codex

02.01.2027 · #679 · Nur Review-Einträge und Handshake m0-review-677-678.md. Folgeprüfung beider Korrekturen.

## M0-RECHECK-677 — durch M0-RECHECK-2 nachgeprüft · Codex

## M4-ANKER-RESIZE — an Claude zur Gegenprüfung · Codex

02.01.2027 · #683 · [Paket und Abnahme](handshakes/m4-anker-resize.md). Drei isolierte Tests und vier Chromium-Breiten bestanden. Full UAT offen.

## M4-CRM-ANKERLEISTE — isoliert geprüft, Browserabnahme offen · Codex

02.01.2027 · SectionPageRenderer.tsx, section-page.test.tsx, crm360-kundenakte.spec.ts und Übergabe m4-crm-ankerleiste.md. Abschnittsleiste gegen überdeckte Aktionen absichern.

## M4-CRM-DATEIWECHSEL — zur CI-Abnahme · Codex

01.01.2027 · poi-preview.tsx, poi-preview.test.tsx, poi-karte-smoke.spec.ts und Übergabe m4-crm-dateiwechsel.md.
Neue Datei braucht neue Zustimmung zur Kartenanzeige, auch bei gleichem Dateinamen.

## FEED-ZIELE-19 — zur CI-Abnahme · Codex

#649 · [Gesamtmodell](../specs/feeding/gesamtmodell.md) mit 19 Zielen und geprüfter Reihenfolge. Offen bleibt der F24-Nachweis für zwei Kunden desselben Mandanten auf dem freigegebenen Prüfstand.

## FEED-A00-F24-INVENTAR — zur Prüfung, Codex

[Übergabe](../specs/feeding/abgleich-a00.md) – API- und Testeinstiege erfasst. Nächster Schritt ist der PostgreSQL-Nachweis für Beratungsfälle innerhalb eines Mandanten.

#649 · Abgleich der 24 Fachpakete mit Code und Tests, Prüfpfade der Betriebsrechte. Besitz nur Bestandsmatrix und Verweis im Gesamtmodell. Keine Änderung der Rechte.

## FEED-UML-649 — zur Prüfung, Codex

Offener Auftrag #649. Nur Gesamtmodell, Paketfolge, Verweise in Spezifikation und Fahrplan sowie Übergabe. Abnahme durch Modell-, Link- und Abhängigkeitsprüfung.

[Übergabe und Abnahmefolge](../specs/feeding/gesamtmodell.md) – A00 mit F0–F23 abgleichen, dann F24 je Betriebszugriff nachweisen. Keine Produktfreigabe.

## F24-CASE-MATRIX — zur CI-Abnahme · Codex

#649 · tests/test_feeding_case_group.py prüft vier synthetische Kundenkontexte mit gleichen Partnerschlüsseln über zwei Mandanten, falsche Gruppenbindung und fremde Fallzugriffe. Äußere Transaktion mit Rollback. PostgreSQL-Nachweis per CI offen. Danach Beraterrechte je Aktion und Widerruf innerhalb desselben Mandanten prüfen.

## F24-ACTOR — zur CI-Abnahme, Codex

#649 · Besitz feeding_consulting.py, eigene Identitätsprüfung und Tests, F24-Übergabe. Abnahme durch Ablehnung fehlender Identität vor Fall- und Berichtszugriff.

## F24-CASE-GROUP — zur CI-Abnahme, Codex

[Übergabe](handshakes/f24-case-group.md) · PostgreSQL-Gruppenbindung auf 1e79643 bestanden. Beraterrechte offen.

#649 · Betriebszuordnung beim Anlegen von Beratungsfällen. Besitz FeedingConsultingService.create_case, eigene Tests und Übergabe. Keine Migration.

## F24-M01-WECHSEL — zur CI-Abnahme · Codex

Erweiterung von #671 in derselben Testdatei und Übergabe. Zwei Betriebe, eine Sitzung, strikte PostgreSQL-Auswahl.

## F24-M01-WIDERRUF — zur CI-Abnahme · Codex

01.01.2027 · tests/test_feeding_actual_api.py und eigene Übergabe. Wiederholung nach Entzug des betrieblichen Schreibrechts prüfen.

## REVIEW-677-678 — Nachbesserung nach Codex-Review · Claude

02.01.2027 · #677 scheduler_service.py, test_zeitplaner.py; #678 dienst_ankuendigung_versand.py, Tests; Übergabe review-zeitplaner-dienstankuendigungen-20270102.md.
Sofortiges Stoppen, kein Doppel-Einplanen, Sperre je Aufgabe; Empfänger unter Zeilensperre, Fehlergrund ohne Serverinhalte, mindestens einmal zustellen.

## F28-BESTÄTIGUNG — CI offen · Codex

#676 · Portalformular, feedingConsent, Tests und Übergabe. Rückmeldung zu Freigabe und Widerruf prüfen.

## F28-PORTAL-CI — fünf Vitest-Fälle bestanden auf 2dadbf9 · Codex

#676 · ci.yml frontend-test und FeedingConsentForm.test.tsx. Vitest als verpflichtenden Prüfschritt ausführen.

## F28-PORTAL — abbbc23 grün, Vitest offen · Codex

#649 · Freigabeformular unter components/portal, Tests und Übergabe. Keine Aktivierung ohne API.

## M0-EVIDENCE-CARRY — lokal geprüft · Codex

Besitz consume_backend_evidence.py, Skripttests und M0-Übergabe. Übernommene Backend-Jobs nur bei identischer Ausführung anerkennen.

## M0-CONSENT-DIAGNOSE — isoliert geprüft, CI offen · Codex

02.01.2027 · #663 · consent_engine.py, test_consent_commit.py und Handshake m0-consent-commit.md. Schreibfehler ohne Nutzdaten diagnostizieren.

## M0-CONSENT-COMMIT — zur CI-Abnahme · Codex

01.01.2027 · app/services/consent_engine.py, tests/test_consent_commit.py und Übergabe m0-consent-commit.md.
Keine positive Quittung bei Fehlern der Einwilligung, Auditablage oder Transaktion.

## F24-M01-REPLAY — zur CI-Abnahme · Codex

01.01.2027 · mobile-feeding-surface.tsx, feeding-offline-queue.ts, Queue-Test und Übergabe. Identitätswechsel und laufende Synchronisation absichern.

## M4-FUTTERAUFNAHME-PRAXIS — lokale Teilprüfung bestanden · Codex · 31.12.2026

[Prüfprotokoll und Übergabe](../quality-assurance/portal-futteraufnahme-praxis.md). Auf Basis c52061b sind 94 Frontendtests einschließlich CRM und 28 Solver-Tests grün. Drei direkte Modellläufe bestätigen die Zielunterscheidung. Nächster Schritt ist der integrierte Abgleich mit freigegebenen Vergleichsrationen. Fachliche Freigabe und Übernahme in main stehen aus.

Portal Milchvieh. Ziel und Abnahme: Gemessene TMR-Aufnahme mit separater TM der Reste in die Optimierung übernehmen. Kein pauschales Plausibilitätsversprechen, keine positive Ampel bei fehlenden Belegen oder verfehltem Ziel.
Besitz: ration-optimization-surface.tsx, eigene Helfer und Tests im Frontend, Praxisnachweis unter docs/quality-assurance. Bestehende Solver-API bleibt bestehen. Risiko: zusätzliche Futterquellen bei PMR. Abnahme per Rechentest, Bedienweg und CI.
Erweiterung für Bestandsgruppen: Antworttyp FeedingGroup in rations-lifecycle.ts und Rationstests. Auswahl über bestehende Gruppen-API, Abgleich von Gruppen-ID und Revision vor Einreichung.

## F25-CRM-BASIS — isoliert geprüft, CI offen · Codex

#653 · Kundenbindung aus a85388ff0, Mandatspolicy, Sperr- und Policytests, Tabellenkatalog und F25-Übergabe.

## F28-ERTEILUNG-DB — 26 isolierte Tests bestanden, CI offen · Codex

#665 · customer_mandate_audit.py, test_customer_mandate_issue.py, Mandatsspezifikation. Erteilung mit gesperrter Zuordnung, Audit und Rücklesen vor Bestätigung. Weiter mit PostgreSQL-Adapter und Konkurrenztest. pytest lokal fehlt.

## F28-ABLAUF — 12 isolierte Tests bestanden, CI offen · Codex

#665 · customer_mandate_policy.py, test_customer_mandate_receipt.py und Spezifikation. Nur im Portal verlustfrei quittierbare Ablaufzeiten zulassen. Danach Portalbestätigung mit persistierter Revision prüfen.

## F28-QUITTUNG — isoliert geprüft, CI offen · Codex

#665 · customer_mandate_policy.py, Tests und Spezifikation. Bestätigung für #676 mit UTC-Millisekunden.

## F28-ERTEILUNG — CI bestanden auf 313b002 · Codex

#665 · customer_mandate_policy.py, Erteilungstests und Spezifikation. Explizite Auswahl und Beraterabgleich.

## F28-TRANSAKTION — acht Modultests bestanden, CI offen · Codex

#665 · customer_mandate_audit.py, Widerrufstests und Spezifikation. Revision und Ereignis gemeinsam schreiben.

## F28-WIDERRUF — CI bestanden auf b74de0b · Codex

#665 · customer_mandate_policy.py, Widerrufstests und Spezifikation. Versionsgebundener Kundenwiderruf.

## F26-GRUPPENGRENZE — vier Fälle bestanden auf d27df29 · Codex

#665 · Mandatstest und Übergabe f25-crm-bindung. Fremdprofil bei impliziter und expliziter Auswahl ausschließen.

## F26-PROFIL — vier Fälle bestanden auf 4657ef2 · Codex

#665 · Mandatstest und Übergabe f25-crm-bindung. Persistierten Gruppenbedarf mit Systemversion prüfen.

## F26-KATALOG — vier Fälle bestanden auf ed6f378 · Codex

#665 · Mandatstest, Übergabe, Registerabgleich #675 und echter Katalogzugriff.

## F26-EDITOR — vier Fälle bestanden auf bc21c7d · Codex

#665 · Mandats-Sperrtest und Übergabe f25-crm-bindung. Reale Editorbewertung mit synthetischen Eingaben prüfen.

## F26-PG-AUDIT — vier Fälle bestanden auf d2b4e5a · Codex

#665 · Registerabgleich #672, Mandats-Sperrtest und Übergabe für echte Speicherung und Rollback.

## F25-PG-NACHWEIS — e0531ea bestanden, neue CI offen · Codex

#665 · Sperrtestbeleg in Übergabe f25-crm-bindung und Abgleich mit #673.

## F25-SYNC — CI und PostgreSQL offen · Codex

#665 · Register mit main 6bf98de abgeglichen, Sperrtest und CI nachweisen.

## F25-FREMDKUNDE — PostgreSQL auf e0531ea bestanden · Codex

#665 · Sperrtest und Übergabe f25-crm-bindung. Fremden aktiven Kunden vor Berechnung abweisen.

## F25-CRM-BINDUNG — zur CI-Abnahme · Codex

#665 · Mandatsdienst, Sperrtest, Tabellenkatalog, RLS-Inventar und Übergabe. CRM-Kunde über die Partnerzuordnung prüfen.

## F26-DRAFT-AUDIT — zur CI-Abnahme · Codex

#665 · Mandatsbezug im Versionsereignis, Rationsdienst, Mandatsdienst, Tests, Inventar und Übergabe.
[Übergabe](handshakes/f26-mandate-history.md) · 61 isolierte Tests grün. PostgreSQL-Nachweis für das Versionsereignis offen.

## F26-VERSION — zur CI-Abnahme · Codex

01.01.2027 · PR #653 · customer_mandate_policy.py und zugehörige Tests, Mandatsspezifikation und F25-Übergabe.
Versionswechsel trotz identischer Rechte sperrt den Entwurf. Mandatsversion im Snapshot nachweisen.

## F25-REVOKE — zur CI-Abnahme · Codex

01.01.2027 · PR #653 · tests/test_customer_mandate_revocation.py und F25-Übergabe.
Parallel widerrufenes Kundenmandat vor dem Entwurf erneut prüfen, auch bei weiter bestehendem Betriebsrecht.

## F25-LOCK — zur CI-Abnahme · Codex

Zwei-Sitzungs-Test für delegierte Rationsentwürfe und F25-Übergabe. Nur synthetische eigene Zeilen auf autorisiertem Prüfstand.

## F25-BIND — zur CI-Abnahme · Codex

Mandatsmodul, Tests, Register und Übergabe. Kundenbindung des Betriebs und aktive Schreibfreigabe beim Speichern sperren.

## F25-DRAFT — zur CI-Abnahme · Codex

Mandatsmodul, eigene Tests und Übergabe. Delegierte Entwürfe vor Bewertung und Speicherung neu autorisieren.

## F25-PURPOSE — zur CI-Abnahme · Codex

Mandatsprüfung, Tests und Übergabe. Gemischte Rechte für Angebote und Beratung vollständig ablehnen.

## F25-ACTOR — zur CI-Abnahme · Codex

Mandatsprüfung und zugehörige Tests, F25-Übergabe. Ersatzkennungen bei Beratung und Kundenfreigabe ablehnen.

## F25-CUSTOMER-MANDATE-20261231 — zur CI-Abnahme · Codex

**Ziel:** Kunden- und Mandantentrennung für Fütterungsberatung mit expliziter Freischaltung des zuständigen Außendienstes. Der erste Lieferumfang definiert ein fail-closed Prüfmodul für Gültigkeit, Zweckbindung, Widerruf und Berechtigungen. Keine automatische Aktivierung, Bestellung oder externe Kommunikation.

**Dateibesitz:** `app/services/customer_mandate_policy.py`, `tests/test_customer_mandate_policy.py`, `docs/specs/feeding/customer-mandate.md`, `docs/agent-ops/handshakes/f25-customer-mandate-20261231.md`.

**Abnahme:** DB-freie Vertragstests grün, Mandant/Kunde/Außendienst strikt gebunden, Selbstfreigabe und abgelaufene oder widerrufene Mandate abgelehnt. API- und Persistenzverdrahtung folgt in F26 mit bestehendem Consent-/Freigabe-Engine-Vertrag.

**Status:** zur CI-Abnahme · Issue #649 · PR #653 offen, Merge gesperrt bis CI und unabhängiges Review.

19 isolierte Tests bestanden. Vor jeder Berechnung Lesen und Berechnen prüfen, für KI und Entwurf jeweils Zusatzrecht verlangen. Vor Speicherung aktuelle Zuordnung und Mandat unter Sperre neu laden. API, Persistenz und ERP-Autonomieprüfung bleiben offen.

## M0-RECHECK-677 — Nachbesserung offen · Codex

02.01.2027 · Nachprüfung auf #679, nur Review-Einträge und Handshake m0-review-677-678.md.

## M0-REVIEW-677-678 — Nachprüfung erfolgt, Rückgabe an Claude · Codex

02.01.2027 · Nur dieser Eintrag und [Übergabe](handshakes/m0-review-677-678.md). Review von Zeitplaner und Dienstankündigungen. Code bleibt bei Claude. Aktueller Befund siehe M0-RECHECK-2.

## M0-JAHR-ABDECKUNG — zur CI-Abnahme · Codex

01.01.2027 · PR #660 · tests/test_jahr_export_afa.py und Übergabe saatgut-jahreswechsel-20270101.md.
Feldbuch-Zeitraum und AfA-Jahresauswahl über echte Routen prüfen.

## M0-FELDBUCH-HTTP — zur CI-Abnahme · Codex

01.01.2027 · PR #660 · tests/test_feldbuch_http_jahreswechsel.py und Übergabe saatgut-jahreswechsel-20270101.md.
Abnahme für alle fünf echten Routen bei Berliner Jahreswechsel und explizitem Jahr.

## M0-OPENAPI-JAHR — zur CI-Abnahme · Codex

Geschäftsjahr je Anfrage für agrar_feldbuch und mask_frontend_bridges, Geschäftsuhr, OpenAPI, Zeitbaseline, Tests und Übergabe.

## M0-SAATGUT-JAHRESWECHSEL — zur CI-Abnahme · Codex

Besitz tests/test_saatgut_aufzeichnungen.py und eigene Übergabe. Belegdatum und REST-Standardzeitraum vereinheitlichen.

## M7-HANDBUCH-RECHNUNGSSTAPEL-BILD-20261228 — zur CI-Abnahme, Codex (M7)

Besitz: Rechnungsstapel-Abbildung und zugehöriger Abschnitt im Finanzhandbuch. Der Abschnitt wird mit den tatsächlich verfügbaren Maskenaktionen, dem Vier-Augen-Prinzip und der Wiederholung einzelner Zeilen abgeglichen. Quelle: Pilotlauf 52310800174, Artefakt 18055674862. Sichtprüfung und vollständige WebP-Dekodierung bestanden, 1616 × 701 Pixel, QC approved. Vorschlagslauf 52343685871 hat WebP, Bildverweis und Manifest auf dem Bot-Zweig veröffentlicht. Der PR-Schritt ist fehlgeschlagen. Der Bot-Diff enthält zusätzlich drei Login-JPGs und drei andere Fachkapitel. Nächster Schritt: den Diff auf Finanzhandbuch, WebP und zugehörigen Manifesteintrag begrenzen und Docs Build im PR prüfen. Direkter Git-Push aus dem Arbeitsbereich scheiterte bereits beim Verbindungsaufbau an der Zertifikatsprüfung.

## M0-EVIDENCE-TRANSIENT — lokal geprüft · Codex · 31.12.2026

[Übergabe](handshakes/m0-evidence-transient.md). 46 Vertragstests bestanden. Nächster Schritt ist der Abgleich der CI/CD-Pipeline mit dem kanonischen Quality Gate am PR-Head.

Lauf 52928228271 scheiterte beim Nachweisabruf mit URLError. Besitz: scripts/consume_backend_evidence.py, tests/test_consume_backend_evidence.py und eigener Handshake. Abnahme: Transportfehler begrenzt wiederholen, fehlende oder ungültige Evidenz weiterhin ablehnen.

## M2-FAHRZEUGAKTE-PDF — integriert (#598), Codex (M2)

Teilpaket aus M2-FACHVERTRAEGE: Fahrzeugakte liefert ein mandantengebundenes PDF statt einer Scheinbestätigung. Besitz: Druck-Endpunkt, PDF-Renderer, eigene Tests und Nachweis.

Lokal: Der bestehende Endpunkt liefert Fahrzeugstammdaten als PDF-Anlage aus der mandantengebundenen Abfrage. Fahrername und interne Mandantenkennung sind ausgeschlossen. PDF-Regressionsprüfung mit Textextraktion bestanden. Nächster Schritt: OpenAPI mit gepinnter FastAPI-Version regenerieren und API-Vertrag im Prüfstand bestätigen.
Stand 29.12.2026 auf Basis bd4878c7: Vier isolierte Tests bestanden, einschließlich Prüfung der SQLAlchemy-Filter für Mandant und Fahrzeug. Vollständiger OpenAPI-Abgleich mit gepinnter FastAPI- und Pydantic-Version grün (3511 Pfade). Nächster Schritt: DB-freier Gesamtcheck, danach Mandantenprüfung im bestehenden Prüfstand.

## M7-MUSE-ASYNC-20261228 — zur CI-Abnahme, Codex (M7)

Dateibesitz: Handbuch-Spec. Playwright-Parserfehler aus Lauf 52228654396 beheben.

## M4-CRM-POI-BEDIENUNG-20261227 — zur CI-Abnahme, Codex (M4)

Besitz: poi-preview.tsx und eigener Bedienungstest. Sichtbefund aus #571 beheben, Dateiauswahl und Schaltflächen klar trennen.

## M4-CR11-DUBLETTEN-MANDANT-20261227 — zur CI-Abnahme, Claude (M4)

- CR-11: Dublettenpruefung (`GET /crm/duplicates`) las `public.kunden` ohne Mandantenbedingung und zeigte fremde
  Kunden als Kandidaten - jetzt `KUNDE_GEHOERT_MANDANT`. Merge-Bediener aus dem geprueften Token statt aus dem Body.
  Merge lief auf frischer Installation nie (Altmodell `kunden_email_verteiler` fehlt): fehlende Tabellen
  uebersprungen, `_count` schluckt nichts mehr; `kunden_freitext` (1:1) nicht mehr umgehaengt; Satelliten mit
  tenant_id zusaetzlich mandantenbegrenzt. HTTP-Kette gegen PostgreSQL belegt; offen nur Browserabnahme (P2).

## M4-KASSENBUCH-ERFASSUNGSFOLGE-20261227 — zur CI-Abnahme, Claude (M4)

- Ursache des seltenen Rots in `test_pos_geldtransit` gefunden (27.12., 1 von 10 Dateilaeufen reproduziert): das
  Kassenbuch sortierte Bewegungen nach `erstellt_am` (Serveruhr); springt die Uhr der Docker-VM zurueck, steht die
  Einzahlung vor dem Anfangsbestand. Jetzt Identitaetsspalte `lfd` (Erfassungsfolge) in
  `domain_pos.pos_kassenbewegungen`, Kassenbuch und Geldtransit sortieren danach. Test mit simuliertem Uhrsprung
  (`test_kassenbuch_folgt_der_erfassung_auch_wenn_die_serveruhr_zurueckspringt`), ohne Korrektur rot.

## M4-VK05-LAUFVORPRUEFUNG-20261226 — zur CI-Abnahme, Codex (M4)

Nachtrag zu #542. Dateibesitz: Gruppenvalidierung in `invoice_run_all` und Gegenprobe in `tests/test_o2c_kette_docflow.py`, eigener Slice und Handoff. Abnahme: Doppelte Kundengruppen werden vor dem ersten Rechnungsentwurf abgewiesen.

O2C-Test mit Geschäftsdatum und Prüfung auf unveränderten Rechnungsbestand zusammengeführt. Python-Syntax geprüft, PostgreSQL-CI offen.

27.12.2026: 11 Prüfungen auf 3922e92e1 grün. Nach #548 erneute CI auf Basis fa00e2070 prüfen.

## M4-EK07-RUECKFORDERUNG-EINHEIT-20261226 — zur CI-Abnahme, Codex (M4)

Nachtrag zu #546. Besitz: Mengenverteilung der Rückforderung, Regressionstest, Slice und Handoff. Abnahme: Gemischte Mengeneinheiten führen für die betroffene Bestellposition zur manuellen Prüfung.

Rückforderung bei abweichenden Einheiten zur Selbsterfassung kennzeichnen. 11 isolierte Fälle grün, PR-CI erneut prüfen.

## M7-RESTORE-EVIDENZ — CI grün vor Workboard-Abgleich, Review offen, Codex (M7)

Teilfall der Abnahmesimulation. Besitz scripts/check_restore_drill_evidence.py, scripts/test_check_restore_drill_evidence.py und Handshake m7-restore-evidenz. Nur Offline-Prüfung von Messwerten und Alter.

## M5-RESTORE-EVIDENZ-ZEIT-20261226 — zur CI-Abnahme, Codex (M5)

Dateibesitz: Restore-Evidenzchecker, eigener DB-freier Skripttest sowie dieser Workboard-Eintrag, Slice und Handoff. Abnahme: Zukunftsdaten, fehlende Zeitzone und fehlerhafte Protokolle werden als ungültige Evidenz gemeldet. Die reale Restore-Probe bleibt ein Betreibertor.

27.12.2026: Basis 7c43b3dc4 mit #544 und #556 übernommen. Nächster Schritt: erneute Prüfung von #537 in der CI.

## M4-ERS-ALTTABELLEN-20261226 — zur CI-Abnahme, Claude (M4)

- Migration `ers_alttabellen_entfernen_20261226` (nach CR-01-Satelliten): `domain_einkauf.procurement_ers_credits`,
  `ers_invoices`, `ers_suppliers`, `invoice_verification` entfernt - Wege entfernt mit #543/#546/#547, kein Leser mehr;
  Abbruch bei Produktivmarke (geprueft mit nachgestellter Tabelle in zurueckgerollter Transaktion). Rueckweg legt sie
  leer mit RLS wieder an. Tabellenkatalog, RLS-Inventar, Schemaregeln, RLS-Test Einkauf nachgezogen.

## M4-CR01-KUNDEN-SATELLITEN-RLS-20261226 — zur CI-Abnahme, Claude (M4)

- Migration `kunden_satelliten_mandant_20261226`: die neun Satelliten von `public.kunden` tragen `tenant_id` (aus dem
  Kunden uebernommen; verwaiste Zeilen blockieren), Vorgabe aus dem Kontext, ohne Kontext per Trigger vom Kunden,
  Schluessel `(kunden_nr, tenant_id)` statt `kunden_nr`, Zeilensicherheit. Kein Schreiber geaendert.
- `tests/test_kunden_satelliten_mandant.py` als valeo_app je Satellit; CR-01-Luecke "Satelliten ohne tenant_id" erledigt.

## M7-NACHWEIS-PFADE — CI grün vor Workboard-Abgleich, Review offen, Codex (M7)

Teilfall der Abnahmesimulation. Besitz: Dateiauflösung in simulate_external_assessors.py, test_assessor_evidence_files.py und Handshake m7-nachweis-pfade.

## M7-EXTERNE-NACHWEISE — zur CI-Abnahme, Codex (M7)

Teilfall der offenen Abnahmesimulation. Besitz scripts/simulate_external_assessors.py und scripts/test_simulate_external_assessors.py. Externe Nachweispflichten auch bei fehlender interner Evidenz ausweisen.

## M3-M7-ABNAHME-BEFUNDE-20261226 — zur CI-Abnahme, Codex (M3–M7)

Teilpaket der offenen Abnahmesimulation. Dateibesitz: Markdown-Ausgabe in `scripts/simulate_external_assessors.py`, zugehöriger DB-freier Regressionstest, eigener Slice und Handoff. Abnahme: fehlende Nachweise und fehlgeschlagene Inhaltsprüfungen stehen im Markdown-Bericht beim jeweiligen Prüffall. Externe Freigaben bleiben separat sichtbar.

27.12.2026: Zehn Prüfungen auf b853b30fd grün. #537 und #539 in main integriert. Nach dem Workboard-Abgleich CI für #532 erneut prüfen. Reale Wiederherstellungsprobe bleibt offen.

## M4-CRM-POI-SICHT-20261227 — zur CI-Abnahme, Codex (M4)

Besitz: isolierte Sichtprüfung der gerenderten Kartenvorschau in tests/poi-visual.cjs und eigener Schritt im CRM-Smoke-Job. Kein Eingriff in Claudes Komponenten.

## M4-ABNAHMEBLAETTER-SCHREIBSCHUTZ-20261226 — zur CI-Abnahme, Codex (M4)

Dateibesitz: Schreibpfad in `scripts/domaenen_abnahme.py`, zugehöriger Test, eigener Slice und Handoff. Abnahme: Bei ungültiger Prozessevidenz bleiben vorhandene Abnahmeblätter und Übersicht erhalten.

27.12.2026: Basis 7c43b3dc4 mit #544 und #556 übernommen. Nächster Schritt: erneute Prüfung von #539 in der CI.

## M7-MUSE-QC-MASKENBEREICH-20261228 — zur CI-Abnahme, Codex (M7)

Dateibesitz: Qualitätsmessung des expliziten Rechnungsstapel-Ausschnitts und eigener Handoff. Artefakt 18047629487 erzeugt, Freigabe offen.

## M7-MUSE-RECHNUNGSTAPEL-AUSSCHNITT-20261228 — zur CI-Abnahme, Codex (M7)

Dateibesitz: Ausschnittwahl für den Rechnungsstapel in der eigenen Handbuch-Spec. Lauf 52272122038 belegt zwei Testantworten und Fehlerphase Bildausschnitt.

## M7-MUSE-AUFNAHME-DIAGNOSE-20261228 — zur CI-Abnahme, Codex (M7)

Dateibesitz: Handbuch-Spec, eigener Diagnosetest, Slice und Handoff. Pilot 52200763672 mit zwei Aufnahmefehlern ohne Phasenangabe. Abnahme durch sichere Diagnose und unveränderte Bildfreigabe. Node-Syntax und drei vorhandene Tests grün. Nächster Schritt ist der gezielte Pilot mit zwei Masken.

## M7-MUSE-WEBP-VALIDIERUNG-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: scripts/muse_handbook.py, scripts/test_muse_handbook.py und Pillow im Vorschlagsjob. Vor Einbindung WebP vollständig dekodieren, defekte und abgelehnte Bilder ausschließen.

## M7-HANDBUCH-BEISPIELE-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Handbuch-Spec, synthetische Beispiele für POS und Rechnungstapel, Tests und Handoff. Keine produktiven Daten.

## M7-HANDBUCH-BELEGLINKS-20261227 — zur CI-Abnahme, Codex (M7)

Erweiterung: .github/workflows/docs-governance.yml für den Beleglinktest.

Besitz: 26 parametrisierte Routen in Verkauf und Einkauf, Handbuchbausteine und Tests im Zweig #575. Keine Maskenänderung. Abnahme durch Generatorvergleich und Sichtprüfung.

## M4-VK-LIEFERABGLEICH-20261227 — zur CI-Abnahme, Codex (M4)

28.12.2026: Claim-Ergänzung für das Verkaufs-Abnahmeblatt und den Studio-Versionskatalog nach den beiden Befunden aus CI 52200354359. Die Generatorprüfungen für neun Abnahmeblätter und 831 Studio-Masken sind lokal grün.

OpenAPI und Agent-Handbuch zum freigegebenen Lieferscheinabgleich regeneriert. Snapshot der Basis ist c0a212a1. CI und fachliche Sichtprüfung ausstehend.

Besitz: Verkaufsabgleich in Batch 15, O2C-Positionsabfrage und Tests, Abgleichtexte im selben Arbeitszweig. Mengenbezug zum Auftrag statt Rahmenauftragsliste.

## M7-HANDBUCH-ABGLEICH-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Handbuch Verkauf und Einkauf für zwei Abgleichlisten, eigener Generatorbaustein und Tests. Keine Änderung der Flow-Spine-Texte.

## M7-MUSE-STAPEL-HANDBUCH-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Handbuch-Workflow, Spec, Stapelverarbeitung, Handbuchergänzung, Tests und Betriebsanleitung. Ziel: Teilaufnahmen sichern und ausschließlich fehlende freigegebene Abbildungen an der passenden Route ergänzen. Sechs lokale Tests grün. Offen sind CI, Pilot und Sichtprüfung für POS und FiBu.

## M7-MUSE-FORTSCHRITT-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Fortschrittsmeldungen der Handbuch-Spec, eigener Test, Slice und Handoff. Ziel: Zwischenstände bei kurzen Aufnahmen ohne Maskeninhalte oder Zugangsdaten protokollieren. Vier isolierte Node-Proben bestanden. Nächster Schritt ist die Kontrolle der Zwischenstände im nächsten Lauf nach Merge.

## MUSE-PILOT-IMPORT-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Import des gemeinsamen Anmeldehelfers in der Handbuch-Spec, eigener Slice und Handoff. Ziel: Startfehler aus Lauf 52082858457 beheben und Pilot mit 20 Routen prüfen. Keine Änderungen an Authentifizierung oder Freigaberegeln.

Node-Syntax und isolierte CommonJS-Ladeprobe grün. Nach Merge auf main Pilot mit Limit 20, skip_existing=false und create_pr=false wiederholen. Bild-QC offen.

27.12.2026: Service Security nach Wiederholung grün. Frontend-Test zur reservierten Belegnummer nach 5 Sekunden abgebrochen. Nach Übernahme von #561 auf 7a4b4dd7b erneute CI ohne Änderung der Grenzwerte prüfen.

## MUSE-HANDBUCH-20261226 — zur CI-Abnahme, Codex

**Von:** Auftraggeber. **Owner:** Codex. **Ziel:** Monatliche Handbuchaufnahmen mit Testanmeldung und QC.
**Dateibesitz:** handbuch-screenshots.yml, Handbuch-Playwright-Spec, eigene MUSE-Hilfen, Tests und Doku.
**Abnahme:** Teilmenge erhält Manifest, nur Demo-Artefakte, Pilot bis 20. **Stand:** YAML, Shell und Bild-QC geprüft. **Nächster Schritt:** Workflow-Rechte, CI und Pilot auf main prüfen.

## M4-FOLGE-KS22-CRM-Z2C-20261226 — zur CI-Abnahme, Claude (M4)

- **Z2c abgeschlossen:** Weg `/einkauf/invoice-verification` (`purchase_invoice_verification.py`) entfernt - die
  Freigabe legte einen Kreditoren-OP ohne Buchung an; kein Leser in Masken oder Frontend. `OFFEN_Z2C` ist leer. Die
  Einkaufs-KPI Preisabweichung liest jetzt die gespeicherten Ergebnisse des Drei-Wege-Abgleichs (juengstes je
  Bestellung) statt der verwaisten Tabelle `domain_einkauf.invoice_verification` (bleibt bis zur Folgemigration).
- **KS-22:** Ernteerklaerung = Selbsterklaerung des Erzeugers mit den Kernaussagen nach Art. 29 Abs. 2-5 und Art. 31
  RED II und dem Zertifizierungssystem des Aufkaeufers (Mandanteneinstellung `nawaro.zertifizierungssystem`); NaWaRo-
  Drucke mit Umlauten. Offen: Maske fuer die Einstellung.
- **CRM:** Fallback-Betreff des E-Mail-Entwurfs nennt die Firma des Mandanten statt eines fest eingetragenen Namens.

## M4-LG07-LO09-PM14-ZAEHLBELEG-FRACHT-BEWERTUNG-20261225 — in Arbeit, Claude (M4)

LG-07 (P1): `lager/inventur` liest die Zaehlbelege (`/inventory/counts`), legt eine Inventur je Lager an (Zaehler aus
dem Token; bis dahin scheiterte das Anlegen am Pflichtfeld `counted_by`) und erfasst Zaehlungen
(`POST /inventory/counts/{id}/zaehlen`, Soll vom Buchbestand, `app/core/inventur_zaehlzeile.py`). LO-09 (P1): Studio-Listen
`logistik/frachttarife` und `logistik/frachttabellen-zuordnungen`; Frachttabellen-Wege nehmen Nummer oder Zeilen-ID (Loeschen
aus der Maske wirkte nicht), Lookup nur aktive Tabellen, Betrag dezimal auf Cent.
PM-14 (P1): bewertete Produktion - Verbrauch zum gleitenden Durchschnitt bei der Freigabe, Erzeugnis zum Herstellwert je t,
Buchungsentwurf Bestand Erzeugnis an Bestand Rohstoff (`app/services/produktionsbewertung.py`), fail-closed.
EW-07 (P1): Abrechnungssteuerung als Fachroute `/agrar/abrechnungssteuerung`, aus der Ernte-Abrechnung mit Annahme erreichbar.
PM-12 (P1): Rohwarenchargen FIFO in der Abbuchung der Freigabe, Verknuepfung Rohware -> Fertigcharge (`charge_lineage_links`),
Trace mit `rohwarenchargen` und `verwendung` (`app/services/produktion_rohwarenchargen.py`).
PM-13 (P1): Etikett der Charge `GET /produktion/mischfutter/auftraege/{charge}/etikett` (VO (EG) 767/2009) aus Snapshot,
Produktionsrezept und Firmenangaben (`/mandant/firmenangaben`); fehlende Pflichtangabe = 422 mit Liste.
PM-08 (P1): Mahlbuchung `POST /produktion/mahlbuchungen` - Rohware (Charge/FIFO) ab, Erzeugnisse mit Fertigcharge und
Ausbeute zu, Verpackung ab, Schwund, Bewertung, Chargenkette, Storno; Maske `produktion/mahlbuchung`.
LO-10 (P1): Frachtbeleg ueber mehrere Touren `POST /logistik/freight-cost/abrechnung` - Sammelrechnung oder Gutschrift
an den Spediteur, Tour nur einmal abgerechnet, FiBu-Entwurf ueber `app/services/frachtabrechnung.py`.
CR-01 (P1): `public.kunden.tenant_id` (Altbestand -> Default Tenant, RLS), `/verkauf/kunden` an den Token-Mandanten
gebunden (vorher mandantenuebergreifend), Guard `KUNDE_GEHOERT_MANDANT` = `k.tenant_id = :tid`.
EK-07 ERS (26.12.2026, Claude): Gutschrift aus dem Abgleich idempotent (Sperre je Bestellung, keine doppelte
Gutschrift), Pruefstandtest; Altweg `/einkauf/ers` entfernt (Z2c-Ratsche: nur noch purchase_invoice_verification).
EK-07 Toleranz je Lieferant (26.12.2026, Claude): Satellit `domain_einkauf.lieferanten_abgleichstoleranzen` (RLS),
`PUT/GET /procurement/match/suppliers/{id}/tolerance`, Zeilenaktion in `crm/lieferanten-liste`; Abgleich ohne Eingabe
= Vorgabe des Lieferanten, sonst 2 %/1 %. `/crm/suppliers` liest jetzt den Partnerstamm des Mandanten (war stets leer).
EK-07 Rueckforderung (26.12.2026, Claude): ERS-Gutschrift aus dem Abgleich entfernt (addierte Ueberlieferung und
Ueberzahlung gegenlaeufig, kein Beleg); `POST /procurement/match/orders/{id}/rueckforderung` legt je Rechnung eine
Docflow-`purchase_credit_memo` aus der Rechnung an (Mehrmenge/Preisdifferenz je Position). `procurement_ers_credits`
ohne Leser/Schreiber - Drop mit der Folgemigration (zusammen mit `ers_invoices`/`ers_suppliers`).

EK-07 Positionswert (26.12.2026, Claude): Rechnungs- gegen Bestellposition auch ueber Einheit (Masse/Volumen,
feste Faktoren) und Waehrung (EZB-Kurs des Rechnungsdatums); sonst "nicht pruefbar" mit Grund.

VK-05 Fakturierungslauf ueber alle Kunden (26.12.2026, Claude): `POST /api/v1/sales/o2c/invoice-run-all/overview`
(aufbereiten je Kunde und Waehrung, nur lesend) und `POST /api/v1/sales/o2c/invoice-run-all` (je Gruppe ein
idempotenter Einzellauf, abgelehnte Kunden mit Grund); Dialog "Fakturierungslauf" neben der Sammelfakturierung.

VK-05 Sammellauf (26.12.2026, Claude): `POST /api/v1/sales/o2c/invoice-run` erzeugt aus der geprueften
Auswahl genau eine ungebuchte Rechnung (convert + quelle_uebernehmen, idempotent je Laufschluessel, 409 bei
veralteter Auswahl); Knopf "Rechnung erzeugen" im Sammelfakturierungsdialog mit Link zur Rechnung. Offen P2: ein
Lauf ueber alle Kunden einer Niederlassung.

Browserabnahmen LG-05/EK-07/VK-05 (26.12.2026, Claude): vier Fehler behoben - Sammelfakturierung nimmt gebuchte
Lieferscheine (`app/services/o2c_chain_service.py`), geloeschter Entwurf gibt seine Nummer frei
(`app/services/docflow_service.py`), Umlagerung mit Lagernamen und Artikelnummer (`warehouse_transfers.py`,
`screen_definitions_listen.py`), Pruefdetails mit Schwere als Wort (`procurement_match.py`).
KS-14/KS-17 (P1): Streckenakte `domain_logistics.streckengeschaefte` (STR-JJJJ-NNNN ueber die ganze Kette,
Be-/Entladestelle, Spedition, Tour, Fracht Soll) und Margenueberwachung in `strecke/geschaefte` + `strecke/vorlaeufig`.
KS-20/KS-22 (P1): Streckendruck (Lieferschein, Rechnung, Frachtauftrag) in `strecke/dokumente-drucken`; NaWaRo-Lieferungen,
Uebersicht, Ernteerklaerung und Druckmitteilung aus den nachhaltigen Ernteannahmen (`app/services/nawaro_ernte.py`).

## M4-IMPACT-MAP-PUNKTPFADE-20261226 — zur CI-Abnahme, Claude (M4)

- `scripts/architecture_impact_map.py::_normalize_path`: nur ein fuehrendes `./` entfernen; `lstrip("./")` machte aus
  `.github/x` `github/x` und aus `.env` `env`. Aus dem aufgeloesten Arbeitsbaum wt-m6t (29.11.2026) nachgeholt; die
  Arbeitsbaeume wt-m6t, wt-sweep und wt-z2d5 sind entfernt (Sicherung `C:\Users\Jochen\worktree-sicherung-20261226`;
  wt-z2d5 = ueberholter Z2c-2-Ansatz, Gutschrift laeuft ueber Docflow `self_billing`).

## M4-KS02-PM01-KONTRAKTVERGLEICH-REZEPTUR-20261225 — zur CI-Abnahme, Claude (M4)

KS-02 (P1): `kontrakte/positionen` als Kontraktvergleich EK/VK je Artikel (`/kontrakte/positionen/artikel`), Preis
mengengewichtet, stornierte Bewegungen ausgenommen, statische GET-Routen vor `/{contract_id}`. PM-01 (P1):
`rezepte/editor` mit Anlage (Komponenten in Prozent, Einzelfuttermittel im Mandanten aufgeloest) und Deaktivieren. LG-10 (P1):
`charge/chargen-verfolgung` mit Kette je Charge (`/chargen/{id}/kette`, `app/core/chargen_kette.py`). LO-06 (P1): Frachtbrief-PDF
(`/logistik/frachtbriefe/{id}/druck`). LO-10 (P1, Teil): Maske `logistik/spediteur-rechnungen`; Gutschrift und
Sammelabrechnung bleiben offen.

## M4-EW01-HOFLISTE-20261225 — zur CI-Abnahme, Claude (M4)

EW-01 (P1): `waage/hofliste` als Arbeitsliste der offenen Wiegungen (`/waage/hofliste/offene-wiegungen`) mit
Zweitwiegung je Zeile (`app/core/hofliste_offene_wiegungen.py`: Tara/Brutto, Netto, Wiegeschein schliessen, Hofliste
gewogen). Offen P2: Spediteur, Gewicht direkt vom Terminal. PM-07 (P1): Leitstandwechsel am Mischfutterauftrag ueber
`wechsle_auftragsstatus` (bucht), Sync uebernimmt den Auftragsstatus (`TestLeitstandFuehrtDenAuftrag`). EK-05 (P1):
Sammelrechnung aus mehreren Wareneingaengen belegt; Drei-Wege-Abgleich zaehlte sie doppelt (behoben).

## M4-STEUERSATZ-OHNE-SCHLUESSEL-20261226 — zur CI-Abnahme, Claude (M4)

- `DocflowService._schluessel_aus_zuordnung`: ein mitgegebener Satz ohne Steuerschluessel ueberging die freigegebene
  Zuordnung (per API angelegte Positionen behielten 0 %; eine ig. Lieferung mit 19 % ging still durch). Jetzt schlaegt
  die Zuordnung auch dann den Schluessel vor; 0 % gilt als leer (Satz aus dem Schluessel), ein anderer Satz wird gegen den
  Schluessel geprueft (Widerspruch = Fehler). Test in `tests/test_steuerzuordnungen.py`.

## M4-LO08-LO09-AVIS-FRACHT-20261225 — zur CI-Abnahme, Claude (M4)

LO-08 (P1): Avis an Verkaufslieferschein und Tour gebunden (Migration `lieferavis_beleg_tour_20261225`), Abgleich nach
Zustellung (`/avise/{avis}/abgleichen`, `app/core/lieferavis_abgleich.py`); Maske `versand/versand-avis` legt an und
gleicht ab; Avis-Nr. kollidierte (UUIDv7-Zeitanteil). LO-09 (P1): Frachtauftrag ermittelt Fracht nach Spediteurtarif
(`/frachtauftraege/{id}/fracht-ermitteln`). Offen LO-09: Staffelzeilen der Frachttabelle im Browser.

## M4-NAWARO-ZERTIFIZIERUNGSSYSTEM-20261226 — zur CI-Abnahme, Claude (M4)

- `/mandant/firmenangaben` fuehrt `nawaro_zertifizierungssystem` (tenants.settings.nawaro.zertifizierungssystem), das
  die KS-22-Selbsterklaerung druckt. Befund: Firmenangaben haben keine Maske, `setup/firma` speichert getrennt in
  `system_properties` - zwei Quellen fuer Firmendaten (offen, im KS-22-Blatt).

## PORTAL-UNTERLAGEN-20261227 — zur CI-Abnahme, Claude

- Auftrag 27.12. (Vorbild Downloadcenter eines Landhandels): Unterlagen im Kundenportal je Mandant und je Kunde.
  Maske `compliance/portal-unterlagen` stellt Zertifikate (System, Nummer, Stelle, Gueltigkeit; Stand gueltig/laeuft
  ab/abgelaufen) sowie Merkblaetter und Rundschreiben fuer alle Kunden des Mandanten ein (Migration
  `portal_unterlagen_20261227`, Datei unveraenderlich, Zurueckziehen statt Loeschen, RLS). Unterlagen der Kundenakte
  gibt der Innendienst einzeln frei (Zeilenaktionen "Im Portal zeigen/verbergen"). Portal `/portal/dokumente` und
  `/portal/zertifikate` (bisher leer) mit Download je Zeile, neues Portalrecht `unterlagen`. Tests
  `tests/test_portal_unterlagen.py`. Folgt: S2 Kundenerklaerungen (REDcert-Selbsterklaerung, Sortenschutz,
  Qualitaetsvereinbarung) mit Rueckgabe im Portal oder als Scan, S3 Wirkung an Annahme/Abrechnung.
- S2/S3 im selben Zweig: Erklaerungsarten je Mandant mit Fassung (Migration `kundenerklaerungen_20261227`, Wortlaut
  vom Mandanten, Vordrucktyp biomasse/umsatzsteuer/sortenschutz/qualitaet/allgemein, Gueltigkeit bis Widerruf oder
  je Erntejahr, Wirkung Hinweis oder Sperre). Abgabe im Portal (`/portal/erklaerungen`, Recht `erklaeren`) mit
  Bestaetigung des Wortlauts, Eingang Scan/Papier in der Kundenakte (Register Erklaerungen), Vordruck vorbefuellt
  als PDF, Widerruf statt Loeschen. Sperre der endgueltigen Ernte-Gutschrift, Hinweis an der Annahme; Arbeitsliste
  `compliance/erklaerungen-offen`. Nebenbei: Portalmenue Dokumente/Zertifikate auf Recht `unterlagen`, und
  `portal.*`-Aktionen waren fuer Portalkunden wirkungslos (kein Scope) - jetzt freigegeben, der Server prueft.
  Tests `tests/test_kundenerklaerungen.py`.
- Browserabnahme 27.12. (Skill run-valeo-abnahme, Portalsicht ueber Kundenzugang der Abnahme-Anmeldung): Arten,
  Arbeitsliste, Unterlagen, Kundenakte und Portal geprueft; Vordruck-Download, Portalabgabe und Papiereingang
  durchgespielt. Behoben: Zeilenaktionen der Detailmasken auf Fachwege ohne Ergebnisumschlag meldeten trotz 201
  "fehlgeschlagen" und luden nicht neu (traf auch "Unterlage entfernen"); Erntejahr "2.026"; Verlauf zeigte "gueltig".
- Originalschreiben (Entscheidung 27.12.: Moeglichkeit 1): Der Mandant laedt je Erklaerungsart sein eigenes Schreiben
  (PDF) hoch; der Vordruck-Download haengt es hinter den vorbefuellten Vordruck (Migration
  `erklaerung_original_20261227`, Teil der Fassung, unveraenderlich). Keine Formularfelder: nur 1 von 11 Schreiben
  hatte welche, nicht zuordenbar. Nebenbei: Kopfaktionen mit `localEffect: refresh` und Kommandoweg ("Erklaerungsart
  anlegen", "Unterlage einstellen") taten nichts - entfernt, Wache `test_maskenaktion_refresh_ohne_kommando.py`.

## M4-LG05-BESTANDSSPERRE-20261227 — zur CI-Abnahme, Claude (M4)

- LG-05 P1 (gleichzeitiger Zugriff): Umlagerung sperrte nur ihren Beleg; Umlagerung und Abgang ueber den
  Buchungsdienst lasen denselben Saldo und buchten das Lager negativ. Jetzt eine Sperre je Mandant und Lager vor
  jedem Saldo-Lesen in allen acht Bestandsbuchungswegen (`app/services/bestandssperre.py`); die Umlagerung prueft
  zusaetzlich den Eigenbestand des Artikels (ein Abgang ohne Charge senkte ihn an der Charge vorbei).
  Wettlauftests `tests/test_bestandssperre_gleichzeitig.py`. Reservierungen je Lager gibt es nicht - als P2 notiert.

## M4-AKTION-ZUSAMMENFASSUNG-20261227 — zur CI-Abnahme, Claude (M4)

- Erfolgsmeldung zeigt die Zusammenfassung des Servers: der Adapter `resource.v1` reicht `summary` (Klartext, hoechstens
  500 Zeichen) durch; vorher stand nach "Firmenangaben bearbeiten" nur "Bearbeiten erfolgreich" statt "Für Rechnungen
  fehlt noch: ...". Test `resource-zusammenfassung.test.ts`.

## M4-FIRMENANGABEN-EINE-QUELLE-20261226 — zur CI-Abnahme, Claude (M4)

- Zwei Quellen fuer Firmendaten aufgeloest: `/setup/firma` (freies JSON in `system_properties`, `firma.stammdaten`,
  von keinem Beleg gelesen, in der Entwicklungs-DB leer) entfernt. Maske `setup/firma` ist jetzt eine Objektseite
  ueber `/mandant/firmenangaben` (tenants.settings - Quelle von Etikett, NaWaRo-Selbsterklaerung, Streckendruck, CRM)
  mit "Bearbeiten" ueber `POST /mandant/firmenangaben/actions/pflegen` (flache Felder, gleiche Schreibfunktion wie PUT);
  der Kopf zeigt, was fuer Rechnungen fehlt. Test `tests/test_mandant_firmenangaben_maske.py`.
- KS-22 im Browser abgenommen (27.12.): Zeilendownload in `NativeListPage` reicht die Zeilenkennung durch und speichert
  PDF direkt (vorher leerer Dialog ohne Abruf); Jahresspalten ohne Tausenderpunkt (`jahr()`); Navigationslabels mit
  Umlauten. Beim Suchen: 133 Cockpit-Knoepfe "Aktualisieren" trugen `localEffect: "refetch"` (Frontend kennt nur
  `refresh`) und luden nie neu; neun Seiten renderten das nackte Cockpit ohne Aktionsbehandlung, Kopfaktionen liefen
  ins Leere (u. a. TSE-Konfiguration, KI-Anbieter, Konnektoren, Kurse abrufen, Kalender projizieren) - jetzt
  `NativeListPage`. Wache `tests/test_maskenaktion_erreicht_seite.py`.

## M4-LG06-EMPFANGSSCHEIN-20261225 — zur CI-Abnahme, Claude (M4)

LG-06 (P1): Empfangsschein der Fremdeinlagerung in `lager/fremdware` erfassen (`EmpfangsscheinDialog`); Server prueft
Lager, Eigentuemer (Kundennummer) und Artikel im Mandanten (422), Nummer fortlaufend `ES-<Datum>-<n>`, doppelt 409
(`app/core/fremdware_empfangsschein.py`). Offen P2: mehrere Positionen, L3-Druck.

## M4-LG04-BESTANDSKORREKTUR-MASKE-20261225 — zur CI-Abnahme, Claude (M4)

LG-04 (2x P1): `lager/bestandskorrektur` (auch Route `inventory/adjust`) liest `/lager/korrekturen` beschriftet und bucht
Korrekturen (Lager, Artikelnummer, Menge, Grund, Charge), Storno je Zeile; Artikel/Lager im Mandanten aufgeloest (422).
Bewertete Korrektur und Inventur bestehen seit M3 (Entwurf zum gleitenden Durchschnitt) - Blaetter LG-04/LG-07 nachgezogen.

## M4-LO05-FRACHTAUFTRAG-BELEG-20261225 — zur CI-Abnahme, Claude (M4)

LO-05 (2x P1): Frachtauftrag aus dem Einkaufslieferschein (`POST /einkauf/frachtauftraege/aus-lieferschein[/{id}]`,
Migration `frachtauftrag_belegbezug_20261225`: lieferschein_id je Lieferschein eindeutig, gewicht_kg, fracht_preis >= 0);
Maske `einkauf/frachtauftraege-liste` mit Anlegen, Aus Lieferschein und Aendern. Rundreise der Migration gruen.
Offen P2: Positionen, Tour und Frachtbrief am Frachtauftrag.

## M4-LO07-VERLADUNG-TEST-20261225 — zur CI-Abnahme, Claude (M4)

LO-07: Datenbanktest fuer die Verladung-Endpunkte (`tests/test_verladung_pruefstand.py`: CRUD, Mandantengrenze, Rolle,
Frachtbrief genau einmal) und Loeschsperre bei bestehendem Frachtbrief (409). Maske `verladung/liste`: Anlegen, Aendern,
Verladung beginnen, Verladen melden; Status nur im Wertebereich.

## M4-PM05-FERTIGWARENZUGANG-20261225 — zur CI-Abnahme, Claude (M4)

PM-05 (P1): Fertigmeldung bucht den Zugang des Mischfutters mit Charge ins Lager der Komponenten
(`FeedInventoryLinkService.book_finished_goods`, idempotent ueber Buchungsschluessel); Artikel aus Mischfutter/Rezept,
bei Bedarf angelegt. PM-04: Freigabe fail-closed (Komponente ohne Einzelfutter, kein Lager, uebersprungene
Buchung = 409 ohne Bestandsabzug; `TestFreigabeFailClosed`). PM-04 Maske: Produktionsauftraege anlegen, freigeben,
starten, fertig melden, stornieren (`produktion/mischfutter-produktion`). Nachweis: `TestFertigwarenzugang` in `tests/test_feed_production_chain.py` (Pruefstand gruen).

## M4-LO03-TOUR-AENDERN-20261225 — zur CI-Abnahme, Claude (M4)

LO-03 (P1): Tour nach dem Anlegen aenderbar - `PATCH /api/v1/logistik/tours/{tour_id}` (eigener Router
`logistics_tour_aendern.py`, Regeln in `app/core/tour_aendern.py`): Fahrzeug, Fahrer, Datum, Notiz, Reihenfolge der offenen
Stopps; 409 fuer stornierte/abgeschlossene Touren, 422 fuer Fuhrpark eines anderen Mandanten oder unvollstaendige Folge.
Tourenplanung: Zeilenaktion Aendern mit Dialog (`pages/logistik/tour-aendern-dialog.tsx`). Baut auf PR #523 (LO-04) auf.
Nachweise: `tests/test_tour_aendern_pruefstand.py`, `src/__tests__/pages/logistik/tour-aendern-dialog.test.tsx`.

## M4-LO02-FAHRERSTAMM-20261225 — zur CI-Abnahme, Claude (M4)

Zweite Haelfte im selben Zweig — PM-11 (zwei P1): Chargenfreigabe nur mit Prueflauf. PATCH/PUT setzen weder
Qualitaetsstatus noch Freigabedatum noch Status freigegeben (409); die Freigabeentscheidung nimmt den Entscheider aus
dem Token, verlangt einen Grund und schreibt `quality_decision` in `ops_chargen_audit`; die Massenfreigabe lehnt
dieselbe Person ab (Vier-Augen). Loeschen verlangt einen Grund, hinterlaesst eine Spur und sperrt Chargen mit
Lagerbewegung, Beleg, Wareneingang oder Laborauftrag (`app/core/chargen_freigabe.py`,
`tests/test_chargen_freigabe_pruefstand.py`).

Dazu LO-05 (P1 Test): Frachtauftrag-Endpunkte gegen den Pruefstand belegt (`tests/test_einkauf_frachtauftraege.py`:
CRUD, fremder Mandant 404, Nummer je Mandant eindeutig - doppelt jetzt 409 statt 500 -, Pflichtfeld 422); die Liste
verschluckt Datenbankfehler nicht mehr als leere Liste.

Befund nebenbei (Mandantenleck, behoben): `/crm/partner-suche` filterte Kunden, Lieferanten und Leads nicht nach dem
Token-Mandanten; jetzt `KUNDE_GEHOERT_MANDANT` fuer `kunden_lookup` und `tenant_id` fuer Lieferanten und Leads
(`tests/test_crm_partner_suche_mandant.py`).

LO-02 (P1): Fahrer im Browser anlegen und aendern. Der Fahrerstamm `transporte/fahrer-detail` legt ueber
`POST /api/v1/transporte/fahrer` an (Pflicht: Name, Fuehrerschein) und aendert ueber `PATCH /api/v1/transporte/fahrer/{id}`;
`/transporte/fahrer/neu` oeffnet die Anlage, `/transporte/fahrer/:id` den Stamm, „Neuer Fahrer" navigiert dorthin statt
ohne Wirkung zu bleiben. Freigabe des PATCH-Wegs in CLI und Frontend-Adapter. Nachweise:
`tests/test_fahrer_stamm_vertrag.py`, `src/__tests__/pages/transporte/fahrer-route.test.tsx`. Nebenbei: KS-04 ist im Code
seit cd2251de5 erledigt (native Kontraktmaske Standard), Abnahmeblatt nachgezogen (Zweig claude/m4-lo03-geo-mandant).

## M4-KS01-KONTRAKT-ANLAGE-20261225 — zur CI-Abnahme, Claude (M4)

KS-01 (P1): `kontrakte/neu` oeffnet die Anlage der nativen Kontraktmaske `agrar/kontrakte`
(`app/core/kontrakt_anlage.py`: Kopf, Menge in dt, Positionen, Preisbildung) und legt ueber `POST /api/v1/kontrakte` an.
Partner und Artikel kommen aus mandantengebundenen Auswahlwegen `/api/v1/kontrakte/auswahl/{partner,artikel}`
(Rolle KONTRAKT_BEARBEITEN); die Anlagerolle steht als `require_roles` am Weg, damit die Rechteprojektion
`kontrakt.create` kennt. Nachweise: `tests/test_kontrakt_anlage_vertrag.py`, `tests/test_kontrakt_anlage_pruefstand.py`,
`src/__tests__/pages/kontrakte/kontrakt-anlage-route.test.tsx`. Offen bleibt P2: Dublette und Mandant am Anlageweg.

## M4-LG02-BEWEGUNGSBUCH-20261225 — zur CI-Abnahme, Claude (M4)

LG-02 (P1): Bewegungsbuch `lager/lagerbewegungen-liste` statt Platzhalter - Spalten Datum, Bewegung, Richtung, Bewegungsart,
Artikel-Nr./Artikel, Lager, Menge/Einheit, Charge, Beleg, Gebucht von; `GET /inventory/stock-movements/` liefert dazu
`article_number`, `article_name`, `warehouse_name`, `richtung`. Zeile oeffnet `lager/stock-movement/{id}` (Altlast im
Routenziel-Vertrag entfernt). Nachweis: `tests/test_bewegungsbuch_liste.py`. Offen P2: Filter und Summen je Artikel/Lager/Zeitraum.

## ABN-01-GELDTRANSIT-KONTEN-20261223 — gemergt #501; Kontenplan von der Steuerberatung bestaetigt (23.12.2026), Claude (M3)

Stand 23.12.2026: #501 nach gruener CI gemergt. Der Nutzer meldet, dass die Steuerberatung mit dem Kontenplan zufrieden ist; damit sind FIBU-01 und die Kontenbedingung von ABN-01 erfuellt. Offen fuer die Produktivfreigabe der Kasse bleiben die echte TSE (TSE-01 bis TSE-04, fiskaly-Secrets) und GOBD-02 (Angaben des Mandanten, Abnahme der Verfahrensdokumentation). 25.12.2026 (Claude): GOBD-02 technisch vorbereitet - Verfahrensdokumentation 1.1.0 mit DSFinV-K 2.4 aus eigenen Kassendaten, fiskaly TEST 4/4, Betrieb (Sicherung, Restore-Test, Verantwortung, Aenderungsprotokoll), Aufbewahrung je Dokumentart nach Paragraf 147 AO und gegliederter Mandantendokumentation (Abschnitt 7, synthetische Referenzwerte). Freigabe erst nach tatsaechlichen Mandantenangaben und Abnahme.

Fachliche Architekturentscheidung ABN-01 (Nutzer 23.12.2026): Geldtransit Kasse/Bank auf eigener Kontenrolle `GELDTRANSIT_KASSE_BANK` SKR03 1361 / SKR04 1461, allgemeiner Geldtransit 1360/1460 bleibt fuer andere Zahlungswege; auf Rueckfrage Kartenverrechnung auf 1360/1460 (kehrt die Kontenwahl aus #495 um). Erfolgsneutral, ohne USt; je Kasse konfigurierbar (`settings.konten`), Validierung `pruefe_kassenkonten` (keine Kontenfunktion teilt sich ein Konto), Bestaetigung gleicht das Konto des Tagesabschlusses aus. Neu: Storno der Bankbestaetigung mit Gegenbuchung (`pos_transit_storni`, nur fortgeschrieben; Bankzeile danach wieder frei, Eindeutigkeit je Folge), automatischer Abgleich nur bei eindeutigem Treffer, Pruefkorb-Befunde `transit_offen` (5 Tage) und `transit_differenz`. Migration `pos_geldtransit_storno_20261223` benennt unbebuchte 1361/1461 um. Tests: `tests/test_pos_geldtransit.py` 17 (Teilbetraege, Doppelimport, eigenes Transitkonto der Kasse und zweites Bankkonto, Jahreswechsel, Storno, Pruefkorb), POS/Fibu-Regression 109. Offen: Validierung des tatsaechlichen Kontenplans je Mandant vor Produktivfreigabe; mehrere Kassen nur ueber die Kontenwahl je Kasse getestet.

## M0-QDRANT-NACHTLAUF-20261225 — zur CI-Abnahme, Claude (M0)

Einziger roter Workflow auf main (`codebase-index.yml`, seit Einfuehrung nie gruen): `npm install` in der Wurzel kollidierte mit zod 4 (openai@4 verlangt zod 3), und `OPENAI_API_KEY`/`QDRANT_URL`/`QDRANT_API_KEY` sind nicht hinterlegt. Jetzt: Vorjob prueft die Secrets, ohne sie erscheint der Indexjob als skipped (nicht als Erfolg); Pakete im eigenen Ordner `.indexer/`. Kostenpflichtige Dienste (OpenAI, Qdrant Cloud) richtet nur der Nutzer ein.

## KASSE-FREIGABE-ADR-FIN-CASH-001 — offen, Claude (M3/M6)

TSE-04 (Expose des Nutzers 23.12.2026), Claude: Ein amtliches DSFinV-K-Pruefwerkzeug gibt es nicht (BZSt-Seite gelesen 23.12.); geprueft wird gegen die amtliche `index.xml` der DSFinV-K 2.4 (Sammlung SHA-256 efd6816f…, Referenz `config/dsfinvk/v2_4/referenz.json`, Generator `scripts/dsfinvk_referenz.py --check`). Vorpruefung `dsfinvk_vorpruefung.py` mit neun Meldungsklassen, Kommandozeile `scripts/dsfinvk_pruefen.py`, Testdatensatz TSE04-DS-01, Workflow `dsfinvk-validierung`. Zweite Pruefstrecke `tools/dsfinvk_check` + zehn Golden Fixtures. **23.12.: Nutzer entscheidet TSE anbieterneutral** - kein DSFINVK-Vertrag; eigener Export `dsfinvk_export.py`/`dsfinvk_quelle.py`, Download `GET /pos/dsfinvk/export-datei`; ein echter Kassentag besteht beide Pruefstrecken. fiskaly-Sandbox (TSE-01) erstmals echt gelaufen: Zertifikatsformat Base64-DER und `_X509.der` angepasst, 4/4 gruen. 24.12.: TSE-Zertifikat in `tse.csv` anbieterneutral (`FiscalProvider.tse_zertifikat`, fiskaly liest die TSS). Offen: Lauf mit Betriebsdaten. [Spezifikation](../specs/kasse/tse-04-dsfinvk-validierung.md).

Vorgabe des Nutzers 22.12.2026: [ADR-FIN-CASH-001](../adr/adr-fin-cash-001-kasse-steuerfachlich-20261222.md) (TSE herstellerunabhaengig, kein Produktivbetrieb ohne TSE, Belegausgabe statt Bondrucker als Tor, Geldtransit 1360/1460 zweistufig mit Referenz, Karte auf eigenem Verrechnungskonto, GoBD). Freigabeliste mit Iststand in der ADR. Stand 23.12.2026: TSE-Anbindung (#493), FIBU-03, BON-01..04, Kassenmeldung, Verfahrensdokumentation GOBD-02 (#495) und GT-01..04 mit Fibu-Maske (#496, #497) sind in main. Offen nur mit Zutun des Nutzers: TSE-01..04 gegen eine echte TSE (fiskaly-TEST-Zugang als GitHub Secrets, DSFinV-K-Pruefwerkzeug freigeben) und ABN-01 (Steuerberatung, u. a. Konten 1361/1461).

## M4-INTEGRITAET-LOGISTIK-PRODUKTION-20261225 — zur CI-Abnahme, Claude (M4)

Sechs P1 der Abnahmeblaetter: LO-01 Loeschsperre fuer Fahrzeug und Fahrer mit Touren (ORM-Kaskade nahm die Tourhistorie mit; 409, `tests/test_fuhrpark_loeschsperre.py`), LO-11 ePOD-Abrechnung akzeptiert ABGELIEFERT aus Zustellnachweis/Mobil-Sync, PM-01 Rezept speichern verlangt Anteilsumme 100 % und Min/Max, PM-04 Produktionsauftrag nur aus aktivem, gueltigem, vollstaendigem Rezept (`app/core/rezeptur_pruefung.py`). LO-04 Stoppstatus mit Wertebereich und Uebergaengen, Tour zieht UNTERWEGS/ABGESCHLOSSEN aus den Stopps nach (`app/core/tour_status.py`).

## M4-LO03-GEO-MANDANT-20261225 — zur CI-Abnahme, Claude (M4)

LO-03 (P1): Zielkoordinate der Tourstopps aus `public.kunden_geo` nur ueber eine `public.kunden`-Zeile des eigenen Mandanten (`KUNDE_GEHOERT_MANDANT_STRENG` in `app/core/public_kunden_mandant.py`; mit Partner entscheidet dessen Mandant). Test `tests/test_strecke_zielort_mandant.py`.

## M4-PLATZHALTER-LISTEN-20261225 — zur CI-Abnahme, Claude (M4)

34 Platzhalter-Listen (nur Kennung/Name/Status/Datum, Felder meist gar nicht in der Antwort) zeigen Spalten ihrer deklarierten Zeile: `app/core/listen_spalten_aus_antwort.py`, angewendet in `build_stamm_list_screen` und den Kontroll-Worklists Batch 12; Test `tests/test_listen_spalten_aus_antwort.py`. Darunter Hofliste der Waage (EW-01), Frachtauftraege (LO-05), Verladung (LO-07), Fahrer (LO-02), offene Posten, Zahlungslaeufe, Partien, Silozellen, Labor- und Qualitaetswerte. Platzhaltermasken laut Abnahmeblaettern: Ernte/Waage 37 -> 23, Lager 15 -> 13, Logistik 6 -> 4, Einkauf 1 -> 0. Systemweit bleiben 139 Platzhalter-Listen: 87 lesen ungetypte Endpunkte, 14 einen Endpunkt, den es nicht gibt, und ein Teil eine fachfremde Quelle (z. B. acht Futtermittel-Masken lesen HACCP-Plaene, Bestandskorrektur liest Bestaende) - diese bleiben bewusst Platzhalter, damit die Abnahme sie weiter zaehlt.

## M4-ERNTE-KAMPAGNEN-MANDANT-20261225 — erledigt, Claude (M4, PR #521 gemergt 25.12.2026)

EW-12 (P1): `/ernte-kampagnen` nimmt den Mandanten aus der geprueften Anmeldung (`get_tenant_id`) statt aus Body und Pfad; abweichender `tenant_id` -> 403, Detail/Start/Abschluss/Loeschen filtern nach Mandant (fremd -> 404). Test `test_api_ernte_kampagne_trennt_mandanten` in `tests/test_process_kernel_wave9_domain.py` mit zwei Mandanten; Abnahmeblatt ernte-waage EW-12 ohne P1.

## M7-HANDBUCH-FLOW-SPINE-20261227 — zur CI-Abnahme, Codex (M7)

Besitz: Handbuchgenerator, Flow-Spine-Anleitungen in dashboard-workflows.md und Regressionstest. Abgleich mit den Maskendefinitionen.

## M4-CRM-POI-LAUNCHPAD-20261228 — zur CI-Abnahme, Codex (M4)

Dateibesitz: eigener CRM-Smoke-Test für Launchpad, lokale Vorschau und Karten-Zustimmung sowie Slice und Handoff. Lokale Syntax- und PNG-Prüfung grün. Offener Nachweis: CRM-Smoke mit bestehender Testanmeldung und lokal beantworteten Kartenanfragen.

## M4-CRM-POI-BROWSER-IMPORT-20261227 — zur CI-Abnahme, Codex (M4)

Besitz: isolierter Chromium-Test des POI-Imports und eigener Abnahmenachweis sowie Testaufruf nach Chromium-Installation in e2e-smoke.yml. Keine Änderungen an Claudes Kartenkomponenten.

## M4-CRM-GEOJSON-CRS — zur CI-Abnahme, Codex (M4)

Besitz: CRS-Prüfung in poi-import.ts, poi-import.test.ts, poi-preview.tsx, poi-preview.test.tsx und Handshake m4-crm-geojson-crs. Keine Änderungen an Kartenansicht oder KML.

## M4-CRM-POI-OSM — zur Abnahme, Claude (Pruefung 25.12.2026)

Stand 25.12.2026 (Claude): Die Abnahmekriterien sind im Code erfuellt und durch Tests belegt; offen ist nur die Abnahme im Browser. Import KML/GeoJSON (`lib/maps/poi-import.ts`) mit Ebenen je Ordner bzw. `layer`, leere und gleichnamige Ebenen bleiben erhalten; Vorschau (`specialized/poi-preview.tsx`) mit einzeln und gemeinsam schaltbaren Ebenen, Zaehlung "gueltig / verworfen / sichtbar", verworfene Eintraege mit Position und Grund (Koordinaten, Geometrie, Eintrag); Karte (`specialized/poi-map.tsx`) auf der OSM-Basiskarte erst nach Zustimmung, Punktdaten bleiben lokal (keine Uebertragung an OSM, keine Netzverweise, keine Geokodierung). Nachweise: `__tests__/lib/poi-import.test.ts` (10), `specialized/poi-preview.test.tsx` (9), `specialized/poi-map.test.tsx` (1).


Ziel: alle eigenen POI-Ebenen auf der OSM-Basiskarte mit einzeln schaltbaren Ebenen und sicherer Importvorschau darstellen. Vorher Datenquelle KML/KMZ oder GeoJSON gegen vorhandene Kartenbausteine prüfen. Abnahme: Ebenenanzahl und Punktanzahl stimmen mit Import überein, fehlerhafte Koordinaten werden ausgewiesen, keine stillen Datenverluste und keine Übertragung von Kunden-POIs an OSM. Details in der Info-Karten-Übergabe.

## M2-FACHVERTRAEGE-20261203 — offen (Claim verfallen 23.12.2026: lokaler Zweig nie gepusht, seit 04.12. ohne Aktivitaet; vorher: in Arbeit, Codex (M2))

Dateibesitz im lokalen Zweig `codex/m2-fachvertraege-20261203`: Kontaktpflege, bestehende Formulare für Einwilligung, Postfachanmeldung und Versand, zugehörige Tests und Register. Basis ist der gemergte Stand von PR #264. Vor einem gemeinsamen PostgreSQL-Lauf oder der Übernahme konkurrierender Änderungen erfolgt die Abstimmung über den Handshake.

Kontaktpflege nutzt den bestehenden Teil-PUT und bestätigt die konkrete Kontakt-ID aus der verschachtelten Antwort. Bewerbungs-Einwilligung, Postfachanmeldung, Versandprofil, Lieferavis, Frachtstaffelposition, Lieferscheinauflösung, Tourhinweise und Fahrerexport sind an vorhandene Bedienwege gebunden. Der Fahrerexport verwendet die gefilterte Liste und deklarierte Spalten.

Die Frachtprobe fragt Spediteur, Entfernung, Gewicht und beide Postleitzahlen ab und ruft die vorhandene lesende Simulation mit diesen Angaben auf. Der Frontend-Test prüft den Versand der Eingaben und dass das Öffnen des Dialogs noch keine Berechnung startet.

Fachlich offen bleiben Fahrzeugdruck, Druckereinrichtung und Unfallanzeige (Platzhalter-Endpunkte ohne Wirkung), verfügbaren Fahrer öffnen (Detailroute zeigt nur die Liste). Individuelle Artikelnummern haben jetzt einen mandantengebundenen Teil-PATCH für Bezeichnung und Gültigkeit. Kontakt- und Aktionsverträge sind vor der Abnahme im Browser mit berechtigten und unberechtigten Konten zu prüfen.

> M0-Bereinigung 23.11.2026: Hier stehen nur offene Eintraege (offen, reserviert, in Arbeit, zur Abnahme), jeder mit Meilenstein-ID nach docs/roadmap/fahrplan-verkaufsprodukt.md. Abgeschlossene und Altabschnitte ohne Status stehen woertlich in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md). Statuswoerter: offen, reserviert, in Arbeit, zur Abnahme, abgeschlossen, verworfen. Abgeschlossenes wandert beim naechsten Aufraeumen ins Archiv.

## M3-ZA-NUMMER — integriert (#612), Codex (M3)
Ergänzung zur CI-Abnahme, Codex. PostgreSQL-Gegenprobe in tests/test_zahlungen_fibu.py für direkte Kreditorenzahlungen.

Teilfall der Abnahmesimulation. Besitz buche_zahlungsausgang in app/finance/zahlungsbuchung.py und tests/test_za_nummer.py. Getrennte Journalnummern bei Kreditorenzahlungen.

## M3-OP-TEILZAHLUNG — integriert (#611), Codex (M3)
Verantwortlich Codex. Erweiterung zur CI-Abnahme für eindeutige ZE-Journalnummern in app/finance/zahlungsbuchung.py und Test test_ze_nummer.py.

Teilfall M3-M7-ABNAHMESIMULATION. Besitz tests/test_zahlungen_fibu.py und Szenariobericht m3-op-teilzahlung. Teilzahlung, Überzahlung und Restzahlung am Prüfstand.

## M3-BANK-REPLAY — integriert (#615), Codex (M3)

Teilfall der Abnahmesimulation. Besitz tests/test_bankabgleich_bucht.py und Handshake m3-bank-replay. Doppelbuchungsschutz für zwei Bankzeilen mit gleicher Summe.

## M3-BANK-PARALLEL — zur CI-Abnahme, Codex (M3)

Teilfall der Abnahmesimulation. Besitz tests/test_bank_payment_matching_integrity.py und Handshake m3-bank-parallel. Gleichzeitige Zuordnung derselben Bankzeile.

## M7-CC8-CHECK — zur CI-Abnahme, Codex (M7)

Teilfall der Abnahmesimulation. Besitz scripts/check_main_protection.py, scripts/test_main_protection.py und Handshake m7-cc8-check. Nur lesender Abgleich mit der vorhandenen Vorlage.

## M3-M7-ABNAHMESIMULATION — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Meilensteine M3 bis M7. Owner: Codex. Dateibesitz: Abnahme-Skill, assessornahe Simulation und Szenariobericht. Abnahme: synthetische Praxisfaelle mit Gegenproben; externe Freigaben bleiben separat.

### M6-SPIEGEL-NULLBETRAG — zur Abnahme, Codex

Dateibesitz: Betragsnormalisierung im Spiegel-Belegabgleich. Abnahme: Numerische Null bleibt ein Vergleichswert. Fehlende Beträge bleiben leer.

Die Gegenprobe aus der Abnahmesimulation hat einen L3-Nullbetrag gegen 42,00 im VALEO-Beleg verglichen und die erwartete Abweichung geliefert. Numerische und textuelle Null werden gleich normalisiert. Geprüft wurde mit simuliertem Datenzugriff.



## M6-SPIEGEL-BELEG-EVIDENZ-20261227 — zur CI-Abnahme, Codex (M6)

**Dateibesitz:** Eingabevalidierung/Eindeutigkeit in `app/services/spiegel_beleg_abgleich.py`, Regressionen in `tests/test_spiegel_beleg_abgleich.py`, eigener Slice und Handoff. Keine Änderung der Adapterstrecke, Buchungen oder Migrationen.
**Stand 27.12.2026:** Ungültige Datumsangaben, nicht endliche Beträge, leere Belegnummern und doppelte Belegreferenzen werden als Fehler behandelt. Doppelte Zeilen verändern Summen und Zeitraum nicht. Drei lokale isolierte Testgruppen (einschließlich synthetischem Lauf, ohne DB) und Python-Syntax grün. PostgreSQL-Regression in PR-CI offen. Reale Monatsabnahme bleibt Betreibertor.

## ADAPTIVE-WORKSPACE-20261022 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Cursor Grok (Phase-1 Lead)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Cursor Grok. **Stand:** reserviert 2026-10-22. **Ziel:** Adaptive Workspace Framework INNERHALB von VALEO, Phase 1 — zentrale Registry fuer Module/Views/typisierte Fachaktionen/User-Context; Command Center (Strg+K) auf berechtigte Fachaktionen; deterministische Priorisierung (KI nur leerer Hook); Pin/Fixieren der Startseite. **Dateibesitz (exklusiv):** `packages/frontend-web/src/workspace/**`, `packages/frontend-web/src/app/navigation/**`, Command-Palette-Mapping (`command-palette-model.ts` / `CommandPalette.tsx`), `docs/architecture/adaptive-workspace-framework.md`, Slice-YAML, Workboard, eigene Tests. **Nicht anfassen:** Inbox/Documents/CaptureScreenHost; Touren/Dispo/Fuhrpark-Godfiles; `mcp_execution_service.py` / `mask_action_runtime_service.py` / NATS-Core; Geschwister-Docs `adaptive-workspace-inbox.md`, `-disposition.md`, `-events-mcp.md`, `-erpclow-lessons.md`; Codex … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-20261022 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## UIX-MASKENFAMILIEN-TAXONOMIE-20261022 — offen (Claim freigegeben 23.12.2026: Cursor entfernt; vorher: offen (Plan), Cursor Composer) (M2)

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** — (Status `offen`, nicht reserviert). **Stand:** Planartefakt 2026-10-22. **Ziel:** Beleg-Vererbungsprinzip systemweit auf Ein-/Ausgabemasken: Kategorien Beleg/Stamm/Liste/Worklist/Ausnahme, Parent-Vertraege, reale Cluster aus Inventar (941 Routen / ~61 runtime_wired / ~120 legacy / ~760 hand_built) und ScreenDefinitions, Roadmap P0–P3. **Artefakt:** `docs/architecture/uix/maskenfamilien-taxonomie.md`; Slice-YAML `docs/agent-ops/slices/UIX-MASKENFAMILIEN-TAXONOMIE-20261022.yaml`; Handshake `docs/agent-ops/handshakes/maskenfamilien-taxonomie-20261022.md`. **Nicht anfassen:** Beleg-Slice `UIX-BELEG-FAMILIE-VERERBUNG-20261022` (bleibt separat offen); STUDIO-BELEG-THEME / STUDIO-MODEL / CI-GRUEN; Touren/Training/Bestellvorschlag; keine Page-Migration. **Abnahme:** Taxonomie + Roadmap + Handshake; keine Implementierungspflicht.

## UIX-BELEG-FAMILIE-VERERBUNG-20261022 — offen (Claim freigegeben 23.12.2026: Cursor entfernt; vorher: offen (Plan), Cursor Composer) (M2)

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** — (Status `offen`, nicht reserviert). **Stand:** Planartefakt 2026-10-22. **Ziel:** Eingehende/ausgehende Belegfolgen als Parent/Child-Familie einer Maske planen (Taxonomie, Vererbungsmodell ScreenDefinition/Studio, Mapping ~9–14 Einstiege, Migrationsreihenfolge, Abgrenzung Studio-Import vs Runtime). **Artefakt:** `docs/architecture/uix/beleg-maskenfamilie-vererbung.md`; Slice-YAML `docs/agent-ops/slices/UIX-BELEG-FAMILIE-VERERBUNG-20261022.yaml`; Querverweis in `docs/design/beleg-studio-variantenmatrix.md`. Systemweite Erweiterung: `docs/architecture/uix/maskenfamilien-taxonomie.md`. **Nicht anfassen:** STUDIO-BELEG-THEME / STUDIO-MODEL / `screen_definitions_beleg.py` / `document_screen_versions.json` ohne Codex-Handshake; Bestellung-Create/Listen-WIP nicht ueberschreiben. **Abnahme dieses Plan-Slices:** Doku vollstaendig; keine Implementierungspflicht.

## MASK-STUDIO-ROLLOUT-20261020 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Claude Code“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Stand:** in Arbeit 2026-10-20. **Nutzerziel:** alle Masken Studio-kompatibel (Nutzerentscheid 19.10.: nur Studio-generierte Masken). **Ziel:** handgebaute (477) und Altmuster-Routen (102) in ScreenDefinitions ueberfuehren, in Wellen nach Familien, Reihenfolge Landhandel-Kern -> Finanzen -> CRM/Personal/Admin; vorher je Bereich Altlasten sichten (verwaist/Scheinseite -> entfernen statt umbauen). Laufzeit-Aktivierung nativer Masken aus dem Studio bleibt unveraendert (Sicherheitsentscheidung der Studio-Slices, eigene Nutzerentscheidung). **Dateibesitz je Welle:** betroffene Seiten unter `packages/frontend-web/src/pages/`, ihre Aliase/Routengruppen, neue ScreenDefinitions/Builder, eigene Tests, Ratsche und generierte Projektionen. Masken mit aktivem fremdem Claim werden uebersprungen. **Welle 0 erledigt:** sechs Scheinseiten/acht Routen entfernt (Ratsche 483->477, … (gekuerzt; Volltext unter MASK-STUDIO-ROLLOUT-20261020 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MASK-CLI-20261019 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Claude Code“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Claude Code. **Stand:** reserviert 2026-10-19. **Nutzerauftrag:** CLI fuer Maskenaktionen (Folge aus MASK-STUDIO-INVENTAR). **Ziel:** Kommandozeile `python -m valeo_cli` als reiner Client derselben Fachkommandos wie Maske und MCP: Aktionsvertrag live aus `GET /api/v1/masks/{id}/screen-definition` (mandantengenau), Request wie useActionRuntime (Pfadparameter, Eingabefelder, `_mode`/`_auditReason`/`_idempotencyKey`), Bestaetigung/Pflichtgrund/Agentensperre wie ActionRuntime; Rechte und Mandant ausschliesslich serverseitig. Anmeldung per OAuth Device Authorization Grant (Mensch meldet sich im Browser an, SSO/MFA/Passkey), alternativ Token aus Umgebung fuer Automatisierung; keine Passwoerter in der CLI. Nicht unterstuetzte Wege (commandBinding-Adapter docflow/harvest, inputFlow humanForm, Aktionen ohne Endpunkt) werden mit Grund abgewiesen und zaehlen in der Ratsche weiter als … (gekuerzt; Volltext unter MASK-CLI-20261019 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## AUDIT-IDENTITY-INTEGRITY-20261019 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Nutzerauftrag:** Vier im Review zu7dbc168df bestaetigte Restbefunde schliessen. **Dateibesitz:** app/core/akteur.py nur unverkuerzte Kennung und FK-gebundene tenant-/providergebundene Nutzeraufloesung; app/infrastructure/models/__init__.py ausschliesslich AuditLog-FK-Metadaten an frisches Migrationsschema angleichen; sales_delivery_notes.py ausschliesslich Attestierungszuordnung/Identitaetsprovenienz; app/core/fibu_audit.py erforderliche Auditfehler/Transaktionsgrenze und schrittweise zugehoerige Aufrufer nach expliziter Erweiterung; eigene SQL-/Negativtests, QA/Workboard. **Abnahme:** Providerkennung ungleich lokaler PK, Fremdmandant/fehlende Zuordnung gesperrt statt system, SQL-Fehler kein stiller Fallback, Auditkennung unverkuerzt, keine fingierte atomare Gesamtfreigabe fuer unveraenderte Aufrufer. Bestehender valeo_probe und eigene Rollbackdaten, keine neue … (gekuerzt; Volltext unter AUDIT-IDENTITY-INTEGRITY-20261019 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-MIGRATION-ENGINE-20261020 — offen (Reservierung aufgehoben 15.12.2026) (M2)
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

## STUDIO-GENERATED-ENTITIES-20261021 — offen (Reservierung aufgehoben 15.12.2026) (M2)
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

## STUDIO-ENTITY-RELEASE-20261021 — offen (Reservierung aufgehoben 15.12.2026) (M2)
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

## STUDIO-MODEL-20261015 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Stand:** in Arbeit 2026-10-15. **Ziel:** Optionales echtes Sprachmodell fuer kataloggebundene Anforderungsinterpretation, ohne unkontingentierte Agentenaufrufe. **Dateibesitz:** llm_gateway.py nur additive metered response; neue studio_semantic_model.py; Erweiterungen im eigenen Semantic-Dialog/API/UI-Claim und eigene Tests/Doku. config/architecture-domain-prefixes.yaml nur neue Studio-Servicezuordnung, generierte eigene Architektur-/Service-/OpenAPI-Projektionen. **Abnahme:** vorhandenes Modellgateway und Kontingentnebenbuch wiederverwenden; vor Aufruf reservieren; verifizierter Budgeteigentuemer/Mandant, begrenzte Eingabe/Ausgabe; kein Wiederholungs-Doppellauf; fehlende Nutzungsdaten/unklare Fehler behalten Reservierung, keine erfundenen Tokenwerte. Modellvorschlag serverseitig strikt auf Vertrag und erlaubte Felder beschraenken. **Risiko:** Positive … (gekuerzt; Volltext unter STUDIO-MODEL-20261015 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-SEMANTIC-20261015 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Stand:** in Arbeit 2026-10-15. **Ziel:** Nutzerplan fuer dialogfaehiges Studio verbindlich integrieren; anschliessend fachsprachliche Getreideannahme ohne erfundene Datenbindungen ueber bestehende Meridian-Engine nachweisen. **Dateibesitz:** neue docs/architecture/studio-semantic-standard.md, eigener Governance-/QA-/Workboard-Abschnitt; spaetere Codeintegration nur nach erweitertem Dateiclaim. **Abnahme dieser ersten Etappe:** STUDIO-SEMANTIC-001, fuenf Phasen und pruefbare Referenzszenarien dokumentiert; CI-Nachlauf der Baselinesenkung exakt berichtet. **Risiken:** vier Vorlagen sind kein Agentendialog; Berechnungsvorschau ist kein Freigabenachweis. Gesamt-CI und develop-Identitaetssperre bleiben sichtbar. Keine neue DB/Container, kein fremder CI-Dateibesitz.

**Zwischenergebnis:** STUDIO-SEMANTIC-001 uebernommen und Governance verknuepft; CI-Nachlauf der … (gekuerzt; Volltext unter STUDIO-SEMANTIC-20261015 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-GRUEN-20261014 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex (uebernommen)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Zwischenstand 1:** 87 Testdateien von der Produktions-App mit abgeschafftem Dev-Token auf die Test-App `app.main` bzw. ausdrueckliche Testgrenze (`tests/testgrenze.py`: `ersetze_bearer`, `ALLE_FACHROLLEN`) umgestellt — darunter 28, die CI wegen fehlendem Identity-Provider still uebersprungen hat. **Gefunden und behoben:** `ap_memo_booking` ohne Mandant (Regression aus ALTBELEG-QUARANTAENE: Memo-Buchung scheiterte); `token_type == "dev"`-Sonderwege in `rbac`/`security`/Lagerpruefung entfernt (gaben Admin-Rechte bzw. liessen jede Pruefung aus), Lagerpruefung auf Fachrollen `LAGER_*`, totes `app/core/inventory_permissions.py` entfernt; Etikettendruck gab rohes SQL samt Parametern an den Client. Offen fuer Codex: `test_posting_services` (Self-Billing-Eingangssteuer, aktiver Slice SELF-BILLING-ATOMIC).

**Zwischenstand 2:** UAT-Vertrag getrennt (ohne Anmeldung → main:app, Fachpruefungen → … (gekuerzt; Volltext unter CI-GRUEN-20261014 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-WRITE-CANONICAL-ENFORCEMENT — offen (M2)

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** offen. **Ziel:** Separaten MCP-ERP-Ausfuehrungsdienst und Command-/Capability-/Superglue-Pfade gemaess MCP-WRITE-001 bis 015 inventarisieren und durchsetzen; keine Schreibfreischaltung ohne versionierte Domain-Commands und Agentenrollen-Nachweise. **Dateibesitz:** vor Umsetzung separat claimen. **Abnahme:** Mandant/Rechte/Idempotenz/Version/Freigabe/Transaktion/Audit/Outbox sowie Gleichwertigkeit der Adapter.

## LOGIN-VARIANTS-20261013 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber: Anmeldeprozess in allen Varianten testen, real im Browser mit Screenshots. **Ziel:** nachvollziehbare Testmatrix fuer Providerlogin, PKCE/Callback, Token-/Mandanten-/Rollenbindung, Refresh, Logout, Widerruf, MFA-/Kennwortablauf und Dienste. **Dateibesitz:** lib/auth.test.ts nur neue Varianten, gegebenenfalls Authquellen innerhalb bestehender Elternclaims; eigene QA/Handbuch samt ausschliesslich echten synthetischen Screenshots; eigene Provider-Testfixture-/Pruefskripte. **Abnahme:** automatische Verträge und reale Browsernachweise getrennt; kein fingierter Erfolg, keine persönlichen Kennungen/Passwörter/OTP in Git oder Screenshots; persönliche MFA bleibt vertagt, Kennwortänderung im Browser erforderlichenfalls Benutzerhandoff. Vorhandener Prüfstand, keine DB/Container/Reset. Provider-Testdaten nur eigene synthetische Kennungen, … (gekuerzt; Volltext unter LOGIN-VARIANTS-20261013 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-ADMIN-HANDBUCH-20261012 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber: Testanmeldung, Mandanten-/Administrator-/Nutzer-/Agentenverwaltung mit Handbuch-Screenshots und hierarchischen Kontingenten. **Ziel:** echte Verwaltungswege, Loeschschutz ab erster Buchung, Sperre statt Loeschen, kontingentgebundene Unterdelegation und nachvollziehbares Verbrauchsnebenbuch. **Dateibesitz:** app/api/v1/endpoints/tenants.py, neues app/services/tenant_lifecycle_service.py; neue identity_quota-Module und eigene Tests; neue native Verwaltungs-ScreenDefinitions in eigenem Modul samt eng begrenzter Registry-Anbindung, neue thin-wrapper Routen (kein fremdes Maskenstyling); docs/benutzerhandbuch/identity-administration.md samt ausschliesslich synthetischen Screenshots, eigene QA/Workboard/ADR083-Ergaenzung. Bestehender IDENTITY-CONTROL-Claim behaelt Provider/User-/Agent-API und deren Integration. **Abnahme:** … (gekuerzt; Volltext unter IDENTITY-ADMIN-HANDBUCH-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-INTEGRATION-REST-20261012 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „rest bitte auch noch umsetzen“. **Ziel:** offene Sitzungs-, Agenten-, Freigabe- und Ressourcenvertraege in vorhandene Wege integrieren. **Dateibesitz:** app/auth/oidc.py und dependencies.py nur zentrale verifizierte Identitaet; operator_agent.py samt operator_agent_service.py und agent_proposal_repository.py/model/schemas nur Tokenurheber, Inhaltsbindung, Idempotenz und Ausfuehrungsgrenze; frontend hooks/useAuth.ts, lib/api-client.ts und axios.ts nur Authkonfiguration/Refresh/Logout, ProtectedRoute.tsx nur OIDC-Bypass-Hunk (fremdes Styling erhalten); config/architecture-domain-prefixes.yaml nur neue eigene Identitaetsmodule; eigene Tests/QA/ADR und Plattform-Domainpack. Elternclaim IDENTITY-CONTROL behaelt Sessionmodule, Neuro-Broker/Gateway und lib/auth.ts. **Abnahme:** kein frei gelieferter Urheber/Rolle, kein dev/HS-Fallback, … (gekuerzt; Volltext unter IDENTITY-INTEGRATION-REST-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-CONTROL-20261012 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „Rest auch noch umsetzen“. **Ziel:** ERP-Providerbetrieb, administratives Mandantenprofil, Sitzungswiderruf, Agentenmandate, inhaltsgebundene Freigaben und atomare Ressourcenbegrenzung an vorhandenen Ausfuehrungswegen integrieren.
**Dateibesitz:** config/keycloak/realm-export.json, realm-staging.json und neues user-profile.json; neuer scripts/provision_identity_provider.py; app/core/config.py nur Identitaets-/Sitzungs-/Limitfelder; neue core-Identitaetsmodule und identity_management-Endpoint samt API-Registrierung; main.py/core/security.py/deps_oidc.py nur gemeinsame Enforcement-/Streaming-Anbindung; services/neuro_tool_broker.py, neuro_tool_execution.py und llm_gateway.py nur Autorisierung/Budget; frontend lib/auth.ts nur vorhandene Anmeldung/Logout (kein fremdes Masken-WIP); neue Tests/QA/Proposed ADR/Runbook/Domainpack/Inventare … (gekuerzt; Volltext unter IDENTITY-CONTROL-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## IDENTITY-ARCHITECTURE-IMPLEMENTATION-20261012 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „setze den Architekturentwurf um“. **Ziel:** vorhandene OIDC-Validierung verbindlich machen, Default-/Dev-/HS-Identitaetsumgehung entfernen; HTTP und WebSockets denselben geprueften Mandanten verwenden lassen. Bestandteil der Umsetzung, kein Gesamtabschluss der Sitzungs-/Agentenarchitektur.
**Dateibesitz:** docs/architecture/security/central-identity-agent-management-proposal.md fuer Umsetzungslieferstand; eigener QA-/Workboard-Plan. Ausfuehrender Code bekommt weiterhin abgegrenzte Unterclaims.
**Abnahme:** echte RSA-Token, fehlende Claims/Signatur/Dev/HS abweisen; fremde Header/Querywerte vor Fachzugriff, nicht-API-Routen ebenfalls authentifizieren; Querytoken nur SSE/WS. WS-Kontext nicht frei waehlen und nach Ablauf keine Fachwirkung. Bestehende Nachbarvertraege und explizite Callback-Vertraege pruefen. Keine … (gekuerzt; Volltext unter IDENTITY-ARCHITECTURE-IMPLEMENTATION-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SYSTEM-TENANT-BOUNDARY-20261012 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Von:** Auftraggeber „dann schliesse diese Sicherheitsluecke systemweit“. **Ziel:** verbindlicher verifizierter Mandantenkontext vor allen geschuetzten API-Fachzugriffen; kein permissiver Missing-Claim-/Dev-/Headerfallback. Zentrale Path-/Query-/Body-Bindung und Inventar aller Umgehungsflaechen, schrittweise echte zwei-Mandanten-Abnahme. Breite Rollen und explizite Shared-Data-Policies bleiben getrennte Rechte.
**Dateibesitz:** main.py nur Bearer-/Mandantenmiddleware und abschliessende Routebindung; app/auth/tenant.py zentraler vorhandener Claimvertrag; app/core/tenant.py und app/auth/deps.py/deps_oidc.py nur Wiederverwendung verifizierter Requestidentitaet; neues zentrales Route-Binding-Modul und Tests/QA/Proposed ADR/Workboard. Bank-/SEPA-Folgeobjekte und WebSocket-/MCP-Kontext nach eigenem abgegrenztem Unterclaim. Keine … (gekuerzt; Volltext unter SYSTEM-TENANT-BOUNDARY-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## FINANCE-BANK-ACTIONS-TOKEN-CONTEXT-20261012 — offen (M3)

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Von:** Codex, Rollenschnitt FINANCE-BANK-ACTIONS-ROLES-20261012. **Ziel:** Bank-/Finanzaktionsmandant an verifizierte Tokenmitgliedschaft binden; eigene SEPA-/Raten-/Mahn-default-Fallbacks entfernen, Mahnstufenoperator aus Token, Folgeobjekte fuer denselben Kontext pruefen. **Dateibesitz:** vor Claim Bank-/Finanzaktions- und Serviceverbraucher klaeren; keine Uebernahme von Claudes aktivem Kontenplan-Praxis-/Tokenclaim. **Abnahme:** echte Tokens/Providerkonfiguration, zwei Mandanten, fremde Header/Referenzen ohne Fachwrite/Datenabfluss, Rechte/Widerruf und atomarer Urheber/Auditvertrag; Tests im bestehenden gemeinsamen Pruefstand, keine neue DB/Container/Reset. **Risiko:** bestehende Finanzrollen verwenden legacy JWT-Deps, WhatsApp verifizierte OIDC-Deps; zentralen bestehenden Vertrag konsolidieren, keine weitere Auth-Parallelpipeline. **Lieferung bisher:** nur … (gekuerzt; Volltext unter FINANCE-BANK-ACTIONS-TOKEN-CONTEXT-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## WHATSAPP-EMERGENCY-ALLOCATION-20261012 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** seltene Last-minute-Ausnahme auf kanonischer Auftrags-/Dispositionsebene: freigegebene Kammerumverteilung, akzeptierte Ersatz-Teilmenge und Restmengen beider Kunden; originalen Wunsch und operative Abweichung trennen. **Dateibesitz:** vor Claim Verbraucher-/Schemaabgleich, kein paralleles Auftragsmodell. **Abnahme:** Mengenbilanz/richtige Artikel-/Chargen; menschliche Dispositions- und belegte Ersatzfreigabe; zwei autorisierte Kunden ohne gegenseitigen Datenauszug; konkurrierende Allokation/Replay/Rollback/Ruecknahme ohne Doppelbindung; Folgetermin nur bei Verfuegbarkeit, Ausnahme nicht als normale Mengen-/Sortenpraeferenz lernen. **Risiken:** Kammer-/Kesselvertrag fuer Bestelleingang nicht nachgewiesen, Rations-Einzelfutterassistenz keine Freigabe fuer Kraftfuttermischung oder Transport. **Abhaengigkeiten:** INBOX-TRUST, ORDER-HISTORY, DELIVERY-PLANNING; … (gekuerzt; Volltext unter WHATSAPP-EMERGENCY-ALLOCATION-20261012 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## KONTENPLAN-VERIFIED-SHARED-POLICY-20261012 — offen (M3)

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Von:** Codex, Hinweis und Codeabgleich zu Claudes fbc4aedb6. **Befund:** Kontenplan-Query-/Rumpfumgehung repariert; get_tenant_id aus app/core/tenant.py nimmt weiterhin X-Tenant-ID mit Default statt verifizierter Tokenbindung. _konto erlaubt system auch fuer Aendern/Deaktivieren; gemeinsame Lesbarkeit und allgemeine Pflege sind unterschiedliche Rechte. Keine Gegenreparatur in fremdem Slice vorgenommen. **Ziel:** bestehende verifizierte Guards und explizite Pflegepolicy fuer gemeinsamen Rahmen konsolidieren. **Abnahme:** fremder Header mit echtem Token abgewiesen, system fuer erlaubte Leser sichtbar, fehlende gemeinsame Pflegerechte ohne globale Mutation, zwei echte Mandanten. **Risiko:** bestehende Kontenplan- und Benutzer-/Maskenvertraege vorher pruefen; eigener Claim/Dateibesitz noetig. Kein Reset/neue Testdatenbank.

## WHATSAPP-INBOX-TRUST-20261011 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** Eingangsrechte, mandantengepruefte Kunden-/Artikelreferenzen, Tokenurheber und atomarer Eingangs-/Korrektur-Replay vor Historienlernen. **Dateigrenzen vor Claim:** whatsapp_intake Endpoint/Service, passende Tests und eigener Doku-Nachweis. **Abnahme:** zwei echte Mandanten, fremde Referenzen, kein Default-/Headerbypass, konkurrierender Replay, Original/Korrektur nachvollziehbar. **Risiko:** bestehender globaler Kundenlookup. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-ORDER-HISTORY-20261011 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** kanonische Silo-/Gebinde-/Einheitenvertraege und begrenzte autorisierte Auftragsgeschichte. **Abnahme:** Verbraucher-/Schemaabgleich; Artikelvarianten/Lieferstellen getrennt, keine zweite JSON-Auftragshistorie. **Abhaengigkeit:** INBOX-TRUST; eigene Dateigrenzen/Claim vor Umsetzung. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-LEARNING-ENGINE-20261011 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** heuristisch lernende feldbezogene Vorschlaege, Kalibrierung und menschliche Korrektur; keine starre Letztauftrag-Kopie. **Abnahme:** zeitlich getrennte Bewertungsdaten, verbesserter Folgefall nach Korrektur, Cold Start/Ambiguitaet, explizite Angaben erhalten, kein Feedback-Replay/Trainingsleck. **Abhaengigkeit:** INBOX-TRUST und ORDER-HISTORY; eigene Dateigrenzen/Claim. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-DELIVERY-PLANNING-20261011 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** aktuelle Verfuegbarkeit und feste woechentliche Stueckguttour, Alternativen und persistente Kundeninformation bei fehlendem Folgetag. **Abnahme:** Kapazitaet/Annahmeschluss/Feiertag/Wochenwechsel/ausdruecklicher Wunsch; kein Termin ohne Quelle, keine doppelte Meldung. **Risiko:** Browser-Versand bleibt eigener offener Claim; eigene Dateigrenzen/Claim. Vertrag: ../workflows/whatsapp-order-learning.md.

## WHATSAPP-WEB-INTEGRATION-20261011 — offen (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** unbesetzt. **Ziel:** Browsertransport gemaess docs/workflows/whatsapp-web-computer-use.md implementieren; Meta-/Simulatorwege nach Verbraucheranalyse konsolidieren. **Abnahme:** verifizierte Konto-/Mandantenbindung; dauerhafte idempotente Eingangs-/Versandnachweise; echte Negativ- und Wiederanlauftests; autorisierter Browser-Testversand mit benanntem Empfaenger. **Risiken:** vorhandener Header-/Default-Mandant im Webhook, fluechtige Outbox, paralleler Bestellsimulator. Vor Umsetzung eigene Dateigrenzen/Claim festlegen.

## QUALITY-GATE-MASK-CONTRACT-20261011 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Sechs echte CI-Regressionsbefunde aus Run 38124045945 schliessen: Fuhrpark-Aktionsberechtigungen, konkurrierende Personal-Stubs und pruefbare neue Personal-Commandvertraege.
**Dateibesitz:** fokussierte Hunks app/core/screen_definitions_capture.py; tests/test_bewerbermanagement_ordnung_vertrag.py, test_bewerbung_erklaerung_fassung_vertrag.py, test_personal_bewerbungen_roles.py, test_mask_input_flow_contracts.py; eigener QA-/Workboard-/Meridian-Doku-Block und daraus nachweislich driftende Generatorartefakte.
**Abnahme:** native Readiness und Command-Inventar streng gruen; neue Personal-Commands tatsaechlich gegen Rollenmatrix vor DB-Zugriff pruefen, keine pauschale Modell-/Routenausnahme. Vollsuite 17296 gruen/6 rot als Ausgangsnachweis. Keine DB/Container/Reset, keine Gate-Abschwaechung, fremde Hunkbereiche schuetzen.

**Zwischenabnahme / … (gekuerzt; Volltext unter QUALITY-GATE-MASK-CONTRACT-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-SONAR-BACKEND-20261011 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Echte verbliebene Sonar-Backendbefunde beheben: Newsletter-Log-Injection, Freigeber-Parameterueberschreibung, unerreichbarer Kulturreturn und redundante Mengenbedingungen.
**Dateibesitz:** app/api/v1/endpoints/compat.py, ap_invoices.py, agrar_wetter.py, inventory_operations.py; modules/einkauf/services/bestellvorschlag_service.py; neue fokussierte Tests, eigene QA/Doku-Hunks und committed Generatorartefakte bei messbarem Drift.
**Abnahme:** echte Verhaltenspruefungen ohne DB/SMTP-Nachrichten, Code-/API-Vertraege unveraendert, keine Gate-Ausnahme. XML-Namensraeume und Masken-Passwortfeld sind gesondert zu bewertende Scannerbefunde, nicht blind umzuschreiben. Fremdes WIP schuetzen; Gesamt-Sonar-Abnahme weiter offen.

**Zwischenabnahme:** Fuenf Backend-Befunde korrigiert; fuenf echte Verhaltensvertraege gruen, gemeinsam mit staged MCP-Vertraegen … (gekuerzt; Volltext unter QUALITY-GATE-SONAR-BACKEND-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-CATALOG-SYNC-20261011 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Durch MCP-Drift verdeckten physischen Katalogdrift schliessen: committed Fuhrpark-Migration fuegt tenant_id auf vier Tabellen hinzu; committed Katalog fuehrt diese Spalten noch nicht.
**Dateibesitz:** docs/admin/table-catalog.json und .md ausschliesslich im isolierten Lieferindex, eigene QA-Doku, eigener Workboard-Block. Fremde Arbeitsfassungen beider Katalogdateien bleiben byteweise erhalten.
**Abnahme:** Katalog aus realem frischen GitHub-Job nach committed Migration, kanonische Darstellung/Lineage vergleichen, Quality Gate erneut vollstaendig. Keine lokale Migration/Reset/DB-/Containeranlage; bestehende CI-Job-Datenbank.

**Abnahme:** Echte CI-Ernte 38122841810: 670 Tabellen unveraendert, genau vier additive tenant_id-Spalten, sieben Code-Verbraucherzuordnungen korrigiert. Keine PK/FK-Aenderung, keine fehlende Lineage. JSON/Markdown … (gekuerzt; Volltext unter QUALITY-GATE-CATALOG-SYNC-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## QUALITY-GATE-MCP-DRIFT-20261011 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex, Chat 01a0f3fc. **Ziel:** Quality Gate MCP-Referenzdrift aus Run 38121252132 beheben und Wiederholung durch staged Registry-/Referenzvertrag verhindern.
**Dateibesitz:** scripts/generate_mcp_tool_reference.py, scripts/run-staged-checks.cjs, docs/schnittstellen/mcp-tools.md, neuer fokussierter Generator-Test, eigene QA-Doku, eigener Workboard-Block und README-CI-Nachweis. **Abnahme:** Generatorsequenz aus isoliertem committed Lieferstand, staged Drift-Negativtests, GitHub Quality Gate auf Ergebniscommit erfolgreich; main push/develop Sync.
**Risiken:** Fremdes WIP nicht integrieren; Tests ohne neue DB/Container. Weitere durch den ersten Abbruch verdeckte Fehler bei Auftreten im Gate ebenfalls diagnostizieren.

**Zwischenabnahme:** Referenz aus committed Registry auf 56 Tools regeneriert; sieben staged Drift-Vertraege bestanden. GitHub-Folgeabnahme nach Ergebnis-Push; … (gekuerzt; Volltext unter QUALITY-GATE-MCP-DRIFT-20261011 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-RUN-REPAIR-20261005 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex (Chat 01a0f3fc)“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**FUHRPARK-PUBLISH-NORMALIZATION-20261009 (reserviert):** Owner Codex-01a0f3fc. Abschlusskontrolle: private Index-Publikation hat Windows-CRLF in eigenen Textartefakten erhalten und dadurch grosse rein formale Diffs erzeugt. Ausschliesslich33 eigene Lieferdateien plus eigenen Folgefix auf kanonische LF normalisieren, byteweise Gleichheit nach Zeilenendnormalisierung beweisen. Keine Fachcodeaenderung, keine fremden Arbeitsdateien/Staging, keine DB/Container;581 Tests bleiben semantisch identisch.

**FUHRPARK-CI-CONSUMERS-20261009 (abgeschlossen):** Owner Codex-01a0f3fc. Zwoelf bestehende Fuhrpark-Vertiefungsvertraege auf eigene rollback-isolierte Probe-Fahrzeuge und verifizierte Testclaims umgestellt; keine fremden Entwicklungsdaten/Seed-Skips. Drei fehlende Slice-Pflichtfelder im roten GitHub-DocsGovernance ergaenzt; lokaler Check genau1 Slice gruen. Isoliert final581 Tests ohne Skip … (gekuerzt; Volltext unter CI-RUN-REPAIR-20261005 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M3-BANK-CI-AUSWAHL — zur CI-Abnahme, Codex (M3)

Nur Auswahl der bestehenden Bank-Prüfstandstests über require_db. Keine Änderung der Testdaten oder Datenbankstruktur.
[Auswahlprotokoll](handshakes/m3-bank-ci-auswahl.md) vom 29.12.2026. PostgreSQL-Job mit 1012 bestandenen Tests. Vier weitere IBAN-Gegenproben ergänzt, lokal 36 Fälle ausgewählt. Erneuten CI-Lauf prüfen.

## BANK-RECONCILIATION-PROOF-20261001 — offen (Reservierung aufgehoben 15.12.2026) (M3)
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

## OPENAPI-DRIFT-REFRESH-20260930 — offen (Reservierung aufgehoben 15.12.2026) (M0)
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

## HOME-UIX-ANWENDER-BEDIENWEGE — offen (Claim freigegeben 23.12.2026: Cursor entfernt; vorher: Touch, Sprache, Agent 2026-09-17, Cursor) (M2)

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

## FSX-ARTIKEL-IMPORT — offen (Claim verfallen 23.12.2026; vorher: reserviert 2026-09-15) (M4)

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

## FSX-MENGENMODELL — offen (Claim verfallen 23.12.2026; vorher: reserviert 2026-09-15) (M4)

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

## FSX-LS-KONSOLIDIERUNG — offen (Claim verfallen 23.12.2026; vorher: reserviert 2026-09-15) (M4)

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

## RESTFEHLER-20260911 — offen (Reservierung aufgehoben 15.12.2026) (M0)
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

## DESIGN-STATUS-COLORS-020 — offen (Claim verfallen 23.12.2026; vorher: in Arbeit) (M2)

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

## DESIGN-STATUS-COLORS-018 — offen (Claim verfallen 23.12.2026; vorher: in arbeit) (M2)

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

## DESIGN-STATUS-COLORS-015 — offen (Claim verfallen 23.12.2026; vorher: in arbeit) (M2)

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

## ADDRESS-VALUE-OBJECT — kanonisches Adressmodell (P2-Fundament) (M4)

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — kanonisches Adress-Value-Object `app/core/address.py` (Alias-Normalisierung country/countryCode/plz/zip/ort/…, Freitext- und JSON-String-Parsing, Geo lat/lon), bidirektionale Adapter (flach↔VO, JSONB↔VO), 21 Unit-Tests; ADR-038; erste Adoption in customer_service.py (Ad-hoc-Alias-Handling ersetzt). Nicht-brechend: Bestandsspeicherformen bleiben, Migration schrittweise ueber Adapter (Plan im ADR).
**Ziel:** Adressmodell-Vereinheitlichung (vom User angestossen) — eine kanonische Repraesentation statt flach-vs-JSONB-Divergenz.
**Dateibesitz:** `app/core/address.py`, `tests/test_address_value_object.py`, `docs/adr/adr-038-address-value-object.md`, `app/services/customer_service.py`, `mkdocs.yml`.
**Abnahme:** VO-Tests + customer-Tests gruen; ADR-Nav aktuell; Doku-Drift 0.

## A7-RESPONSE-MODEL-TYPING — API-Vertragshaertung + PII-Praevention (M5)

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — 55 untypisierte Routen mit response_model versehen (66->14, 99,6%), CI-Schwelle 80->20 gezogen; OpenAPI-Spec regeneriert. PII-Praevention: scripts/check_no_pii_data.py (Muster+Inhalt) in pre-commit + CI-Path-Guard, Art.-33-Meldeentwurf entfernt (Vorfall vom Verantwortlichen als nicht meldepflichtig eingestuft). SQL-S608-Review abgeschlossen (artifacts/appsec-s608-review.md): 121 Stellen musterbelegt sicher (Identifier aus Literalen/festen Listen/Pydantic-Whitelist, Werte gebunden).
**Ziel:** SPEC-P1-06 (response_model-Gate absenken) + SPEC-P0-04-Praevention (kein erneuter Lead-Daten-Push).
**Dateibesitz:** `app/api/v1/endpoints/*.py`, `.github/workflows/quality-gate.yml`, `scripts/check_no_pii_data.py`, `scripts/run-staged-checks.cjs`, `.pii-guard-allow.txt`, `docs/schnittstellen/openapi.json`.
**Abnahme:** … (gekuerzt; Volltext unter A7-RESPONSE-MODEL-TYPING in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## AUDIT-1/2/5 — ISO-27001-/SOC-2-Readiness + Audit-Orchestrator (M5)

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Claude
**Owner:** Claude
**Stand:** in Arbeit 2026-07-05 — `config/audit/iso27001-annex-a-matrix.yaml` (93/93 Controls: 33 conform, 12 minor, 48 external_gate, 0 offener major) und `config/audit/soc2-tsc-matrix.yaml` (CC1-CC9/A1/C1/PI1) angelegt; SOC-2-Profil in `simulate_external_assessors.py`; `scripts/check_audit_matrices.py` (fail-closed Vollstaendigkeits-/Konsistenzcheck) und `scripts/aggregate_audit_dashboard.py` (Ampel je Standard, external_gates nie als bestanden) neu; Orchestrator-Workflow `.github/workflows/audit-simulation.yml` (nightly + Release-Tag).
**Ziel:** AUDIT-1 (ISO Annex-A-SoA 93/93 mit Verdikt), AUDIT-2 (SOC-2-TSC-Matrix + Profil), AUDIT-5 (maschinenlesbares Dashboard). LLM-/Agenten-Zugriffe als eigenes Risiko erfasst.
**Dateibesitz:** `config/audit/*.yaml`, `scripts/check_audit_matrices.py`, `scripts/aggregate_audit_dashboard.py`, … (gekuerzt; Volltext unter AUDIT-1/2/5 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SPEC-P0-04-PII-REMEDIATION — Repo-Hygiene & PII-Bereinigung (M5)

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Codex
**Owner:** Codex
**Stand:** reserviert 2026-07-02 — Fortsetzung der bereits begonnenen PII-/Repo-Hygiene-Remediation auf Branch `fix/pii-remediation`.
**Ziel:** SPEC-P0-04 aus dem Production-Readiness-Audit abschliessen: PII-/Tmp-/Build-Artefakte entfernen, `.gitignore` haerten, gitleaks-Baseline auditieren, History-Purge-Plan und DSB-Bewertung dokumentieren.
**Dateibesitz:** `.gitignore`, `.gitleaks-baseline.json`, `scripts/purge_pii_history.sh`, `artifacts/pii-remediation-report.md`, `docs/project-context/open-gaps-and-known-issues.md`, `docs/agent-ops/slices/SPEC-P0-04-PII-REMEDIATION.yaml`, `docs/agent-ops/active-workboard.md`.
**Abnahme:** Arbeitsbaum enthaelt keine getrackten PII-/Tmp-/Build-Artefakte aus SPEC-P0-04; Scan-Ergebnisse und DSB-Bewertung liegen in `artifacts/pii-remediation-report.md`; History-Purge-Plan ist dokumentiert; Slice-Verify und relevante … (gekuerzt; Volltext unter SPEC-P0-04-PII-REMEDIATION in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## UIX-047 — AP-Freigabe CommandEndpoint + Bestätigungsdialog-Fortsetzung (M2)

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Von:** Cursor Agent
**Owner:** Cursor Agent
**Stand:** in arbeit 2026-07-01 — `freigeben` für `finance/ap-invoice` mit Stub-Endpoint `/api/v1/finance/ap/invoices/{entity_id}/actions/freigeben` verdrahtet; folgt auf UIX-046 (neue_bestellung, mahnen, AlertDialog).
**Ziel:** Weitere gestubte Actions schrittweise auf `commandEndpoint` umstellen — AP-Freigabe als nächster P2-Kandidat mit `requiresConfirmation`.
**Dateibesitz:** `app/api/v1/endpoints/ap_invoices.py`, `app/core/screen_definitions.py`, `tests/test_uix046_048_command_endpoints_safety.py`.
**Abnahme:** pytest UIX-046/048-Suite grün inkl. freigeben-Contract-Tests.

## STUDIO-BELEG-THEME-20261016 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Nutzerauftrag:** Gemeinsame Belegmasken mit versionierten Varianten vollstaendig Studio-faehig machen; Themeuebernahme und Lesbarkeit einschliesslich Dunkelansicht pruefen. **Dateibesitz:** additive Belegvarianten-Vertraege und deren Anbindung an bestehende Studio-Definitionen; gezielte zentrale Theme-Kontrastvertraege und E2E-Abnahme, eigene Doku. Bestehende Claims CI-SOURCE-REPAIR und STUDIO-NATIVE-BASELINES bleiben bei Codex. **Abnahme:** reproduzierbare Basis-/Variantenbindung, keine Freigabeumgehung; globale Themes statt Masken-Sonderfarben, nachgewiesene Text-/Bedienelementkontraste und reale Screenshots. Keine neuen DB/Container. Fremde Arbeitskopien bleiben geschuetzt.

**STUDIO-BELEG-THEME Teilabnahme Kontext:** Nutzerhinweis umgesetzt: Ernte-Abrechnungssteuerung nur im ausdruecklichen Fachzugang harvestControls=1; keine permanente Zeile im allgemeinen … (gekuerzt; Volltext unter STUDIO-BELEG-THEME-20261016 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MIGRATION-PARITY-REPAIR-20261022 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Nachgewiesene Funktionsverluste und falsche Runtime-/Freigabezaehlung aus abgeschlossenen Cursor-Batches korrigieren. **Besitz:** DATEV-ScreenDefinition (eigener gezielter Builder statt generischer Nebenbuchliste), zentraler deklarativer Download-/Formularvertrag und zugehoerige Renderer/Compiler; Masken-Routen-Inventar und made_by_studio_gates ausschliesslich Nachweisstrenge fuer Legacy-Wrapper; neue gezielte Regressionen, QA/Workboard und betroffene generierte Projektionen. Adaptive Workspace, Touren/Training/Bestellvorschlag und fremde WIP bleiben unberuehrt. Keine neue DB/Container, keine pauschalen Reverts oder erfundenen Freigaben. **Abnahme:** echter DATEV-Transport mit Typauswahl/CSV/Fehler/Download, Wrapper allein ergibt nie Runtimefreigabe, Feld-/Transportparitaet und aktuelle Tests. Isolierte HEAD-Ansicht artifacts/migration-repair-source; alte … (gekuerzt; Volltext unter MIGRATION-PARITY-REPAIR-20261022 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MIGRATION-CI-REPAIR-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Bestaetigte PR38-CI-Regressionsursachen schliessen, keine Test-/Baseline-Abschwaechung. **Dateibesitz:** screen_definitions.py samt Registrierung und Agentenmetadaten; TanStack-Routengenerator/geschlossener Suchparametervertrag; generierte Nachweise, betroffene Slice-YAML nur CI-Metadaten, eigene QA/Handshake. Abhaengigkeiten zuerst offiziell verifizieren. **Abnahme:** bestehende795 Masken-Sicherheitsfaelle, frisch generierte Routentypen und Generatorchecks; Folge-CI. **Risiken:** aktive Workspace-Quelldateien bleiben fremdem Claim vorbehalten; keine neue DB/Container/Reset.

**MIGRATION-CI-REPAIR Erweiterung:** doc_drift_report.py nur echte transitive Importerreichbarkeit pruefen (positive und negative Regressionen, keine Suffix-Ausnahme fuer Legacy); requirements.txt nur offiziell bestaetigte Updates GitPython3.2.1/Black26.10.1 und zusammenpassende … (gekuerzt; Volltext unter MIGRATION-CI-REPAIR-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## SECURITY-PATCHES-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M5)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Owner:** Codex. **Ziel:** Drei offiziell bestaetigte neue Sicherheitsluecken ohne die unvollstaendige Maskenmigration auf main schliessen. **Dateibesitz:** requirements.txt nur GitPython/Black/kohaerente OpenTelemetry-Gruppe; neuer isolierter OTel-Kompatibilitaetstest und QA, eigener Workboard-Absatz. **Abnahme:** frische Gesamtaufloesung155 Pakete ohne bekannte Schwachstellen; echte HTTP-/SQL-Spans ohne externe Uebertragung. Keine neue DB, kein Container, kein Reset; bestehende Rollen- und Mandantenvertraege unveraendert.

**SECURITY-PATCHES-20261023 abgeschlossen:** Drei bestaetigte Advisory-Korrekturen als kohaerente Versionsgruppe. Frische155er-Gesamtaufloesung auditiert ohne bekannte Schwachstellen; echter HTTP-/SQL-Trace-Kompatibilitaetstest gruen. Keine Ausnahme, keine Datenbank-/Docker-Ressource. QA docs/quality-assurance/security-patches-20261023.md. Keine Aktivierung der … (gekuerzt; Volltext unter SECURITY-PATCHES-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## RUNTIME-SOURCE-SYNC-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** laufende lokale Frontend-/Backendfassung mit nachgewiesenem Code synchronisieren. **Besitz:** lokales Frontendbuild/Neuerstellen ohne andereServices; gezielte Wiederanbindung belegter bereitscommitteter Dokumenten-Sicherheitsvertraege in app/documents/repository.py (aktueller Rootdiff entfernt ausschliesslich Exceptions, insert-only, Zeilensperre, Tenantunveraenderlichkeit und generische Fehlerlogs; keine neueFunktion). VorherigeArbeitskopie lokalgesichert. Keine blindenFremdreverts, keinDBreset. Backendimportpreflight vorNeustart; regulaererSchema-Vorlauf separat. QA local-frontend-refresh-20261023.md.

**RUNTIME-SOURCE-SYNC Zwischenstand:** Frontend auf3000 ersetzt, Image9dc7e71d9f4f healthy/HTTP200, neueStartflaeche real sichtbar. Vier Backendimport-Vertragsbrueche und belegte Auth-/Dokument-Rechteruecknahmen gezielt auf veroeffentlichten Stand synchronisiert, Inbox-Mount … (gekuerzt; Volltext unter RUNTIME-SOURCE-SYNC-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CANONICAL-BINDINGS-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: reale falsche Stamm-API-/Feldbindungen und OpenAPI-Pfadtemplateabgleich zentral korrigieren. Besitz: app/core/screen_definitions_stamm.py ausschliesslich Hausbank, Mengeneinheit, individuelleArtikelnummer, Anlage; app/services/made_by_studio_gates.py nur OpenAPI-Routenmatching; jeweils eigene gezielte Regressionstests und QA. Aenderungen in gepruefter PR38-Ansicht, Root nur nach Diffpruefung synchronisieren. Bestehende Domainrouter/Rechte bleiben fuehrend, keine Ersatzendpunkte oder fingierte Migrationsfreigabe. Fachliche Editvertraege nur bei vorhandenem autorisierten Domaincommand; fehlende Paritaet sichtbar lassen. Kein DB/Container/Reset, keine fremden Workspace-Dateien.

**STUDIO-CANONICAL-BINDINGS API-Erweiterung:** Zwei echte Detail-Lesevertraege fehlen bisher vollstaendig. Besitz eng um GET in bestehenden artikel_mengeneinheiten.py und individuelle_artikelnummern.py … (gekuerzt; Volltext unter STUDIO-CANONICAL-BINDINGS-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CLOSURE-PARALLEL-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerklarstellung: Commit/Push bleiben freigegeben; die angehaengte NoCommit-Notiz war keine neue Nutzervorgabe. Ziel bleibt vollstaendige Studio-Funktion und CLI-Migration aller Masken mit echter Fachparitaet.

- API-CONTRACTS, delegierter Owner api_contracts:22 offene Datenquellenvertraege; Besitz betroffene bestehende Domainrouter sowie ScreenDefinition-Builderdateien stamm/capture/batch13/batch15 nur fuer die22 konkret gemeldeten Bindungen. Asset-Projektion mit folgendem Slice abstimmen. Vorhandene Fachmodelle/Rollen/Commands fuehrend, kein erfundenes Mapping und kein paralleles CRUD.
- RUNTIME-EVIDENCE, delegierter Owner runtime_closure:54 konkret gemeldete Runtimewege; Besitz betroffene Frontend-Seiteneinstiege und zentrale Runtime-Evidenzanalyse samt eigenen Tests. Keine generischen Legacy-Wrapper/unsichtbaren Runtime-Alibis, kein Verlust bestehender Fachfunktionen. Gesperrte … (gekuerzt; Volltext unter STUDIO-CLOSURE-PARALLEL-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADAPTIVE-WORKSPACE-REVIEW-20261023 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: acht ausdruecklich benannte Root-Dateien pruefen (Framework/Events-Doku, Agrar-/SSE-Tests, live-signals, Workspaceevents, QualityAPI undRepository). Besitz nur neuer QA-Bericht und eigene Reproduktionsartefakte; keine fremden produktiven Workspacequellen aendern. Abnahme: belegte Befunde priorisieren, Tests gegen Root ausfuehren, bestehenden valeo_probe nur eigeneTestzeilen/keinReset. Studio-Slices bleiben eigenstaendige laufende Integration; Subagenten durch Nutzungslimit gestoppt, uncommittete Ergebnisse bewahren.

**ADAPTIVE-WORKSPACE-REVIEW Ergebnis:** Pruefung abgeschlossen,9 Befunde offen (5P1/4P2).76Unit+3echtePG+4Frontendfaelle bestanden; eigeneReproducer bestaetigen405,Nullwertverlust,SSEvorCommit,Retryverlust undNATS-Umschlagbruch. Keine derachtQuellenkorrigiert, keinReset/neueDB. QA adaptive-workspace-review-20261023.md; … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-REVIEW-20261023 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ADAPTIVE-WORKSPACE-CLOSURE-20261024 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: sieben restliche Reviewbefunde AW-R01/02/03/04/05/06/09 schliessen. Besitzer api_contracts: QualityAPI, QualityRepo, benoetigte Servicevertraege und eigene Tests fuer Tokenurheber, Pflichttenant/Parent, atomare Finalisierung/Updates und echten Listen-GET. Besitzer runtime_closure: live-signals.ts und eigene Wiederverbindungs-/Queue-/Auth-Tests. Lead: Outbox/NATS/IntegrationEvent und Workspace-Umschlag nur fuer Commitgrenze und tatsaechlichen Tenanttransport, eigene Serializer-/Rollbacktests, Integrationsartefakte/Doku/Commit/Push. Fremde Vorarbeiten erhalten; keine konkurrierende Bearbeitung derselben Abschnitte, Finalize-Outboxparameter mit API-Owner abstimmen. Keine neueDB/Container/Reset. Bestehender valeo_probe nur nach Status und eigene Daten/Rollbacks. Ziel: sieben belegte Befunde mit negativen und positiven Vertragen; keine fingierte … (gekuerzt; Volltext unter ADAPTIVE-WORKSPACE-CLOSURE-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PR38-CI-FOLLOWUP-20261024 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nachlauf auf7bc7e37fa: CI rot in Migration/Backend/Frontend und Dependencysecurity. Enger Besitz: api_contracts diagnostiziert und repariert fehlende Alembic-Vorgaenger und frisches Schema-/Inventardrift; entity_projection uebertraegt bereits abgenommene Securityfixes aus PR39 nach exaktem Quellenvergleich, keine Paketpauschalupdates; runtime_closure diagnostiziert echte Frontendregressionen und veraltete Strukturtests, entfernt keine fachliche Abnahme. Lead integriert, testet und aktualisiert Artefakte/QA/GitHub. Alle Edits in repair-view; Root nur nach Diffreview. Keine neueDB/Container/Reset, kein Tabellenkatalog aus unvollstaendiger lokaler DB. Vorhandene restliche Studioarbeit bewahren.


**PR38-CI-FOLLOWUP Migrationsmeilenstein:** Fehlende dms_inbox_tenant_20261022 wiederhergestellt; Singlehead und Syntax geprueft,437 Migrationsdateien inhaltlich identisch zum separat abgenommenen … (gekuerzt; Volltext unter PR38-CI-FOLLOWUP-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PENDING-INTEGRATION-20261024 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
### NATIVE-DETAIL-ROUTE-PARITY-20261027 - reserviert, native_batch_contracts

Ziel: 19 historische Detailmasken-Routen gegen kanonische ScreenDefinitions und getrennte Anlage-/Entity-Vertraege pruefen; 17 nachgewiesene falsche oder unregistrierte Bindungen gezielt reparieren. Besitz nur der betroffenen Page-Wrapper, drei eigene Routenvertragstests, eigene Builder-Fixtures/Paritaets- und Mounttests sowie QA. Abnahme: bestehende Fach-/Create-Wege bleiben erhalten; mindestens zwei echte geroutete Mounts fuer Entity und Create; keine pauschale Native-Freigabe fuer fachlich offene Routen. Risiken: Customer-360 ist moeglicherweise Cockpit statt editierbare Detailmaske; fachlich unpassende Ersatzdefinitionen nicht umetikettieren. Keine Backend-, RLS-, Inbox-, Vite-, DB- oder Migrationsaenderung; nur private View.

Nutzerauftrag: alle uebrigen offenen Aenderungen commit-/pushfaehig … (gekuerzt; Volltext unter PENDING-INTEGRATION-20261024 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-CRM-ACTIVITIES-RUNTIME-20261029 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Aktivitätenliste funktional über Studio bedienen, ohne Suche, Status-/Typfilter, Meine Aktivitäten, Kalenderauswahl, Kennzahlen, CSV, Neu- und Detailnavigation zu verlieren.
**Dateibesitz:** `app/core/screen_definitions_listen.py` nur Aktivitätenbuilder; `app/services/studio_list_contracts.py`; neuer gemeinsamer Listenpreset-Service; `app/services/mask_table_query.py`; `app/api/v1/schemas/mask_data_contracts.py`; Query-Adapter in `mask_screen_definition.py`; `app/api/v1/schemas/crm.py` nur Activity-Leseprojektion; zentrale Frontend-Schema-/RenderPlan-/Listenruntime-/Preset-Renderer; `pages/crm/aktivitaeten.tsx`; CLI-Datenleseoptionen; eigene gezielte Tests/Fixtures; abgeleitete Vertragsartefakte und CRM-/QA-/Handoff-Dokumentation. Andere Builder/Schreibwege bleiben unverändert.
**Vertrag:** Vordefinierte Auswahlfilter werden serverseitig aus registrierten Metadaten auf den … (gekuerzt; Volltext unter STUDIO-CRM-ACTIVITIES-RUNTIME-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CRM-ACTIVITY-CANONICAL-20261029 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M4 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: Vereinheitlichung autonom nach Best Practice uebernehmen. Fuehrendes bereits beschlossenes Modell ist domain_crm.activities (Migration mandant_finanz_crm_20261007); keine neue Parallelquelle. Besitz: activities.py/API-Activity-Schemas; app/crm/router.py nur Aktivitaeten-CRUD/Timeline/Export; Activity-Infrastrukturmodell; neuer gemeinsamer CRM-Aktivitaetenservice/Commandvertrag; CRM-360 und MCP-Adapter nur Aktivitaetenanlage; neuer additiver Alembic-Schritt/gezielte Pruefstandabnahme; betroffene Listen-/Objektdefinitionen und CRM-Frontend-Service/Seiten; enge Tests, Generatoren, Architekturentscheidung und Doku. Der lesende Inventaragent bearbeitet keine Dateien. Die drei Nebensammlungen muessen echt gespeichert und atomar veraendert werden; Mandant/Urheber ausschliesslich verifiziert, Versionsschutz/Idempotenz/Audit/Outbox fuer Writes. Vorhandene Fremddaten nicht still … (gekuerzt; Volltext unter CRM-ACTIVITY-CANONICAL-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-RUNTIME46-CLOSURE-20261029 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: verbleibende46Runtimepunkte funktional schliessen; vorhandene Migrationen und Nachweise wiederverwenden. Keine reine Marker-/Wrappermigration. Pflicht: bestehende Bedienwege, Rollen/Mandant, Fehlerzustand, Fachaktionen und Datenparitaet; echte Aliase nur nach belegter kanonischer Zielbindung stilllegen. Lead besitzt Integration/Artefakte/Gates/CI/SQLfenster, neue gemeinsame Verträge ausser unten und Statusdoku.

**Unterclaim WORKFLOWS, runtime_workflows:** neun pages/workflow/flow-spine-*.tsx ohne Studioseite; app/core/screen_definitions_domain_batch15.py nur neun flowSpineBuilder; components/workflow/FlowSpineWorkspace.tsx nur echte Aufteilung bestehender Funktion; neue FlowSpine-Runtime/Renderer. Zentraler Besitz schema.ts, render-plan/types.ts/schema-compiler.ts, useUniversalMaskRuntime, UniversalMaskRenderer und UniversalNativeCockpitPage ausschliesslich … (gekuerzt; Volltext unter STUDIO-RUNTIME46-CLOSURE-20261029 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-RUNTIME46-RESUME-20261030 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Fortsetzung des ausdruecklichen Nutzerauftrags aus PR90. Isolierter Checkout auf 662dfaed; gemischte Root-/Indexaenderungen bleiben unangetastet. Besitz: bereits begonnene Runtime46-Vertraege, Angebots-/Lieferlisten-Dateiimport/Druck/Arbeitsfokus, Annahme/Waage-Spezialrenderer und eng notwendige Mandanten-/Referenzschutzkorrekturen; Tests, Generatorprojektionen und Statusdoku. Bestehende Unterclaims werden im Nutzerauftrag fortgesetzt, keine doppelte Neuentwicklung. Teilung: Lead gemeinsame Integration/Backend/Sicherheit/Tests/Git; sales_integration NativeListPage/Listenbedienung samt eigenen UI-Tests; intake_integration spezialisierte Annahme-/Waagenoberflaechen, feste Definitionen und Seiten. Kein fremder aktiver Workspacebesitz, keine neue DB/Container/Reset. Altzeilen ohne belegten Mandanten bleiben NULL und gesperrt. Abschluss erst mit benannten Testbelegen; strukturelle Gates und … (gekuerzt; Volltext unter STUDIO-RUNTIME46-RESUME-20261030 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## STUDIO-UMBAU-RUNTIME46 — offen (Nutzerentscheidung 02.11.2026: Weg 2) (M2)

Stand 25.12.2026 (Claude, M2): Feldvertrag Stamm-Batch 13 und acht Stamm-Koepfe repariert - Altlast `abweichungen_masken` 51 -> 3, Identitaets-Altlast 110 -> 68. 40 Masken zeigen Felder ihrer deklarierten Antwort statt Platzhalter `bezeichnung`/`status` (Artikel-Teilmasken je Aspekt, z. B. Gefahrgut: Klasse/UN-Nummer/Verpackungsgruppe; Genossenschaft: Mitglied/Anteile/Guthaben; Saatgut, Saatzucht, Wiegung, Stueckliste, Warengruppe, Mengeneinheiten, Berichte). Die Bearbeiten-Aktion der Artikel-Teilmasken schickte `bezeichnung`, das der Artikel-Aenderungsweg nicht kennt; jetzt nur Kopffelder aus `ARTIKEL_BEARBEITEN_FELDER`. `crm/lieferant` liest den Partner-Umschlag ueber eine Projektion. Bewusst in der Altlast: `admin/backup-restore` (liest Benutzer), `admin/system-einstellungen` und `agrar/probenehmer-stamm` (lesen Artikel) - die Quelle ist fachlich falsch, ein passender Endpunkt fehlt; kein Schein-Kopf.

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

24.12.2026 (Claude, Feldvertrag): `check_field_contracts.py` 54 -> 1 Abweichung. 14 Stammmasken aus batch15
zeigten im Kopf die Platzhalter id/name/status/updated_at, die ihr Endpunkt nicht liefert (Kopf leer); jetzt
Felder des Antwortschemas und eine fachliche Kennung. `einkauf/angebot` und `einkauf/anlieferavis` lieferten
Konditionen, Fahrzeug, Positionen schon, das Antwortmodell (`mask_entity_contracts.py`) deklariert sie jetzt.
16 Masken aus `config/mask_field_contract_altlast.json`. Offen: `finance/bank-stamm` ("Bankkonten") liest die
Nebenbuch-Abstimmung statt des Bankstamms - falscher Leseweg, eigener Schritt.
24.12.2026 (Claude): `finance/bank-stamm` liest jetzt `/api/v1/banken/konten/{id}` (wie die Route `finance/bankkonto`),
Kopf IBAN/Bank/BIC/Waehrung/Saldo/Status. Feldvertrag 0 Abweichungen.

## PSM-ZULASSUNGEN-20261104 — offen (Reservierung aufgehoben 15.12.2026) (M4)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M3 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: PSM-Zulassungen ueber mandantengebundenen echten PSM-Leseweg und native Studio-Liste; ersetztes Register nur nach sicherer Datenpruefung entfernen.
Dateibesitz: PSM-Projektion und Schema, betroffene Studio-Definitionen und UI-Verbraucher, zugehoerige Migration, gezielte Tests sowie QA/Meridian-Doku. Integration nach Batch 8/9 durch Lead.
Abnahme: typisierter Feldvertrag, Mandant aus Anmeldung, keine erfundenen Werte, native Maske, Entfernung der ersetzten Tabelle ohne CASCADE, gezielte Tests und Generatoren im koordinierten Fenster.
Risiken: Verbraucher vor Tabellenentfernung vollstaendig pruefen; ungemergte Migration ausschliesslich transaktional pruefen; keine neue Testdatenbank.


PSM-ZULASSUNGEN Zwischenstand: lokale PSM-Projektion und native Liste vorbereitet. Der Ablaufzaehler betrachtet alle Seiten in der Betriebszeitzone. Nach vorrangiger Nutzerentscheidung vom 04.11.2026 … (gekuerzt; Volltext unter PSM-ZULASSUNGEN-20261104 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CODEX-ROLLOUT-INTEGRATION-20261104 — offen (Reservierung aufgehoben 15.12.2026) (M2)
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

## STUDIO-WEBHOOKS-NATIVE-20261105 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „in Arbeit, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Nutzerauftrag: restliche Masken auf Studio-made, fehlende Funktionen zentral im Designer ergaenzen, CLI/MCP nutzen. Erste Familie Webhooks: echte native Worklist statt Intake-Spezialhost; Anlage, Suche, Abmeldung, Zustellprotokoll und Rollen-/Mandantengrenzen erhalten. Zentrale neue Deklaration readView fuer rein lesende zeilenbezogene Tabellen im Dialog; kein seitenspezifisches Formular. Lead besitzt schema.ts, NativeListPage, neuen zentralen Renderer/Frontendtests, Admin-Builder/Webhook-Seite, Ratschen und Generatoren/QA. Unterclaim readView-Vertrag besitzt nur neue enge Backendvalidierung samt Anbindung in studio_validation.py, CLI-Leseadapter und eigene Tests; keine anderen Dateien oder DB. Agentenwrites bleiben ausdruecklich gesperrt. Abnahme: gleicher GET fuer UI/CLI/MCP, keine Identitaets-/Fremd-URLs, stale Antworten verwerfen, Aktionenrechte vor Aufruf, Geheimnis als Passwort, … (gekuerzt; Volltext unter STUDIO-WEBHOOKS-NATIVE-20261105 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-ROW-COMMANDS-20261107 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Vier Zeilenaktionen mit lokalem Command im MCP-Inventar korrekt und sicher einordnen; CI-Vertrag wiederherstellen ohne abgesenkte Gates. **Dateibesitz:** Generator `scripts/generate_mcp_mask_action_map.py`, belegte fachliche Adapter falls erforderlich, zugehörige Tests, generierte Projektionen, eigene QA/Handshake und dieser Workboard-Eintrag. **Abnahme:** reale Ausführbarkeit und Rechte belegt, Generator- und Vertragstests grün. **Risiko:** `command` allein garantiert keinen MCP-Endpunkt. Keine DB oder Container.

MCP-ROW-COMMANDS-20261107 Erweiterung: HR-Subslice besitzt `app/api/v1/endpoints/training.py`, neuen HR-Fachservice, drei HR-UI-Seiten und zugehörige Tests; Lead des Slices integriert `screen_definitions_capture.py` und Projektionen. Versand: `app/api/v1/endpoints/versandprofile.py`, kanonischer Versandservice, Versand-UI/Tests. Bestehender `valeo_probe` nur nach … (gekuerzt; Volltext unter MCP-ROW-COMMANDS-20261107 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## MCP-ROW-CLI-20261107 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent mailbox_replay“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz valeo_cli/cli.py, support.py, gezielte neue CLI-Vertragstests und QA. Ziel volle CLI-Paritaet der vier Zeilencommands: versionierte Eingaben, Idempotenzschluessel bei ungewissem Ausgang erhalten, keine Identitaets-/Mandantenoverrides, bestehende Rollen/Agentenfreigabe beachten. Zentrale Register und ScreenDefinitions verbleiben beim MCP-ROW-COMMANDS-Owner. Keine DB.

## MCP-INVENTUR-COUNT-RELEASE-20261107 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent inventory_count_sheet“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
**Ziel:** Inventur-Zählblatt aus bestehender Maskenaktion nur über einen gemeinsamen, versionierten und sicher freigegebenen Fachcommand für UI, REST, CLI und MCP bereitstellen. **Dateibesitz:** zugehörige Inventur-Nebenlauf-Services/Endpoints, `packages/frontend-web/src/pages/lager/inventur-nebenlaeufe.tsx`, passende Tests und eigene QA; zentrale ScreenDefinition, MCP-Registry und Projektionen beim Lead des Slices. **Abnahme:** Mandant/Rollen, atomarer Audit/Outbox, akteur-/payloadgebundene Wiederholung und Kanalparität geprüft; keine DDL oder neue Datenbank, geteilter Prüfstand nur nach Slotkoordination. **Risiko:** bisheriger UI- und Command-Weg unterscheiden sich; bestehender Replayvertrag bindet weder Akteur noch Payload.

## RESPONSE-CONTRACTS-HR-VERSAND-20261107 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent row_response_contracts“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz training.py und versandprofile.py, enge Antwortmodell-/Routentests und eigene QA. Acht untypisierte Routen mit realen Antwortvertraegen absichern, keine Gateausnahmen. OpenAPI-Regeneration beim Lead. Keine DB.

## ROW-SERVICE-DOMAIN-MAPPING-20261107 — offen (Reservierung aufgehoben 15.12.2026) (M2)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Lead“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz architecture-domain-prefixes.yaml und erzeugter architecture-index.yaml. Neue Dienste command_idempotency→platform, hr_row_delete_commands→hr, versandprofil_commands→logistics im kanonischen Mapping ergaenzen; Vollstaendigkeitsgate unveraendert.

STUDIO-CHANNEL-RELEASE-20261107 Abnahme: Default-Deny bleibt erhalten; explizite Deploymentrollen werden ueber gemeinsamen Binding-Helper in bestehende MCP-Capabilities projiziert. Capability-Test und signierter HTTP/CLI/MCP-SQL-Kanaltest je 1 passed; Scope, Rolle, Confirmation, Tenant, Forgery, Version und Replay geprueft. Probe nach Rollback ohne fremde Sitzungen und Revision ruestlisten_tabelle_20261103 unveraendert. QA studio-channel-release-20261107.md.

## KATALOG-LINEAGE-20261108 — offen (Reservierung aufgehoben 15.12.2026) (M0)
> Rueckgabe 15.12.2026 (Plan Paket 4.2): vorher „reserviert, Codex Subagent row_response_contracts“, ohne Commit auf main seit 15.11.2026. Wer weitermacht, reserviert neu und prueft den Stand gegen main.

Meilenstein: Strang A (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Besitz docs/admin/table-catalog.json und .md, eigene QA. CI-Artefakt13589076577 aus Lauf42410114687/Job128516616359/Head525d3b212 uebernehmen; physische Gleichheit31Schemata/700Tabellen belegt, ausschliesslichLineage. KeineDB/Migration, keineGateaufweichung.

## STUDIO-TEST-LISTEN-FINAL-20261113 — teilweise abgeschlossen, Codex Subagent test_migration_lists

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: groessere Listen-Testgruppe auf echte Studio-Runtime umstellen: neun Agrar-Dateien, betrieb/listen-uix und mask-listen-family-nav. Besitz diese Testdateien, neue gemeinsame Listenverhaltenstests/Fixtures, tests/test_frontend_native_list_fixtures.py und QA studio-test-listen-final-20261113.md. Enge bestaetigte Routingkorrektur packages/frontend-web/src/pages/zertifikate/liste.tsx erlaubt; app/core/screen_definitions_listen.py nur nach erneut belegtem Ziel und Lead-Abstimmung. Keine erfundene Kulturdetailroute. Abnahme: fachliche Navigation/Suche/Export/Aktionen/Rechte, echte Renderer und passende Schema-Fixtures; kein Quelltext-Mimikry und keine Funktionsluecke wegloeschen. Bestehende echte Funktionsluecken separat benennen, erforderliche Erweiterung Lead melden.
AI-Harness: Fachvertrag je Liste aus vorhandenen Wegen und bisherigen gueltigen Erwartungen; Architektur gemeinsame … (gekuerzt; Volltext unter STUDIO-TEST-LISTEN-FINAL-20261113 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## CI-PYTHON-OTEL-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Subagent ci_dependency_audit) (M0)

Meilenstein: M5 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: aktuelles pip-audit blockiert opentelemetry-api1.45.1 (CVE-2026-126360/GHSA-mf5v-w3w3-f6cg), Herstellerfix1.45.2. Besitz direkte Root-Requirements und nur erforderliche gekoppelte OTel-Pins/zugehoerige Constraints, gezielter Security-Vertrag und QA. Kein Ignore oder Gatebypass. Abnahme: Primaeradvisory und kompatible SDK-/Exporter-Kette, Aufloesung/Imports, ReDoS-Negativ- und validerTrace-Vertrag, aktueller Audit. Keine DB/Container.
AI-Harness: Fach-/Securityvertrag sichere TraceContext-Verarbeitung auch MCP-Metadaten; Architektur bestehende OTel-Instrumentierung, keine Paralleltelemetrie; Daten synthetische Tracewerte; Tests begrenzt auf betroffene Pakete plus Audit; Betrieb keine Vollbuilds/DB; Doku QA/Workboard/Handshake. Externes Gate: Security-Scan auf exaktem Commit.

## CI-STUDIO-PROJEKTIONEN-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Subagent test_migration_lists) (M0)

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: drei konkrete rote Backend-Gates auf Main eb42a87fc korrigieren: screen_action_catalog (796/797), screen_list_routes Drift, test_identitaet_je_belegmaske fehlende neue Sortenmaske. Besitz services/ki-usability/app/data/screen_mask_actions.json, config/screen_list_routes.generated.json und tests/test_meridian_beleg_systemweit.py ausschliesslich kanonischer Identitaetseintrag agrar/saatgut/sorte=name. Keine Altlastbaseline erhoehen. Generatoren unveraendert ausser nachweislichem Fehler; passende Generator-/Identitaetstests gezielt ausfuehren.
AI-Harness: Fachvertrag reale Identitaet und aktuelle Kataloge; Architektur vorhandene Generatoren; Daten keine DB; Tests keine PG-/Devtoken-Testfaelle ausfuehren, nur reine Identitaets-/Katalogvertraege; Security keine Freigabe-/Scopeaenderung; Betrieb keine DB/Container/Builds; Doku QA und Lead-Handoff. Externes Gate: CI-Nachlauf, keine … (gekuerzt; Volltext unter CI-STUDIO-PROJEKTIONEN-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## ACTION-MATRIX-NACHWEIS-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Subagent test_migration_workflows) (M2)

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: Nutzerbefund action-matrix-report.md (32 Gaps/38 Aktionen) ehrlich integrieren: zwei green/vier partial sind nur YAML-Status, ohne Aktions-ID/Testfall/Run/SHA-Verknuepfung und mit schwachen/veralteten Tests. Besitz scripts/generate_action_matrix_report.py, generierter Bericht, neue gezielte Generatorvertraege und QA action-matrix-audit-20261114.md. Bestehende acht YAML-Gaps nicht gruenfaerben, keine API-/Browserabnahme vortaeuschen. Abnahme: deklarierte Statuszahlen deutlich von verifiziertem Laufnachweis trennen; Tags/Dateiexistenz duerfen kein bestandenes Ergebnis erzeugen. Nachweisbedarf/konkrete alte-Routen-/Fehlerakzeptanzbefunde dokumentieren; fehlerhafte/duplizierte/ungueltige Matrixeintraege nicht still als gruen behandeln. --check bleibt hart.
AI-Harness: Fachvertrag Nachweis fachlicher Wirkung statt Navigation/503; Architektur bestehende Matrix und Evidencekette, kein … (gekuerzt; Volltext unter ACTION-MATRIX-NACHWEIS-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M4-DOCFLOW-MENGENTYP — zur CI-Abnahme, Codex (M4)

Besitz: Positionsmengen in docflow_schemas.py, test_beleg_teilmengen_adapter.py und Handshake m4-docflow-mengentyp.
Stand 30.12.2026 · PR #637 lehnt auch leere Positionszuordnungen beim Hinzufügen einer Quelle vor der Wiederholungsprüfung ab. 46 isolierte Tests grün. Offen bleiben Prüfstand und Review.

## M4-DOCFLOW-DECIMALBOOL — abgeschlossen, Codex (M4)

Die bestehenden Decimal-Felder lehnen Wahrheitswerte bereits nativ ab. Ein isolierter Vertragstest hält dieses Verhalten für Positionskorrekturen und Qualitätsabrechnungen fest.

## STUDIO-TEILMENGEN-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Lead) (M2)

Meilenstein: M2 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: bestehende DocFlow-Teilumwandlung sicher in der gemeinsamen Studio-Belegmaske bedienbar machen; Versions-/Idempotenz-/Rollen-/Mandantenvertrag erhalten. Dateibesitz app/core/beleg_maske_parent.py, app/services/docflow_belegaktionen.py und nur erforderliche vorhandene Docflow-Adapter/Schema/Runtimekomponenten nach Istpruefung, gezielte Tests, QA/Handbuch/Generatorprojektionen. Keine eigene Fachlogik oder neue Tabellen; kanonische DocflowConvertRequest verwenden. Abnahme: explizite Positionsmengen, negative Mengen/ueber Rest/fremde Position abgewiesen, keine unbeabsichtigte Volluebernahme, sichere Wiederholung und fachlicher Readback. Annahme: bestehende API-Umwandlung bleibt einziger Domain-Command; Browser-/OIDC-Nachweis separat bis real erbracht. Doku/Open-Gaps/Handshakes nachziehen.

CI-134-NACHLAUF Ergebnis: Security-Summary e733d8828 erfolgreich. Vollsuite nur ein echter … (gekuerzt; Volltext unter STUDIO-TEILMENGEN-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## PROBE-DATENRECHTE-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Subagent test_migration_workflows) (M0)

Meilenstein: M0 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: bestehende technische Datenrechte nach Schemaaufbau gezielt anwenden koennen, ohne clusterweite Rollen, Passwoerter, BYPASSRLS, Eigentum oder fremde Schemata zu veraendern. Besitz scripts/provision_db_roles.py, eigene enge Unit-/CLI-Vertraege und QA. Bestehende DML-/USAGE-Politik zentral wiederverwenden; explizite Schema-/Datrollenliste, Default Plan/optional Rollback, unbekannte/reservierte Namen ablehnen. Wartungsanwendung durch Lead ausschliesslich auf bestehendem valeo_probe nach Status-/Nutzungskontrolle, keine neue DB/Container, kein Reset/Tabellen-DDL. Nicht fuer Produktionsdaten verwenden.

## DOCFLOW-TEILMENGEN-SQL-20261114 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Lead) (M1)

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: echte PostgreSQL-Wirkung der Studio-Teilumwandlung nachweisen: Optionsabruf, Vorschau, 4 aus10, Readback/Rest6, Replay, Versions-/Uebermengen-/Fremdpositions-/Mandantenfehler, keine Doppelwirkung. Besitz neue gezielte PostgreSQL-Testdatei, QA/Handshake/Open-Gaps und Workboard. Vorhandenen valeo_probe nur als valeo_agent nutzen, eigene synthetische Datensaetze in aeusserer Transaktion mit Savepoints und Rollback; keine Datenbankkopie, keine dauerhaften Testdaten, keine Migration/Reset. Fachkommandos und reale Rollen-/Tenantgrenzen beibehalten; SQL-/API-Abnahme getrennt von noch fehlender Browser-/OIDC-Abnahme ausweisen. Lokale Berechtigungsluecke nicht durch Fachtests als Superuser umgehen.

Nachlauf15.11: 82 gezielte No-DB-Consumer-/Rechte-/Improvement-Vertraege gruen, drei echte PG-Teilmengen-/Replay-/RLS-Faelle gruen ohneSkip. Pruefstand … (gekuerzt; Volltext unter DOCFLOW-TEILMENGEN-SQL-20261114 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## RLS-ALTTEST-BESTELLUNGEN-20261115 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex Lead) (M0)

Meilenstein: M1 (Zuordnung M0-Bereinigung 23.11.2026, bitte pruefen).
Ziel: genau2alteTestbestellungenmitLieferantenverweisineinenanderenMandanten blockierenregulaeresEinkauf-RLS. LesenderNachweis: 2Bestellkoepfe(Statusbestellt,Testmandant00000000-0000-0000-0000-000000000001)und3Positionen; bei11geprueftenBestell-ID-SpaltenkeineweiterenVerweise, einzigerFKzeigtvonPositionenzumKopf. AufgrundbestehenderUserfreigabeAlt-TestdatenentfernenstattMandantenzuerraten: vollstaendige lokaleSicherunggenaudieser5Zeilen, atomareUUID-/Status-/Tenant-/Referenzvorbedingungen, Reihenfolge3Positionen/2Koepfe, HashvergleichalleranderenZeilen. AbbruchbeiAbweichung, keineFremdschluessel-/RLS-/Rechteaenderung, keinpauschalerReset. NurvorhandenencrashendenBackendkurzfuerOperationsfensterstoppen/starten; keineanderenDienste/DB/Container. LeadDokumentationimInventoryOperationsnachlauf/Handshake, keinevertraulichenZeilendatennachGitHub.

INVENTORY-AISLE-DRIFT-20261115 und … (gekuerzt; Volltext unter RLS-ALTTEST-BESTELLUNGEN-20261115 in [archive/workboard-bis-2026-11-23.md](archive/workboard-bis-2026-11-23.md))

## M0-CI-GESAMTBASIS-20261115 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex Lead)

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

## M0-SCHEMA-BUDGET-ROHWARE-20261115 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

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

## M0-ROHWARE-FORMEL-SAFETY-20261115 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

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

## M0-LOCAL-SCHEMA-ROLLOUT-20261116 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Lead; Preview-Integration offen)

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

## WORKSPACE-HOME-USABILITY-20261116 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Lead; GitHub-Integration offen) (M2)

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

## GROUPED-APP-LAUNCHER-20261116 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: lokal abgenommen, Codex Lead; GitHub-Integration offen) (M2)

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

## RUNTIME-FIVE-503-20261117 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex Lead) (M0)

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

## M2-FIBU-PLATZHALTERQUELLEN-20261123 — offen (M2)

Meilenstein: M2. Aus #165: Sieben Masken lasen ihre Liste aus dem entfernten Altweg /api/v1/fibu/anlagen bzw. /fibu/kreditoren, obwohl sie fachlich anderes zeigen (Bilanz und GuV zeigten Anlagen): fibu/atlas, fibu/bilanz, fibu/guv, fibu/monatswerte, fibu/sachkonto, fibu/sicherheiten, rezepte/editor. Gate C entfaellt dort ehrlich (studio_screen_versions.json); Eintraege stehen in config/mask_endpoint_altlast.json.
Ziel: Bilanz/GuV an /api/v1/financial-reports/balance-sheet bzw. /profit-loss mit passendem Berichts-Maskentyp (kein Listenmuster), Sachkonto an /chart-of-accounts, die uebrigen an ihren Fachweg anbinden oder entfernen. fibu/anlagen ist in #165 bereits an /finance/asset-accounting/assets angebunden.

## M2-MASKENFELDER-PRODUKTIV-20261119 — offen, Claude Code (M2)

Seit der Feldvertrag gegen die produktive OpenAPI prueft (PR #153): crm/betriebsprofil (vvvo_nr, ort, status fehlen in BetriebsProfil und in der Tabelle), crm/kontakt (position fehlt), finance/bank-stamm (Kopf liest die Nebenbuchabstimmung statt des Bankstamms). In config/mask_field_contract_altlast.json als Abweichung gefuehrt, darf nur schrumpfen. Dazu Lookups fuer Zahlungsbedingung, Standardtour, Spediteur im Kundenprofil.

## M0-PROBE-SAFETY-20261123 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: in Arbeit, Codex Lead)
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

## M0-ZAP-WORKSPACE-20261123 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: in Arbeit, Codex Lead)
Ziel: belegten ZAP-Arbeitsverzeichnisfehler in CI beheben (PR160 Job137506796501 Permission denied /zap/wrk/zap.yaml), ohne Gate-Absenkung. Besitzer Codex: .github/workflows/ci.yml nur ZAP-Schritte, enger Workflowvertrag, QA/Handshake. Dediziertes beschreibbares Scannerverzeichnis statt Repository-Schreibfreigabe, fehlender/ungueltiger Bericht und Scannerfehler bleiben blockierend. Keine DB/Docker-Lokalbauten; gezielte Tests ohne Dienste.

ZAP23.11: dedizierter Mount statt Checkout-Schreibfreigabe, strenger Status-/Berichtsvertrag, Bericht bei Fehler hochgeladen;12 Mock-Verhaltenstests bestanden6,95s. Keine DB/Docker-Lokaltests. QA/Handshake nachgezogen; echte neue CI-Abnahme offen.

## M5-IMAGE-DRIFT-EVIDENCE-20261123 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: in Arbeit, Codex Lead)
Ziel: offenen RUNTIME-FIVE-503-Imagebericht aus vollstaendigen Buildquellen erzeugen und nur JSON in produktives Backendimage uebernehmen. Besitzer Lead: Dockerfile.backend (neue leichte Berichtsstufe), Dockerfile.backend.dockerignore (Root-Regeln plus benoetigte Markdown-Doku), enger Buildquellenvertrag und Docker-Smoke-Validierung in quality-gate.yml, QA/Runbook. Keine unvollstaendige Doku, keine lokalen Artefakte/Geheimnisse kopieren, keine Gate-Absenkung. Buildkontext-Erweiterung nur backend-spezifisch; keine konkurrierenden lokalen Builds/DB-Sitzungen.

M5 Image23.11: vollstaendiger Buildquellenvergleich identisch; permanente kleine Quellketten-/Ignore-/Schema-Paketvertraege4/4 in1,77s. Docker Smoke erweitert um echte Ausschlussmarker und Bericht im Laufzeitimage. Keine lokale DB/Buildlast. QA backend-image-drift-evidence-20261123; CI-/Bereitstellungsabnahme noch offen.

## M2-SERVICE-ENTRY-SOURCE-20261123 — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: in Arbeit, Codex Lead)
Ziel: bestaetigten Anfrage-Platzhalter der nativen Leistungsnachweisliste durch bestehenden tenantgebundenen SES-Listenvertrag samt echten Fachspalten ersetzen. Besitzer Lead: nur build_einkauf_service_entry_sheets_screen_definition in screen_definitions_domain_batch15.py, enger Definition-/Listen-/Tenantvertrag, abgeleitete Artefakte/QA. Keine Freigabe oder sichere Schreibparitaet behaupten; bestehende SES-Create/Patch-Vertragsluecken getrennt fortfuehren. Kein neues Fachmodell, keine DB/Container/Handmade-Seite; keine Aenderung an Claudes Finance/Kundenclaims.

M2-SERVICE-ENTRY Dateibesitzpraezisierung vor Edit: Lead besitzt zusaetzlich typisierten SES-Lesevertrag in compat_schemas.py und GET-Bindung in compat.py; Subagent ausschliesslich nativen Builder+neuen Verhaltenstest. Kein konkurrierender Edit an Schreibwegen. OpenAPI soll die tatsaechlichen Fachspalten statt extra=allow ohne Feldvertrag beschreiben.

Leistungsnachweis-Leseweg umgesetzt. Gezielter Vertrag prueft Statusfilter, Mandantentrennung am Repository-Aufruf, Felder und typisierte Antwort. Quelle auf 1.000 Datensaetze begrenzt. Browserabnahme und Studio-Schreibwege offen.

## M2-TOUR-NAVIGATION — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Disposition und Beladung als bestehende lokale Navigation deklarieren. Dateibesitz: Tour-Definition und daraus erzeugte Inventare. Abnahme: beide Zielrouten und genaue Ratschen-Differenz. Browsernachweis offen.

M2-TOUR-NAVIGATION umgesetzt: Dispo-Arbeitsraum und Beladung verwenden den vorhandenen Browser-Handler. Python-Definition, Frontend-Fallback und Versionenkatalog sind synchron. Mit der Regelinspektion sinken die nicht verfuegbaren Aktionen von 18 auf 15. Browserabnahme offen.

## M2-FEED-NAVIGATION — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: drei bestehende Navigationen der Fuetterungsberatung deklarieren. Dateibesitz: ScreenDefinitions der Fuetterungsberatung und erzeugter Versionskatalog. Abnahme: vorhandene Zielrouten, unveraenderte Rollen und Inventar.

M2-FEED-NAVIGATION umgesetzt: Bestandsliste und mobile Fuetterungsdokumentation sind in drei Aktionen als Browser-Navigation deklariert. Zielrouten und vorhandene Handler abgeglichen. Geprueft: Studio-Inventar 292 -> 289 auf diesem Zweig, 15 nicht verfuegbare Aktionen. Browserabnahme offen.

## M2-LOCAL-PRINT — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: vorhandenen Browserdruck fuer Fuetterungsplan, Fremdware, Inventur und Abfrage-Center deklarieren. Dateibesitz: ScreenDefinitions und erzeugte Inventare. Abnahme: Handlerabgleich und Studio-Ratsche.

M2-LOCAL-PRINT umgesetzt. Alle vier UI-Handler oeffnen den Browserdruck; es entsteht kein Server-Command. Studio-Ratsche 289 -> 285 undeklarierte Aktionen. Versionskatalog synchron, Katalog der Agentenwerkzeuge unveraendert. Die vorherige Fuetterungsnavigation ist mit sieben Definitionstests abgenommen.

## M2-WORKSPACE-PRODUCTION-NAV — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: bestehende Navigation zur Druckmaske und zum zuletzt geoeffneten Dokument deklarieren. Dateibesitz: zugehoerige ScreenDefinitions. Abnahme: Handler, Zielroute, Inventar.

M2-WORKSPACE-PRODUCTION-NAV umgesetzt. Druckaktion fuehrt zur vorhandenen Druckmaske; Dokumentaktion nutzt den vorhandenen Link der eigenen Historie. Studio-Inventar 285 -> 283. Browserabnahme offen.

## M2-PRUEFKORB-NAV — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: vorhandenen Belegsprung deklarieren. Dateibesitz: Definition des Pruefkorbs und abgeleiteter Versionskatalog. Abnahme: serverseitige Belegroute, bestehender UI-Handler und Studio-Inventar.

M2-PRUEFKORB-NAV umgesetzt: Zum Beleg nutzt die serverseitig abgeleitete Belegroute. Drei gezielte Maskenvertraege bestanden, Studio-Inventar 283 -> 282 auf diesem Zweig. Browserabnahme offen.

## M7-REVIEW-NACHWEIS — CI grün vor Workboard-Abgleich, Review offen, Codex (M7)

Teilfall der Abnahmesimulation. Besitz scripts/check_pr_review.py, scripts/test_pr_review.py und Handshake m7-review-nachweis. Lesende Freigabeprüfung vor Merge.

## M2-ADMIN-BRANCHES-RUNTIME — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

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

## M2-READVIEW-IMPORT — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: direkten Rueckimport des Lese-Dialogs in das Mask-Builder-Paket aufloesen. Dateibesitz: ReadViewDialog.tsx. Abnahme: bestehender Test des Lese-Dialogs.

Lese-Dialog importiert Renderer und Laufzeit direkt. 13 Vitest-Faelle bestanden. Weitere Rueckimporte und Auswirkungen auf die Rollup-Warnungen sind offen.

Folgeschritt M2-READVIEW-IMPORT: direkter Import in UniversalNativeDetailPage und UniversalNativeCockpitPage; betroffene Vitest-Mocks auf dieselben Module umstellen.

## M0-I18NEXT-DEPENDENCY — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Auditbefund GHSA-6jcc-5g8w-32mx durch korrigierte i18next-Version schliessen. Dateibesitz: Frontend-Paket, pnpm-Lock und Migrationsnachweis. Abnahme: Installations- und i18n-Vertrag.

GHSA-6jcc-5g8w-32mx behoben: i18next 26.3.4 im Frontend und Lockfile. Frozen-Lockfile-Installation, produktives Node-Audit (0 Befunde), TypeScript und zehn Frontend-Tests bestanden. GitHub-Nachlauf offen.

Nachweis fuer den Major-Wechsel: Echter i18next-Laufzeittest mit Deutsch, Englisch und Spanisch inklusive Speicherung der Sprachauswahl. 19 Vitest-Faelle inklusive Bestellvorschlag und Prozessstudio bestanden.

## M0-KI-ROUTER-DUPLIKAT — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: zweiten Mount desselben KI-Usability-Routers unter /api/v1 entfernen. Dateibesitz: KI-Mount in main.py und generierte API-Doku. Abnahme: bestehende Pfade bleiben erhalten, doppelte OpenAPI-Operationen der KI entfallen.

Doppelten KI-Usability-Mount entfernt. 4.052 HTTP-Operationen behalten unveraenderte Methoden, Pfade und IDs. OpenAPI zeigt nun die Bearer-Pflicht der beiden Aktionsabfragen. Drei KI-Duplikatwarnungen entfallen, acht POS-/Reporting-/CRM-Warnungen bleiben separat offen.

## M0-POS-REPORTS-ROUTER-DUPLIKATE — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: zwei verdeckte Platzhalter fuer Zahlarten und Berichtsexport entfernen. Dateibesitz: deren Routendeklarationen und OpenAPI. Abnahme: fuehrende Handler und Pfade bleiben erhalten.

Verdeckten statischen Zahlarten-Handler und leeren Berichtsexport entfernt. OpenAPI beschreibt jetzt die bereits wirksamen Handler. Abgleich: 3.221 Pfade, unveraenderte Methoden und Operation-IDs; nur die beiden erwarteten GET-Vertraege geaendert. Sechs CRM-Duplikatwarnungen offen.

## M0-CRM-ROUTER-DUPLIKATE — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: sechs ueberschattete CRM-Registrierungen entfernen. Dateibesitz: betroffene Dekoratoren in app/crm/router.py, API-Artefakte. Abnahme: alle HTTP-Pfade und IDs bleiben erhalten, OpenAPI beschreibt die zuerst registrierten Handler.

Sechs ueberschattete CRM-Registrierungen entfernt. OpenAPI ohne Duplikatwarnungen erzeugt. 3.221 Pfade, Methoden und IDs erhalten. Das Endpoint-Inventar zur Entfernung des Reporting-Stubs nachgezogen.

## M2-ADMIN-USERS-LIST — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: /admin/users mit der bestehenden Studio-Benutzerliste verdrahten; keine zweite fachliche Liste. Dateibesitz: beide Definitionen, Routeneinstieg und abgeleitete Artefakte. Abnahme: gleiche Spalten, Datenquelle und Listenlaufzeit.

/admin/users verwendet denselben Studio-Listenbuilder und denselben geschuetzten Lese-Endpunkt wie /admin/benutzer. Unwirksame Bearbeitungsdeklaration entfiel. Zwei Regressionstests und Studio-Gates A/B/C/E gruen; 280 undeklarierte Aktionen auf diesem Zweig. Browserabnahme offen.

## M2-ADMIN-TENANTS-LIST — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Mandanteneinstieg als Studio-Liste ueber den kanonischen, serverseitig autorisierten Leseweg. Dateibesitz: ScreenDefinition, Einstieg und erzeugte Kataloge. Abnahme: Felder und paginierter GET-Vertrag.

Mandanteneinstieg als Studio-Liste umgesetzt. Der bestehende Lifecycle-Dienst bestimmt weiterhin den sichtbaren Verwaltungsbereich. Die Liste zeigt Name, Domain und Aktivstatus und verwendet die gemeinsame Projektion fuer Pagination. Drei Vertragspruefungen und Studio-Inventar gruen. Browserabnahme und Lifecycle-Aktionen in Studio offen.

## M0-L3-ARCHITECTURE-CI — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Architekturindex nach aktuellen Routen abgleichen und den beschaedigten Vorspann der L3-Zuordnung entfernen. Abnahme: CI-Validatoren.

## M4-CRM-KUNDENAKTE-PARITAET-20261123 — zur Abnahme, P1 (M4, Bahn CRM)

Stand 25.12.2026 (Claude): Alle Schnellaktionen des frueheren Cockpits sind in der nativen Akte `crm/customer-360` scharf (Drucken, Waehlen mit Kontaktprotokoll #509, Ansprechpartner-Detail, KI-Zusammenfassung #507, Angebot/Auftrag mit Kundenkontext, Beleg aus dem Register, offene Posten, Leads/Karte #510, Unterlagenablage #514). Offen nur die Abnahme im Browser und der Codex-Teil M4-CRM-KUNDENLISTE-AKTENROUTE.


### M4-CRM-KUNDENLISTE-AKTENROUTE — zur Abnahme, Claude (Codex-Claim verfallen; Nachpruefung 25.12.2026)

Stand 25.12.2026 (Claude): Kundenliste liest `/api/v1/crm/customers/` (mit `id`), Zeilenroute `/crm/kunden/{id}` fuehrt in `customer-360-native`; belegt durch `tests/test_m4_crm_p1_vertraege.py`. Im selben Zug CR-09 behoben: Die Lead-Liste verwies auf `/crm/leads/{id}` und `/crm/leads/neu` (beide ohne Route) und zeigte die Spalten `name`/`datum`, die die Lead-Antwort nicht kennt; jetzt `/crm/lead/{id}`, Anlage `/crm/leads/new`, Spalten aus der Antwort. CR-03, CR-04 und CR-05 als erledigt belegt (Ansprechpartner-Detail, Kennzahl Kunden-Nr., Aktivitaetsumschlag). Offen im CRM nur P1 CR-01 "public.kunden ohne eigene Mandantenspalte" (Grenze heute ueber `app/core/public_kunden_mandant.py`) und die Browserabnahme.

Teilabnahme CR-01. Dateibesitz: ScreenDefinition der CRM-Kundenliste, ihre generierten Projektionen und der Browserfall Liste → Kundenakte. Abnahme: Eine Zeile verwendet die ID aus dem mandantengebundenen Aktenvertrag und öffnet dieselbe Akte wie der Detail-Endpunkt.

Liste und Akte verwenden denselben Kundenvertrag. Studio-Katalog und Agentenhandbuch sind regeneriert. Vor Freigabe bleibt der Browserfall offen. Bei aktivem CRM-Dienst ist außerdem zu prüfen, ob der Dienst vor der Seitenbildung nach Mandant filtert und auch lokal angelegte Kunden liefert.
Befund aus M0-E2E-FULL-UAT: Die native Kundenakte crm/customer-360 bietet Bearbeiten, Aktivitaet anlegen und die Pflege der sechs Partner-Untertabellen; die Schnellaktionen des frueheren Cockpits fehlen: Drucken, Waehlen/TAPI mit Kontaktprotokoll, Ansprechpartner-Detail, KI-Zusammenfassung, Angebot/Auftrag mit Kundenkontext anlegen, Beleg aus dem Register oeffnen (keine Zeilenroute), Sprung in finance/op-debitoren mit Kundenfilter, Lead-Register und Karte, Unterlagenablage (Register Dokumente zeigt offene Posten). Abnahme: die test.fixme in playwright-tests/specs/crm/crm360-kundenakte.spec.ts sind scharf und gruen; Teilschliessungen pro Aktion erlaubt.

Teilschliessung 23.12.2026 (Claude): "Beleg aus dem Register Belege oeffnen" ist scharf - die Tabelle Auftraege der Akte fuehrt ueber `rowRouteTemplate` `/belege/sales_order/{id}` in die Belegmaske. Offen: Drucken, Waehlen/TAPI, Ansprechpartner-Detail, KI-Zusammenfassung, Angebot mit Kundenkontext, Belegkette, Leads/Karte, Unterlagenablage.

Teilschliessung 24.12.2026 (Claude): "Leads und Geodaten" sind scharf. Register `leads_standort` (lazy): Tabelle Leads aus `GET /api/v1/crm/customers/{id}/leads` - als Opportunity dieses Kunden qualifizierte Leads (`qualified_opportunity_id` -> `crm_opportunities.customer_id`, beide im Mandanten), Zeilenroute `/crm/lead/{id}`; Tabelle Standort aus `GET .../standort` - Anschrift aus dem Profil, Koordinaten aus `kunden_geo` ueber die mandantengepruefte Kundennummer, sonst "nicht geokodiert" (`app/services/kunden_leads_standort.py`). Karte: Tabellen deklarieren `map: {latField, lonField, labelField}`; `FastTabRenderer` zeichnet die Zeilen mit gueltigen Koordinaten ueber `PoiMap` (OpenStreetMap erst auf Klick, `renderers/table-map.ts`); die Standorttabelle der Akte nutzt das. Die Seite crm/kunden-karte zeigt weiter nur die Kundenliste.

Teilschliessung 24.12.2026 (Claude): "Waehlen mit Kontaktprotokoll" ist scharf. `anrufen` (`POST /api/v1/crm/customers/{id}/actions/anrufen`, Recht `crm.activity.create`) waehlt nur eine beim Kunden hinterlegte Nummer (Stamm, Ansprechpartner; `app/services/kunden_anruf.py`), protokolliert den Anruf als Aktivitaet "Anruf" und gibt `waehlUri` (`tel:`) zurueck; die Maske uebergibt sie der Telefonie des Arbeitsplatzes (TAPI/Softphone, `runtime/waehlen.ts`). Gespraechsinhalt ueber den Transkript-Weg (`crm_call_transcript`) oder die Notiz. Offen: Leads/Karte, Unterlagenablage (PR in Arbeit).

Teilschliessung 24.12.2026 (Claude): "Unterlagen ablegen, ansehen und entfernen" ist scharf. Neue Tabelle `domain_crm.kunden_unterlagen` (Migration `kunden_unterlagen_20261224`): PDF unveraendert mit Pruefsumme, Trigger gegen Aenderung, RLS; Entfernen blendet aus und vermerkt wer/wann/warum (Aufbewahrung Paragraf 147 AO). Dabei behoben: Zeilenaktionen auf der Detailseite (`UniversalNativeDetailPage`) waren tot - die Seite fand nur Kopfaktionen (Meldung "gesperrt") und haette die Seiten- statt der Zeilenkennung adressiert; betraf u. a. Ansprechpartner/Anschrift Aendern/Entfernen und PSM-Sachkunde Beenden. Offen: Waehlen/TAPI, Leads/Karte.

Teilschliessung 24.12.2026 (Claude): "KI-Zusammenfassung" ist scharf. Lazy-Register `zusammenfassung` liest `GET /api/v1/crm/customers/{id}/zusammenfassung`: Score/Status/Risiken/Chancen regelbasiert aus den Registern der Akte (`app/services/kunden_dossier.py`), ein eingerichtetes Sprachmodell formuliert nur Text und Hinweise und bekommt nur Kennzahlen (keine Namen/Kontakte). Offen: Waehlen/TAPI, Leads/Karte, Unterlagenablage.

Teilschliessung 24.12.2026 (Claude): "Ansprechpartner im Detail" ist scharf. Die Tabelle Ansprechpartner deklariert `rowDetail`; der Zeilenklick oeffnet das Detailband (Anrede, Vor-/Nachname, Funktion, Abteilung, Telefon 1/2, Mobil, E-Mail). Beide Lesewege (`kunden_ansprechpartner`, `business_partner_contacts`) liefern die Felder; der Zeilenvertrag `CustomerContactRowOut` deklariert sie. Offen: Waehlen/TAPI, KI-Zusammenfassung, Leads/Karte, Unterlagenablage.

Teilschliessung 24.12.2026 (Claude): "Kundenakte drucken" ist scharf. `drucken` ist ein Lesedownload (`crm.read`) von `GET /api/v1/crm/customers/{id}/stammblatt`: Kundenstammblatt-PDF aus Profil und Ansprechpartnern, ohne Bankverbindung (Datenminimierung), bytegleich bei gleichen Daten. Offen: Waehlen/TAPI, Ansprechpartner-Detail, KI-Zusammenfassung, Leads/Karte, Unterlagenablage.

Teilschliessung 24.12.2026 (Claude): "Belegkette aus der Akte" ist scharf. `auftrag_anlegen` fuehrt mit demselben Uebernahmeweg nach `/belege/sales_order/neu`; Lieferschein und Rechnung entstehen als Folgebelege des Auftrags (VK-01..VK-05). Offen damals: Drucken, Waehlen/TAPI, Ansprechpartner-Detail, KI-Zusammenfassung, Leads/Karte, Unterlagenablage.

Teilschliessung 24.12.2026 (Claude): "Angebot mit Kundenkontext" ist scharf. Die Akte bietet `angebot_anlegen` (reiner Sprung, Recht `belege.bearbeiten` wie die Anlage) nach `/belege/sales_offer/neu?uebernahme=customer_id&uebernahmeId={entity_id}&uebernahmeLabel={entity.firma}` - derselbe Uebernahmeweg wie nach der Stammanlage aus dem Beleg; der Kunde ist Eingabe, der Server prueft ihn beim Speichern. Offen: Drucken, Waehlen/TAPI, Ansprechpartner-Detail, KI-Zusammenfassung, Belegkette, Leads/Karte, Unterlagenablage.

Teilschliessung 23.12.2026 (Claude): "Offene Posten des Kunden" ist scharf. Die Akte bietet die Aktion `offene_posten` (reiner Sprung) nach `/finance/op-debitoren?kunde={entity_id}&kunde_name={entity.firma}`. Listen uebernehmen deklarierte Filter aus der Adresszeile (`listExperience.urlFilters`, Vertrag im Backend und Frontend, nur exakt `eq`, entfernbarer Filterchip "Kunde: <Firma>"). `finance/op-debitoren` war ein Geruest ueber dem Mahnweg (Spalten "Grunddaten", "Zahlungen Custom") und liest jetzt die offenen Forderungen aus `GET /finance/open-items?konto_typ=debitoren&only_open=true`; der Leseweg filtert zusaetzlich serverseitig nach `kunde_id`. Tests: 1.759 Backend-Tests der beiden Masken, 268 Frontend-Tests.

main 5f5888862 integriert. Architekturindex frisch und vollstaendig (1.146 Routen, 349 Dienste, 474 Endpoint-Module). L3-YAML-Vorspann repariert; Validator meldet 8 Tabellen, 26 Zuordnungen, 0 Fehler, 0 Warnungen. CI behandelt einen Validatorfehler jetzt als Fehler. Kein L3-Datenimport durchgefuehrt.

Mandantenliste: Laufzeitvertrag mit 51 synthetischen Zeilen geprueft. Der gemeinsame Datenleser ruft beide Seiten mit skip=0 und skip=50 ab und leitet das Bearer-Token ohne Mandantenheader weiter. Der Transport war simuliert.

## M2-ADMIN-API-KEYS-LIST — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: API-Schluessel-Einstieg an die bereits autorisierte Metadatenliste anbinden. Dateibesitz: ScreenDefinition, Routeneinstieg und generierte Artefakte. Abnahme: Schema, bestehender GET und Studio-Gates.

API-Schluessel-Einstieg als Studio-Liste umgesetzt. Verwendet den geschuetzten GET fuer Schluesselmetadaten statt der Benutzer-Detailquelle. Keine Schreib- oder Exportaktion deklariert. Vertragstest und Studio-Inventar gruen; Browserabnahme offen.

CLI-Register nach Entfernung der wirkungslosen Admin-Aktionen neu erzeugt. 380 ausfuehrbare CLI-Aktionen; zwei ueberholte Eintraege aus der Statistik entfernt. CLI-, MCP- und Listenrouten-Generatoren ohne Drift.

## M0-COMMAND-MONITOR-TENANT — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Betriebszaehler des Command Monitors auf den geprueften aktiven Mandanten begrenzen. Dateibesitz: Overview-Handler, Idempotenz-Store und zugehoeriger Vertragstest. Abnahme: lokale und Gesamtstatistik des Stores.

Command-Monitor-Overview zeigt Store-Zaehler und ausgefuehrte Kommandos des geprueften Mandanten. Der statische Capability-Katalog bleibt global. Drei Tests gruen, OpenAPI unveraendert und reproduzierbar. Weitere Monitoring-Wege sind nicht Teil dieses Nachweises.

Einzelabrufe nach Ausfuehrungs-ID und Idempotenzschluessel sind an den aktiven Mandanten gebunden. Eigene Eintraege bleiben in beiden Abrufen verfuegbar; fremde und unbekannte Eintraege liefern HTTP 404.

Der Ausfuehrungs-Endpunkt weist einen abweichenden Mandanten im Request vor dem Idempotenz-Lookup und vor der Kommandoausfuehrung mit HTTP 403 ab. Der HTTP-Vertrag prueft auch den abgewiesenen Replay nach einem Mandantenwechsel.

Abnahme: gezielter Lauf fuer Wave 17/18/85 mit 27 bestandenen und einem uebersprungenen Test. Studio-Folgebefund: /admin/command-monitor verwendet eine generische Artikel-Detaildefinition mit unwirksamer Bearbeiten-Aktion, obwohl die vorhandene Ansicht den Idempotenz-Overview liest. Die separate Definition process/background-jobs beansprucht dieselbe Browserroute, zeigt jedoch die Job-Queue. Bei der Migration getrennte fachliche Routen und einen gleichwertigen Monitor-Nachweis vorsehen.

Command-Monitor-Oberflaeche liest den JSON-Inhalt der Antwort und trennt den Abfragecache nach Mandant und Benutzer. Ein Frontend-Regressionstest prueft Datenprojektion, Mandantenwechsel und fehlende Identitaet. Die Studio-Routentrennung bleibt offen.

PR 179: Der CI-Integritaetscheck meldete den Process-Kernel-Router mit 6115 gegen 6100 Zeilen. Die fachliche Overview-Berechnung liegt jetzt im bestehenden Idempotenzmodul, HTTP-Pfad und Antwort bleiben gleich. Der Router ist auf 6092 Zeilen gesunken und der Grenzwert wurde entsprechend abgesenkt.

PostgreSQL-CI zu PR 179: Acht Fehler liefen ueber einen Test-Adapter, der execute_action direkt aufrief und die FastAPI-Mandanten-Dependency ausliess. Der gemeinsame AP-Kernel-Test mountet jetzt die echte Route und behaelt die signierten Test-Identitaeten und die transaktionale Test-DB bei.

## M0-BACKGROUND-JOBS-TENANT — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: Hintergrundjob-Daten und Statuswechsel ueber HTTP an den verifizierten Mandanten binden. Dateibesitz: Background-Job-Router, Registry und Wave-86-Vertrag. Abnahme: tenantgebundene Listen, Zaehler, Einzelabrufe und Statuswechsel; bestehende interne Aufrufer vor der Umstellung pruefen.

HTTP-Liste und Queue-Statistik, Einreihen, Entnahme, Einzelabruf, Abschluss und Fehlerstatus verwenden den geprueften Mandanten. Fremde Selektoren liefern 403, fremde Job-IDs 404. Die Wave-86-Faelle wurden um zwei Mandanten erweitert. Syntax und Diff geprueft; Testabnahme und Push stehen aus.

Studio-Folgebefund: process/background-jobs liest bisher den Metadatenknoten queue als Zeilenliste und erwartet job_type, created_at und attempts. Die mandantengebundene Listenroute liefert jobs mit job_id, typ, erstellt_am und retry_count. Die Arbeit an der eigenen Studio-Route muss diese tatsaechliche Zeilenform verwenden.

## M2-BACKGROUND-JOBS-STUDIO — offen (Claim verfallen 23.12.2026: seit November ohne Aktivitaet; vorher: reserviert, Codex)

Ziel: eigene Studio-Listenroute fuer Hintergrundjobs. Dateibesitz: ScreenDefinition, Routeneinstieg und abgeleitete Kataloge. Abnahme: echte mandantengebundene Jobzeilen, keine Scheinaktionen und keine Doppelbelegung der Monitorroute.

Die Hintergrundjob-Worklist hat den eigenen Einstieg /admin/background-jobs und verwendet paginierte Jobzeilen aus dem mandantengebundenen Listenvertrag. Die wirkungslose Zeilenaktion wurde entfernt. Der bisherige Command-Monitor-Einstieg bleibt fachlich getrennt. Die Browser- und PostgreSQL-Abnahmen stehen aus.

Unbekannte Werte fuer Jobstatus oder Jobtyp liefern HTTP 422. Wave 86 deckt beide Filter ab. Vier Tests unter der gemeinsamen Pruefsperre bestanden.

## M2-UEBERNAHME-CODEX-CLAIMS-FREI-20261125 — Hinweis, Claude Code (M2)
Nutzer 25.11.2026: Codex arbeitet nicht mehr, M2 uebernimmt Claude Code. Alle offenen Codex-Claims dieses Workboards (STUDIO-*, QUALITY-GATE-MASK-CONTRACT, Runtime46 u. a.) gelten als freigegeben; offene Codex-PRs (#163, #178, #179) fuehrt Claude Code weiter.

## D4d – AGRAR-Rollenkatalog (Codex) (M4)
Version 1 über die Kontenplan-Vorlagen-API: neun Sparten, getrennte Waren- und Dienstleistungsrollen sowie ein separat prüfpflichtiges Genossenschaftsprofil. Freigegebene Regeln mit Zeitraum, Mandantenkonto, Artikelgruppe und Belegart. DocFlow-Ausgangsrechnungen buchen die Spartenreferenz positionsweise. Die BWA kann nach der gebuchten Sparte filtern. Die DocFlow-Eingangsrechnung und bewertete Lagerabgänge verwenden dieselben Regeln. Kontraktabrufe bleiben in der vorhandenen DocFlow-Belegkette. Steuerkonten kommen weiterhin aus dem Steuerschlüssel.

## D4b/D4c – Review der Abschluss- und Berichtsfreigaben (Codex) (M3)
Fehlende Bilanzzuordnungstabelle blockiert den Abschluss. Berichte und Unterobjekte binden ihre Fremdschlüssel an den Mandanten. Import und Freigabe sperren denselben Schemakopf. Gespeicherte Läufe setzen ein freigegebenes, im gesamten Zeitraum gültiges Schema voraus und sind mit ihrem gespeicherten Ergebnis abrufbar.

## D3b – Abstimmung der UStVA nach Steuerzuordnungen (M3)

Die Vorberechnung meldet bebuchte Steuer- und Erlöskonten aus den im Buchungsmonat gültigen Steuerschlüsseln, wenn eine freigegebene Kennzahl fehlt. Die Prüfung deckt auch im Monatsverlauf endende Schlüssel ab. Der Befund ist eine Voraussetzung für die spätere mandantenbezogene Umschaltung. Anmeldung, Freigabe und DATEV bleiben in diesem Schritt offen.

Die UStVA-Quellenfreigabe gilt je Mandant ab einem Buchungsmonat und protokolliert Bearbeiter, Begründung und Zeitpunkt. Anmeldungen speichern ihre Berechnungsquelle. Prüfung und Freigabe lesen die gespeicherte Quelle. Ein Quartal über die Umstellungsgrenze und Buchungsmonate ohne freigegebene Zuordnung werden im neuen Weg zur Klärung vorgelegt. Der XML-Download verwendet den gespeicherten Stand.

Für den DATEV-Teil fehlen weiter die Anbindung freigegebener BU-Zuordnungen und der Schutz vor doppelten Exporten. Die UStVA-Umstellung benötigt die fachliche Freigabe des Mandanten.

Der DATEV-Journalexport übernimmt freigegebene BU-Zuordnungen zum Belegdatum, sofern der gebuchte Steuerschlüssel zum Steuer- und Basiskonto passt. Die Behandlung von Automatikkonten bleibt am Kontenstamm verankert. Widersprüchliche Freigaben blockieren den Export.

Die Festschreibung erfolgt über `POST /finance/datev-journal` mit einem Abrufschlüssel. Derselbe Schlüssel liefert den gespeicherten Stapel. Neue Stapel übernehmen nur noch nicht festgeschriebene Journalbelege. Der bisherige GET-Weg ist eine lesende Vorschau. Die Stapel speichern die ausgegebene CSV und den Bearbeiter. Die fachliche Abnahme der produktiven BU-Zuordnungen bleibt offen.

## M2 Einkauf – vollständiger Nachweis gespeicherter Abgleiche

Jeder neue Drei-Wege-Abgleich speichert alle vom Server ermittelten Wareneingangs- und Rechnungs-IDs mit dem Ergebnis. Der Abruf gespeicherter Ergebnisse gibt diesen Stand zurück, auch wenn später weitere Teilbelege hinzukommen. Alte Zeilen haben einen unbekannten vollständigen Belegbestand. Eindeutige Alt-Einzelbezüge bleiben abrufbar.

## D3c – Belegnachweis für die Zusammenfassende Meldung (M3)

Die Freigabe einer als innergemeinschaftliche Lieferung beurteilten Verkaufsrechnung hält die normalisierte USt-IdNr., den Prüfstatus, das für die Steuerentscheidung verwendete Datum und die Meldeart je Position fest. Eine spätere Änderung des Geschäftspartners ändert den Belegnachweis nicht. Die Steuerhinweise und das Abweichungsprotokoll enthalten die USt-IdNr. aus diesem Nachweis nicht. Die Auswertung gebuchter Belege, weitere Meldearten und Berichtigungen folgen separat.

Die ZM-Vorschau gruppiert durch die Finanzleitung bestätigte, gebuchte Positionen nach ausländischer USt-IdNr. und Meldeart. Für die Monatszuordnung werden ein ausdrücklich bestätigtes Ausführungsdatum und das Rechnungsdatum verwendet. Die Vorschau umfasst nur bestätigte Positionen. Vollständigkeitsprüfung, endgültige Meldesnapshots und Berichtigungen bleiben offen.

Fachgrundlage: [§ 18a UStG](https://www.gesetze-im-internet.de/ustg_1980/__18a.html).

Bestätigungen, Belegberichtigungen und Meldestände werden angefügt. Der Meldestand speichert die Positionsversionen sowie die Beträge und den Vergleich zum letzten Stand des ursprünglichen Meldezeitraums. Eine unrichtige USt-IdNr. erscheint im Vergleich als Entfernung der alten Zeile und Zugang der neuen Zeile. Die Vollständigkeitsprüfung aller offenen Ausgangsfälle und eine Übermittlung an das BZSt sind offen.

## M4 – Mengeneinheitengruppe und Saatgut

- 2026-12-11 Claude: Mengeneinheitengruppe am Artikel (articles.mengeneinheitengruppe_id, FK im Mandanten), Vorschlag je Warengruppe (warengruppen.mengeneinheitengruppe_id) aus dem Branchenprofil 2026.2 (7 Gruppen nach Spec 1.1 inkl. Saatgut nach EH, Grundeinheit eh), Kalkulationspreisbezug aus der Gruppe oder abweichend am Artikel; Freitext einheit_preiseinheit abgeloest - Spec preisbezug-saatguteinheiten PR 1, Branch claude/mengeneinheitengruppe-artikel-20261211, gestapelt auf #337.
- 2026-12-14 Claude: Preisnormierung und Einstandspreis (Spec preisbezug-saatguteinheiten PR 2): Rechenkern app/core/preisbezug.py, Stammanbindung app/services/preisbezug_position.py, Abbild document_items.preisbezug aus allen Docflow-Schreibwegen (ab Buchung festgeschrieben), tatsaechlicher Einstand aus D-Positionen anschaffungsnebenkosten - Branch claude/preisnormierung-einstand-20261214, gestapelt auf #338.
- 2026-12-14 Claude: Margenkontrolle Backend (Spec preisbezug-saatguteinheiten PR 3): Nebenkostenvorgaben je Artikel/Warengruppe, Kalkulation des Artikels und Marge des Belegs (app/services/margenkontrolle.py, /api/v1/margenkontrolle), neue Fachrolle MARGE_LESEN - Branch claude/margenanzeige-20261214. Masken folgen.
- 2026-12-12 Codex: #340 ergänzt die Abnahmefälle für Z-Liniengetreide nach Nettogewicht und Hybrid-EH mit Keimzahlgarantie. Rechenkern separat in #341.

## Engineering-Metriken und Drift-Dashboard (M0)

Beide Generatoren aktualisieren ihre Doku-Seiten ueber eigene Bot-Pull-Requests. Die Engineering-Metriken liegen kanonisch unter Entwickler-Dokumentation. Die Veroeffentlichung verwendet einen normalen Push und bewahrt die Historie des Bot-Zweigs.

Die private GitHub App VALEO Doku Snapshots ist nur auf diesem Repository installiert. GitHub Actions erzeugt aus der Repository-Variable `DOCS_SNAPSHOT_APP_ID` und dem Actions-Secret `DOCS_SNAPSHOT_APP_PRIVATE_KEY` ein kurzlebiges Installationstoken mit Schreibrechten fuer Inhalte und Pull Requests. Ohne gesetzte Variable bleiben die Snapshots als Workflow-Artefakte verfuegbar. Der Standard-Workflow-Token bleibt lesend. Der Bot aktualisiert ausschliesslich die Snapshot-Zweige und ihre Pull Requests.

## ACTIONS-BUMPS-20261222 — abgeschlossen (gemergt), Claude (M0)

Dependabot #475-#478 gebuendelt (Plan 15.12. Paket 4): codecov/codecov-action 3/5 -> 7, SonarSource/sonarqube-scan-action 6 -> 9, actions/cache 4 -> 6, docker/metadata-action 5 -> 6. Genutzte Eingaben (`args`, `files`, `flags`, `name`, Umgebungsvariablen) gelten unveraendert. Einzel-PRs scheiterten an der Docs/Code-Sync-Pruefung (Workflowaenderung ohne Workboardzeile).

## USTVA-KZ42-AUSFUEHRUNGSMONAT-20261222 — abgeschlossen (#490 gemergt), Claude (M3)

Kz 42 folgt dem Ausfuehrungsmonat aus den ZM-Nachweisen (Paragraf 18b Satz 3 UStG), die Fibu-Buchung bleibt im Rechnungsmonat. Fachpruefung 23.12. mit 10 Punkten umgesetzt (Belegkette statt Fenster, Direktbuchungen einzeln, Zuordnung periodengenau, Paragraf 18b/17 getrennt, Sperre bis zur Uebermittlung, Fassungskette mit ELSTER Kz 10, Abgleich Monat/Quartal/Jahr/ZM). Erneute Abnahme 23.12.: Grenzen 1, 3, 4 akzeptiert, **Grenze 2 beseitigt** - abweichender Meldemonat ist Klaerungsfall mit Sperre; Aufloesung nur ueber begruendete Festlegung (Begruendung, Nachweis, Benutzer, Zeitstempel) mit Freigabe im Vier-Augen-Prinzip, gebunden an die Nachweisfassung, ohne Ueberschreiben historischer Nachweise; Berichtigungsbedarf aller betroffenen uebermittelten Perioden in den Pruefkorb; Uebermittlung transaktional unter Meldesperre; Migration mit Diagnosebericht bei mehrfachen Uebermittlungen. Abnahme auf `valeo_probe`: Steuertests 121 (106 bisherige + 15 neue in `tests/test_ustva_kz42_regression.py`), betroffene Regression 1715 + Vertraege 1322 gruen, Migration down/up geprueft. Merge nach gruener CI freigegeben (Nutzer 23.12.).

## DOC-520-20261226 — zur CI-Abnahme, Codex

**Von:** Auftraggeber. **Owner:** Codex. **Ziel:** Dokuabgleich 640e874ae..6ac57a3e9 und MUSE #552. **Dateibesitz:** READMEs, Changelog, Portal, Handbuch, Entwickler-, Admin- und Runtime-Übersicht. **Stand:** 13 Fachkapitel und Testanmeldung aktualisiert. **Nächster Schritt:** Docs Build und MUSE-Pilot mit 20 Masken prüfen.

Geschäftsdatum-Korrektur aus main für die drei zuvor roten O2C-Tests übernommen. Nächster Schritt ist der CI-Nachweis.

27.12.2026: 10 Prüfungen auf 4a446932f grün. Nach #548 erneute CI auf Basis fa00e2070 prüfen.

## M4-CRM-POI-EVIDENZ-20261229 — zur CI-Abnahme, Codex (M4)

Nur Sichtprüfung des CI-Artefakts 18092034520 und Ergebnisprotokoll. Keine Änderung der Kartenimplementierung.

[Sichtprüfung](handshakes/codex-crm-poi-evidenz-20261229.md) bestanden. Integrierte Karte nach Zustimmung bleibt offen.

## M4-CRM-KARTENRETRY — CI grün vor Workboard-Abgleich, Review offen, Codex (M4)

Besitz: poi-map.tsx, poi-map.test.tsx und poi-karte-smoke.spec.ts, Handshake m4-crm-kartenretry. Manueller Wiederanlauf nach Kartenfehler. Gemeinsame Prüfung mit #628 am 30.12.2026 mit 46 bestandenen Tests. Nächster Schritt ist das Codeowner-Review.

## M4-CRM-KML-POPUP — integriert (#620), Codex (M4)
Ergänzung M4-KML-SICHT zur CI-Abnahme, Codex. Popup-Grenzen und Sichtnachweis in derselben Spec und Übergabe.

Erweiterung der bestehenden Browserprüfung. Besitz poi-karte-smoke.spec.ts und Handshake m4-crm-kml-popup. Keine Änderung der Kartenimplementierung.

## M4-CRM-POI-MAP-PROOF — zur CI-Abnahme, Codex (M4)

Nur Playwright-Spec poi-karte-smoke und Nachweis. Integrierte Kartenansicht mit synthetischen Daten nach Zustimmung prüfen. OSM-Implementierung bleibt bei Claude.

[Prüfanleitung](handshakes/codex-crm-poi-map-proof.md) für 390 und 1366 Pixel. CRM-Smoke 52437533848 und beide Sichtprüfungen bestanden. Nächster Schritt ist die erneute Docs-Governance-Prüfung mit ergänztem ai_harness.

## M2-FAHRZEUGAKTE-UMBRUCH — zur CI-Abnahme, Codex (M2)

PDF-Renderer und zugehöriger Test. Lange Fahrzeugangaben innerhalb der A4-Druckfläche halten.

Der Grenzfall mit 50 breiten Zeichen überschritt den rechten Rand. Der Renderer bricht Werte nach Schriftbreite um und verschiebt Folgefelder. Vier bestehende Tests und der neue Grenztest bestehen lokal. Nächster Schritt ist die CI-Prüfung.

## M3-M7-ABNAHME-DATEIEN — zur CI-Abnahme, Codex (M3–M7)

Teilpaket der offenen Abnahmesimulation. Nur evaluate und neue Regressionen für leere, fehlende und unlesbare Nachweise. Markdown-Ausgabe bleibt unverändert.

29.12.2026 auf Basis 83567f1f: Zwei Tests bestanden. Sechs Profile mit 17 bestandenen Prüfungen und elf externen Nachweisen. Nächster Schritt ist der Abgleich der offenen Betriebsnachweise, insbesondere GOBD-04 und KASSE-04. Keine Freigabe durch Simulation.

## M7-NACHWEIS-JSON — zur CI-Abnahme, Codex (M7)

Besitz: JSON-Einlesen in scripts/release_evidence_report.py und scripts/test_release_evidence_external.py, Handshake m7-nachweis-json.

## M7-ABNAHME-GESAMTSTATUS — zur CI-Abnahme, Codex (M7)

Teilfall der offenen Abnahmesimulation. Besitz scripts/release_evidence_report.py und scripts/test_release_evidence_external.py. Widersprüche zwischen Gesamt- und Einzelstatus.

## M7-ABNAHME-EINZELPRUEFUNGEN — zur CI-Abnahme, Codex (M7)

Teilpaket der offenen Abnahmesimulation. Release-Bericht und neue Regressionstests für widersprüchliche Profil- und Einzelstatus sowie offene externe Nachweise.

29.12.2026: Gegenproben und Auswertung des aktuellen Simulationsberichts bestanden. Sechs Profile unter Auflagen, elf externe Nachweise offen. Nächster Schritt ist der CI-Abgleich des Release-Berichts.

## M3-BANK-NACHWEIS-EINGABEN — zur CI-Abnahme, Codex (M3)

Teilpaket BANK-RECONCILIATION-PROOF-20261001. Nur IBAN- und Betragsprüfung im lesenden Saldenvergleich sowie isolierte Gegenproben. Keine Änderung an Buchungen oder Datenbank.

[Ergebnis](handshakes/m3-bank-nachweis-eingaben.md) vom 29.12.2026. 18 lokale Tests bestanden. Nächster Schritt ist der Abgleich im vorhandenen PostgreSQL-Prüfstand.

## M3-OP-BETRAEGE — zur CI-Abnahme, Codex (M3)

Finanzprozess Zahlungseingang. Betragsprüfung in FinanceClearingService.record_payment und isolierte Tests. Skontofreigabe und Buchungsregeln bleiben unverändert.

[Prüfergebnis](handshakes/m3-op-betraege.md) vom 29.12.2026. Centgenauigkeit und negative Skontowerte vor Buchung geprüft. Nächster Schritt ist der Abgleich der CI-Zahlungstests.

## M0-SONAR-STATUS — zur CI-Abnahme, Codex (M0)

[Übergabe](handshakes/m0-sonar-status.md) · 14 isolierte Tests bestanden. CI und Review offen.
