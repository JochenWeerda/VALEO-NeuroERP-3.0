---
title: Steuerfindung - verbindliche Entwicklungsvorgabe (03.12.2026)
status: accepted
owner: Nutzer (Vorgabe), Claude Code (Umsetzung)
type: spec
last_reviewed: 2026-12-03
---

# Steuerfindung - verbindliche Entwicklungsvorgabe

Vom Nutzer am 03.12.2026 uebergeben. Der Text stuetzt sich auf eine KI-gestuetzte Recherche ("TaxGraph") und amtliche
Quellen; er ersetzt nach eigener Aussage **keine** Steuerberatung. Deshalb gilt: technische Umsetzung und Tests der
konfigurierbaren Regeln sind freigegeben, die **produktive Aktivierung ungepruefter Konten- und Buchungsregeln nicht**.

Ergaenzung des Nutzers (03.12.2026): **Verhaeltnismaessigkeit.** Die wenigsten Rechnungen sind international. Inland-
und EUR-Belege durchlaufen keine internationale Pruefung; Auslandsfaelle bekommen Hinweis, Pruefkorb und Wiedervorlage
statt einer Sperre. Gesperrt wird nur, was nachweislich falsch waere.

Umsetzungsstand und Entscheidungen: `docs/specs/steuer/ist-soll-20261203.md`, `docs/adr/adr-steuerfindung-20261203.md`.

## 1. Grundsatz

- Zentraler, deterministischer Steuerfindungsdienst; Entscheidung je **Position**, gemischte Saetze je Beleg.
- Die Steuerart des Kunden bestimmt nie allein den Schluessel. Einfluss haben: Mandant und Registrierungen,
  Niederlassung und Rechnungsaussteller, Richtung (Ein-/Verkauf), Partnerstatus mit Gueltigkeit, Artikelsteuerklasse,
  Zolltarifnummer, Leistungsdatum, Leistungsort, Beginn/Ende der Warenbewegung, Bestimmungsland, Transport-
  verantwortung, Unternehmerstatus, USt-IdNr. und Pruefstatus, Nachweisstatus, Belegart, Vorsteuerabzug,
  Selbstfakturierung, Reihengeschaeft, innergemeinschaftliches Verbringen.
- Keine KI-Entscheidung; KI hilft nur bei Erfassung und Erkennung.
- Jede Entscheidung dokumentiert Rechtsgrundlage und Entscheidungsparameter.

## 2. Steuerkategorien (mindestens)

DE_DOMESTIC_STANDARD, DE_DOMESTIC_REDUCED, DE_DOMESTIC_ZERO_RATE, DE_AGRICULTURE_FLAT_RATE, DE_FORESTRY_FLAT_RATE,
DE_SMALL_BUSINESS, EU_INTRA_COMMUNITY_SUPPLY, EU_INTRA_COMMUNITY_ACQUISITION_STANDARD,
EU_INTRA_COMMUNITY_ACQUISITION_REDUCED, EU_INTRA_COMMUNITY_TRANSFER, EU_REVERSE_CHARGE_SERVICES, DE_REVERSE_CHARGE,
THIRD_COUNTRY_EXPORT, THIRD_COUNTRY_IMPORT, NON_TAXABLE_IN_GERMANY, TAX_REVIEW_REQUIRED.
Steuerfrei, nicht steuerbar, 0 % und Reverse Charge sind getrennte Arten - nie ein allgemeiner Schluessel "0 %".

## 3. Agrarhandel, § 24 UStG

- Durchschnittssatz 7,8 % (2025 und 2026), Forst 5,5 %; zeitlich versioniert, nie fest codiert.
- Voraussetzungen u. a.: Vorjahresumsatz hoechstens 600.000 EUR, kein wirksamer Verzicht.
- Partnerstatus: Regelbesteuerung, Durchschnittssatz, Kleinunternehmer, unbekannt; gueltig ab/bis, Bestaetigungsdatum
  und -quelle, Nachweisdokument, Pruefstatus. Wechsel zum Jahreswechsel moeglich.
