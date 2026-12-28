---
title: MUSE – Parserfehler im Screenshot-Pilot
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Korrektur des asynchronen Playwright-Callbacks.
---

# MUSE-Parserfehler

[Lauf 52228654396](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52228654396) bricht beim Parsen ab. Die fehlende Stapeldatei ist eine Folge davon. Der Routing-Callback ist jetzt asynchron, damit Playwright die synthetischen Antworten abwarten kann.

Babel reproduziert den alten Fehler und akzeptiert die Korrektur. Zwei Tests für Beispieldaten und ein Stapeltest bestanden. Nach CI und Übernahme denselben Pilot mit zwei Masken ausführen.
