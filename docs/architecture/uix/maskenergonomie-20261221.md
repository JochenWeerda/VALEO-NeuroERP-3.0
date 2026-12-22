---
title: Funktionale Maskenergonomie für VALEO NeuroERP 3.0
type: reference
owner: Codex
status: aktiv
last_reviewed: 2026-12-21
---

# Forschungsbericht – Funktionale Maskenergonomie für VALEO NeuroERP 3.0

**Empirische Untersuchung von L3-Bildschirmmasken, ergänzt durch SAP Mobile Start und SAP Joule Work**

**Stand:** 21. Dezember 2026
**Untersuchtes Repository:** VALEO-NeuroERP-3.0
**Lokaler Git-Stand:** `99ad371e1`
**Leitprinzip:** Form follows Function
**Auftragsart:** Ausschließlich Recherche und Analyse

---

## 1. Zusammenfassung der wichtigsten Erkenntnisse

Die Untersuchung bestätigt, dass sich aus den vorhandenen L3-Bildschirmaufnahmen konkrete, messbare Ordnungsprinzipien für die Weiterentwicklung des VALEO-Maskengenerators ableiten lassen.

Besonders bemerkenswert ist die hohe geometrische Konsistenz der Eingabefelder und der verwandten Belegmasken.

Gleichzeitig zeigt die Untersuchung von SAP Mobile Start und dessen Weiterentwicklung zu SAP Joule Work einen zweiten wichtigen Ansatz für VALEO. Die Benutzeroberfläche muss sich stärker am aktuellen Arbeitsauftrag, an der Benutzerrolle und am verwendeten Endgerät orientieren.

**Meine zentrale Empfehlung für VALEO lautet daher, drei unterschiedliche Stärken in einer gemeinsamen Maskenarchitektur zu vereinen.**

| Referenz | Zu übernehmendes Prinzip |
|---|---|
| L3 | Informationsdichte und räumliche Gewohnheiten |
| SAP Mobile Start / Joule Work | Aufgabenorientierung, Priorisierung und mobile Bedienung |
| VALEO Meridian | Deklarative Maskengenerierung, Prozessintegration und KI-Unterstützung |

### 1.1 Wichtigste quantitative Ergebnisse

| Merkmal | Ergebnis |
|---|---:|
| Vorgefundene Capture-Verzeichnisse | 8 |
| Vorgefundene PNG-Dateien | 1.022 |
| Zusätzliche Artikelstammdaten-JPGs | 10 |
| Insgesamt untersuchte Bilddateien | 1.032 |
| Pixelidentisch unterschiedliche Bilder | 600 |
| Große Bildschirmaufnahmen nach erster visueller Bereinigung | 303 |
| Automatisch abgrenzbare Arbeitsbereiche | 292 |
| Visuell unterschiedliche Arbeitsbereiche bei mittlerer Toleranz | 107 |
| Vergleichbare Ansichten der geometrischen Detailanalyse | 36 |
| Erkannte feldähnliche Innenflächen | 477 |
| Median der Feldinnenhöhe | 21 px |
| Median des vertikalen Feldrasters | 24 px |
| Median des vertikalen Zwischenraums | 3 px |
| Median der Feldinnenbreite | 73 px |
| Median der sichtbaren Feldbeschriftung | 9 px |
| Median der Tabellenfläche bei sechs Belegansichten | 54,44 % |
| Median der Tabellenfläche bei 13 weiteren tabellarischen Ansichten | 67,10 % |

Die Zahlen beziehen sich auf die lokal untersuchten Bildaufnahmen. Sie sind keine unmittelbar zu übernehmenden CSS-Vorgaben.

### 1.2 Wichtigste architektonische Erkenntnis

VALEO verfügt bereits über einen erheblichen Teil der benötigten technischen Infrastruktur.

Die größte Verbesserung lässt sich voraussichtlich durch folgende Maßnahmen erreichen:

1. Vereinheitlichung der Dichteprofile.
2. Einführung semantischer Feldgrößen.
3. Ergänzung funktionaler Feldgruppen.
4. Verbindliche Layoutregeln je Maskenfamilie.
5. Automatische geometrische Qualitätsprüfungen.
6. Aufgabenorientierte mobile Einstiegsseiten.
7. Deterministische Layoutoptimierung im vorhandenen Schema Compiler.

Ein zusätzlicher konkurrierender Maskengenerator wäre dafür nicht erforderlich.

---

# 2. Tatsächlich untersuchter Screenshot-Bestand

## 2.1 Lokale Inventur

Untersucht wurde rekursiv das Verzeichnis:

`[lokales Bilderverzeichnis]`

Folgende Capture-Verzeichnisse wurden gefunden.

| Verzeichnis | PNG-Dateien |
|---|---:|
| L3-Capture-2026-08-19 | 156 |
| L3-Capture-2026-08-21-delta | 139 |
| L3-Capture-2026-08-21-full-masks | 373 |
| L3-Capture-2026-08-21-nav-drill | 101 |
| L3-Capture-2026-08-21-nav-precise | 37 |
| L3-Capture-2026-08-22-calib | 0 |
| L3-Capture-2026-08-22-dropdown-correct | 107 |
| L3-Capture-2026-08-22-dropdown-leaves | 109 |
| **Gesamt** | **1.022** |

Zusätzlich wurde ein Ordner mit zehn JPG-Aufnahmen zu L3-Artikelstammdaten gefunden und in die Bildinventur sowie OCR-Auswertung einbezogen.

Damit bestätigt sich der dokumentierte PNG-Bestand vom 23. August 2026.

### Wichtige Korrektur der bisherigen Interpretation

Die 373 Dateien im Verzeichnis `full-masks` entsprechen nicht automatisch 373 unabhängigen vollständigen Fachmasken.

Davon besitzen:

- 351 Aufnahmen das Format 1936 × 1048 Pixel.
- 15 Aufnahmen das Format 1300 × 12 Pixel.
- Sieben weitere Aufnahmen unterschiedliche Ausschnittformate.

Zudem enthalten die großen Aufnahmen Wiederholungen, geöffnete Menüs und unterschiedliche Zustände derselben Anwendung.

## 2.2 Bildschirmauflösungen

| Auflösung | Anzahl | Interpretation |
|---|---:|---|
| 1920 × 1080 | 487 | Desktop- beziehungsweise Remote-Desktop-Aufnahmen |
| 1936 × 1048 | 449 | Fensteraufnahmen einschließlich Rahmen |
| 1100 × 380 | 37 | Ausschnitte |
| 1300 × 12 | 15 | Sehr schmale technische Ausschnitte |
| 1536 × 1152 | 10 | Zusätzliche Artikelstammdaten-Aufnahmen |
| 2200 × 1050 | 7 | Abweichendes Aufnahmeformat |
| Sonstige | 27 | Menü-, Detail- und weitere Ausschnittformate |
| **Gesamt** | **1.032** | |

## 2.3 Bereinigung des Datenbestands

| Verarbeitungsschritt | Verbleibende Bilder |
|---|---:|
| Ausgangsbestand | 1.032 |
| Nach Entfernung pixelidentischer Wiederholungen | 600 |
| Davon große Aufnahmen nach zusätzlicher visueller Bereinigung | 303 |
| Weitere unterschiedliche Sonderformate | 86 |
| Insgesamt mittels OCR untersuchte Repräsentanten | 389 |
| Große Aufnahmen mit erkanntem Arbeitsbereich | 292 |
| Visuell unterschiedliche Arbeitsbereiche bei mittlerer Toleranz | 107 |
| Vertiefende OCR mit vergrößerter Darstellung | 49 |
| Einheitlich normalisierte geometrische Vergleichsgruppe | 36 |

Die vollständige Inventur wurde durchgeführt. Die quantitative Detailanalyse ist eine geschichtete, fachlich ausgewählte Vergleichsgruppe innerhalb des Gesamtbestands. Eine statistisch repräsentative Zufallsstichprobe aller tatsächlich existierenden L3-Funktionen lässt sich aus dem Aufnahmebestand nicht ableiten.

## 2.4 Inhaltliche Klassifikation

Folgende Merkmale wurden innerhalb der 107 visuell unterschiedlichen Arbeitsbereiche erkannt.

| Erkennungsmerkmal | Ansichten |
|---|---:|
| Mindestens fünf feldähnliche Flächen | 72 |
| Große zusammenhängende Arbeits- oder Tabellenfläche | 75 |
| Hinweise auf Stammdaten | 25 |
| Hinweise auf Belege und Positionen | 33 |
| Hinweise auf Listen, Filter oder Übersichten | 15 |
| Hinweise auf Auswertungen, Vorschauen oder Berichte | 18 |
| Erkannte Abbrechen-Beschriftung | 7 |

Die Kategorien überschneiden sich. Eine Belegmaske kann gleichzeitig eine Positionstabelle, einen Stammdatenverweis und einen geöffneten Dialog enthalten.

Im größeren Bestand der 292 abgrenzbaren Arbeitsbereiche wurden außerdem zwei Aufnahmen mit erkennbaren Wartehinweisen gefunden.

Eine zuverlässige Gesamtzahl sämtlicher Fehlerdialoge, Ladezustände und eigenständiger Fachmasken konnte nicht bestimmt werden.

---

# 3. Analysemethodik und Messunsicherheit

## 3.1 Eingesetzte Verfahren

Die lokale Untersuchung erfolgte mit:

- Python
- OpenCV 4.10
- NumPy
- Pillow
- Tesseract OCR
- Connected-Component-Analyse
- Grauwert- und Farbhäufigkeitsanalyse
- Vergleich verkleinerter Bildrepräsentationen
- Erkennung wiederkehrender horizontaler und vertikaler Linien
- Auswertung räumlicher Textkoordinaten

Für die OCR war lokal das englische Sprachmodell verfügbar. Die Erkennung deutscher Fachbegriffe wurde durch eine begrenzte Liste fachlicher Begriffe unterstützt.

Personenbezogene Inhalte, Kundenwerte, Belegnummern und konkrete Geschäftsdaten wurden nicht in den Bericht übernommen.

## 3.2 Bereinigung visueller Duplikate

Zunächst wurden pixelidentische Bilder anhand ihres dekodierten Bildinhalts erkannt.

Anschließend wurden verkleinerte Grauwertdarstellungen verglichen. Dadurch konnten geringfügige Unterschiede durch Cursor, Fensterzustände und ähnliche Aufnahmeeffekte reduziert werden.

Für die Arbeitsbereiche wurde zusätzlich eine Sensitivitätsanalyse durchgeführt.

