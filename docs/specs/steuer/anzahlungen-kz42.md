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

## Grenzen und offene Punkte

* Belegpositionen sind nie negativ; eine Schlussrechnung hat deshalb keine Abzugszeilen. Die **Verrechnung des
  Anzahlungskontos mit der Forderung** bei der Schlussrechnung (Buchung) ist ein eigener Schritt und noch nicht
  automatisiert - bis dahin bleibt der Saldo auf dem Anzahlungskonto, die Steuermeldung ist davon unberuehrt.
* Anzahlungsschluessel und Anzahlungskonto legt die Kanzlei in der Zuordnung fest (keine Vorbelegung im
  Kontenrahmen-Entwurf, keine erfundenen Konten).
* Steuerpflichtige Inlandsumsaetze (Mindest-Istversteuerung § 13 Abs. 1 Nr. 1 a Satz 4 UStG) sind nicht Teil dieses
  Schritts.

Code: `app/finance/steuerfindung/anzahlung.py`; Test: `test_anzahlung_kz41_und_zm_erst_mit_der_ausfuehrung`.
