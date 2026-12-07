---
title: Zusammenfassende Meldung (D3c) - Meldezeitraum, Dreiecksgeschaeft, Berichtigung vs. Entgeltaenderung
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-06
---

# Zusammenfassende Meldung (Wave D3c) - fachliche Entscheidungen

## Entscheidung 06.12.2026: Meldezeitraum

Gepruefte Rechtslage (Nutzerentscheidung nach steuerrechtlicher Pruefung): Fuer den **ersten Abnehmer im
innergemeinschaftlichen Dreiecksgeschaeft** ist der **Ausfuehrungsmonat** massgeblich, das Rechnungsdatum ist
unbeachtlich. Die Zuordnung aus PR #296 bleibt; sie darf nicht auf den Rechnungsmonat umgestellt werden.

| Meldeart | Meldezeitraum | Grundlage |
|---|---|---|
| `lieferung` (ig. Warenlieferung) | Rechnungsmonat, spaetestens der auf die Ausfuehrung folgende Monat | § 18a Abs. 8 Satz 1 UStG |
| `leistung` (sonstige Leistung) | Ausfuehrungsmonat | § 18a Abs. 8 Satz 1 UStG |
| `dreieck` (erster Abnehmer) | Ausfuehrungsmonat | § 18a Abs. 8 Satz 2 i. V. m. Abs. 7 Satz 1 Nr. 4, § 25b Abs. 2 UStG, UStAE 18a.3 |

Umsetzung `app/finance/steuerfindung/zusammenfassende_meldung.py::meldemonat`:

- `ausgefuehrt_am` ist Pflicht. Ein fehlendes Ausfuehrungsdatum wird nie durch das Rechnungsdatum ersetzt.
- Eine Rechnung vor dem Ausfuehrungsmonat einer EU-Lieferung (Voraus- oder Anzahlungsrechnung) ist eine **Klaerung**,
  keine automatische Zuordnung.
- Quartalsmeldung: Der Zeitraum `JJJJ-Qn` fasst die drei Monate zusammen.
- Regressionstests in `tests/test_steuerfindung_beleg.py`: Monatswechsel, Jahreswechsel, verspaetete Rechnung,
  normale Lieferung vs. Dreieck, fehlendes Ausfuehrungsdatum, Vorausrechnung.

Weitere Rechtsgrundlagen: § 18b UStG (UStVA im Ausfuehrungszeitraum), § 14a Abs. 7 UStG (Rechnungsangaben).

## Abgleich mit dem Code (Stand 06.12.2026)

| Punkt | Stand |
|---|---|
| Meldezeitpunkt Ausfuehrung beim Dreieck | erfuellt |
| Kein Rueckfall auf das Rechnungsdatum | erfuellt (Pflichtfeld, Test) |
| Normale Lieferung und Dreieck getrennt | im Meldemonat erfuellt; **die Meldeart `dreieck` wird aber manuell gesetzt**, ohne steuerliche Qualifikation aus der Steuerfindung |
| USt-IdNr. des letzten Abnehmers | als auslaendische EU-USt-IdNr. geprueft; Abgleich mit dem Bestimmungsland fehlt |
| Bemessungsgrundlage netto | erfuellt (Nettobetrag der gebuchten Position) |
| Kein Steuerausweis | erfuellt (Position mit deutscher Steuer wird abgelehnt) |
| UStVA Kz 42, Steuerjournal | **fehlt** - die Steuerfindung kennt keine Dreieckskategorie |
| Rechnungshinweise § 14a Abs. 7 | **fehlt** |
| Berichtigung vs. Entgeltaenderung | getrennt (07.12.2026): Berichtigung als Version im urspruenglichen Zeitraum mit Monatsfrist ab Erkennen; Entgeltaenderung aus gebuchter Gutschrift im Zeitraum der Aenderung, negativ zulaessig |

## Folgewave D3e: Dreiecksgeschaeft in der zentralen Steuerfindung

Vorgabe 06.12.2026: Abgangsland, Bestimmungsland und Partnerland reichen fuer § 25b UStG nicht aus. Das Dreiecks-
geschaeft wird eine eigene Steuerfallkategorie der bestehenden Engine (keine zweite Steuerfindung). Die
Steuerentscheidung ist die einzige Quelle fuer Buchung, Steuerjournal, ZM, UStVA und Rechnung; die ZM-Meldeart
`dreieck` folgt aus ihr.

