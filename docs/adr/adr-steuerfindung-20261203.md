---
title: Steuerfindung als eigene Kerndomaene - Grundentscheidungen
status: accepted
owner: Claude Code
type: adr
last_reviewed: 2026-12-03
---

# Steuerfindung als eigene Kerndomaene

**Status:** Accepted (Nutzervorgabe 03.12.2026, `docs/specs/steuer/steuerfindung-vorgabe-20261203.md`)
**Datum:** 2026-12-03

## Kontext

Die Steuer einer Belegposition kam bisher aus dem Steuerschluessel des Artikels; Gutschriften hatten eine eigene,
mehrparametrige Aufloesung. Partnerstatus, Warenbewegung, USt-IdNr.-Pruefung und Nachweise flossen nicht ein. Die
Vorgabe verlangt einen zentralen, deterministischen Dienst mit versionierten Kategorien, Saetzen und Mappings.

## Entscheidungen

1. **Eine Steuerfindung** in `app/finance/steuerfindung/` (Kerndomaene Finance). Sie ist eine reine Funktion ueber
   einen vollstaendig beschriebenen Steuerfall; Daten (Saetze, Partnerstatus, Pruefstatus) liefern Leser von aussen.
   Ergebnis: Kategorie, Satz, Rechtsgrundlage, Entscheidungsparameter, Hinweise, Pruefbedarf. Bestehende Wege
   (Belegposition, Gutschrift) werden schrittweise angebunden, nicht dupliziert.
2. **Kategorie, Satz, UStVA-Kennzahl, Sachkonto und DATEV-BU sind getrennte Objekte.** Die Kategorie ist fachlich
   (z. B. `DE_AGRICULTURE_FLAT_RATE`); Saetze sind je Kategorie zeitlich versioniert (`domain_erp.steuersaetze`);
   Konten und Kennzahlen folgen in Wave D als eigene, versionierte Zuordnungen.
3. **Keine stillschweigende Annahme.** Fehlt eine Angabe, die die Entscheidung aendern wuerde, ist das Ergebnis
   `TAX_REVIEW_REQUIRED` mit Grund - nie ein Standardschluessel.
4. **Verhaeltnismaessigkeit** (Nutzer 03.12.2026): Inland/EUR ohne internationale Pruefung; Auslandsfaelle mit
   Hinweis, Pruefkorb und Wiedervorlage statt Sperre; gesperrt wird nur, was nachweislich falsch waere.
5. **Keine produktive Aktivierung** ungepruefter Konten- und Buchungsregeln; neue Saetze und Zuordnungen tragen einen
   Freigabestatus.
6. **Korrekturen an #271/#272:** Der EZB-Tageskurs ist kein Ersatz fuer den BMF-Monatskurs, er bleibt Handelskurs;
   fehlt der Monatskurs noch, wird die Rechnung mit vorlaeufigem Status freigegeben und nach dem Kursabruf abgeglichen. Die Kunden-Steuerart "§ 13b" entfaellt (Reverse Charge nur je
   Tatbestand). `app/finance/tax_resolver.py` (Steuerfreiheit aus dem Land der Anschrift) wird entfernt.

## Wave A2 (umgesetzt)

- `app/finance/steuerfindung/kategorien.py`: die 16 Kategorien der Vorgabe mit Art (steuerpflichtig, Nullsatz,
  pauschal, Kleinunternehmer, steuerfrei, nicht steuerbar, Erwerb, Reverse Charge, Einfuhr, Pruefung), Satzart und
  Rechtsgrundlage.
- `domain_erp.steuersaetze` (Migration `steuersaetze_20261203`): Satz je Mandant, Land, Satzart und Zeitraum mit
  Rechtsgrundlage, Quelle und Freigabestatus; nur freigegebene Saetze zaehlen; RLS je Befehl. Saat: 19/7/0 %, § 24
  7,8 % und 5,5 % ab 2025 - fruehere § 24-Saetze sind bewusst nicht angelegt (Pruefbedarf statt Annahme).
- `app/finance/steuerfindung/engine.py`: `bestimme(Steuerfall, Satzleser)` je Position. Inland ohne USt-IdNr./
  Nachweis; ig. Lieferung nur mit Warenbewegung, Unternehmer und gueltiger USt-IdNr. (ungueltig -> Inlandssteuer,
  nicht pruefbar -> Pruefbedarf, Nachweis ausstehend -> Wiedervorlage); Ausfuhr; Erwerb mit getrennter Vorsteuer und
  eingeschraenktem Abzug; Einfuhr; § 24 nur fuer Eigenerzeugnisse; Kleinunternehmer; § 13b nur mit Tatbestand.
- Noch nicht angebunden: Belegposition und Gutschrift nutzen die Engine ab Wave B/C.

## Wave B1 (umgesetzt)

