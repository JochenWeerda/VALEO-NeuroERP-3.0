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
Rechnungsmonat. Quelle sind die ZM-Nachweise einschliesslich Berichtigungen und Entgeltaenderungen. Betraege ohne
Ausfuehrungsnachweis stehen nicht in Kz 42, sondern als Klaerung im Buchungsmonat und im Monat davor. Abweichungen
zwischen Buchung und Nachweis (z. B. Storno) sind ebenfalls Klaerungen.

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
