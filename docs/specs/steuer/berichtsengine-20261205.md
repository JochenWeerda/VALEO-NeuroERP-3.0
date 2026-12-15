---
title: Berichts-Engine - versionierte Auswertungsschemata, BWA-Entwurf Agrarhandel, Import (Wave D4c)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-05
---

# Berichts-Engine (Wave D4c)

Nutzerentscheidung 04.12.2026: Die BWA-Kontenzuordnung ist eine eigene, versionierte und konfigurierbare Zuordnung -
keine ungepruefte Ableitung aus Kontonummern. Architekturvorgabe: `valeo-agrar-architektur.md` (D4c, Odoo-Muster:
Zeilen mit stabilen Codes, Kontenselektoren, Saldo-Bedingungen, Formeln, Drilldown).

## Modell

| Tabelle | Inhalt |
|---|---|
| `berichtsschemata` | Schluessel, Typ (`bwa`, `guv`, `bilanz`, `intern`), Version, Status (entwurf/freigegeben/gesperrt), Gueltigkeit, Quelle, Freigabe |
| `berichtszeilen` | Zeilencode, Bezeichnung, Reihenfolge, Art (`konten`, `formel`, `ueberschrift`), Formel, Vorzeichen, Bezugszeile fuer Prozent |
| `berichtszeilen_selektoren` | Kontenbereich von/bis, Bedingung (`alle`, `soll`, `haben`), Herkunft (`entwurf`, `l3`, `kanzlei`, `manuell`) |
| `berichtslaeufe` | Ergebnis je Lauf mit Schema-Version und Zeitraum - nur Anfuegen (Trigger) |

Alle Tabellen je Mandant mit RLS. Freigegebene Schemata aendern sich nicht; Aenderung = neue Version.

## Rechenregeln (`app/finance/berichtsengine.py`)

- Grundlage: `jahresabschluss.kontensalden` (dieselben Salden wie Bilanz und GuV).
- Kontenzeile = Vorzeichen x Summe (Soll minus Haben) der getroffenen Konten; Erloeszeilen Vorzeichen -1.
- Formeln: `[ZEILE]`-Verweise, `+ - * /`, Klammern, Zahlen; eigener Parser, **kein eval**. Unbekannte Verweise und
  Zyklen sind Schemafehler; Division durch null ergibt keinen Wert.
- Pruefung vor Freigabe und Berechnung: Formeln, Zyklen, Bezugszeilen, Selektoren nur an Kontenzeilen, sich
  ueberschneidende Bereiche verschiedener Zeilen (Doppelzaehlung).
- Laufzeit: ein Konto in zwei Zeilen ist Klaerung; bei BWA/GuV ist jedes Erfolgskonto mit Saldo ohne Zeile Klaerung.
  Abstimmung mit der Summen- und Saldenliste: Summe der Erfolgskonten = zugeordnet + nicht zugeordnet.

## BWA-Entwurf "Agrarhandel"

`BWA_AGRAR_ENTWURF`: neutraler fachlicher Entwurf auf SKR03-Kontenbereichen (Umsatz, Erloesschmaelerungen, sonstige
Erloese, Wareneinsatz, Rohertrag, Kostenarten, Betriebsergebnis, neutrales Ergebnis). **Kein L3-Original, keine
Kanzleivorgabe** - vor der Freigabe zu pruefen. Die Gliederung nach Sparten (Getreide, Oelsaaten, Futtermittel,
Duenger, Pflanzenschutz, Saatgut, Betriebsmittel, Dienstleistungen, Logistik) kommt ueber Dimensionen (D4d).

## Wege

`/api/v1/finance/berichtsschemata`: Liste, `POST /vorlage/bwa-agrar` (Entwurf), `GET /{id}` (mit Pruefung),
`POST /{id}/neue-version`, `POST /{id}/selektoren` (CSV `zeile;konto_von;konto_bis;bedingung`, Herkunft z. B. `l3` -
fuer spaeter bereitgestellte L3-BWA-Zuordnungen), `POST /{id}/freigeben` (Finance-Admin), `GET /{id}/auswertung`,
`POST/GET /{id}/laeufe`. Der Abruf unter `GET /{id}/laeufe/{lauf_id}` liefert den gespeicherten Stand. Entwürfe können als Vorschau berechnet werden. Speichern setzt eine Freigabe und einen vollständig in der Gültigkeit liegenden Zeitraum voraus.

## Rohertragsrechnung (Wave D5)

Nutzerentscheidung 06.12.2026: uebliche Definition - Wareneinsatz = Einkauf + Anfangsbestand - Endbestand,
Rohertrag = Umsatz - Wareneinsatz, Quote = Rohertrag / Umsatz. `app/finance/rohertrag.py` rechnet ueber ein
**Rohertragsprofil** (Berichtsschema Typ `intern`, Zeilen `VK`, `EK`, `BEST`, optional `WE`), Vorlage
`ROHERTRAG_ENTWURF` (SKR03-Bereiche, Entwurf; Bestandsveraenderungen 3960-3969 bewusst nicht im Einkauf).
Anfangs-/Endbestand als Stichtagswerte im Geschaeftsjahr (Saldenvortrag). Mit `WE` (laufende Bestandsfuehrung) zaehlt
der gebuchte Wareneinsatz; die Abweichung zur Formel ist Inventurdifferenz (Klaerung) - keine doppelte
Beruecksichtigung. Je Sparte nur mit laufender Bestandsfuehrung (sonst Klaerung). Weg
`GET /finance/berichtsschemata/{id}/rohertrag?von&bis&sparte`, Vorlage `POST /vorlage/rohertrag-agrar`.

## Offen

Sparten-Dimensionen und Rollenkatalog (D4d), Ueberschrift-/Hierarchie-Darstellung im Frontend (Studio-Maske),
Vorjahresvergleich, Bilanz-Schema ueber den Bilanzausweis (D4b).