- Steuerstatus je Geschaeftspartner mit Gueltigkeit in der vorhandenen Tabelle `domain_crm.supplier_tax_profiles`
  (gilt fuer alle Partner), erweitert um Bestaetigungsdatum, -quelle, Nachweis, Pruefstatus
  (unbestaetigt/bestaetigt/zweifelhaft) und die bestaetigte § 24-Umsatzgrenze (Migration
  `partner_steuerstatus_20261203`). Ein neuer Status schliesst den alten am Vortag; Rueckdatierung vor einen
  bestehenden Zeitraum wird abgelehnt - Historie wird nie ueberschrieben.
- `partnerstatus.status_am` liefert den Status fuer die Steuerfindung; "zweifelhaft" zaehlt als unbekannt
  (Pruefbedarf), § 24 ohne bestaetigte Umsatzgrenze bleibt § 24 mit Hinweis (Verhaeltnismaessigkeit).
- Die Steuerart am Partner beschreibt nur noch die Ansaessigkeit (Inland/EU/Drittland); Landwirt-Arten wurden als
  unbestaetigter Status uebernommen. Kundenakte: Aktion "Steuerstatus", Anzeige im Reiter Steuern.

## Wave B2 (umgesetzt)

- VIES-Pruefung auslaendischer EU-USt-IdNrn. mit Protokoll `domain_crm.ust_id_pruefungen` (Migration
  `ust_id_pruefungen_20261203`, RLS): gepruefte und anfragende Nummer (`tenants.settings.ust_id`), Zeitpunkt,
  Provider, die sieben Status der Vorgabe, VIES-`requestIdentifier` als Transaktionsreferenz, Fehler, Belegreferenz,
  naechste Pruefung.
- Ungueltig und Ausfall sind getrennt; ein Ausfall haelt das Speichern nicht auf, wird nie positiv gewertet und fuehrt
  in der Steuerfindung zu Pruefbedarf. Wiederholung: Ausfall am Folgetag, gueltig nach 90 Tagen
  (`POST /finance/ust-id/pruefungen/wiederholen`).
- Die Aktion "Steuerangaben" prueft eine geaenderte EU-Nummer sofort. Das qualifizierte BZSt-Verfahren ist als
  Provider/Status vorgesehen und wird angebunden, sobald der Zugang des Mandanten besteht.

## Wave B3 (umgesetzt)

- Gutschriftsvereinbarung mit Vereinbarungsdatum, Gueltigkeit und Nachweis (`business_partner_billing_configs`,
  Migration `selbstfakturierung_20261203`). `require_self_billing_agreement(..., am=Lieferdatum)` lehnt eine Gutschrift
  ab, deren Vereinbarung erst nach der Lieferung getroffen wurde oder am Liefertag nicht galt; Altvereinbarungen ohne
  Datum gelten weiter.
- Steuerlicher Widerspruch (§ 14 Abs. 2 Satz 3 UStG) getrennt von der kaufmaennischen Beanstandung:
  `POST /self-billing/{id}/widerspruch` haelt Zeitpunkt, Grund und Person fest, markiert die Vorsteuerkorrektur als offen
  und protokolliert am DocFlow-Beleg; Gutschrift und Dokument bleiben unveraendert. Die Korrekturbuchung folgt mit dem
  Kontenmapping (Wave D).

## Wave C1 (umgesetzt)

- Die Steuerfindung entscheidet am Beleg je Position (`app/finance/steuerfindung/beleg.py`): Steuerfall aus Artikel
  (Steuerklasse ueber den Artikelschluessel, neue Merkmale `urerzeugnis`/`forstwirtschaftlich`, Migration
  `steuerfall_merkmale_20261203`), Partnerstatus zum Leistungsdatum, VIES-Status, Ansaessigkeit und Warenbewegung (neuer
  Baustein `warenbewegung` mit Abgangs- und Bestimmungsland in allen Belegarten mit Preisen; Folgebelege erben die
  Bausteine ihrer Zielart).
- **Pruefend, nicht ersetzend:** Bis die Schluessel fuer steuerfreie/nicht steuerbare/Reverse-Charge-Umsaetze mit dem
  Kontenmapping freigegeben sind (Wave D), bleibt der gewaehlte Schluessel; Abweichungen erscheinen im Belegkopf
  ("Hinweise der Steuerfindung"), bei der Freigabe steht die Entscheidung an der Position und Abweichungen im
  Belegprotokoll. Der stimmige Inlandsfall erzeugt keinen Hinweis; nichts sperrt.

## Wave C2 (umgesetzt)

- Nachweise je Beleg (`domain_compliance.steuernachweise`, Migration `steuernachweise_20261203`, RLS): bei der
  Freigabe eines Verkaufsbelegs mit Auslandsziel (auch Lieferschein ohne Preise) ein offener Gelangens- bzw.
  Ausfuhrnachweis mit Frist (Versand + 30 Tage), Verantwortlichem (wer freigibt) und Eskalation (Frist + 30 Tage).
