---
title: Anzahlungen bei steuerfreien EU-Lieferungen und im Dreiecksgeschaeft (Kz 41/42, ZM) - Fall 19
status: umgesetzt
stand: 2026-12-07
---

# Anzahlungen, Kz 41/42 und ZM (Fall 19)

Vorgabe 07.12.2026: Kennzahl 42 (und 41) erst bei Ausfuehrung der Lieferung bedienen, Anzahlungen und Restzahlung zum
gesamten Nettoentgelt zusammenfuehren, keine doppelte Erfassung in UStVA und ZM. Prinzip: Komplexitaet im Backend -
der Anwender waehlt keinen Steuerschluessel.

## Ablauf

| Beleg | Steuerpruefung | UStVA | ZM |
|---|---|---|---|
| Anzahlungsrechnung (`abrechnung.rechnungsart = anzahlungsrechnung`) | Position als `anzahlung`; das System schlaegt den **freigegebenen Anzahlungsschluessel** der Zuordnung vor (`anzahlung_steuerschluessel`) und prueft, dass dessen Erloeskonto keine Kz 41/42 bedient | nicht in Kz 41/42 (Anzahlungskonto ohne Kennzahl) | abgelehnt |
| Schlussrechnung (`rechnungsart = schlussrechnung`, `anzahlungsrechnungen` = Nummern) | Gesamtentgelt, verrechnete Anzahlungen und Restforderung als Hinweis; Anzahlungsrechnungen muessen existieren, vom selben Kunden stammen und duerfen das Entgelt nicht uebersteigen | Gesamtentgelt in Kz 41/42 im Ausfuehrungszeitraum | Gesamtentgelt, Meldemonat nach `meldemonat` |

Klaerungen statt stiller Zuordnung: Anzahlungsschluessel nicht freigegeben, anderer Schluessel gewaehlt, Erloeskonto
unbekannt oder einer Kz 41/42 zugeordnet (Abweichung an der Position; im Dreiecksgeschaeft sperrt sie die Freigabe).
Die Voranmeldung meldet jede gebuchte Anzahlungsrechnung, die ein Kz-41/42-Erloeskonto beruehrt.

## Meldezeitraum der Kz 42

Kz 42 folgt dem Ausfuehrungsmonat (§ 18b Satz 3 UStG), nicht der Buchungsperiode; die Buchung bleibt im
Rechnungsmonat. Quelle sind die ZM-Nachweise einschliesslich Berichtigungen und Entgeltaenderungen
(`voranmeldung._kz42_dreieck`). Nachbesserung nach der Fachpruefung von PR #490 (23.12.2026):

| Punkt | Umsetzung |
|---|---|
| 1 Ausfuehrungsmonat | Kein starres Fenster mehr. Ein gebuchter Beleg ohne Nachweis steht als Klaerung in jedem Monat, in dem er ausgefuehrt wurde - Lieferscheine der Belegkette (`delivery_to_invoice`), sonst `lieferung.liefertermin` - und in jedem Buchungsmonat, auch ueber den Jahreswechsel. Ohne beides: Klaerung im Buchungsmonat, "nicht bestimmbar". |
| 2 Direktbuchungen | Jede Buchung ohne Beleg auf einem Kz-42-Konto steht einzeln (Buchungsnummer, Betrag); +1.000 und -1.000 heben sich nicht auf. |
| 3 Zeitliche Gueltigkeit | Ob eine Buchungszeile Kz 42 bedient, entscheidet die in ihrer Periode gueltige freigegebene Zuordnung (`kz42_konten`); ein Nachweis zaehlt nur in einem Monat mit Kz-42-Zuordnung. |
| 4 § 18b gegen § 17 | Berichtigung (`zm_belegberichtigungen`) ersetzt Meldemonat und Betrag der urspruenglichen Position; Entgeltaenderung (`zm_entgeltaenderungen`) steht mit eigenem Beleg im Monat der Aenderung. Der Abgleich je Beleg deckt eine als Berichtigung erfasste Minderung auf (Rechnung und Gutschrift weichen ab). |
| 5 Anzahlungen | Anzahlungskonten bedienen keine Kennzahl; Kz 42 nur mit dem Gesamtentgelt der Schlussrechnung im Ausfuehrungsmonat. |
| 6 Sperre | Klaerungen halten Berechnung, Pruefung, Freigabe **und** Uebermittlung auf; die Uebermittlung prueft den Stand erneut. |
| 7 Archiv | Uebermittelte Anmeldungen unveraenderlich (Trigger `vat_return_uebermittelt_fest`); eine Berichtigung ist eine neue Fassung (`version`, `berichtigung_von`, ELSTER Kz 10 = 1). Je Zeitraum hoechstens eine uebermittelte Erstmeldung und je Fassung hoechstens eine uebermittelte Berichtigung; ohne Abweichung keine neue Fassung. |
| 8 Abgleich | `voranmeldung.abgleich` und `GET /vat-return/abgleich?jahr=`: Quartal = Summe der Monate, Jahr = Summe der Quartale, Kz 42 = ZM-Dreieckssumme, dazu der Berichtigungsbedarf je uebermittelter Fassung. |

