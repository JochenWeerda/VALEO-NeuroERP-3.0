---
title: End-to-End-Test der Steuer- und Belegkette (Dreiecksgeschaeft mit Anzahlung)
status: umgesetzt
stand: 2026-12-07
---

# E2E: Einkauf -> Anzahlung -> Streckengeschaeft -> Lieferung -> Schlussrechnung -> KoSIT -> Fibu -> Zahlung -> ZM -> UStVA -> Periodenabschluss

`tests/test_e2e_steuerkette.py` laeuft ueber die echten Dienste in einer zurueckgerollten Pruefstand-Transaktion
(synthetische Partner NL -> DE -> DK, Konten, Betraege):

| Schritt | Pruefung |
|---|---|
| Einkauf (Strecke NL -> DK) | Eingangsrechnung mit Dreiecksbaustein; erst nach freigegebener Ausgangsrechnung endgueltig `EU_TRIANGULAR_INTERMEDIARY_PURCHASE`, gebucht ohne Erwerbsteuer |
| Anzahlung (Oktober) | Anzahlungsrechnung ueber den freigegebenen Anzahlungsschluessel, gebucht auf das Anzahlungskonto, bezahlt (Bank an Forderung) |
| Lieferung | Lieferschein, Ausfuehrung 28.11. |
| Schlussrechnung (Dezember) | Gesamtentgelt 1.000 auf das Kz-42-Erloeskonto, Verrechnung der Anzahlung (Anzahlungskonto an Forderung), offener Posten 700 |
| E-Rechnung | XRechnung mit AE/VATEX-EU-AE, BT-113 (PrepaidAmount), letzter Abnehmer als BT-48; KoSIT-Pruefung und Pruefbericht im Archiv |
| Zahlung | Restforderung 700 (Bank an Forderung) |
| Fibu | Erloes 1.000 nur aus der Schlussrechnung, Anzahlungskonto ausgeglichen, Forderung 0, Bank 1.000 |
| ZM | Dreieck im Ausfuehrungsmonat November, 1.000; Anzahlungszeile abgelehnt; Meldestand Erstmeldung |
| UStVA | Kz 42 im Ausfuehrungsmonat (§ 18b Satz 3 UStG): Oktober 0, November 1.000, Dezember 0, Q4 1.000; keine Steuer. Ohne Ausfuehrungsnachweis, nach Storno oder bei Direktbuchung: Klaerung |
| Periodenabschluss | Oktober gesperrt: eine Zahlung in die Periode wird weder gebucht noch ausgeziffert |

Vom E2E gefundene und behobene Zusammenspielfehler:

* Die kumulierte Mengenpruefung im Dreiecksgeschaeft zaehlte Anzahlungsrechnungen als Teilverkaeufe (Ware wird nicht
  geliefert) - jetzt ausgenommen.
* Die Voranmeldung meldete das Anzahlungskonto als "bebuchtes Erloeskonto ohne Kennzahl" - es ist bewusst ohne
  Kennzahl (Erloeskonto eines freigegebenen Anzahlungsschluessels) und keine Klaerung mehr.
