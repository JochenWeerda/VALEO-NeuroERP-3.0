---
title: MUSE – Qualitätsmessung des Maskenbereichs
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Bildaufnahme und Qualitätsprüfung des Rechnungsstapels verwenden denselben Bereich.
---

# MUSE-Qualitätsmessung

[Artefakt 18047629487](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52290668611/artifacts/18047629487) zeigt die zwei synthetischen Rechnungsstapel. Das Bild ist 1616 × 701 Pixel groß. Die Qualitätsprüfung meldete 1616 × 176 Pixel und beließ es auf pending.

Die Prüfung vor und nach der Aufnahme misst jetzt denselben ausdrücklich gewählten Maskenbereich. Fehlt der Bereich, wird die Aufnahme verworfen. TypeScript-Parsing und isolierte Prüfung der Messung mit 176 und 701 Pixeln sowie fehlendem Bereich bestanden. Der neue Pilot nach Integration und der POS-Befund stehen aus.
