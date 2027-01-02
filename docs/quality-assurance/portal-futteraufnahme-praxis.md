# M4 · Rationsberatung im Portal

Stand 31.12.2026, Codex. Arbeitszweig `codex/m4-futteraufnahme-praxis`, Basis `c52061b`.

## Bedienweg

In der Rationsoptimierung „Neue Ration“ öffnen und die aktuelle Milchviehgruppe wählen. Die drei Vorlagen enthalten Beispielwerte. Körpermasse, Laktationstag, Milchmenge, Inhaltsstoffe und Preis mit dem Betrieb abgleichen. Eine Trockensteherration erfordert einen eigenen Bedarfspfad.

Für eine Voll-TMR ohne weitere Futterquellen die 24-Stunden-Bilanz einschalten. Alle Vorlagen und alle zugehörigen Reste für denselben Zeitraum wiegen. Trockenmasse (TM) von Vorlage und Rest getrennt bestimmen. Bei mehreren Vorlagen den nach Frischmasse gewichteten TM-Gehalt verwenden. Verluste, Tierwechsel und Selektion können die Schätzung verfälschen. Mehrere repräsentative Tage vergleichen.

Synthetisches Rechenbeispiel für 58 Kühe

| Größe | Frischmasse | TM-Gehalt | Trockenmasse |
|---|---:|---:|---:|
| Vorlage | 2.900 kg | 42 % | 1.218 kg |
| Rest | 145 kg | 40 % | 58 kg |
| Differenz | 2.755 kg | | 1.160 kg |

Die Aufnahme beträgt 20 kg TM je Kuh und Tag. Der Frischmasse-Restanteil beträgt 5 %. Beide Werte dienen der Rechenkontrolle. Bei PMR separat gefüttertes Kraftfutter und ggf. Weideaufnahme einbeziehen. Nach einem Systemwechsel die Gesamtaufnahme neu eingeben.

## Prüfkriterien und Schnittstellen

- Die bestehende Gruppen-API liefert die zugänglichen Bestandsgruppen. Bei gewählter Bestandsgruppe vor dem Entwurf die ID und Revision erneut prüfen. Dieser Clientvergleich ersetzt keine atomare serverseitige Versionsprüfung.
- Das Profil an `/optimize/from-profile` erhält bei Messung identische Werte für Ziel und beide TM-Grenzen. Bei abweichendem optimalem Ergebnis über 0,01 kg stoppt die Übernahme. Das betrifft auch mögliche Saisonkorrekturen. Das Eingabefenster von 8 bis 28,5 kg folgt dem Modell und bestätigt keine tierindividuelle Eignung.
- Vorprüfung, harte Grenzen, Mengenbilanz und Leistungsnachweis kontrollieren. Die Ampel trennt fachliche Hinweise von Sperren. Eine Einreichung zur Prüfung ist keine Fütterungsfreigabe. Die Erlösschätzung nutzt Modellmilch in kg. Zielmilch und ECM ersetzen keinen fehlenden Leistungsbeleg.

## Lokale Prüfung und Übergabe

Im Frontend liefen `vitest run src/__tests__/pages/futtermittel poi-` mit 94 bestandenen Tests in zehn Dateien und eine gezielte strikte TypeScript-Prüfung der geänderten Dateien. Der direkte Aufruf von `gfe_requirements` lieferte für ein festes 20-kg-Band dreimal 20 kg. Chromium mit synthetischen API-Antworten zeigte den ersten Schritt bei 1366 und 390 Pixeln. Nach der Korrektur der Navigation betrug die Seitenbreite mobil 390 statt 540 Pixel. Wechsel zu Schritt 2 bestanden.

Offen sind der integrierte Lauf mit Anmeldung und echtem Solver, der Vergleich mit fachlich geprüften Referenzrationen für Frischmelker und Hochleistung sowie die Kontrolle der Mischung im Stall. Vor Freigabe Ist-Aufnahme, limitierende Achse, Strukturversorgung und Futterkosten je Kuh mit der Referenz abgleichen. Für CRM zusätzlich den integrierten Kartenabruf mit simuliertem Ausfall und Wiederholung prüfen.