- Regeln: Eigenerzeugtes Getreide vom Pauschalierer 7,8 % (Vorsteuer beim Haendler Kz 66); vom optierenden Landwirt
  7 %; Duenger/Pflanzenschutz 19 % unabhaengig vom Kundenstatus; beguenstigte Futtermittel/Getreide/Saatgut 7 % nur bei
  erfuellter Warenklassifikation; zugekaufte Handelsware eines Pauschalierers nie automatisch 7,8 %; Maschinen und
  Anlagegueter gesondert.

## 4. Selbstfakturierung (§ 14, § 14c, § 15 UStG, Abschn. 14.3 UStAE)

Vorherige Vereinbarung mit Gueltigkeit; Bezeichnung "Gutschrift"; eindeutige Nummernkreise; Lieferant leistet,
Haendler stellt aus; Steuerfindung nach Lieferantenstatus und Produkt; E-Rechnung Typ 389; Widerspruch (Rechnungswirkung
entfaellt, Vorsteuer pruefen), Storno, Korrektur, Schutz vor Doppelabrechnung. Getrennt von kaufmaennischer Gutschrift,
Rechnungskorrektur, Stornorechnung, Retoure, nachtraeglicher Preisaenderung. Historisches wird nie ueberschrieben.

## 5. EU-Warenverkehr

- Innergemeinschaftliche Lieferung (§ 4 Nr. 1b, § 6a, § 14a, § 18a, § 18b UStG, §§ 17a-17d UStDV): tatsaechliche
  Warenbewegung, Unternehmer, gueltige auslaendische USt-IdNr., Bestimmungsland, Gelangensnachweis, Buchnachweis, ZM.
  Eine auslaendische Anschrift allein loest keine Steuerfreiheit aus. Nachweisstatus getrennt (kommt nach der
  Lieferung), Ueberwachung mit Frist, Verantwortlichem, Eskalation, Korrektur.
- Innergemeinschaftlicher Erwerb: deutscher Satz der Ware; Erwerbsteuer und Vorsteuer getrennt; eingeschraenkter
  Vorsteuerabzug moeglich.
- Verbringen zwischen eigenen Lagern verschiedener Mitgliedstaaten - kein Kundenverkauf.

## 6. VIES / BZSt (freigegeben)

Pruefung bei Erfassung/Aenderung auslaendischer USt-IdNrn.; qualifizierte BZSt-Bestaetigung soweit verfuegbar. Status
NOT_CHECKED, VALID, INVALID, QUALIFIED_MATCH, QUALIFIED_MISMATCH, SERVICE_UNAVAILABLE, REVIEW_REQUIRED. Gespeichert:
gepruefte und anfragende USt-IdNr., Zeitpunkt, Provider, Ergebnis, Transaktionsreferenz, qualifiziertes Ergebnis,
Belegreferenz. Ausfall: Stamm speichern, Status "nicht pruefbar", Wiederholung planen, nie automatisch positiv; ein
Ausfall fuehrt nicht automatisch zu deutscher Umsatzsteuer. Risikobasierte Wiederholungspruefung.

## 7. Drittland

Ausfuhr (§ 4 Nr. 1a, § 6 UStG): Ausfuhrnachweis, Ausgangsvermerk, MRN, Nachweisstatus, Kz 43, keine ZM. Einfuhr:
Einfuhrumsatzsteuer getrennt, Zollbeleg, Abzugsberechtigung, Kz 62, keine Verwechslung mit Erwerbsteuer.

## 8. Reverse Charge (§ 13b UStG)

Keine allgemeine Kunden-Steuerart "Reverse Charge"; Entscheidung nur je gesetzlichem Tatbestand (Abs. 1 EU-Dienst-
leistungen, Abs. 2 sonstige, Ausgangsumsaetze, Sondertatbestaende mit Wertgrenzen/Warenklassifikation). Normaler
inlaendischer Getreidehandel ist **kein** Fall der Anlage 3 UStG. USt-IdNr. ist nicht fuer jeden Tatbestand Pflicht.
Rechnungshinweis "Steuerschuldnerschaft des Leistungsempfaengers".

