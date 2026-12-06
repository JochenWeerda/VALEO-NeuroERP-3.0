---
title: Innergemeinschaftliches Dreiecksgeschaeft (§ 25b UStG) in der zentralen Steuerfindung (Wave D3e)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-06
---

# Dreiecksgeschaeft (Wave D3e)

Fachliche Vorgabe 06.12.2026: Abgangs-, Bestimmungs- und Partnerland reichen fuer § 25b UStG nicht aus. Das
Dreiecksgeschaeft ist ein eigener, rollenbezogener Steuerfall der bestehenden Steuerfindung (keine zweite Engine).
Die Steuerentscheidung ist die Quelle fuer Buchung, Steuerjournal, UStVA, ZM und Rechnungsfreigabe.

Rechtsgrundlagen: § 3 Abs. 6a und 7, § 3d, § 13a Abs. 1 Nr. 5, § 14a Abs. 7, § 18a, § 18b, § 25b Abs. 1-6 UStG;
UStAE 3.14, 18a.3, 25b.1; EuGH C-247/21 (08.12.2022); BFH XI R 35/22 (17.07.2024); ELSTER UStVA 2026.

## Sachverhalt: Belegbaustein `dreiecksgeschaeft`

Auf Auftrag, Rechnung, Bestellung und Eingangsrechnung (`app/core/belegvertrag.py`):

| Feld | Inhalt |
|---|---|
| `rolle` | erster Abnehmer, letzter Abnehmer, erster Lieferer |
| `ust_id_erster_lieferer`, `ust_id_erster_abnehmer`, `ust_id_letzter_abnehmer` | tatsaechlich verwendete USt-IdNrn. (das Land der USt-IdNr. zaehlt, nicht das Partnerland) |
| `transport_durch` | erster Lieferer, erster Abnehmer als Abnehmer, erster Abnehmer als Lieferer, letzter Abnehmer |
| `unmittelbarer_warenfluss`, `ansaessig_im_bestimmungsland` | Ja/Nein als Auswahl - "nicht beantwortet" ist nie "erfuellt" |
| `gegenbeleg` | Belegnummer des verknuepften Einkaufs/Verkaufs (erster Abnehmer) |

Abgangs- und Bestimmungsland kommen aus dem Baustein `warenbewegung`.

## Pruefung (`app/finance/steuerfindung/dreieck.py`)

Fehlende Angabe = Klaerung ("Sachverhalt unvollstaendig"), verletzte Voraussetzung = Klaerung ("§ 25b nicht
anwendbar - Reihengeschaeft einzeln beurteilen"). Nie eine stille Umklassifizierung.

- drei USt-IdNrn. aus drei verschiedenen EU-Mitgliedstaaten; Warenbewegung zwischen zwei EU-Staaten
- Befoerderung/Versendung durch den ersten Lieferer oder den ersten Abnehmer *als Abnehmer* (Abholung durch den
  letzten Abnehmer oder Transport des ersten Abnehmers als Lieferer: kein Dreiecksgeschaeft)
- unmittelbarer Warenfluss; erster Abnehmer nicht im Bestimmungsland ansaessig
- USt-IdNr. des ersten Abnehmers weder aus Abgangs- noch Bestimmungsland, identisch auf Einkauf und Verkauf
  (Gegenbeleg); USt-IdNr. des letzten Abnehmers aus dem Bestimmungsland

## Steuerfaelle (`kategorien.py`, `engine.py::_dreieck`)

| Rolle / Richtung | Kategorie | Behandlung | UStVA (Zuordnungsentwurf) |
|---|---|---|---|
| erster Lieferer / Verkauf | `EU_INTRA_COMMUNITY_SUPPLY` | regulaere ig. Lieferung | Kz 41 |
| erster Abnehmer / Einkauf | `EU_TRIANGULAR_INTERMEDIARY_PURCHASE` | Erwerb gilt als besteuert (§ 25b Abs. 3), keine Erwerbsteuer | - |
| erster Abnehmer / Verkauf | `EU_TRIANGULAR_INTERMEDIARY_SALE` | nicht steuerbar, Steuerschuldner letzter Abnehmer, ZM `dreieck` | Kz 42 |
| letzter Abnehmer / Einkauf (Inland) | `EU_TRIANGULAR_FINAL_CUSTOMER` | Steuer nach § 25b Abs. 2, Satz nach Ware | Kz 69 (nur Steuer), Kz 66 nur bei Berechtigung |

Die Zuordnungen (Konten, Kennzahlen) stehen als **Entwurf** in `VORLAGE_SKR03` und wirken erst nach fachlicher
Freigabe. Konten legt die Kanzlei fest (keine geratenen Konten).

## Rechnungsfreigabe

Die Freigabe einer Verkaufsrechnung mit `EU_TRIANGULAR_INTERMEDIARY_SALE` sperrt, wenn im Kopf- oder Fusstext fehlt:
"Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG", "Steuerschuldnerschaft des Leistungsempfaengers" oder die
USt-IdNrn. des ersten und letzten Abnehmers - oder wenn die Position Steuer ausweist. Bewusste Ausnahme vom Grundsatz
"Hinweis statt Sperre": eine spaetere Ergaenzung heilt nicht rueckwirkend (EuGH C-247/21, BFH XI R 35/22).

## Zusammenfassende Meldung

Die Meldeart `dreieck` folgt aus der Steuerentscheidung: Die Freigabe haelt `zm_nachweis` mit Meldeart `dreieck` und
der USt-IdNr. des letzten Abnehmers fest; `bestaetigen` lehnt `dreieck` ohne diese Entscheidung ab und ebenso
`lieferung` fuer eine Position mit Dreiecksentscheidung. Meldezeitraum = Ausfuehrungsmonat (siehe
`zusammenfassende-meldung-d3c.md`).

## Tests

`tests/test_steuerfindung_dreieck.py` (Faelle der Vorgabe 1-10, 16-18, 20: gueltiges NL-DE-DK, Transportveranlasser,
Abholung, gleiche Laender, unterschiedliche USt-IdNrn., Ansaessigkeit, fehlende Rechnungshinweise, unvollstaendiger
Sachverhalt, letzter Abnehmer mit und ohne Vorsteuerabzug, keine doppelte Erwerbsbesteuerung, UStVA Kz 42/69/66)
und `tests/test_steuerfindung_beleg.py` (Belegkette mit Gegenbeleg, Rechnungssperre, ZM aus der Entscheidung).

## Offen (eigene Folge-PRs)

- **Entgeltaenderungen** (UStAE 18a.4): nachtraegliche Rabatte/Boni/Aufschlaege im Meldezeitraum der Aenderung,
  negative Summen, getrennt von der Berichtigung urspruenglicher Fehler (18a.5, Frist ein Monat) - Faelle 13-15.
- **Anzahlungsrechnung vor Lieferung** (Fall 19): Die ZM-Zuordnung meldet bei EU-Lieferungen eine Klaerung (#299);
  die Anzahlungsbehandlung in Kz 42 ist noch nicht modelliert.
- **E-Rechnung (EN 16931)**: Abbildung des Dreiecksgeschaefts in XRechnung/ZUGFeRD (Kategorie, Befreiungsgrund) mit
  Validierungstests - fachlich zu klaeren, bevor ein Code gesetzt wird.
- **Laengere Lieferketten und erfasste letzte Abnehmer** (UStAE 25b.1): heute Klaerung, keine Automatik.
- Aufzeichnungspflichten § 25b Abs. 6 ueber die gespeicherte Steuerentscheidung je Position; ein eigener Bericht fehlt.
