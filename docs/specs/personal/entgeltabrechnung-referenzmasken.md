# Entgeltabrechnung: Referenzen fuer Ein- und Ausgabemasken

Stand 01.01.2027. Recherche fuer den Ausbau der Lohnvorschau zur Entgeltabrechnung. Die Angaben sind
umschrieben, kein Gesetzeswortlaut; massgeblich bleiben die verlinkten Quellen.

## Quellen

| Quelle | Gelesen | Ergiebig fuer |
|---|---|---|
| [EBV § 1](https://www.gesetze-im-internet.de/entgbv/__1.html), [§ 2](https://www.gesetze-im-internet.de/entgbv/__2.html) | vollstaendig | Pflichtinhalt der Entgeltbescheinigung (Ausgabe) |
| [Lexware: Mitarbeiter anlegen](https://help.lexware.de/de-form/articles/548461-mitarbeiter-innen-in-lexware-office-lohn-gehalt-korrekt-anlegen) | ja | Ablauf und Gruppen der Stammdatenerfassung |
| [Lexware: Entgelte erfassen](https://help.lexware.de/de-form/articles/12114866-entgelte-in-der-lohnabrechnung-erfassen) | ja | Bewegungsdaten je Monat, Entgeltarten |
| [Frappe HRMS: Salary Slip](https://docs.frappe.io/hr/salary-slip.md), [Salary Structure](https://docs.frappe.io/erpnext/user/manual/en/human-resources/salary-structure) | ja | Gliederung Abrechnung, Komponentenmodell (Open-Source-Referenz) |
| DATEV Lohn und Gehalt (Leseprobe Bildungspartner) | nicht lesbar | - |

Offen zu lesen: Lexware-Checkliste "Anlage von Mitarbeiterdaten" (vollstaendige Feldliste), Frappe Salary
Structure Assignment und Payroll Entry, DATEV-Hilfe zu Lohn und Gehalt, Vorgaben zu Beitragsnachweis und
Lohnsteuer-Anmeldung.

## Ablauf (alle Quellen)

Stammdaten → Bewegungsdaten des Monats → Abrechnung (Vorschau, Pruefung, Abschluss) → Ausgaben
(Entgeltbescheinigung, Journal, Buchung, Meldungen). Lexware und Frappe erfassen die Verguetung brutto;
netto ist nie Eingabe. Aenderungen gelten ab dem laufenden Abrechnungsmonat (Lexware); Einmalbetraege sind
eigene Positionen, nicht Aenderungen der Struktur (Frappe "Additional Salary").

## Eingabe 1: Beschaeftigten-Stammdaten (Reiter)

| Reiter | Felder | Beleg |
|---|---|---|
| Person | Name, Anschrift, Geburtsdatum, Staatsangehoerigkeit | EBV § 1 Abs. 1 Nr. 2, Lexware |
| Beschaeftigung | Beschaeftigtentyp (Angestellt, Minijob, Ausbildung, Geschaeftsfuehrung mit Variante), Beginn, Ende, Taetigkeit, Arbeitszeit, Mehrfachbeschaeftigung, Uebergangsbereich | EBV Nr. 4, 5, 10, 11; Lexware |
| Steuer | Steuer-ID, Steuerklasse (mit Faktor), Kinderfreibetraege, Kirchensteuermerkmal, Frei- und Hinzurechnungsbetraege (Jahr/Monat) | EBV Nr. 7 |
| Sozialversicherung | Versicherungsnummer, Krankenkasse = Einzugsstelle, Beitragsgruppenschluessel, Pflege-Kennziffer (kinderlos / Kinderzahl / Elterneigenschaft), Art der Versicherung | EBV Nr. 3, 8, 9; Lexware |
| Verguetung | Bruttoentgelt bzw. Struktur aus Komponenten (Betrag oder Formel), Zahlweise | Lexware, Frappe |
| Auszahlung | Bankverbindung, Zahlungsart | Frappe (Payment Account) |

Historisierung: jede Aenderung mit Gueltig-ab-Monat (wie `domain_hr.lohn_parameter`), nie Ueberschreiben.

## Eingabe 2: Bewegungsdaten je Monat

- Tage: Steuertage, SV-Tage (EBV Nr. 6), Arbeits-, Fehl- und unbezahlte Tage (Frappe "Payment Days").
- Entgeltpositionen: Entgeltart aus Katalog + Anzahl + Betrag (Lexware). Je Entgeltart fest hinterlegt:
  laufend oder einmalig, Wirkung auf steuerpflichtigen Arbeitslohn, SV-Brutto und Gesamtbrutto
  (EBV § 1 Abs. 2 Nr. 1), Pauschalversteuerung mit Rechtsgrundlage (Nr. 2 d).
- Katalogbeispiele (Lexware): Abfindung, Vorschuss, Urlaubsabgeltung, bAV, Ueberstunden, Praemie,
  Fahrtkostenzuschuss, Zuschlaege Feiertag/Nacht/Sonntag, Firmenwagen, Jobrad, Jobticket, Sachbezug, VWL,
  Kurzarbeit, Pfaendung, Nachzahlung.

## Ausgabe 1: Entgeltbescheinigung (EBV § 1)

1. Kopf: Arbeitgeber, Beschaeftigter, Versicherungsnummer, Beginn/Ende, Abrechnungszeitraum mit Steuer- und SV-Tagen.
2. Merkmale: Steuer (Klasse, Faktor, Kinderfreibetraege, Kirchensteuer, Freibetraege, Steuer-ID) und SV
   (Beitragsgruppe, Einzugsstelle, Pflege-Kennziffer, Uebergangsbereich, Mehrfachbeschaeftigung).
3. Positionen: jede Bezuege- und Abzugsart einzeln, mit laufend/einmalig und Wirkung auf die drei Bruttos.
4. Summen: steuerpflichtiger Arbeitslohn (laufend / sonstige), SV-Brutto (je Zweig, laufend / einmalig),
   Gesamtbrutto, pauschal besteuerte Bezuege je Rechtsgrundlage.
5. Gesetzliche Abzuege: Lohnsteuer, Kirchensteuer, Soli; AN-Beitraege KV, RV, PV, ALV - laufend / einmalig getrennt.
6. Nettoentgelt; AG-Zuschuesse (freiwillige/private KV und PV, berufsstaendische Versorgung).
7. Weitere Bezuege, Abzuege, Verrechnungen, Einbehalte; Auszahlungsbetrag.
8. Kennzeichnung als Bescheinigung nach § 108 Abs. 3 GewO; je Zeitraum in Textform (§ 2), Kirchensteuermerkmal schwaerzbar.

## Ausgabe 2 ff. (noch ohne gelesene Referenz)

Lohnjournal (je Periode, je Beschaeftigtem und Lohnart), Buchungsuebergabe an die FIBU (heute
`build_payroll_closeout`: Journal und DATEV-ASCII), Beitragsnachweis je Einzugsstelle, Lohnsteuer-Anmeldung.
Frappe belegt nur "Salary Register" und die Buchung.

## Abgleich mit VALEO (01.01.2027)

- Vorhanden: Lohnvorschau und Monats-Closeout-Vorschau (`/personal/lohn/berechnung`, `/lohn/closeout-preview`),
  Parameter je Abrechnungsmonat aus `domain_hr.lohn_parameter`.
- Fehlt: Beschaeftigten-Stammdaten fuer Steuer und SV (Steuerklasse und Krankenkasse sind nur Eingabe der
  Vorschau), Entgeltarten-Katalog mit den EBV-Kennzeichen, Bewegungsdaten je Monat, Steuer- und SV-Tage,
  Trennung laufend/einmalig (Voraussetzung fuer Jahres-BBG und Maerzklausel bei Einmalzahlungen),
  Entgeltbescheinigung nach EBV, Lohnjournal, Beitragsnachweis, Lohnsteuer-Anmeldung.
- Masken nach Hausstandard: Stammdaten als Studio-Objektmaske mit den Reitern oben, Bewegungsdaten als
  Arbeitsliste je Abrechnungsmonat, Entgeltbescheinigung als Ausgabe der Abrechnung.