## 9. UStVA 2026 (amtlicher Vordruck USt 1 A vom 29.12.2025), versioniert je Meldejahr

| Geschaeftsvorfall | Bemessung | Steuer | Vorsteuer |
|---|---|---|---|
| Inland 19 % | 81 | berechnet | - |
| Inland 7 % | 86 | berechnet | - |
| Inland 0 % | 87 | - | - |
| Steuerfreie EU-Lieferung | 41 | - | - |
| Ausfuhr | 43 | - | - |
| Steuerfreier EU-Erwerb | 91 | - | - |
| EU-Erwerb 19 % | 89 | berechnet | 61 |
| EU-Erwerb 7 % | 93 | berechnet | 61 |
| EU-Erwerb 0 % | 90 | - | - |
| EU-Erwerb andere Saetze | 95 | 98 | 61 |
| § 13b EU-Dienstleistungen | 46 | 47 | 67 |
| § 13b Grunderwerb | 73 | 74 | 67 |
| § 13b andere Leistungen | 84 | 85 | 67 |
| § 13b Ausgangsumsatz | 60 | - | - |
| EU-Ausgangsdienstleistungen § 18b S. 1 Nr. 2 | 21 | - | - |
| Uebrige nicht steuerbare Umsaetze | 45 | - | - |
| Abziehbare Vorsteuer | - | - | 66 |
| Abziehbare Einfuhrumsatzsteuer | - | - | 62 |

89 und 93 sind Bemessungsgrundlagen verschiedener Saetze, kein Paar. Einkauf vom Pauschalierer: Vorsteuer Kz 66
(77/76/80 betreffen Ausgangsumsaetze eines selbst nach § 24 besteuerten Unternehmers). Bemessung, Steuer und Vorsteuer
technisch getrennt; amtliche Rundung auf Meldeebene; Abstimmung Steuerjournal - Fibu - UStVA - ZM.

## 10. Konten (SKR03 2026 als Vorlage)

8125 steuerfreie ig. Lieferungen; 8120 steuerfreie Umsaetze § 4 Nr. 1a; 3420/3425 ig. Erwerb 7 %/19 %; 1572/1574
Vorsteuer ig. Erwerb (1572 nicht ausdruecklich nur 7 %); 1772/1774 Umsatzsteuer ig. Erwerb (1772 nicht ausdruecklich nur
7 %). Steuerkategorie, Satz, UStVA-Mapping, Sachkonto und DATEV-BU-Schluessel sind eigene Objekte; SKR03, SKR04,
individuelle Rahmen, Gueltigkeit, Version, Freigabestatus; keine stillschweigenden Standardkonten; produktiv erst bei
vollstaendig zugeordneten und freigegebenen Konten; keine doppelte Steuer ueber DATEV-Automatikkonten.

## 11. Fremdwaehrung (§ 16 Abs. 6 UStG, Abschn. 16.4 UStAE, Art. 230 MwStSystRL)

Trennen: Belegwaehrung, Handelskurs, steuerlicher Kurs, Buchfuehrungswaehrung, Zahlungskurs, realisierte Kursdifferenz.
Soll: BMF-Monatskurs des Leistungsmonats; Anzahlung: Vereinnahmungsmonat; Ist: Vereinnahmungsmonat. Tages-/Vormonats-
kurse nur mit rechtlicher Grundlage; EZB-Tageskurs nie eigenmaechtig als endgueltiger Steuerkurs. Unterscheiden:
Monatskurs noch nicht veroeffentlicht / Waehrung nicht in der BMF-Liste / Abruffehler / genehmigte Alternative. Eine
Rechnung nicht blockieren, nur weil der Monatskurs noch fehlt: vorlaeufiger Bewertungsstatus, spaeterer dokumentierter
Abgleich. Gespeichert: Paar, Richtung, Wert, Quelle, Art, Steuermonat, Veroeffentlichung, Abruf, Grundlage,
Finalisierungsstatus. Steuer in EUR ausweisen.

## 12. E-Rechnung

