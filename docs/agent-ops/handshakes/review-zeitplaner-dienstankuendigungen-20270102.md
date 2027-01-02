---
title: Handshake REVIEW-ZEITPLANER-DIENSTANKUENDIGUNGEN-20270102
type: handshake
audience: [agent]
owner: Claude Code
status: aktiv
last_reviewed: 2027-01-02
version: 1.1.0
description: Gegenseitiges Review Codex -> Claude zu #677 (Zeitplaner) und #678 (Dienstankuendigungen per Mail) und die Nachbesserungen.
---

# Handshake REVIEW-ZEITPLANER-DIENSTANKUENDIGUNGEN-20270102 (Codex → Claude → Codex)

## Verfahren

Seit 02.01.2027 prüfen Codex und Claude ihre PRs gegenseitig: fachliche Korrektheit und Datenintegrität,
Mandantentrennung und Rechte, Datenschutz und Revisionsfähigkeit, Parallelzugriffe und Wiederholschutz,
Fehlerbehandlung und Testabdeckung, Auswirkungen auf ERP-Prozessketten. Das Review ersetzt keine
formale GitHub-Freigabe. Admin-Merges, die den Branchschutz umgehen, sind für alle PRs ausgeschlossen.

## #677 Zeitplaner (Zweig `fix/zeitplaner-start`)

| Befund Codex | Nachbesserung | Nachweis |
|---|---|---|
| Faden schlief bis 60 s, `stop()` wartete 5 s | `threading.Event`, `stop()` weckt sofort, wartet bis 30 s auf eine laufende Aufgabe | `test_stoppen_weckt_den_faden_sofort_und_raeumt_den_plan` |
| Neustart registrierte Aufgaben doppelt | Alle Aufgaben tragen die Marke `valeo-zeitplaner`; sie wird vor dem Einplanen und beim Stoppen entfernt | `test_eingeplant_sind_nur_aufgaben_mit_wirkung` (zweimal registriert = vier Aufgaben) |
| Nachprüfung 0d648ce: Neustart nach abgelaufener Stop-Wartezeit ließ zwei Fäden laufen (gemeinsames Haltesignal gelöscht) | Start und Stop unter einer Sperre; jeder Faden hat sein eigenes Haltesignal; `start()` lehnt ab, solange der Vorgänger lebt, und erlaubt nach dessen Ende genau einen Neustart | `test_neustart_waehrend_der_vorgaenger_noch_arbeitet_wird_abgelehnt` (alter Stand mit 10-ms-Wartezeit: fremder Faden) |
| Führungswechsel während laufender Aufgabe | Sitzungssperre je Aufgabe (`aufgaben_sperre`, zwei int4-Schlüssel); ein neuer Führer überspringt, was noch läuft | `test_laufende_aufgabe_wird_bei_fuehrungswechsel_nicht_doppelt_gestartet` (PostgreSQL) |

## #678 Dienstankündigungen per Mail (Zweig `feat/dienst-ankuendigung-versand`, auf #677)

| Befund Codex | Nachbesserung | Nachweis |
|---|---|---|
| Während des Laufs beendeter Empfänger bekam trotzdem Post (Liste vorab geladen) | Vor dem Versand wird die Empfängerzeile `FOR UPDATE` gelesen und muss noch aktiv sein. Ein gleichzeitiges Beenden wartet, bis der Versuch protokolliert ist | `test_waehrend_des_laufs_beendeter_empfaenger_erhaelt_nichts` (mit altem Dienst: 2 Mails statt 1) |
| Vertrauliche Inhalte in Fehlermeldungen | Nachweis, Maske und Log enthalten nur die Fehlerart und den SMTP-Code (`_grund`), nie Serverantwort, Adresse oder Zugangsdetails | `test_fehlschlag_ist_nachweis_ohne_serverinhalte_...` (mit altem Dienst: Servertext im Nachweis) |
| Doppelversand bei DB-Fehler nach SMTP-Annahme | Bewusst **mindestens einmal**: Scheitert das Protokollieren, gilt die Mail als nicht zugestellt und geht erneut hinaus. Eine doppelte Mitteilung wiegt leichter als eine fehlende Pflichtinformation | `test_scheitert_das_protokoll_nach_angenommener_mail_geht_sie_erneut_hinaus` |

## Entschieden

- 02.01.2027, Jochen: Die Dienstankündigungs-Mail wird **mindestens einmal** zugestellt. Eine Reservierung („höchstens einmal“) entfällt.

## Offen

- Codex prüft die Nachbesserungen erneut.
- Die formale Freigabe hängt am Branchschutz. Alle PRs laufen unter demselben GitHub-Konto wie der einzige Codeowner.
