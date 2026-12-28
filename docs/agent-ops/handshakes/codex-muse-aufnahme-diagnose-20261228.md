---
title: MUSE – Diagnose fehlgeschlagener Aufnahmen
type: reference
audience: [entwickler, agent, qa]
owner: Codex
status: aktiv
last_reviewed: 2026-12-28
version: 1.0.0
description: Eingrenzung von Aufnahmefehlern ohne Masken- oder Zugriffsdaten.
---

# MUSE-Aufnahmediagnose

Lauf [52200763672](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/actions/runs/52200763672) verwarf beide Masken und erzeugte kein Bildartefakt. Die alte Meldung lässt die konkrete Ursache offen.

Der nächste Pilot protokolliert je fehlgeschlagener Maske die Maskenkennung, die Fehlerphase und die Anzahl erfolgreich ausgelieferter synthetischer Antworten. Bei null Antworten zuerst die Zuordnung von Maske und Datenabfrage prüfen. Ist die Antwort angekommen, lässt sich anhand der Phase prüfen, ob der Beleg fehlt, der Bildausschnitt ihn verfehlt oder die Aufnahme scheitert.

Node-Syntaxprüfung sowie zwei Tests der Beispieldaten und ein Stapeltest bestanden. Nach grüner CI den Pilot für POS-Klärfälle und Rechnungsstapel mit Limit zwei und ohne Bild-PR ausführen. Bilder erst nach Sichtprüfung freigeben.
