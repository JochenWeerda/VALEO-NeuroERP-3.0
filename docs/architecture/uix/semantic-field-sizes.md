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

## Optionale Ableitung nach PR 467

Im Studio oder in einer kontrollierten Vorschau kann der Aufrufer den bestehenden Compiler so verwenden.

```ts
const plan = compileRenderPlanFromScreenDefinition(schema, {
  ...options,
  featureFlags: { ...options.featureFlags, semanticLayout: true },
})
const proposal = suggestLayout(plan, 1280, 400, { lines: 5 })
```

Der Helfer liegt in `render-plan/layout-optimizer.ts`. Die Breite bezeichnet den verfügbaren Inhaltsbereich, die Höhe den freien Tabellenkörper in Pixeln. Zeilenzahlen werden nach Tabellenschlüssel übergeben. Fehlende Zeilenzahlen bleiben unbekannt. Die Schwellen 768 und 1200 px ergeben ein, zwei oder drei Formularspalten. Die bestehende ScrollPolicy liefert den Besitzer. Auf schmalen Flächen und unter 160 px Resthöhe übernimmt die Seite. Nur die zuständige Tabelle bekommt eine Höhenbegrenzung. Der Vorschlag verwendet die tatsächlich kompilierte Zeilenhöhe inklusive Bedienreserve.

Mit dem Schalter erhalten Kopf- und Tabfelder Größen und bei bekanntem Schlüssel eine Gruppe. Feste Schlüssel statt übersetzter Labels, explizite fieldSize vor Ableitung, keine Änderung von Felddaten oder Tab-Reihenfolge. Der Helfer liest positive numerische maxLength-Metadaten, sofern am Feld vorhanden, sowie einfache Regeln maxLength:40 oder maxLength=40 im Agentenvertrag. Er führt keine Regeln aus. Unbekannte Angaben erzeugen keine neue Validierung. Die Vollbreite von Tabellen im Renderer bleibt verbindlich.

FastFormRenderer zeichnet Größen und data-field-group aus. Gruppenzonen, Spalten, Dichte, Aktionspositionen und Tabellenhöhe sind Empfehlungen für die Vorschau. Nur bereits im Plan erlaubte Aktionen werden ausgewertet. Das bestehende Layout bleibt ohne Schalter erhalten. Kein globaler Rollout. Die Browserfixture nutzt den echten Formularrenderer mit einem vereinfachten Tabellenkörper und simuliertem Schreib- bzw. Lesezustand. Die Kalibrierung vollständiger angemeldeter Belegmasken bleibt offen.
