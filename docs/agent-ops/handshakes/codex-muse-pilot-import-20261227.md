---
title: MUSE-Pilot und Anmeldehelfer
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Fehler beim Laden des gemeinsamen Playwright-Helfers und Nachprüfung.
---

# MUSE-Pilot

[Erster Lauf](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52082858457) auf 887a0c4a4 mit 20 Routen, ohne Überspringen und ohne PR. Der benannte Import von TEST_USERS aus dem CommonJS-Modul scheiterte vor der Testausführung. Ohne Teilmanifest konnte die Bildprüfung nicht starten.

Claim 1d0b5d62e7e4d6a526b7c7054f6632555b34b60c. Die Spec lädt den gemeinsamen Helfer im MUSE-Zweig über createRequire. Die Anmeldelogik, die Beschränkung auf den lokalen Testserver und die Freigaberegeln bleiben unverändert.

Node 24 prüfte die transpilierte Syntax und den Import mit einer lokal nachgebildeten CommonJS-Fassung der Helfer. Diese Probe deckt den echten Playwright-Loader und Keycloak nicht ab.

Nach grüner CI und Merge den auf main begrenzten Workflow mit limit=20, skip_existing=false, create_pr=false erneut starten. Teilmanifest, WebP-Dateien und Freigaben separat prüfen. Änderungen an CRM oder am gemeinsamen Prüfstand sind nicht Teil dieses Pakets.
