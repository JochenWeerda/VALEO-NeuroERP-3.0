---
title: MUSE – Teilfehler und nicht deklarierte Variablen im Screenshot-Lauf
type: reference
audience: [entwickler, agent, qa]
owner: Claude
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Lauf 9 scheiterte an nicht deklarierten Variablen in captureRoute; Teilfehler blockieren den Bilder-PR nicht mehr.
---

# MUSE-Teilfehler im Screenshot-Lauf

[Lauf 52252944775](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52252944775) (9, nach #583) bricht schon bei der ersten Maske ab:
`captureRoute` weist `phase` zu und liest `muse`, ohne dass eine der beiden Variablen dort deklariert ist (`ReferenceError: muse is not defined`).
Beide sind jetzt lokal in `captureRoute` deklariert; `phase` beginnt mit `seitenaufruf`.

`scripts/muse_batches.cjs` wirft bei Teilfehlern nicht mehr: der Fehler steht in Log und Job-Summary, der `propose`-Job schlaegt die freigegebenen Bilder trotzdem vor, unvollstaendige Masken bleiben `pending`.

Pruefung: `playwright test --list` und `tsc --strict` auf der Spec ohne Befund. Danach den gezielten Lauf (`slugs=planung__kalender,workspace__lager`, `create_pr=true`) starten.