| Toleranz für abweichende Bildpunkte | Unterschiedliche Arbeitsbereiche |
|---|---:|
| 1 % | 151 |
| 2,5 % | 107 |
| 5 % | 81 |

**Statistische Ableitung:** Die Zahl unabhängiger visueller Zustände hängt deutlich vom verwendeten Ähnlichkeitsschwellwert ab.

Die 107 Ansichten stellen eine zweckmäßige mittlere Vergleichsbasis dar. Sie entsprechen keiner nachgewiesenen Anzahl eigenständiger Fachmasken.

## 3.3 Normalisierung der Bildschirmfläche

Erkannt wurden unter anderem:

- Seitliche Remote-Desktop-Ränder.
- Äußere Fensterrahmen.
- Titelleisten.
- Hauptnavigation.
- Ein- und ausgeklappte Symbolleisten.
- Untere Statusleisten.

Für die 36 geometrisch vergleichbaren Ansichten wurde ein gemeinsamer nutzbarer Arbeitsbereich bestimmt.

| Merkmal | Messwert |
|---|---:|
| Bildschirmbreite | 1920 px |
| Bildschirmhöhe | 1080 px |
| Arbeitsbereich beginnt horizontal | 74 px |
| Arbeitsbereich beginnt vertikal | 137 px |
| Arbeitsbereich endet vertikal vor Statusleiste | 1061 px |
| Nutzbare Breite | 1846 px |
| Nutzbare Höhe | 924 px |

Die nachfolgenden relativen Positionsangaben beziehen sich überwiegend auf diesen Arbeitsbereich.

Die Koordinaten wurden nach folgendem Prinzip normalisiert:

\[
x_{rel}=\frac{x-x_0}{W}
\]

\[
y_{rel}=\frac{y-y_0}{H}
\]

\[
A_{rel}=\frac{Breite\cdot Höhe}{W\cdot H}
\]

## 3.4 Vertrauenswürdigkeit

| Merkmal | Vertrauenswürdigkeit |
|---|---|
| Dateianzahl und Bildauflösung | Sehr hoch |
| Pixelidentische Wiederholungen | Sehr hoch |
| Wiederkehrendes vertikales Feldraster | Hoch |
| Geometrie eindeutig abgegrenzter Tabellenflächen | Hoch |
| Feldinnenhöhen | Hoch |
| Position erkannter Fachbeschriftungen | Mittel bis hoch |
| Semantische Beurteilung von Feldbreiten | Mittel |
| Sichtbare Texthöhen | Mittel |
| Tatsächliche Schriftgröße in Punkt | Niedrig |
| Schriftfamilie und Schriftgewicht | Niedrig |
| Tatsächliche Tastaturbelegung | Nur bei sichtbarer Beschriftung |
| Tatsächliches Interaktionsverhalten | Aus Einzelbildern nicht zuverlässig bestimmbar |

Die geometrische Wiederholung ist wesentlich belastbarer als die Interpretation einzelner OCR-Treffer.

---

# 4. Statistische Ergebnisse

## 4.1 Geometrie der Eingabefelder

Erkannt wurden 477 hinreichend rechteckige, überwiegend weiße Innenflächen mit feldtypischer Höhe und Breite.

Die Erkennung verwendete eine Mindestbreite von 28 Pixeln, einen Höhenbereich von 16 bis 25 Pixeln und weitere geometrische Einschränkungen.

Dadurch bleiben beispielsweise sehr kleine Kontrollkästchen, einige farbige Pflichtfelder und große mehrzeilige Eingabebereiche teilweise unberücksichtigt.

| Messgröße in px | n | Minimum | P25 | Median | Mittelwert | P75 | P90 | Maximum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Feldinnenhöhe | 477 | 17 | 21 | 21 | 21,10 | 21 | 21 | 25 |
| Feldinnenbreite | 477 | 28 | 63 | 73 | 88,20 | 86 | 159,8 | 501 |
| Vertikales Raster | 166 | 24 | 24 | 24 | 24,38 | 24 | 25 | 36 |
| Vertikaler Zwischenraum | 166 | 1 | 3 | 3 | 3,34 | 3 | 4 | 15 |
| Abstand Beschriftung zum Feld, je Ansichtsmedian | 18 | 6 | 13,25 | 18 | 23,83 | 30,5 | 47,3 | 59,5 |

Der Abstand zwischen Beschriftung und Feld ist stärker von der Länge der jeweiligen Beschriftung abhängig und entsprechend vorsichtiger zu interpretieren.

## 4.2 Überprüfung auf Übergewichtung feldreicher Masken

Zusätzlich wurden die Medianwerte je Ansicht bestimmt.

| Größe | Ansichten | Median der Ansichtsmediane |
|---|---:|---:|
| Feldinnenhöhe | 33 | 21 px |
| Feldinnenbreite | 33 | 73 px |
| Vertikales Raster | 27 | 24 px |
| Vertikaler Abstand | 27 | 3 px |

Damit bleibt das Ergebnis auch bei einer gleichmäßigeren Gewichtung der einzelnen Ansichten stabil.

## 4.3 Häufigkeit charakteristischer Geometrien

| Muster | Häufigkeit |
|---|---:|
| Exakt 21 px hohe Feldinnenflächen | 450 von 477 |
| Anteil | 94,34 % |
| Exakt 24 px vertikales Raster | 133 von 166 |
| Anteil | 80,12 % |
| Exakt 3 px vertikaler Zwischenraum | 132 von 166 |
| Anteil | 79,52 % |
| Ansichten mit mindestens einer 21-px-Feldinnenfläche | 33 von 33 auswertbaren Feldansichten |

### Statistische Schlussfolgerung

Die Ausgangsanwendung verwendet mit hoher Wahrscheinlichkeit ein weitgehend einheitliches geometrisches Grundraster für einzeilige Eingabefelder.

Die besonders hohe Übereinstimmung der Feldhöhen ist ein belastbarer Hinweis darauf, dass zentrale Größenklassen eine wichtige Voraussetzung für konsistente ERP-Masken sind.

---

# 5. Wiederkehrende räumliche Ordnungsprinzipien

## 5.1 Hauptnavigation und Symbolleisten

In allen 36 normalisierten Vergleichsansichten wurde der Hauptmenüeintrag für die Erfassung an derselben Bildschirmposition erkannt.

| Element | Bildschirmkoordinate |
|---|---|
| Hauptmenüeintrag Erfassung | x = 301 px, y = 35 px |
| Wiederkehrende Symbolbeschriftungen | y ≈ 93 px |
| Untergeordnete Funktionsbeschriftungen | y ≈ 122 px |
| Beginn des Facharbeitsbereichs | y = 137 px |

Die Symbolleiste kann eingeklappt werden. In den untersuchten Aufnahmeformaten beträgt der gewonnene vertikale Arbeitsraum ungefähr 87 bis 88 Pixel.

Das entspricht bei 924 Pixeln Facharbeitsbereich rund 9,5 % zusätzlicher Höhe.

**Empfehlung für VALEO:** Eine einklappbare Funktionsleiste ist insbesondere für Benutzer mit kleinen Notebook-Bildschirmen und für umfangreiche Positionstabellen sinnvoll.

## 5.2 Funktionale Bildschirmzonen

Aus den untersuchten Ansichten ergibt sich folgende abstrahierte Ordnung.

| Bildschirmzone | Wiederkehrende Funktion |
|---|---|
| Oberster Bereich | Navigation und Wechsel des Arbeitsbereichs |
| Oberer Fachbereich | Identifikation, Belegkontext, Geschäftspartner |
| Oberer bis mittlerer Bereich | Detailinformationen und Register |
| Zentraler Bereich | Positionen, Listen oder fachliche Hauptbearbeitung |
| Unterhalb der Haupttabelle | Positionsdetails und Bearbeitungsfelder |
| Unterer Bereich | Summen, Prüfwerte und Abschlussinformationen |
| Links unten | Fachbezogene Aktionen |
| Rechts unten | Abschluss, Beenden oder Abbrechen |
| Unterster Rand | Technischer und organisatorischer Kontext |

Diese Ordnung ist eine empirische Ableitung. Nicht jede Maske enthält sämtliche Zonen.

## 5.3 Filter und Suche

In sieben Ansichten der Detailgruppe wurden explizite Filterbeschriftungen erkannt.

In fünf dieser sieben Ansichten befand sich die erste Filterbeschriftung exakt bei:

- x = 6 px relativ zum Arbeitsbereich
- y = 5 px relativ zum Arbeitsbereich

Damit beginnt die Filterfunktion in diesen Fällen unmittelbar links oben.

Für VALEO ergibt sich daraus eine klare Empfehlung, Arbeitslisten mit einer stabilen, unmittelbar erreichbaren Filterzone auszustatten.

## 5.4 Position von Geschäftspartner und Belegidentität

Die gemessenen Belegmasken zeigen unterschiedliche fachliche Anordnungen.

| Element | Relative Position im Arbeitsbereich |
|---|---|
| Angebotsnummer | Links oben |
| Auftragsdatum | Links oben |
| Kunde im Verkaufs-Lieferschein | Oberer Bereich, etwa 26 % der Breite |
| Lieferant im Einkaufs-Lieferschein | Links oben |
| Lieferant in der Einkaufsrechnung | Links oben |
| Einkaufs-Belegnummer | Rechts oben, etwa 87 % der Breite |
| Einkaufs-Lieferdatum | Rechts oben, etwa 88 % der Breite |

Daraus lässt sich keine universelle Regel ableiten, nach der jede Belegnummer zwingend links oder rechts stehen muss.

Belastbar ist dagegen die Zuordnung zum oberen Identifikationsbereich.

**Empfehlung:** Für VALEO sollte innerhalb einer Belegfamilie eine einheitliche Identifikationszone definiert werden. Ihre interne Reihenfolge muss den fachlichen Arbeitsablauf berücksichtigen.

---

# 6. Schriftgrößen und Größenverhältnisse

## 6.1 Tatsächlich gemessene sichtbare Texthöhen

Die folgenden Werte stammen aus OCR-Begrenzungsrahmen. Sie beschreiben die sichtbare Höhe der erkannten Schriftzeichen.

| Textelement | Auswertbare Ansichten | Median | Mittelwert | P90 |
|---|---:|---:|---:|---:|
| Hauptnavigation | 36 | 8 px | 8,00 px | 8 px |
| Symbolleistenbeschriftung | 36 | 9 px | 9,83 px | 12 px |
| Feldbeschriftung | 18 | 9 px | 9,53 px | 12 px |
| Erkennbare Titelbegriffe | 8 | 11 px | 11,00 px | 12 px |
| Positionsüberschrift | 7 | 9 px | 9,00 px | 9 px |
| Tabellenüberschrift bei Belegen | 6 | 9 px | 9,00 px | 9 px |
| Untere Aktionsbeschriftungen | 16 | 11 px | 10,50 px | 11,75 px |