BT-3, BT-5, BT-6, BT-110, BT-111, Kategorie, Befreiungsgrund, Rechtsgrundlage, Aussteller, Selbstfakturierung,
Anzahlung/Endrechnung; EN 16931 (XRechnung/ZUGFeRD) mit Schema und Schematron validieren; Uebergangsfristen 2026/2027;
PDF und strukturierte Daten widerspruchsfrei.

## 13. Tax Snapshot

Je finalisiertem Beleg unveraenderlich und versioniert: Regel-ID und -Version, Rechtsgrundlage, Kategorie, Satz,
Leistungsdatum, Bemessung, Steuer, abziehbare Vorsteuer, Beleg- und Steuerwaehrung, steuerlicher Kurs, Partnerdaten,
Warenbewegung, USt-IdNr.-Pruefstatus, Nachweisstatus, Konten- und UStVA-Mapping, Freigabezeitpunkt und -verantwortlicher.
Keine Neuberechnung finalisierter Belege; Korrektur ueber Folgeereignisse; GoBD-Hash-Kette.

## 14. Nummern und Niederlassungen (§ 14 Abs. 4 UStG, Abschn. 14.5 UStAE, § 146 AO)

Eindeutig, nicht zwingend lueckenlos. Niederlassungen 0-19 wie vereinbart; eine Niederlassung ist kein eigenes
Steuersubjekt (Mandant, Rechnungsaussteller, Niederlassung, Lager, Buchungseinheit trennen). Entwurfs-ID, optionale
Reservierung, atomare und konkurrenzsichere Vergabe je Mandant und Belegart, protokollierte Abbrueche, keine
Wiederverwendung ausgestellter Nummern. Bevorzugt Nummer bei Finalisierung. Belegauswahl ueber das Nummernfeld,
typisierte Belegreferenzen im Document Flow, keine Freitext-Verknuepfungen.

## 15. Mindesttests (32 Faelle)

Duenger an Pauschalierer 1.000/190; Futter an Pauschalierer 1.000/70; Getreide vom Pauschalierer 1.000/78; vom
Optierenden 1.000/70; Handelsware eines Pauschalierers ohne § 24; Statuswechsel zum Jahreswechsel; gemischte 7/19 %;
DE-NL steuerfrei mit Voraussetzungen; NL-Kunde ohne Warenbewegung; ungueltige USt-IdNr.; VIES-Ausfall; fehlender
Gelangensnachweis; EU-Erwerb 19 % 1.000/190/190; EU-Erwerb 7 %; eingeschraenkter Vorsteuerabzug; EU-Dienstleistung RC;
Inlandsgetreide ohne RC; Ausfuhr; EUSt; Fremdwaehrung mit BMF-Kurs; ohne veroeffentlichten Kurs; Anzahlung/Endrechnung
mit verschiedenen Kursen; Selbstfakturierung ohne Vereinbarung; Widerspruch; Korrektur ohne Ueberschreiben;
historischer Beleg nach Regelaenderung; gleichzeitige Reservierung; Entwurfsabbruch; UStVA gegen Steuerjournal;
DATEV ohne doppelte Steuer; XRechnung/ZUGFeRD in Fremdwaehrung; Mandantentrennung aller Steuerkonfiguration.

## 16. Waves und Quality Gates

A Audit, Ist-Soll, Regelwerk, versionierte Kategorien und Saetze - B § 24, Partnerstatus, Selbstfakturierung, VIES -
C EU, Drittland, Reverse Charge, Nachweise - D Konten, UStVA 2026, DATEV, Steuerjournal, ZM - E Waehrung, E-Rechnung,
Snapshot, GoBD - F Nummernreservierung, Belegauswahl, Document Flow, Regression. Je Wave: Konventionen, Rueckwaerts-
kompatibilitaet, getestete Migrationen, Mandantentrennung, keine stillen Steuer-Fallbacks, keine Testumgehung, keine
produktive Aktivierung ungepruefter Konten, begruendete Skips, keine Aenderung historischer Belege, volle CI, ADRs,
kleine PRs, Abschlussbericht je Wave.
