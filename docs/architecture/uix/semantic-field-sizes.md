---
title: Semantische Feldgrößen im VALEO-Maskengenerator
type: reference
audience: [entwickler, product, qa]
owner: Codex
status: in_arbeit
last_reviewed: 2026-12-21
version: 1.0.0
---

# Semantische Feldgrößen

`ScreenFieldDefinition.fieldSize` beschreibt die Darstellungsbreite eines Fachfelds. Der Vertrag begrenzt weder gespeicherte Inhalte noch die fachliche Eingabelänge. Er ersetzt keine `maxLength`- oder Fachvalidierung.

| Größe | Typischer Inhalt | Desktop-Obergrenze |
| --- | --- | ---: |
| `micro` | Kürzel, Einheit | 9 ch einschließlich Bedienreserve |
| `xs` | Positionsnummer, Prozentsatz | 12 ch |
| `sm` | Menge, Preis, Datum | 17 ch |
| `md` | Beleg- oder Kundennummer | 24 ch |
| `lg` | Suchbegriff, Matchcode | 34 ch |
| `xl` | Name, Artikelbezeichnung | 52 ch |
| `wide` | Anschrift, Beschreibung | 82 ch |
| `full` | Bemerkung, Langtext, Tabelle | verfügbare Breite |
| `adaptive` | kontextabhängiger Inhalt | intrinsische Breite |

Die Werte enthalten gegenüber den Forschungswerten eine kleine Bedienreserve für Auswahlpfeile, Kalender-, Such- und Währungselemente. Unter 640 Pixeln gilt für jede Größe die volle verfügbare Breite. Tabellen werden unabhängig von einer fehlerhaften Feldangabe als `full` gerendert.

## Qualitätsvertrag

- Unbekannte Werte blockieren bereits die Compilerfreigabe.
- Der Renderplan erhält `fieldSize` unverändert aus der ScreenDefinition.
- Der UniversalMaskRenderer projiziert die Größe als `data-field-size` und die zentrale CSS-Schicht setzt die Obergrenze.
- Die Breitenklasse verändert keinen Feldwert und fügt keine Eingabelängenbegrenzung hinzu.
- Der Browsernachweis prüft alle neun Größen und den mobilen Vollbreiten-Rückfall.

Eine Migration bestehender ScreenDefinitions ist nicht Bestandteil dieses Pakets. Der Generator kann Größen zunächst ausdrücklich setzen. Eine spätere automatische Ableitung nach Feldtyp benötigt eigene Kalibrierung und Gegenproben, damit beispielsweise eine fachlich lange Belegnummer nicht aufgrund ihres Typs zu schmal wird.