## 6.2 Größenverhältnisse

Aus den Medianen ergeben sich folgende Verhältnisse.

| Verhältnis | Ergebnis |
|---|---:|
| Titel zu Feldbeschriftung | 1,22 |
| Aktionsbeschriftung zu Feldbeschriftung | 1,22 |
| Tabellenüberschrift zu Feldbeschriftung | 1,00 |
| Feldinnenhöhe zu sichtbarer Beschriftungshöhe | 2,33 |
| Vertikales Feldraster zu sichtbarer Beschriftungshöhe | 2,67 |

### Interpretation

Die visuelle Hierarchie der untersuchten Desktop-Anwendung entsteht überwiegend durch Anordnung, Gruppierung, Linien und Flächen.

Die Unterschiede der sichtbaren Schrifthöhen fallen vergleichsweise gering aus.

## 6.3 Geschätzte Schriftgrößen

Eine sichtbare Zeichenhöhe von neun Pixeln kann je nach Schriftart und Darstellung beispielsweise zu einer nominalen Schriftgröße von ungefähr 11 bis 13 CSS-Pixeln gehören.

Diese Umrechnung bleibt unsicher, weil folgende Informationen fehlen:

- Verwendete Schriftfamilie.
- Windows-DPI-Einstellung.
- Remote-Desktop-Skalierung.
- Exakte Zeichenformen.
- Skalierung des Aufnahmeprogramms.

Eine belastbare Bestimmung der ursprünglichen Schriftgröße in typografischen Punkten ist deshalb nicht möglich.

## 6.4 Empfohlene Typografie für VALEO

Die folgenden Werte sind vorgeschlagene Ausgangswerte für visuelle Tests.

| Element | Expert Desktop | Standard Desktop | Mobil |
|---|---:|---:|---:|
| Maskentitel | 18 px | 20 px | 20 px |
| Gruppenüberschrift | 14 px | 15 px | 16 px |
| Feldbeschriftung | 12 px | 13 px | 14 px |
| Feldinhalt | 14 px | 14 px | 16 px |
| Tabellenüberschrift | 12 px | 13 px | 14 px |
| Tabelleninhalt | 13 px | 14 px | 15–16 px |
| Aktionsbeschriftung | 13 px | 14 px | 16 px |
| Technische Zusatzinformation | 12 px | 12 px | 13 px |

Empfohlen wird eine klare, gut lesbare Sans-Serif-Schrift mit tabellarischen Ziffern für kaufmännische Werte.

Übermäßig große Seitenüberschriften sollten bei häufig verwendeten Erfassungsmasken vermieden werden.

---

# 7. Feldbreiten und Feldhöhen

## 7.1 Wiederkehrende Feldbreiten

Die häufigsten erkannten Feldinnenbreiten waren:

| Breite in px | Anzahl |
|---|---:|
| 73 | 91 |
| 63 | 37 |
| 81 | 20 |
| 82 | 19 |
| 64 | 14 |
| 41 | 13 |
| 55 | 13 |
| 39 | 11 |
| 79 | 11 |
| 71 | 11 |

Die Verteilung zeigt eine deutliche Häufung kurzer und mittlerer Felder.

## 7.2 Fachlich zuordenbare Beispiele

| Feldfunktion | Gemessene Innenbreite | Innenhöhe |
|---|---:|---:|
| Angebotsnummer | 75 px | 23 px |
| Auftragsdatum | 73 px | 21 px |
| Verkaufs-Lieferdatum | 73 px | 21 px |
| Einkaufs-Bestellung Lieferdatum | 70 px | 21 px |
| Einkaufs-Lieferscheinnummer | 70 px | 21 px |
| Einkaufs-Lieferdatum | 70 px | 21 px |
| Einkaufsrechnung Belegnummer | 73 px | 21 px |

Bei den Stammdaten wurden außerdem wiederkehrende Breiten von 207, 229 und 253 Pixeln sowie deutlich längere Felder beobachtet.

Diese Breiten lassen sich nicht für sämtliche Fälle zweifelsfrei einer bestimmten Datenart zuordnen.

## 7.3 Wichtigste funktionale Ableitung

**Die Feldbreite sollte sich nach der erwarteten Darstellung des fachlichen Inhalts richten.**

Ein Feld für eine Mengeneinheit benötigt normalerweise weniger Platz als ein Feld für eine Artikelbezeichnung.

Die bisher verbreitete Aufteilung einer vollständigen Bildschirmbreite in drei oder vier gleich große Formularspalten verschenkt bei zahlreichen kurzen ERP-Feldern Arbeitsfläche.

## 7.4 Empfohlene semantische Feldgrößen für VALEO

| Größenklasse | Typischer Inhalt | Empfohlene Ausgangsbreite |
|---|---|---|
| `micro` | Kürzel, Einheit, Kennzeichen | 5–7 ch |
| `xs` | Positionsnummer, Prozentsatz | 8–10 ch |
| `sm` | Menge, Preis, Datum | 12–15 ch |
| `md` | Belegnummer, Kundennummer | 16–22 ch |
| `lg` | Suchbegriff, Matchcode | 24–32 ch |
| `xl` | Name, Artikelbezeichnung | 35–50 ch |
| `wide` | Anschrift, Beschreibung | 50–80 ch |
| `full` | Bemerkung, Langtext | Verfügbare Breite |
| `adaptive` | Automatisch optimiertes Feld | Inhalts- und kontextabhängig |

`ch` ist eine schriftbezogene CSS-Einheit. Für Datumswähler, Auswahlpfeile, Währungssymbole und Suchschaltflächen muss zusätzlicher Platz eingeplant werden.

Die Feldgrößenklasse darf die tatsächliche fachliche Eingabelänge nicht begrenzen.

Umsetzungsstand 21.12.2026: Der typisierte Generatorvertrag und seine mobile Rückfallregel sind im Paket `M2-SEMANTISCHE-FELDGROESSEN-20261221` umgesetzt. Details und kalibrierte Bedienreserven stehen im [Vertrag semantische Feldgrößen](semantic-field-sizes.md). Eine automatische Migration bestehender Masken ist davon ausdrücklich getrennt.

## 7.5 Vertikale Anordnung

Empfohlen werden folgende Testwerte.

| Merkmal | Expert Desktop | Standard | Touch |
|---|---:|---:|---:|
| Bedienelementhöhe | 30–32 px | 34–36 px | 44–48 px |
| Vertikaler Zwischenraum | 4–6 px | 8 px | 10–12 px |
| Abstand zwischen Gruppen | 12 px | 16 px | 20 px |
| Seitenrand | 12–16 px | 16 px | 16 px |

Das Verhältnis von Feldhöhe zu Abstand sollte zentral gesteuert werden. Individuelle Abstände je Maske erschweren die Gewöhnung und die Wartung.

---

# 8. Tabellen- und Listenproportionen

## 8.1 Vergleich der Belegmasken

Die folgenden Messungen beziehen sich auf die größte eindeutig zuordenbare zusammenhängende Tabelleninnenfläche.

| Belegart | Beginn Y | Breite | Höhe | Anteil Arbeitsfläche |
|---|---:|---:|---:|---:|
| Verkaufsangebot | 113 px | 1837 px | 568 px | 61,2 % |
| Verkaufsauftrag | 113 px | 1837 px | 568 px | 61,2 % |
| Verkaufs-Lieferschein | 251 px | 1837 px | 440 px | 47,4 % |
| Einkaufsbestellung | 231 px | 1839 px | 624 px | 67,3 % |
| Einkaufs-Lieferschein | 272 px | 1837 px | 428 px | 46,1 % |
| Einkaufsrechnung | 278 px | 1845 px | 441 px | 47,7 % |

### Tabellenflächen im Vergleich

```mermaid
xychart-beta
    title "Anteil der Tabellenfläche am Arbeitsbereich"
    x-axis ["VK Angebot", "VK Auftrag", "VK LS", "EK Bestellung", "EK LS", "EK Rechnung"]
    y-axis "Prozent" 0 --> 80
    bar [61.2, 61.2, 47.4, 67.3, 46.1, 47.7]
```

## 8.2 Statistische Auswertung

| Messgröße | n | Min. | P25 | Median | Mittel | P75 | P90 | Max. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tabellenbeginn Y in px | 6 | 113 | 142,5 | 241 | 209,67 | 266,75 | 275 | 278 |
| Tabellenbreite in px | 6 | 1837 | 1837 | 1837 | 1838,67 | 1838,5 | 1842 | 1845 |
| Tabellenhöhe in px | 6 | 428 | 440,25 | 504,5 | 511,5 | 568 | 596 | 624 |
| Tabellenanteil in % | 6 | 46,09 | 47,47 | 54,44 | 55,13 | 61,17 | 64,22 | 67,28 |
| Weitere Tabellensichten in % | 13 | 55,12 | 65,80 | 67,10 | 69,36 | 72,00 | 80,51 | 83,79 |

Die sechs Belegansichten sind fachlich verwandt. Angebot und Auftrag verwenden offensichtlich dieselbe oder eine nahezu identische Layoutstruktur.

Werden diese beiden Ansichten als eine einzige geometrische Vorlage gewertet, sinkt der Median der fünf verbleibenden Tabellenflächen auf 47,70 %.

Das unterstreicht die Notwendigkeit, die statistischen Ergebnisse als Orientierung für verschiedene Maskenvarianten zu verwenden.

## 8.3 Tabellenzeilen und sichtbare Datensätze

In mehreren gefüllten Listen konnten regelmäßige Abstände zwischen den erkannten Textzeilen nachgewiesen werden.

| Ansicht | Erkanntes Textzeilenraster | Erkannte regelmäßig angeordnete Textzeilen |
|---|---:|---:|
| Kontakt- und Kontrollliste | 18 px | 38 |
| Berichts- und Vorschauansicht | 18 px | 22 |
| Waage beziehungsweise Wiegung | 23 px | 32 |

Diese Werte beschreiben erkannte Textzeilen einschließlich möglicherweise vorhandener Überschriften. Sie sind keine sichere Zählung vollständiger Datensätze.

Für zahlreiche Belegaufnahmen waren die Tabellen weitgehend leer. Dort konnte die tatsächliche Datenzeilenhöhe nicht zuverlässig gemessen werden.