Benoetigte Sachverhaltsdaten (heute nicht im `Steuerfall`): Rolle und tatsaechlich verwendete USt-IdNrn. aller
Beteiligten (Land der USt-IdNr. statt Partnerland), Verknuepfung Einkauf/Verkauf ueber dieselbe Ware, unmittelbarer
Warenfluss, Transportveranlasser, Zuordnung der bewegten Lieferung, Ansaessigkeit des mittleren Unternehmers.
Fehlende Angaben gelten nie als erfuellt: Ergebnis ist dann eine Klaerung.

Rollen: erster Lieferer (regulaere ig. Lieferung), erster Abnehmer Einkauf (Erwerb gilt als besteuert, § 25b Abs. 3 -
keine doppelte Erwerbsteuer), erster Abnehmer Verkauf (Kz 42, ZM Dreieck, kein Steuerausweis), letzter Abnehmer im
Inland (Steuerschuld § 25b Abs. 2, Kz 69, Vorsteuer Kz 66 nur bei Berechtigung).

Rechnungsfreigabe: Pflichthinweise "Innergemeinschaftliches Dreiecksgeschaeft nach § 25b UStG" und
"Steuerschuldnerschaft des Leistungsempfaengers", USt-IdNrn. des ersten und letzten Abnehmers; ohne sie keine
endgueltige Freigabe (EuGH C-247/21 vom 08.12.2022, BFH XI R 35/22 vom 17.07.2024: keine rueckwirkende Heilung).
EN-16931-Abbildung fuer XRechnung/ZUGFeRD mit Validierungstests.

Entgeltaenderungen (§ 17, § 18a Abs. 7a/10 UStG, UStAE 18a.4/18a.5): nachtraegliche Aenderung im Meldezeitraum der
Aenderung, negative Summen zulaessig, Saldierung je USt-IdNr. und Meldeart; urspruengliche Fehler als versionierte
Berichtigung des urspruenglichen Zeitraums, Frist ein Monat ab Erkennen.

Kennzahlen und Kategorien werden ueber `steuerzuordnungen` als Entwurf gefuehrt und fachlich freigegeben - keine
produktive Aktivierung ohne Freigabe.

## Entgeltaenderung und Berichtigung (umgesetzt 07.12.2026)

Zwei getrennte Ereignisarten, zwei getrennte, unveraenderliche Tabellen:

| | A. Entgeltaenderung (§ 17 UStG, UStAE 18a.4) | B. Berichtigung (§ 18a Abs. 10 UStG, UStAE 18a.5) |
|---|---|---|
| Anlass | Bonus, Rabatt, Skonto, Preisnachlass nach der Lieferung | urspruenglich falsche oder fehlende Angaben |
| Quelle | gebuchte Gutschriftposition (`sales_credit_memo`), verknuepft mit der bestaetigten Rechnungsposition | Bearbeiter mit Nachweisreferenz |
| Meldezeitraum | Monat des Gutschriftdatums (Zeitraum der Aenderung) | urspruenglicher Meldezeitraum |
| Betrag | Differenz, negativ; Zeilensumme darf negativ werden | ersetzende Gesamtangabe der Position (Version) |
| USt-IdNr./Meldeart | aus der urspruenglichen Meldung (zuletzt berichtigte Fassung) | neu angegeben |
| Speicher | `domain_erp.zm_entgeltaenderungen` (eine Zeile je Gutschriftposition) | `domain_erp.zm_belegberichtigungen` (Version je Position, `erkannt_am`) |
| Frist | - | ein Monat ab `erkannt_am`; Ergebnis meldet `frist_bis` und `frist_versaeumt` |

