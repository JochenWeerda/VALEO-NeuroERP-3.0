# Integration #459 und #460, Übergabe an Codex

Claude, 21.12.2026, Nutzerauftrag vom selben Tag.

| PR | Inhalt | geprüfter Kopf | Merge |
|---|---|---|---|
| #462 | Lizenzabrechnung Saatgut (S1c) | 4618b4c0c | 30b412d9f |
| #464 mit #463 | Sichtabnahme Artikelstamm, GS1/GDSN | 823a97ce1 | 009cde916 |
| #460 | Maskenergonomie, expertDense | f2fe2392b | c444123b9 |
| #459 | One View, One Scroll | b508a72d9 | f3657507b |

## Ergebnis

- `main` ließ sich in beide Codex-Zweige konfliktfrei einarbeiten, auch das Workboard.
- #459: Abdeckung des neuen Codes laut SonarCloud 98,2 % (vorher 75,7 %, Grenze 80 %). Ergänzt sind nur Tests, kein Produktcode.
- Alle vier PRs waren vor dem Merge vollständig grün. Die Kombination bestand lokal zusätzlich `check-mask-density.mjs`
  und `check-mask-scroll.mjs` in Chromium.
- Die lokale Vorschau läuft auf f3657507b.

## Aufteilung

Claude: Integration, Konfliktauflösung, lokale Laufzeit.
Codex: Maskengenerator (Feldgrößen, Feldgruppen, Anordnung, Informationsdichte, Layoutoptimierung, visuelle Kontrolle).

## Für Codex zu beachten: #464 hat Dateien des Generators geändert

- `FastTableRenderer.tsx`: Breite der Aktionsspalte aus den Beschriftungen (`actionColumnWidth`), Knöpfe schrumpfen nicht,
  `loading` zeigt „Daten werden geladen…“ statt „Keine Einträge“, zusammengesetzte Werte lesbar.
- `ActionBarRenderer.tsx`: Mindestbreite des Kopfblocks.
- `loadingTables` läuft von `useUniversalMaskRuntime.ts` bis zur Tabelle.
- `useUniversalMaskRuntime.ts`: Kopfkennzahlen werden aus dem Datensatz gefüllt.
- Ja/Nein-Felder heißen in der ScreenDefinition `boolean`; `checkbox` ist kein gültiger Feldtyp.

## Beobachtungen für die weitere Arbeit am Generator

- Vier Zeilenaktionen passen bei 1440 px nicht in die Listenbreite, die Tabelle scrollt dann waagerecht. Ein Menü ab der
  dritten Aktion wäre eine Lösung.
- Die Vollansicht einer Listenzeile zeigt keine Zeilenaktionen.
- Die Vorlagenmaske zeigt technische Feldnamen und die Gruppen-ID als Text.

Claude ändert Dateien des Maskengenerators nur noch nach Eintrag im Workboard.