## 8.4 Spaltenproportionen

Bei Angebot und Auftrag wurden übereinstimmende vertikale Spaltengrenzen festgestellt.

| Spaltenfunktion | Gemessene Breite |
|---|---:|
| Artikelnummer | ca. 80 px |
| Bezeichnung | ca. 268 px |
| Menge | ca. 64 px |
| Einheit | ca. 39 px |

Damit ist die Bezeichnung in diesen beiden Ansichten ungefähr 4,2-mal so breit wie die Mengenspalte und etwa 6,9-mal so breit wie die Einheitenspalte.

**Dieses Verhältnis ist für den Maskengenerator wesentlich aussagekräftiger als eine Vorgabe mit festen Pixelwerten.**

## 8.5 Empfohlene VALEO-Tabellenregeln

| Datentyp | Breite | Ausrichtung |
|---|---|---|
| Positionsnummer | Sehr schmal | Rechts |
| Artikelnummer | Schmal bis mittel | Links |
| Artikelbezeichnung | Flexibel, bevorzugt breit | Links |
| Menge | Schmal | Rechts |
| Einheit | Sehr schmal | Links |
| Einzelpreis | Schmal bis mittel | Rechts |
| Rabatt | Schmal | Rechts |
| Gesamtbetrag | Mittel | Rechts |
| Datum | Mittel | Einheitlich |
| Status | Inhaltsabhängig | Einheitlich |
| Aktionen | Fest begrenzt | Randbereich |

Die Rechtsausrichtung numerischer Werte ist eine ergonomische Empfehlung. Die vorhandenen Screenshots erlaubten hierzu keine hinreichend umfassende statistische Bestätigung.

Für Geldbeträge und Mengen sollten tabellarische Ziffern verwendet werden.

---

# 9. Regeln je Maskenfamilie

## 9.1 Verkaufsbelege

### Gemessene Tatsachen

Angebot und Auftrag besitzen:

- Identischen Tabellenbeginn.
- Identische Tabellenbreite.
- Identische Tabellenhöhe.
- Übereinstimmende Spaltengrenzen.
- Übereinstimmende Position der Statusbeschriftung.
- Übereinstimmende Position der Summenbeschriftungen.
- Übereinstimmende Position der Beenden-Aktion.

Beim Lieferschein beginnt die Tabelle 138 Pixel tiefer. Der zusätzliche obere Raum wird unter anderem für Liefer- und Geschäftspartnerinformationen verwendet.

Die Verkaufsansicht mit Rechnungsnummer besitzt einen abweichenden Aufbau. Eine identische Positionstabelle konnte dort nicht sicher bestätigt werden.

### Empfehlung

VALEO sollte eine gemeinsame Verkaufsbelegfamilie verwenden.

```mermaid
flowchart TD
    A["Gemeinsame Beleggrundstruktur"]
    A --> B["Verkauf"]
    A --> C["Einkauf"]
    B --> D["Angebot"]
    B --> E["Auftrag"]
    B --> F["Lieferschein"]
    B --> G["Rechnung"]
    C --> H["Bestellung"]
    C --> I["Wareneingang"]
    C --> J["Eingangsrechnung"]
```

Gemeinsam bleiben sollten:

- Identifikationsbereich.
- Geschäftspartnerkontext.
- Positionserfassung.
- Summenbereich.
- Aktionszonen.
- Grundlegende Tastaturnavigation.

Variabel bleiben müssen:

- Lieferanschriften.
- Steuerinformationen.
- Konditionen.
- Chargen.
- Lagerorte.
- Leistungszeitpunkte.
- Versand- und Logistikinformationen.

## 9.2 Einkaufsbelege

Die untersuchten Einkaufsbelege enthalten häufig eine deutliche räumliche Trennung zwischen dem Lieferanten links und den Beleginformationen rechts.

Empfohlen wird eine gemeinsame Einkaufsstruktur mit:

- Lieferantenidentität.
- Eigener und externer Belegnummer.
- Bestell- und Lieferbezug.
- Positionstabelle.
- Mengen- und Preisprüfung.
- Rechnungsabgleich.

## 9.3 Finanzbuchhaltung

Die untersuchten Offene-Posten- und Abrechnungsansichten weisen große tabellarische Arbeitsflächen auf.

In einer Offene-Posten-Ansicht wurden zwei übereinander angeordnete Tabellenbereiche mit 514 und 125 Pixeln Höhe erkannt.

Empfehlung:

- Filterbereich oben.
- Hauptbuchungs- oder Kontrolltabelle zentral.
- Zugeordnete Details darunter.
- Summen und Differenzen dauerhaft sichtbar.
- Einheitliche Dezimalausrichtung.
- Spezifische Tastatursteuerung für Buchungserfassung.

## 9.4 Kunden- und Lieferantenstammdaten

Eine Kundenstammdatenaufnahme enthielt 47 erkannte feldähnliche Flächen. Davon besaßen 44 eine Innenhöhe von 21 Pixeln.

Die Anordnung zeigt mehrere parallele vertikale Feldreihen.

Empfehlung:

- Geschäftspartneridentität dauerhaft sichtbar.
- Adressinformationen zusammenhängend darstellen.
- Ansprechpartner und Kommunikation gruppieren.
- Zahlungsbedingungen, Kreditinformationen und Bankdaten fachlich trennen.
- Selten verwendete Informationen über Register erreichbar machen.

Für einen eigenständigen Lieferantenstamm liegt keine gleichwertig belastbare geometrische Detailmessung vor.

## 9.5 Artikelstammdaten

Neben den PNG-Dateien wurden zehn zusätzliche Artikelstammdaten-JPGs untersucht.

Wiederkehrende fachliche Inhalte betreffen unter anderem:

- Artikelidentität.
- Langtexte.
- Preise.
- Lagerbestand.
- Disposition.
- Vertragsbezüge.
- Verkauf und Einkauf.

Empfehlung für VALEO:

| Gruppe | Beispiele |
|---|---|
| Identität | Artikelnummer, Matchcode, Bezeichnung |
| Klassifikation | Warengruppe, Artikelrolle, Variante |
| Mengen | Basiseinheit, Verkaufseinheit, Umrechnung |
| Einkauf | Lieferant, Einkaufspreis |
| Verkauf | Verkaufspreis, Preisgruppe |
| Lager | Lagerort, Bestand, Mindestbestand |
| Fachinformationen | Futtermittel, Saatgut, PSM, Dünger |
| Historie | Bewegungen, Belege, Preisentwicklung |

Die Artikelidentität sollte beim Registerwechsel erhalten bleiben.

## 9.6 Lager und Logistik

Erkannte Lager- und Inventuransichten kombinieren kurze Identifikationsfelder mit großflächigen Tabellen.

Empfehlung:

- Artikel und Lagerort zuerst.
- Buchungsart und Datum unmittelbar erreichbar.
- Bewegungsmengen im zentralen Arbeitsbereich.
- Scan- und Tastaturbedienung unterstützen.
- Bestandsinformationen dauerhaft sichtbar halten.

## 9.7 Kontrakte

Die untersuchten Kontraktansichten zeigen Filter- und Auswahlbereiche oberhalb breiter Tabellen.

Eine Kontraktansicht erreichte einen Tabellenflächenanteil von rund 67 %.

Empfehlung:

- Vertragspartner.
- Artikel und Qualität.
- Gültigkeitszeitraum.
- Kontraktmenge.
- Abgerufene Menge.
- Restmenge.
- Preisbindung.
- Zugehörige Belege.

Diese Informationen sollten räumlich nach ihrer Bedeutung für den aktuellen Abruf geordnet werden.

## 9.8 Produktion

Die vorhandenen Produktionsaufnahmen deuten auf die Kombination aus Buchungskopf, Artikelbezug, Mengen und tabellarischen Buchungsinformationen hin.

Die Stichprobe reicht für eigenständige belastbare Produktionsproportionen nicht aus.

Empfohlen wird eine getrennte Darstellung von:

- Produktionsauftrag.
- Eingesetzten Rohwaren.
- Soll- und Ist-Mengen.
- Produzierten Artikeln.
- Abweichungen.
- Buchungsabschluss.

## 9.9 Agrarhandel und Warenannahme

Die Waagenansicht ist besonders interessant.

Hier wurde ein Textzeilenraster von 23 Pixeln erkannt. In anderen gefüllten Kontrolllisten lag es bei 18 Pixeln.

Das entspricht einem rechnerischen Unterschied von rund 28 %.

Die Stichprobe besteht allerdings nur aus einer eindeutig auswertbaren Waagenansicht.

Zudem waren F1, F2 und F5 als Funktionshinweise sichtbar. Ihre genaue technische Wirkung kann aus dem Screenshot nicht vollständig abgeleitet werden.

Empfehlung für VALEO:

- Größere Bedienelemente für industrielle Arbeitsplätze.
- Gewicht und Fahrzeugidentifikation prominent darstellen.
- Erst- und Zweitwiegung eindeutig unterscheiden.
- Qualitätsinformationen unmittelbar zuordnen.
- Häufige Aktionen mit großen Touch-Zielen versehen.
- Bestehende Waagen- und Buchungslogik unangetastet lassen.

## 9.10 Listen und Kontrollmasken

Empfehlung:

- Filter links oben.
- Haupttabelle über möglichst große Breite.
- Aktive Zeile eindeutig markieren.
- Details unterhalb oder neben der Auswahl.
- Summen und Trefferzahl sichtbar halten.
- Filterzustand beim Wechsel in Detailansichten erhalten.

## 9.11 Auswertungen und Dialoge

Bei mehreren Dialogaufnahmen wurden OK und Abbrechen nebeneinander erkannt. Dabei befand sich OK links von Abbrechen.

Eine generelle Position sämtlicher Dialoge konnte nicht nachgewiesen werden.

Empfehlung:

- Dialoge auf einen abgegrenzten Arbeitsauftrag beschränken.
- Eingaben vor der Aktion anordnen.
- Eindeutige Hauptaktion verwenden.
- Abbrechen durchgängig verfügbar halten.
- Fokus nach dem Schließen zur Ausgangsposition zurückführen.

---

# 10. Vergleich mit der bestehenden VALEO-Maskenarchitektur

## 10.1 Tatsächlich vorhandene technische Grundlage

Die Untersuchung des lokalen Quellcodes bestätigt folgende bestehende Architektur.

