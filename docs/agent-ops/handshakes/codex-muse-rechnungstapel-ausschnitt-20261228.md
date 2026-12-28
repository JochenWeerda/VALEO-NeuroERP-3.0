---
title: MUSE – Bildausschnitt für den Rechnungsstapel
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Auswahl der Rechnungsstapelmaske für die Screenshot-Aufnahme.
---

# MUSE-Bildausschnitt für den Rechnungsstapel

[Pilot 52272122038](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52272122038) lieferte für den Rechnungsstapel zwei synthetische Antworten und scheiterte beim Bildausschnitt. Der Test wählt jetzt den im Frontend ausgewiesenen Maskenbereich. Die Prüfung des sichtbaren Beispielbelegs und die Bildfreigabe bleiben bestehen.

Babel-Parsing und ein isolierter Test der Aufnahmefunktion waren lokal erfolgreich. Nächster Schritt ist der Browserpilot nach CI. POS meldete null Testantworten und bleibt ein eigener Befund.