- Status fuer die Steuerfindung: liegt vor / ausstehend (Wiedervorlage) / fehlt (Frist ueberschritten - Hinweis,
  Korrektur pruefen). Eine im vorhandenen Register bestaetigte Gelangensbestaetigung zaehlt als Nachweis; Folgebelege
  nutzen den Nachweis ihres Vorgaengers. Erfassung mit Referenz (z. B. MRN): `POST /finance/steuernachweise/{id}/
  erfassen`; offene Liste `GET /finance/steuernachweise`. Nichts sperrt.

## Wave C3 (umgesetzt)

- § 13b als Auswahl je Position (`kategorien.RC_TATBESTAENDE`, Abs. 1 und Abs. 2 Nr. 1-12), gespeichert in
  `document_items.metadata.rc_tatbestand`, geprueft beim Speichern; die Steuerfindung nimmt Reverse Charge nur mit
  diesem Tatbestand an (nie aus dem Partner; Getreide ist kein Tatbestand).
- Baustein `einfuhr` (Zoll-MRN, Datum, Einfuhrumsatzsteuer, abziehbar) fuer Wareneingang und Eingangsrechnung; die
  EUSt bleibt getrennt von Erwerbsteuer und Rechnung, mit erfasstem Zollbeleg entfaellt der Erfassungshinweis.
  Meldung (Kz 62) und Buchung folgen mit Wave D.

## Wave D1 (umgesetzt)

- Zuordnung Kategorie -> Erloes-/Aufwands-, Steuer-, Vorsteuerkonto, UStVA-Kennzahlen (Bemessung, Steuer, Vorsteuer),
  DATEV-BU und optional Steuerschluessel als eigenes Objekt `domain_erp.steuerzuordnungen` je Mandant, Kontenrahmen,
  Richtung und Zeitraum mit Freigabestatus (Migration `steuerzuordnungen_20261204`, RLS).
- SKR03-Vorlage nach der Vorgabe (Konten SKR03 2026, Kennzahlen Vordruck 2026) als **Entwurf**; DATEV-BU und nicht
  bestaetigte Konten bleiben leer. SKR04/individuell: keine geratene Vorlage.
- Freigabe nur vollstaendig (Pflichtfelder je Art und Richtung), mit Begruendung, Rolle Finance-Admin; festgehalten wer
  und wann. Freigegebene Zeilen sind unveraenderlich; Aenderung = neue Zeile mit spaeterem Beginn. Nur freigegebene
  Zuordnungen wirken - die Steuerfindung nutzt sie ab Wave D2.

## Wave D2 (umgesetzt)

- Freigabe einer Zuordnung prueft, dass ihre Konten im Kontenplan des Mandanten bebuchbar sind und zur Rolle passen
  (z. B. fehlt 8125, bis die Kanzlei es anlegt). Nennt sie einen Steuerschluessel, muss ein vorhandener Schluessel zu
  ihr passen; fehlt er, wird er aus ihr angelegt (Satz aus `steuersaetze`, Kennzeichen intracom/export/RC/§ 24) - so
  buchen und melden die vorhandenen Wege (Buchung, UStVA, DATEV) die neuen Kategorien.
- Beleg: Eine Position ohne gewaehlten Schluessel bekommt beim Speichern den der freigegebenen Zuordnung; ein bewusst
  gewaehlter Schluessel bleibt, die Abweichung erscheint als Hinweis. Entwuerfe wirken nie.

## Nachtrag zu Wave C2/C3 (Reviews #279 und #280)

- Manuelles Erfassen eines Nachweises erfordert eine nichtleere Belegreferenz (maximal 64 Zeichen nach
  Entfernen aeusserer Leerzeichen). Leere Erfassungen werden mit HTTP 422 abgewiesen, ohne Status oder
  eine vorhandene Referenz zu aendern. Das bestaetigte Gelangensregister ist weiterhin ein eigener Nachweisweg.
- Die Auswahl eines §-13b-Tatbestands ist ein Pruefanlass, kein Nachweis. In der Engine ist nur der
  modellierte Eingangsfall nach Abs. 1 mit gesondert ermittelten Voraussetzungen entscheidbar:
  sonstige Leistung eines Unternehmers im EU-Ausland, inlaendischer Leistungsort nach § 3a Abs. 2
  und qualifizierter Empfaenger. Der Belegadapter liefert diese Merkmale derzeit nicht aus einer
  verlaesslichen Quelle und meldet daher Pruefbedarf, auch bei Freitext mit ausgewaehltem Tatbestand.
  Abs.-2-Sonderfaelle und Ausgangsleistungen bleiben bis zur Modellierung ihrer Voraussetzungen
  in der Einzelpruefung. Der vorhandene Freigabeworkflow und historische Belege bleiben unveraendert.

## Konsequenzen

Wave B bindet Partnerstatus, § 24 und VIES an; C die Warenbewegung und Nachweise; D Konten/UStVA/DATEV; E Snapshot
und Fremdwaehrung; F Nummern. Jede Wave ergaenzt diese ADR oder eine eigene.