### Direkter Solver-Test

28 Python-Tests für Bedarfsgrenzen, Ergebnisvertrag, erreichbare Ersatzlösung und Aufnahmeeffekte sowie weitere 59 Tests für Pansenrisiko, Saisonprofile und weiche Ziele bestanden. Drei zusätzliche Aufrufe von `_optimize_internal` mit dem Projektfutterkatalog nutzten eine synthetische Holstein-Gruppe mit 670 kg, Laktationstag 110, zweiter Laktation, 4,1 % Fett und 3,5 % Eiweiß. Die TMR blieb bei 20 kg TM. Kosten, Komponenten und verfügbare Mengen sind betrieblich zu prüfen.

| Milchziel kg/Tag | Modellversorgung kg/Tag | Befund |
|---:|---:|---|
| 28 | 28,6 | Ziel im Modell gedeckt |
| 38 | 35,9 | Eiweiß limitiert, 2,1 kg fehlen |
| 55 | 35,7 | Stresstest, 19,3 kg fehlen |

Alle drei Solver-Läufe meldeten technisch optimal. Nur der erste erreichte das Ziel. Die abweichenden Werte der Ersatzlösungen sind szenariobezogen. Sie sind weder eine Leistungsprognose noch ein betrieblich belegtes Maximum. Die Portaltests mit synthetischen Antworten und diese Python-Aufrufe liefen getrennt.

### Separater CRM-Prüfnachweis am gleichen Stand

Die lokale Chromium-Prüfung mit der echten PoiPreview-Komponente und lokal simulierten Kartenkacheln hat vier Fälle bestanden. Bei 390 und 1366 Pixeln zeigte GeoJSON nach HTTP 503 die Warnung und lud auf Wunsch eine neue Karte. KML funktionierte auf beiden Breiten direkt. Vor der Zustimmung gab es keinen Kachelabruf. West blieb ausgeblendet. In allen vier Aufnahmen waren der Nordpunkt, die Schließen-Schaltfläche und die als Klartext dargestellte Beschreibung sichtbar. Keine aktiven HTML-Elemente im Popup. Der Test nutzte den Maskeninhalt aus dem CRM-Smoke ohne Anmeldung und Launchpad. Die Prüfung der vollständigen Portalnavigation und des externen Dienstes bleibt offen.

## Vergleichsgrundlage

Die sieben [fodjan-Erfahrungsberichte](https://fodjan.com/de/erfahrungsberichte/) zeigen Aufgaben von der Betriebsberatung bis zum Mischwagen. Aus dem [Rationsvergleich](https://fodjan.com/wp-content/uploads/2020/07/Rationsvergleich-1024x653.jpg) und der [mobilen Mengenerfassung](https://fodjan.com/wp-content/uploads/2020/04/App_Ration_DE.png) folgen weitere Prüfpunkte für den direkten Alt-Neu-Vergleich und die Erfassung am Futtertisch. Historische Bilder belegen keinen aktuellen API-Vertrag.

Weitere Grundlagen sind die [fodjan-Schnittstellenübersicht](https://fodjan.com/de/hilfe/schnittstellen-in-fodjan-ueberblick/), [ZIFOwin der LfL](https://www.lfl.bayern.de/mam/cms07/ite/dateien/zifowin_futteroptimierungssystem__anleitung_.pdf), [HYBRIMIN Futter 7](https://hybrimin.com/hybrimin-futter-7/) und die [DLG-Information 01/25](https://www.dlg.org/fileadmin/downloads/Landwirtschaft/Tierhaltung/Futtermittel/Fachinfos/Rinder/DLG_Information_01_25.pdf). Keine externe Anbieter-API angebunden.