```mermaid
flowchart TD
    A["Meridian Screen Studio"]
    B["ScreenDefinition"]
    C["Schema Compiler"]
    D["RenderPlan"]
    E["UniversalMaskRuntime"]
    F["UniversalMaskRenderer"]
    G["FastFormRenderer"]
    H["FastTableRenderer"]
    I["ActionBarRenderer"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    F --> H
    F --> I
```

Diese Architektur eignet sich grundsätzlich für die Umsetzung der empirisch abgeleiteten Regeln.

## 10.2 Bewertung der bestehenden Komponenten

| Komponente | Vorhandene Fähigkeit | Empfohlene Ergänzung |
|---|---|---|
| Meridian Screen Studio | Definition und Vorschau von Masken | Geometrische Analyse und Optimierungsvorschau |
| Single Mask Builder | Zentraler Maskenvertrag | Erweiterte semantische Layoutregeln |
| ScreenDefinition | Feldtypen, Aktionen, Tabellen, Layout | Größenklassen, Gruppenzuordnung, Layoutpriorität |
| Schema Compiler | Übersetzung in RenderPlan | Deterministische Feldanordnung |
| RenderPlan | Aufbereitete Darstellung | Berechnete Breiten und Gruppenpositionen |
| UniversalMaskRuntime | Laufzeitsteuerung | Bestehende Funktion erhalten |
| UniversalMaskRenderer | Zentrale Darstellung | Erweiterte Zonen- und Dichtesteuerung |
| FastFormRenderer | Felddarstellung | Unterschiedliche Feldbreiten |
| FastTableRenderer | Tabellen, Spaltenpriorität, Größenanpassung | Fachliche Mindest- und Idealbreiten |
| ActionBarRenderer | Aktionsdarstellung | Konsistente Priorisierung je Gerät |
| Generator Readiness Gates | Struktur- und Vertragsprüfung | Ergonomische Prüfungen |
| Visual Audit | Automatisierte Darstellungsprüfung | Geometrische Vergleichsmetriken |

## 10.3 Bereits vorhandene ScreenDefinition-Eigenschaften

Im Schema sind unter anderem vorhanden:

- `preferredMode`
- `mobileMode`
- `density`
- `floorplan`
- `columnNavigation`
- `sectionNavigation`
- `contextRail`
- `tableProfile`
- `summaryPlacement`
- `statusPlacement`
- `stickyHeader`
- `stickyFooter`
- `enterMovesFocus`
- `keyboardShortcut`
- `documentVariant`

Felder besitzen bereits Eigenschaften wie:

- `type`
- `required`
- `readOnly`
- `format`
- `unit`
- `currencyField`
- `renderHint`

Damit ist ein erheblicher Teil der fachlichen Beschreibung verfügbar.

Die wesentliche Lücke liegt in der expliziten geometrischen und funktionalen Zuordnung einzelner Formularfelder.

## 10.4 Bestehende Maskenfamilien

Die Repository-Dokumentation enthält bereits eine systemweite Maskenfamilien-Taxonomie sowie ein Vererbungsmodell für Belegmasken.

Außerdem existieren:

- Variantenbindungen.
- Versionierte Basisdefinitionen.
- Studio-Bearbeitung von Variantenbeschriftungen.
- Gemeinsame Renderpfade.
- Mechanismen zur Unterscheidung von Desktop, Tablet und Mobilgerät.

Die Dokumentation unterscheidet zu Recht zwischen einer vorhandenen Architekturplanung und der tatsächlich abgeschlossenen funktionalen Migration.

Diese Unterscheidung sollte bei jeder weiteren Optimierung erhalten bleiben.

---

## 10.5 Erweiterung der Untersuchung durch SAP Mobile Start

### Aktueller Entwicklungsstand

SAP Mobile Start wurde inzwischen zur **Joule Work Mobile App** weiterentwickelt und umbenannt.