### Abweichender Meldemonat (Abnahme 23.12.2026, Grenze 2)

Liegt der Meldemonat eines Nachweises ausserhalb der Liefermonate der Belegkette, ist das ein **Klaerungsfall**,
der Berechnung, Freigabe und Uebermittlung im Meldemonat und in den Liefermonaten sperrt. Aufloesen nur durch eine
begruendete Festlegung (`domain_erp.zm_meldemonat_festlegungen`, `app/finance/steuerfindung/meldemonat_festlegung.py`):

1. Antrag (`POST /finance/zusammenfassende-meldung/meldemonat-festlegungen`, `finance_write`) mit Begruendung
   (mind. 10 Zeichen) und Nachweisreferenz; Benutzer-ID und Zeitstempel werden festgehalten.
2. Freigabe (`POST .../{id}/freigeben`, `finance_admin`) durch eine andere Person - Vier-Augen auch als
   Pruefbedingung der Datenbank; wiederholte Freigabe und zweiter Antrag zur selben Fassung: Konflikt.
3. Die Festlegung bestaetigt den Monat des Nachweises; ein anderer Monat verlangt zuerst die Berichtigung des
   Nachweises (§ 18b UStG). Historische Nachweise werden nie ueberschrieben; die Tabelle wird nur fortgeschrieben.
4. Gebunden an Nachweisfassung und Ausfuehrungsmonate zum Antrag: jede spaetere Berichtigung oder Aenderung der
   Belegkette erzeugt den Klaerungsfall neu.
5. Nach Freigabe und nach jeder Bestaetigung oder Berichtigung eines Nachweises legt das System den
   Berichtigungsbedarf uebermittelter Voranmeldungen aller betroffenen Monate und Quartale in den Pruefkorb
   (`ustva_berichtigung`, je Fassung einmal).

Transaktionssicherheit: Berechnung, Freigabe und Uebermittlung nehmen dieselbe transaktionsgebundene Sperre wie jede
ZM-Aenderung und Festlegung; die Uebermittlung prueft unter dieser Sperre und der Zeilensperre der Anmeldung erneut,
eine gleichzeitige zweite Uebermittlung derselben Fassung scheitert an der Eindeutigkeit (409).

## Buchhalterische Verrechnung und E-Rechnung (umgesetzt 07.12.2026)

Beim Buchen der Schlussrechnung (`anzahlung.verrechnung`, eine Quelle fuer Buchung und E-Rechnung):

| Buchung | Soll | Haben |
|---|---|---|
| Gesamtentgelt | Forderung (Debitor) | Erloeskonto Kz 41/42 |
| je verrechnete Anzahlung | Anzahlungskonto (Erloeskonto ihres Schluessels) | Forderung (Debitor) |

Der offene Posten der Schlussrechnung ist die Restforderung. Klaerung statt Buchung: Anzahlungsrechnung nicht
gebucht oder fremder Kunde, mit Umsatzsteuer (steuerpflichtige Anzahlungen sind nicht Teil dieses Schritts),
Anzahlungskonto nicht eindeutig, Anzahlung schon in einer anderen gebuchten Schlussrechnung verrechnet (keine
Doppelbuchung), Anzahlungen ueber dem Rechnungsbetrag. Die Steuermeldung bleibt unveraendert: Kz 41/42 und ZM nur aus
dem Gesamtentgelt der Schlussrechnung.

E-Rechnung der Schlussrechnung: BT-113 = verrechnete Anzahlungen, BT-115 = Bruttobetrag minus BT-113, BG-3 (BT-25/26)
je Anzahlungsrechnung - in UBL und CII, mit den Referenzvalidatoren geprueft (Referenzrechnung `schlussrechnung-k`).

## Grenzen und offene Punkte

* Belegpositionen sind nie negativ; eine Schlussrechnung hat deshalb keine Abzugszeilen.
* Anzahlungsschluessel und Anzahlungskonto legt die Kanzlei in der Zuordnung fest (keine Vorbelegung im
  Kontenrahmen-Entwurf, keine erfundenen Konten).
* Steuerpflichtige Inlandsumsaetze (Mindest-Istversteuerung § 13 Abs. 1 Nr. 1 a Satz 4 UStG) sind nicht Teil dieses
  Schritts.

Code: `app/finance/steuerfindung/anzahlung.py`; Test: `test_anzahlung_kz41_und_zm_erst_mit_der_ausfuehrung`.