Klaerungen statt stiller Zuordnung: Gutschrift ohne Rechnungsbezug, Rechnungsposition nicht fuer die ZM bestaetigt,
Gutschrift mit deutscher Steuer, Minderungen ueber das gemeldete Entgelt hinaus (Rueckgaengigmachung oder Berichtigung
pruefen), Gutschriftdatum vor dem urspruenglichen Meldezeitraum. Saldierung je USt-IdNr. und Meldeart geschieht in der
Vorschau und im Meldestand; der Meldestand des urspruenglichen Zeitraums bleibt durch eine Entgeltaenderung
unveraendert. Die UStVA erfasst die Minderung ueber die Buchung der Gutschrift im Steuerjournal (keine zweite
Rechnung). Weg: `POST /finance/zusammenfassende-meldung/entgeltaenderungen`. Test:
`test_zm_entgeltaenderung_im_zeitraum_der_aenderung_und_berichtigung_im_ursprung`.

## Randfaelle nach dem Review vom 07.12.2026

| Punkt | Umsetzung |
|---|---|
| Nur Minderungen | Nachberechnung (Preisaufschlag) als **positive** Differenz: gebuchte Verkaufsrechnungsposition mit ausdruecklichem `bezug_position_id`; sie zaehlt nie zugleich als Lieferung (beide Richtungen gesperrt) |
| Belegdatum = Aenderungszeitpunkt | `geaendert_am` (z. B. Skontozahlung, Bonusvereinbarung) bestimmt den Meldemonat, das Belegdatum wird daneben festgehalten (`belegdatum`). Spaeter als der Beleg nur, wenn bereits eingetreten; nie vor dem urspruenglichen Meldezeitraum |
| Berichtigungsfrist | `erkannt_am` Pflicht fuer neue Berichtigungen, sonst begruendete `frist_ausnahme`; Fristende nach § 108 Abs. 3 AO (`app/core/fristen.py`: Wochenende, bundeseinheitliche und landesrechtliche Feiertage am Sitz des BZSt, NW). Altsaetze unveraendert |
| Berichtigung nach Entgeltaenderung | Entgeltaenderungen folgen in der Vorschau der zuletzt berichtigten USt-IdNr./Meldeart ihrer Ursprungsposition; die Berichtigung nennt die betroffenen `folgezeitraeume`, dort ist ein neuer Meldestand faellig. Gespeicherte Meldestaende bleiben unveraendert. Eine Berichtigung unter den Saldo der Minderungen wird abgelehnt |

Die anfaengliche Annahme "Feiertage am Sitz des BZSt (NW)" ist durch die Entscheidung unten ersetzt.

## Fristen und Uebermittlung (Entscheidung 07.12.2026 nach Wettbewerbsvergleich)

Vergleich mit Lexware (Steuerkalender ohne Landesfeiertage), ADDISON und DATEV (regionale Feiertage konfigurierbar):

| Regel | Umsetzung |
|---|---|
| Standardfrist | Monatsfrist § 108 AO, Wochenenden und **bundeseinheitliche** Feiertage (konservativ: nie zu spaet) |
| Regionale Feiertage | nur mit fachlich freigegebener Behoerdenzuordnung `domain_erp.fristen_kalender` (Land, gueltig ab, Begruendung, Freigebende), unveraenderlich, juengere Freigabe ersetzt aeltere |
| Kein Behoerdensitz im Code | keine Annahme Bonn/Saarlouis; ohne Freigabe bundesweit |
| Wiedervorlage | standardmaessig 7 Tage vor Fristende, je Freigabe einstellbar (0-28) |
| Historisierung | jede Berichtigung speichert `frist_bis` und `fristregel` (Land, Regelversion, Kalenderfreigabe) |
| Nullsummen | intern vollstaendig erhalten (Vorschau, Meldestand) |
| Erst-/Berichtigungsmeldung | Meldestand Version 1 = Erstmeldung, jede Folgeversion = Berichtigung |
| Export (`GET .../meldestaende/{id}/export`) | Erstmeldung ohne Nullbetraege; Berichtigung mit allen Zeilen, falsch gemeldete USt-IdNr./Meldeart der Vorversion mit 0, die zutreffende mit dem Gesamtbetrag (ELSTER-Hilfe ZM) |

Offen: Abgleich der Exportregeln mit der jeweils geltenden BZSt-Schnittstellenbeschreibung vor dem produktiven
Versand; ein XML-/ELSTER-Format erzeugt VALEO noch nicht.