Die Anwendung bildet einen mobilen Einstiegspunkt für Geschäftsprozesse, Anwendungen, Aufgaben und weitere Unternehmensinformationen. [SAP Help Portal](https://help.sap.com/docs/joule-work-mobile/administration-guide-sap-build-work-zone-setup/overview?utm_source=chatgpt.com)

Damit ist für die weitere VALEO-Entwicklung sowohl das ursprüngliche SAP Mobile Start als auch dessen aktuelle Weiterentwicklung relevant.

### Untersuchte öffentliche Bildschirmdarstellungen

- SAP Mobile Start im hellen und dunklen Design.
- SAP Mobile Start Startseite.
- SAP Mobile Start Anwendungsübersicht.
- SAP Mobile Start Aufgabenübersicht.
- SAP Joule Work mit Arbeitsbereichen.
- SAP Joule Work mit dialogorientierter KI-Unterstützung.

Die SAP-Analyse basiert auf öffentlichen Bildvorschauen, offiziellen Präsentationen und SAP-Bildbeschreibungen. Eine vollständige geometrische Pixelvermessung der SAP-Originalaufnahmen war über den verfügbaren Webzugriff nicht möglich.

### A. Aufbau der ursprünglichen SAP-Mobile-Start-Oberfläche

Die untersuchten Darstellungen zeigen eine Gliederung nach:

- Aktuellen Meldungen.
- Überwachungsinformationen.
- Anwendungsvorschlägen.
- Geschäftlichen Aufgaben.
- Anwendungszugriffen.

SAP zeigt in einer offiziellen Präsentation die drei wesentlichen Ansichten Start, Anwendungen und Aufgaben auf nebeneinander dargestellten Smartphones. [assets.dm.ux.sap.com](https://assets.dm.ux.sap.com/webinars/sap-user-groups-k4u/pdfs/230504_a_hitchhikers_guide_to_sap_fiori_ux.pdf?utm_source=chatgpt.com#page=85)

In einer weiteren veröffentlichten Darstellung werden aktuelle Ereignisse oberhalb von Monitoring-Kennzahlen angeordnet. Die Informationsstruktur bleibt im hellen und dunklen Erscheinungsbild erhalten. [SAP News](https://news.sap.com/germany/2021/07/app-mobile-loesungen-intelligentes-unternehmen/?utm_source=chatgpt.com)

### B. Weiterentwicklung zu Joule Work

Besonders relevant ist die von SAP dokumentierte Oberfläche der Version 3.1.

Die beschriebene Bildschirmaufnahme enthält eine untere Navigation mit fünf Bereichen:

1. Start
2. Joule
3. Workspaces
4. Apps
5. To-dos

Im oberen Bereich der Arbeitsbereichsübersicht befinden sich Zugriffe auf Favoriten, zuletzt besuchte Bereiche und letzte Aktivitäten. Zusätzlich lassen sich bevorzugte Arbeitsbereiche oben anheften. [SAP Community](https://community.sap.com/t5/technology-blog-posts-by-sap/sap-ux-q3-2026-update-part-1-ai-joule-mobile-sap-build-work-zone/ba-p/14451534?utm_source=chatgpt.com)

### C. Ableitbare moderne Gestaltungsprinzipien

| SAP-Beobachtung | Übertragbares Prinzip für VALEO |
|---|---|
| Aktuelle Aufgaben auf der Startseite | Arbeitsbedarf unmittelbar anzeigen |
| Monitoring-Karten | Entscheidungsrelevante Kennzahlen priorisieren |
| Favoriten | Persönliche Arbeitswege verkürzen |
| Zuletzt verwendet | Unterbrochene Arbeit wiederaufnehmen |
| Angeheftete Arbeitsbereiche | Individuelle Arbeitsorganisation |
| Untere Navigation | Häufige mobile Funktionen erreichbar halten |
| Eigener KI-Zugang | Assistenz dauerhaft auffindbar machen |
| Aufgabenübersicht | Offene Vorgänge systemübergreifend bündeln |

### D. Wesentlicher Unterschied der Nutzungssituationen

| Eigenschaft | L3 Desktop | SAP Mobile Start / Joule Work |
|---|---|---|
| Primäre Aufgabe | Umfangreiche Datenerfassung | Arbeitsorientierung und Zugriff |
| Informationsdichte | Hoch | Kontextabhängig |
| Navigation | Menü und Symbolleiste | Mobile Hauptnavigation |
| Tabellen | Großflächig | Selektiv und kontextbezogen |
| Bedienung | Maus und Tastatur | Touch und mobile Interaktion |
| Informationspriorisierung | Fachmaske | Aufgaben und aktuelle Ereignisse |
| Personalisierung | Aus Bildern begrenzt beurteilbar | Favoriten und Arbeitsbereiche |
| KI-Unterstützung | Nicht untersucht | Integrierter Zugang |

**Entscheidende Schlussfolgerung für VALEO:** Die Startseite und die eigentliche Fachmaske erfüllen verschiedene Aufgaben. Deshalb sollten sie unterschiedliche Layoutregeln besitzen und dennoch auf derselben technischen Plattform aufbauen.

---

## 10.6 Vorgeschlagene mobile VALEO-Navigation

Für ein mobiles VALEO NeuroERP erscheint folgende Struktur sinnvoll.

| Position | Bereich | Funktion |
|---|---|---|
| 1 | Start | Aktuelle Informationen und Prioritäten |
| 2 | Aufgaben | Offene Vorgänge und Freigaben |
| 3 | Neuro | KI-Assistent und Spracheingabe |
| 4 | Arbeiten | Rollenbezogene Fachanwendungen |
| 5 | Mehr | Suche, Favoriten, Einstellungen |

Die genaue Bezeichnung und Reihenfolge sollten durch Bedienversuche überprüft werden.

### Beispiel für den Außendienst im Landhandel

Eine persönliche Startseite könnte unmittelbar anzeigen:

- Heute anstehende Kundenbesuche.
- Noch offene Angebote.
- Rückrufaufgaben.
- Unbestätigte Aufträge.
- Auslaufende Kontrakte.
- Lieferabweichungen.
- Aktuelle Preisänderungen.

Darunter könnten häufig verwendete Aktionen erscheinen:

- Kunden suchen.
- Auftrag erfassen.
- Angebot erstellen.
- Artikelpreis prüfen.
- Bestand abfragen.
- Besuch dokumentieren.

### Beispiel für Lager und Warenannahme

Eine andere Benutzerrolle erhält eine Startseite mit:

- Wartenden Fahrzeugen.
- Offenen Verwiegungen.
- Fälligen Wareneingängen.
- Qualitätsprüfungen.
- Fehlenden Dokumenten.
- Lagerplatzinformationen.

Im lokalen Repository sind mit `TerminalShell.tsx` und `WarehouseLayout.tsx` bereits entsprechende Ansätze einer vereinfachten unteren Navigation vorhanden.

Die bestehende TerminalShell sieht unter anderem große Touch-Ziele und die Bereiche Start, Eingang, Inventur und Berichte vor.

Diese vorhandenen Komponenten sollten in die weitere Architekturprüfung einbezogen werden.

---

# 11. Erkannte technische Schwachstellen

## 11.1 Inkonsistenz zwischen `expertDense` und `dense`

**Diese vermutete Inkonsistenz wurde im Quellcode bestätigt.**

Das TypeScript-Schema definiert:

```typescript
export type ScreenDensity =
  | 'comfortable'
  | 'compact'
  | 'expertDense'
```

Der UniversalMaskRenderer setzt den Dichtewert unter anderem direkt auf das HTML-Attribut:

```tsx
data-density={plan.shell.density}
```

Die bestehende CSS-Datei definiert hingegen folgende Selektoren:

```css
[data-density="comfortable"]
[data-density="compact"]
[data-density="dense"]
```

Ein Selektor für `expertDense` fehlt in dieser Datei.

### Gegenüberstellung

| Profil | Schema / Compiler | CSS |
|---|---|---|
| Comfortable | `comfortable` | `comfortable` |
| Compact | `compact` | `compact` |
| Expert | `expertDense` | `dense` |

Damit trifft der vorhandene CSS-Selektor `dense` nicht direkt auf ein Element mit `data-density="expertDense"` zu.

### Empfohlene risikoarme Behandlung

Das bestehende Schema sollte zunächst unverändert bleiben.

Als abwärtskompatible Möglichkeit ist ein gemeinsamer CSS-Selektor zu prüfen:

```css
[data-density="expertDense"],
[data-density="dense"] {
  /* Gemeinsame, abgestimmte Design Tokens */
}
```

Vor der Übernahme müssen die tatsächlich verwendeten CSS-Variablen, Vererbungen und Komponenten geprüft werden.

Ein bloßer Alias allein garantiert noch keine veränderte Darstellung. Bei der Quellcodesuche waren die Variablen für Feldhöhe und Feldabstand überwiegend als Definitionen in der Dichte-CSS erkennbar.

## 11.2 Unterschiedliche Tabellenhöhen

Im Schema Compiler sind folgende Standardwerte vorhanden.

| Profil | Compiler | CSS-Token |
|---|---:|---:|
| `comfortable` | 52 px | 44 px |
| `compact` | 44 px | 36 px |
| `expertDense` beziehungsweise `dense` | 36 px | 32 px |

Zusätzlich hebt der Compiler bei vorhandenen, erlaubten Zeilenaktionen die Zeilenhöhe auf mindestens 52 Pixel an.

Diese Sonderbehandlung dient der Aufnahme ausreichend großer Aktionsflächen und muss bei jeder Optimierung erhalten bleiben.

### Bewertung

Die Unterschiede sind eine potenzielle Quelle für Darstellungsabweichungen. Sie belegen noch keinen tatsächlich auftretenden Darstellungsfehler in jeder Maske.

Insbesondere bei virtualisierten Tabellen müssen berechnete und gerenderte Zeilenhöhen übereinstimmen.

Andernfalls können Scrollpositionen, sichtbare Zeilen und die Berechnung des Tabellenbereichs voneinander abweichen.

## 11.3 Gleichmäßige Formularspalten

Die untersuchte Datei `render-utils.ts` enthält für den Desktop unter anderem folgende Rasterlogik:

- Expert Desktop mit drei beziehungsweise vier Spalten.
- Andere Desktopprofile mit zwei beziehungsweise drei Spalten.
- Tablet mit zwei Spalten.
- Mobile mit einer Spalte.

Der FastFormRenderer behandelt Tabellenfelder bereits als Elemente über die gesamte Breite.

Für herkömmliche Felder fehlt in der untersuchten Felddefinition eine vergleichbar differenzierte Breitensteuerung.

Das begrenzt die automatische Umsetzung einer fachlich sinnvollen Informationsdichte.

## 11.4 Fehlende ergonomische Prüfungen

Die bestehenden Generator Readiness Gates prüfen bereits wichtige Eigenschaften wie:

- Schema-Gültigkeit.
- Datenquellen.
- Tabellenbindungen.
- Spaltenvollständigkeit.
- Aktionsklassifizierung.
- Filterbarkeit.
- Sortierbarkeit.
- Workflowdeklaration.
- Testselektoren.

Eine systematische Prüfung der gemessenen Feldproportionen, Bildschirmflächennutzung oder konsistenten Position fachlicher Gruppen ist dort noch nicht erkennbar.

## 11.5 Bereits vorhandene Visual-Audit-Tests

Positiv ist, dass der vorhandene Meridian Visual Audit bereits folgende Auflösungen berücksichtigt:

- 1366 × 768
- 1440 × 900
- 1920 × 1080

Außerdem prüft er unter anderem:

- Dichteattribute.
- Floorplan.
- Tabellenprofil.
- Sichtbarkeit von Aktionen.
- Tatsächliche Zeilenhöhe ausgewählter Tabellen.
- Überlauf des sichtbaren Bereichs.

Diese Tests sind eine geeignete Grundlage für die Erweiterung der ergonomischen Qualitätssicherung.

---

# 12. Empfohlene herstellerneutrale Designregeln

## 12.1 Form follows Function als verbindlicher Generatorgrundsatz

Für alle automatisch erzeugten Masken sollten folgende Fragen beantwortet werden:

1. Was möchte der Benutzer fachlich erledigen?
2. Welche Informationen benötigt er zuerst?
3. Welche Felder bearbeitet er häufig?
4. Welche Informationen gehören unmittelbar zusammen?
5. Welche Daten müssen gleichzeitig sichtbar sein?
6. Welche Funktionen benötigt er nur gelegentlich?
7. Wie wird die Aufgabe abgeschlossen?
8. Welches Eingabegerät verwendet der Benutzer?

Die Anordnung sollte aus diesen Eigenschaften abgeleitet werden.

## 12.2 Ergänzung der ScreenDefinition

Folgender Entwurf beschreibt eine mögliche additive Erweiterung. Es handelt sich um einen Architekturvorschlag, der nicht implementiert wurde.

```typescript
type FieldSizeClass =
  | 'micro'
  | 'xs'
  | 'sm'
  | 'md'
  | 'lg'
  | 'xl'
  | 'wide'
  | 'full'
  | 'adaptive'

type FieldImportance =
  | 'primary'
  | 'secondary'
  | 'supplementary'

interface FieldLayoutDefinition {
  size?: FieldSizeClass
  group?: string
  importance?: FieldImportance
  minWidthCh?: number
  preferredWidthCh?: number
  maxWidthCh?: number
  align?: 'start' | 'end'
  keepWithNext?: boolean
}

interface ScreenFieldDefinition {
  layout?: FieldLayoutDefinition
}
```

Bereits vorhandene Felddefinitionen ohne zusätzliche Eigenschaften würden zunächst ihr bisheriges Verhalten behalten.

Die Erweiterung darf bestehende Pflichtfelder, Sichtbarkeitsregeln, Datenbindungen und technische Feldschlüssel nicht verändern.

## 12.3 Funktionale Feldgruppen

Empfohlene Gruppen für eine Verkaufsrechnung:

| Gruppe | Zugeordnete Informationen |
|---|---|
| Identität | Belegnummer, Belegart, Datum, Status |
| Geschäftspartner | Kundennummer, Name, Anschrift |
| Lieferung | Lieferadresse, Lieferdatum, Versandart |
| Konditionen | Zahlungsbedingung, Skonto, Preisgruppe |
| Steuer | Steuerart, Steuerkennzeichen, Steuerland |
| Positionen | Artikel, Menge, Einheit, Preis |
| Zusammenfassung | Netto, Steuer, Brutto |
| Abschluss | Speichern, Prüfen, Drucken, Freigeben |

Diese Gruppen sollten über einen zentralen Vertrag an den RenderPlan weitergegeben werden.

## 12.4 Automatische Layoutoptimierung

Der vorhandene Schema Compiler sollte um einen deterministischen Optimierungsschritt erweitert werden können.

```mermaid
flowchart TD
    A["Felddefinitionen lesen"]
    B["Datentyp und Fachbedeutung bestimmen"]
    C["Größenklasse berechnen"]
    D["Funktionale Gruppen bilden"]
    E["Verfügbare Breite ermitteln"]
    F["Felder auf Raster verteilen"]
    G["Pflichtfelder und Reihenfolge prüfen"]
    H["RenderPlan erzeugen"]
    I["Geometrische Qualität prüfen"]

    A --> B --> C --> D --> E --> F
    F --> G --> H --> I
```

### Verbindliche Bedingungen

Der Algorithmus sollte:

- Keine Felder entfernen.
- Keine Berechtigungen verändern.
- Keine fachlichen Validierungen verändern.
- Keine Aktionen neu erfinden.
- Keine Pflichtfelder verdecken.
- Keine unkontrollierten Änderungen der Tastaturreihenfolge erzeugen.
- Für identische Eingaben reproduzierbare Ergebnisse liefern.
- Explizite fachliche Vorgaben höher gewichten als automatische Vorschläge.

Ein Sprachmodell kann im Screen Studio Layoutvorschläge erzeugen. Die produktive Darstellung sollte durch validierte, deterministische Regeln erfolgen.

## 12.5 Adaptive Informationsdichte

Empfohlen wird eine Weiterentwicklung der vorhandenen Profile.

| Nutzungssituation | Profil | Schwerpunkt |
|---|---|---|
| Buchhaltung | `expertDense` | Schnelle Massenerfassung |
| Verkauf Innendienst | `expertDense` | Positionen und Tastatur |
| Einkauf | `expertDense` | Vergleich und Prüfung |
| Artikelstamm | `compact` oder `expertDense` | Viele Fachinformationen |
| CRM | `compact` | Übersicht und Beziehungen |
| Außendienst Tablet | `tabletTouch` | Touch und Kontext |
| Außendienst Smartphone | `mobileStack` | Kurze Arbeitsaufträge |
| Waage und Lagerterminal | `tabletTouch` | Große Bedienelemente |
| Geschäftsführung | `comfortable` | Kennzahlen und Entscheidungen |

Hierbei müssen die bereits getrennten Konzepte `ScreenDensity` und `ScreenLayoutMode` erhalten bleiben.

## 12.6 Übertragbare mobile Gestaltungsregeln aus SAP

Für VALEO empfehle ich folgende zusätzliche Prinzipien:

1. Persönliche Startseite nach Benutzerrolle.
2. Offene Aufgaben unmittelbar erreichbar.
3. Favoriten und zuletzt verwendete Fachfunktionen.
4. Unterbrochene Vorgänge wiederaufnehmen.
5. Dauerhaft auffindbarer Zugang zum KI-Assistenten.
6. Direkte Navigation von Kennzahlen zur jeweiligen Fachliste.
7. Mobile Kurzerfassung für häufige Vorgänge.
8. Große Bedienziele für industrielle Geräte.
9. Geschäftliche Freigaben weiterhin über die bestehende Rechte- und Aktionslogik.
10. Einheitliche Fachbegriffe über sämtliche Endgeräte.

## 12.7 Tastaturorientierte ERP-Bedienung

Die folgenden Tastaturregeln sind Empfehlungen. Eine vollständige entsprechende Belegung in L3 wurde nicht nachgewiesen.

| Taste | Vorgeschlagene Funktion |
|---|---|
| Tab | Nächstes Feld |
| Shift + Tab | Vorheriges Feld |
| Enter | Nächstes geeignetes Eingabefeld |
| F4 | Fachliche Auswahl öffnen |
| Strg + S | Speichern |
| Strg + P | Druckfunktion |
| Escape | Aktuellen Dialog oder Auswahl schließen |

Voraussetzungen:

- Mehrzeilige Textfelder behalten ihre erwartete Enter-Funktion.
- Browserfunktionen werden nur bei ausdrücklich definierten Maskenaktionen überschrieben.
- Nicht erlaubte Aktionen bleiben gesperrt.
- Der Fokus darf nicht verloren gehen.
- Destruktive Aktionen benötigen weiterhin ihre vorhandenen Schutzmechanismen.

## 12.8 Neue ergonomische Qualitätsprüfungen

Ergänzend zu den bestehenden Readiness Gates empfehle ich folgende zunächst hinweisende Prüfungen.

| Vorgeschlagene Prüfung | Bewertungsziel |
|---|---|
| `field_width_fit` | Feldbreite passt zum Datentyp |
| `field_alignment` | Zusammengehörige Felder sind ausgerichtet |
| `group_cohesion` | Funktionale Gruppen bleiben zusammen |
| `table_area_ratio` | Haupttabelle erhält ausreichend Raum |
| `visible_row_capacity` | Ausreichend sichtbare Arbeitszeilen |
| `action_zone_consistency` | Wiederkehrende Aktionspositionen |
| `density_token_consistency` | Schema, CSS und Renderer stimmen überein |
| `focus_order_consistency` | Tastaturreihenfolge ist nachvollziehbar |
| `required_field_visibility` | Pflichtfelder bleiben erreichbar |
| `mobile_touch_target` | Ausreichende Größe mobiler Bedienelemente |
| `family_layout_consistency` | Verwandte Masken folgen gemeinsamen Regeln |
| `viewport_overflow` | Kein unbeabsichtigter horizontaler Seitenüberlauf |

Die Prüfungen sollten zunächst als Hinweise ausgegeben werden. Nach Kalibrierung anhand fachlich abgenommener Referenzmasken können ausgewählte Kriterien verbindlich werden.

---

# 13. Priorisierter, regressionsarmer Umsetzungsplan

## Phase 1 – Technische Konsistenz

**Priorität P0 – geringes bis mittleres Risiko**

- Dichteprofile vollständig inventarisieren.
- Verwendung von `expertDense` und `dense` abgleichen.
- Tatsächlich berechnete CSS-Werte im Browser prüfen.
- Zeilenhöhen zwischen Compiler, Renderer und CSS vergleichen.
- Bestehende Visual Audits um Dichteprüfungen erweitern.
- Unterschiedliche Berechtigungen bei Zeilenaktionen testen.

Abnahmekriterium ist die technisch nachvollziehbare Übereinstimmung zwischen vorgesehener und dargestellter Dichte.

## Phase 2 – Semantische Feldgrößen

**Priorität P1 – geringes Risiko bei optionaler Aktivierung**

- Optionale Feldgrößenklassen ergänzen.
- Bestehende Definitionen unverändert rendern lassen.
- Mapping von Datentyp zu Standardbreite entwickeln.
- Vorschau im Screen Studio ergänzen.
- Erste Referenzmasken gezielt aktivieren.

## Phase 3 – Funktionale Gruppen

**Priorität P1 – mittleres Risiko**

- Gruppenmetadaten definieren.
- Anordnung im RenderPlan abbilden.
- Zusammengehörige Felder gemeinsam umbrechen.
- Tastaturreihenfolge mit visueller Reihenfolge abgleichen.
- Bestehende Register und Statuspositionen erhalten.

## Phase 4 – Belegmaskenfamilie

**Priorität P1 – hoher fachlicher Nutzen**

Pilotmasken:

1. Verkaufsangebot.
2. Verkaufsauftrag.
3. Lieferschein.
4. Rechnung.
5. Einkaufsbestellung.
6. Einkaufsrechnung.

Abnahmekriterien:

- Wiedererkennbare Identifikationszone.
- Gemeinsame Positionserfassung.
- Stabile Summenposition.
- Gemeinsame Aktionshierarchie.
- Erhalt variantenspezifischer Fachanforderungen.
- Keine Veränderung der Belegnummernlogik.
- Keine Veränderung von Buchung, Druckstatus oder Freigabe.

## Phase 5 – Mobile Startseite nach SAP-Prinzipien

**Priorität P1 – eigenständig abgrenzbarer Nutzen**

- Rollenbezogenes Startseitenmodell.
- Aufgaben und Wiedervorlagen.
- Favoriten.
- Letzte Aktivitäten.
- KI-Zugang.
- Mobile Kurzerfassung.
- Bestehende Terminalnavigation berücksichtigen.

Pilotrollen:

- Außendienst.
- Vertriebsinnendienst.
- Lager.
- Waage.
- Einkauf.
- Geschäftsführung.

## Phase 6 – Automatische Layoutoptimierung

**Priorität P2 – mittleres bis höheres Risiko**

- Deterministische Optimierungsregeln.
- Bewertung der Flächennutzung.
- Vorschau im Screen Studio.
- Vergleich der bisherigen und vorgeschlagenen Darstellung.
- Übersteuerungsmöglichkeit für fachliche Sonderfälle.
- Versionierung der akzeptierten Layoutentscheidungen.

## Phase 7 – Erweiterte visuelle Abnahme

**Priorität P2 – kontinuierliche Qualitätssicherung**

Empfohlene Testmatrix:

| Bildschirmformat | Zweck |
|---|---|
| 1366 × 768 | Kleines Notebook |
| 1440 × 900 | Standard-Notebook |
| 1920 × 1080 | Büroarbeitsplatz |
| 2560 × 1440 | Großer Arbeitsplatz |
| 1024 × 768 | Tablet beziehungsweise Terminal |
| 390 × 844 | Smartphone |
| 430 × 932 | Großes Smartphone |

Zusätzlich sollten Browserzoom, Textvergrößerung, lange Feldinhalte und unterschiedliche Benutzerrechte geprüft werden.

Als Testdaten sind ausschließlich synthetische oder ausdrücklich freigegebene anonymisierte Datensätze zu verwenden.

---

# 14. Offene Fragen und Grenzen der Untersuchung

Folgende Punkte konnten aus dem erreichbaren Material nicht abschließend bestimmt werden:

1. Die ursprüngliche Windows-DPI-Einstellung.
2. Die exakte Schriftfamilie und Schriftgröße von L3.
3. Die vollständige Tastaturbelegung.
4. Das tatsächliche Verhalten beim Wechsel zwischen Eingabefeldern.
5. Die vollständige Zahl eigenständiger Fachmasken.
6. Die vollständige Unterscheidung sämtlicher Fehler- und Dialogzustände.
7. Die genaue Darstellung aller Pflichtfelder.
8. Die zuverlässige numerische Ausrichtung in sämtlichen Tabellen.
9. Die tatsächliche Laufzeitwirkung der festgestellten CSS-Inkonsistenz.
10. Die vollständige geometrische Vermessung der aktuellen SAP-Mobile-Oberfläche.
11. Die tatsächliche Zeitersparnis durch die vorgeschlagenen Änderungen.

Insbesondere die Verbesserung der Bearbeitungsgeschwindigkeit sollte später mit realen Arbeitsaufträgen geprüft werden.

Geeignete Messgrößen sind:

- Zeit bis zur vollständigen Belegerfassung.
- Anzahl notwendiger Mausklicks.
- Anzahl notwendiger Tastatureingaben.
- Häufigkeit von Fokusverlusten.
- Anzahl notwendiger Scrollbewegungen.
- Fehlerquote.
- Gleichzeitig sichtbare fachlich relevante Informationen.

---

# 15. Maschinenlesbare quantitative Forschungsergebnisse

Der folgende JSON-Block trennt Messwerte, statistische Ableitungen und vorgeschlagene Designregeln.

```json
{
  "research": {
    "project": "VALEO-NeuroERP-3.0",
    "date": "2026-12-21",
    "repository_commit": "99ad371e1",
    "principle": "Form follows Function",
    "mode": "read_only",
    "sources": [
      "L3 local screenshots",
      "VALEO repository",
      "SAP Mobile Start",
      "SAP Joule Work"
    ]
  },
  "inventory": {
    "capture_directories": 8,
    "png_files": 1022,
    "additional_jpg_files": 10,
    "total_images": 1032,
    "full_masks_directory_files": 373,
    "full_masks_large_images": 351,
    "pixel_unique_images": 600,
    "large_visual_representatives": 303,
    "other_visual_representatives": 86,
    "ocr_images": 389,
    "recognized_workspaces": 292,
    "visual_workspace_clusters": {
      "threshold_1_percent": 151,
      "threshold_2_5_percent": 107,
      "threshold_5_percent": 81
    },
    "enhanced_ocr_images": 49,
    "normalized_comparison_views": 36
  },
  "measured": {
    "reference_workspace_px": {
      "screen_width": 1920,
      "screen_height": 1080,
      "offset_x": 74,
      "offset_y": 137,
      "width": 1846,
      "height": 924
    },
    "field_inner_height_px": {
      "n": 477,
      "min": 17,
      "p25": 21,
      "median": 21,
      "mean": 21.1,
      "p75": 21,
      "p90": 21,
      "max": 25,
      "exact_21px_count": 450
    },
    "field_inner_width_px": {
      "n": 477,
      "min": 28,
      "p25": 63,
      "median": 73,
      "mean": 88.2,
      "p75": 86,
      "p90": 159.8,
      "max": 501
    },
    "vertical_field_pitch_px": {
      "n": 166,
      "min": 24,
      "p25": 24,
      "median": 24,
      "mean": 24.38,
      "p75": 24,
      "p90": 25,
      "max": 36
    },
    "vertical_field_gap_px": {
      "n": 166,
      "min": 1,
      "p25": 3,
      "median": 3,
      "mean": 3.34,
      "p75": 3,
      "p90": 4,
      "max": 15
    },
    "visible_text_height_median_px": {
      "navigation": 8,
      "toolbar": 9,
      "field_label": 9,
      "recognized_title": 11,
      "table_header": 9,
      "action_label": 11
    },
    "document_table_area_percent": {
      "n": 6,
      "min": 46.09,
      "p25": 47.47,
      "median": 54.44,
      "mean": 55.13,
      "p75": 61.17,
      "p90": 64.22,
      "max": 67.28,
      "deduplicated_template_median": 47.7
    },
    "other_table_area_percent": {
      "n": 13,
      "min": 55.12,
      "p25": 65.8,
      "median": 67.1,
      "mean": 69.36,
      "p75": 72,
      "p90": 80.51,
      "max": 83.79
    },
    "document_layouts": {
      "sales_quote": {
        "table_y": 113,
        "table_width": 1837,
        "table_height": 568,
        "area_percent": 61.2
      },
      "sales_order": {
        "table_y": 113,
        "table_width": 1837,
        "table_height": 568,
        "area_percent": 61.2
      },
      "sales_delivery": {
        "table_y": 251,
        "table_width": 1837,
        "table_height": 440,
        "area_percent": 47.4
      },
      "purchase_order": {
        "table_y": 231,
        "table_width": 1839,
        "table_height": 624,
        "area_percent": 67.3
      },
      "purchase_delivery": {
        "table_y": 272,
        "table_width": 1837,
        "table_height": 428,
        "area_percent": 46.1
      },
      "purchase_invoice": {
        "table_y": 278,
        "table_width": 1845,
        "table_height": 441,
        "area_percent": 47.7
      },
      "sales_invoice": {
        "table_area_percent": null,
        "reason": "No reliably comparable table detected"
      }
    },
    "observed_text_row_pitch_px": {
      "control_list": 18,
      "report_view": 18,
      "weighing": 23
    }
  },
  "repository_findings": {
    "schema_density_values": [
      "comfortable",
      "compact",
      "expertDense"
    ],
    "css_density_values": [
      "comfortable",
      "compact",
      "dense"
    ],
    "density_selector_mismatch": true,
    "runtime_visual_effect_verified": false,
    "compiler_default_row_height_px": {
      "comfortable": 52,
      "compact": 44,
      "expertDense": 36
    },
    "css_table_row_height_px": {
      "comfortable": 44,
      "compact": 36,
      "dense": 32
    },
    "row_action_minimum_height_px": 52,
    "existing_document_variant_binding": true,
    "existing_visual_audit": true,
    "existing_semantic_field_size_class": false
  },
  "derived_principles": {
    "consistent_vertical_grid": true,
    "shared_quote_order_geometry": true,
    "variable_document_header_height": true,
    "stable_primary_action_zones": true,
    "prefer_functional_groups": true,
    "separate_mobile_entry_and_business_form": true,
    "confidence": {
      "field_height": "high",
      "field_pitch": "high",
      "table_geometry": "high_within_sample",
      "field_semantics": "medium",
      "font_size": "low",
      "keyboard_behavior": "limited"
    }
  },
  "recommended_design_rules": {
    "status": "proposal_not_implemented",
    "field_size_classes": [
      "micro",
      "xs",
      "sm",
      "md",
      "lg",
      "xl",
      "wide",
      "full",
      "adaptive"
    ],
    "desktop_expert": {
      "control_height_px": [30, 32],
      "field_gap_px": [4, 6],
      "group_gap_px": 12,
      "field_label_font_px": 12,
      "field_value_font_px": 14
    },
    "desktop_standard": {
      "control_height_px": [34, 36],
      "field_gap_px": 8,
      "group_gap_px": 16
    },
    "touch": {
      "control_height_px": [44, 48],
      "field_gap_px": [10, 12],
      "group_gap_px": 20,
      "field_value_font_px": 16
    },
    "document_table_target_percent": [45, 70],
    "list_table_target_percent": [60, 85],
    "mobile_navigation": [
      "start",
      "tasks",
      "assistant",
      "workspaces",
      "more"
    ],
    "layout_optimizer": {
      "deterministic": true,
      "optional_activation": true,
      "preserve_existing_defaults": true,
      "preserve_permissions": true,
      "preserve_business_logic": true,
      "preserve_api_contracts": true,
      "preserve_action_runtime": true,
      "preserve_required_fields": true,
      "preserve_focus_order": true
    }
  }
}
```

---

# 16. Quellen und Referenzen

## Lokale VALEO-Dokumentation

Untersucht wurden insbesondere:

- `AGENTS.md`
- `docs/MASKEN.md`
- `docs/design/l3-to-meridian-habit-parity.md`
- `docs/design/valeo-meridian-experience.md`
- `docs/design/l3-full-mask-functional-gap-inventory.md`
- `docs/architecture/uix/universal-mask-runtime-status.md`
- `docs/architecture/uix/maskenfamilien-taxonomie.md`
- `docs/architecture/uix/beleg-maskenfamilie-vererbung.md`
- `docs/adr/adr-056-vendor-neutral-erp-habit-contract.md`

## Lokale Quellcodereferenzen

Unterhalb von `packages/frontend-web` insbesondere:

- `src/components/mask-builder/schema.ts`
- `src/components/mask-builder/render-plan/schema-compiler.ts`
- `src/components/mask-builder/renderers/render-utils.ts`
- `src/components/mask-builder/renderers/FastFormRenderer.tsx`
- `src/components/mask-builder/renderers/FastTableRenderer.tsx`
- `src/components/mask-builder/UniversalMaskRenderer.tsx`
- `src/components/mask-builder/runtime/generatorReadiness.ts`
- `src/features/screen-studio/StudioPreview.tsx`
- `src/features/screen-studio/StudioVariantPresentation.tsx`
- `src/styles/density.css`
- `tests/e2e/meridian-visual-audit.spec.ts`

## Öffentliche SAP-Referenzen mit Bildschirmdarstellungen

- [SAP – Ankündigung der neuen Mobile Experience mit Bildschirmdarstellungen](https://news.sap.com/germany/2021/07/app-mobile-loesungen-intelligentes-unternehmen/)
- [SAP – Mobile Start, Präsentation mit drei iPhone-Ansichten, Seite 85](https://assets.dm.ux.sap.com/webinars/sap-user-groups-k4u/pdfs/230504_a_hitchhikers_guide_to_sap_fiori_ux.pdf#page=85)
- [SAP Mobile Start – User Guide](https://help.sap.com/doc/5be10697c8e64fbe89dad26d5bcd3334/1.12/en-US/b6e1fdb8de2f46d587c3fa0d55a0540c.pdf)
- [SAP Mobile Start – Version 2.0 Release Update](https://community.sap.com/t5/technology-blog-posts-by-sap/sap-mobile-start-v2-0-release-update/ba-p/13871838)
- [SAP – Joule Work Mobile App](https://help.sap.com/docs/joule-work-mobile/administration-guide-sap-build-work-zone-setup/overview)
- [SAP UX Q3/2026 – Joule Work und moderne mobile Arbeitsbereiche](https://community.sap.com/t5/technology-blog-posts-by-sap/sap-ux-q3-2026-update-part-1-ai-joule-mobile-sap-build-work-zone/ba-p/14451534)

---

# 17. Abschließende Architekturentscheidung

Meine Empfehlung für die weitere Entwicklung von VALEO NeuroERP 3.0 ist die konsequente Weiterentwicklung des bestehenden Meridian Single Mask Builders zu einem fachlich gesteuerten, adaptiven Maskengenerator.

Dabei sollten vier Ebenen unterschieden werden:

| Ebene | Aufgabe |
|---|---|
| Fachlichkeit | Welche Informationen und Aktionen benötigt der Benutzer? |
| Semantik | Welche Bedeutung und Priorität besitzen die Informationen? |
| Layout | Welche räumliche Anordnung unterstützt die Aufgabe? |
| Endgerät | Wie werden die Informationen unter den vorhandenen Bedingungen bedient? |

Die technische Architektur sollte weiterhin einer gemeinsamen Definition folgen.

```mermaid
flowchart TD
    A["Fachliche ScreenDefinition"]
    B["Maskenfamilie und Variante"]
    C["Semantische Layoutregeln"]
    D["Schema Compiler und RenderPlan"]
    E["UniversalMaskRuntime"]
    F["Desktop"]
    G["Tablet"]
    H["Smartphone"]
    I["Lager und Waage"]

    A --> B --> C --> D --> E
    E --> F
    E --> G
    E --> H
    E --> I
```

**Die eigentliche Innovation für VALEO besteht darin, dieselbe fachliche Maske automatisch für unterschiedliche Arbeitssituationen optimieren zu können.**

Der Mitarbeiter in der Buchhaltung benötigt eine dichte, tastaturorientierte Arbeitsoberfläche. Der Außendienst benötigt einen schnellen Zugriff auf Kunden, Preise und Aufträge. Der Mitarbeiter an der Waage benötigt große, eindeutig zugeordnete Bedienelemente. Die Geschäftsführung benötigt priorisierte Kennzahlen und Abweichungen.

Alle vier sollten auf denselben fachlichen Definitionen, Berechtigungen und Geschäftsprozessen aufbauen.

---

**Abschlussvermerk:** Die Untersuchung erfolgte ausschließlich lesend am VALEO-Repository und am ursprünglichen Bildbestand. Es wurden keine Änderungen am VALEO-Quellcode, an Datenbanken, Originalscreenshots oder Git-Ständen vorgenommen. Temporäre lokale Analyseprogramme und Auswertungsdateien wurden nach Abschluss entfernt. Die vorgeschlagenen Erweiterungen sind noch nicht implementiert oder durch funktionale Laufzeittests abgenommen.

## 18. One View – One Scroll

[Verbindliche P0-Ergänzung und Designvertrag in PR #459](https://github.com/JochenWeerda/VALEO-NeuroERP-3.0/pull/459).
Kurze Belege wachsen mit der Zahl der Positionen. 150 Positionen dienen als Belastungstest.
Die ursprünglichen Aussagen beziehen sich auf den oben genannten Untersuchungsstand.
[Maschinenlesbare Messwerte und Vorschläge aus Abschnitt 15](maskenergonomie-20261221.json).
