---
title: Fortschritt im MUSE-Handbuchlauf
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-27
version: 1.0.0
description: Zwischenstände bei kurzen Aufnahmen und Abgrenzung zur Freigabe.
---

# MUSE-Aufnahme

Claim a3e5ca6d8643c02843712c3f76120cd9ef87bee9. Beim [Lauf 52113368314](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52113368314) war der Aufnahmeschritt aktiv. Die bisherige Schwelle von 25 Routen lieferte bei einem 20er-Pilot keine Zwischenmeldung.

Künftig nach der Routenauswahl Startzahl und je fünf bearbeitete Routen Zähler sowie Teilmanifest. Der manuelle Modus behält 25. Die abschließende Speicherung bleibt für Restmengen erhalten. Ein Zwischenstand belegt keine Bildfreigabe.

Lokale Gegenprobe mit Node 24, synthetischen Routen und simuliertem Screenshot sowie Manifest-Schreiber. Erwartete Speicherstände bei 7 Routen sind 5 und 7, bei 20 sind es 5, 10, 15, 20 und die Endspeicherung. Leerer MUSE-Stapel und manueller Lauf mit 26 Routen ebenfalls bestanden. Keine echte Anmeldung in dieser Probe.

Nach Merge im nächsten Lauf Startzahl, Zwischenstände, Abschluss und Bild-QC getrennt prüfen. Laufende Aufnahmen nicht doppelt starten.
