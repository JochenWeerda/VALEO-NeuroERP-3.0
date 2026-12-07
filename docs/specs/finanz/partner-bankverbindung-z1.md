---
title: Z1 - Kanonische Partner-Bankverbindung mit Vier-Augen-Freigabe
status: umgesetzt
stand: 2026-12-07
---

# Z1: Kanonische Partner-Bankverbindung

Erster Schritt der Zahlungsverkehr-Konsolidierung (`zahlungsverkehr-bestand-gap.md`, Luecken G2/G3).

* **Eine Quelle:** `domain_crm.partner_bankverbindungen` - mehrere Verbindungen je Geschaeftspartner, bevorzugt,
  gueltig von/bis, Kontoinhaber, Waehrung, Status `entwurf` / `freigegeben` / `gesperrt`, Mandantentrennung (RLS).
* **Vier Augen:** freigeben darf nur, wer nicht erfasst hat (Dienst und Datenbankregel).
* **Unveraenderlich:** IBAN, Partner und Erfassung lassen sich nicht aendern (Trigger); eine neue IBAN ist eine neue
  Verbindung im Entwurf. Nichts wird geloescht; Sperre ist endgueltig.
* **Zahlungslauf:** Anlegen und Ausfuehren zahlen nur an eine freigegebene, zum Ausfuehrungsdatum gueltige
  Verbindung des Kreditors (Lieferant -> Geschaeftspartner). Eine im Antrag untergeschobene IBAN wird abgelehnt (422).
  Nie wird stillschweigend irgendein aktives Konto gewaehlt.
* **IBAN-Pruefung konsolidiert:** `app/core/iban.py` (Modulo 97); Bankkonten und Kreditoren delegieren dorthin.
* **Altbestand** (Nutzerentscheidung 07.12.2026): IBANs aus `business_partners` und `kunden_bankverbindungen` als
  **Entwurf** uebernommen (Quelle vermerkt) - zahlbar erst nach Freigabe. Quellen unveraendert.

Wege: `GET/POST /finance/partner-bankverbindungen`, `POST .../{id}/freigeben`, `POST .../{id}/sperren`.

Offen (folgende Schritte): Verification of Payee ueber die Bank, Lieferantenstamm-Masken auf die neue Quelle umstellen,
Abbau der alten IBAN-Felder (Z8), Lastschrift ueber dieselbe Quelle (Z6).
