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
6. **Korrekturen an #271/#272:** Der EZB-Tageskurs ist kein Ersatz fuer den BMF-Monatskurs (nur fuer Waehrungen ohne
   BMF-Kurs, § 16 Abs. 6 Satz 4 UStG/Abschn. 16.4 UStAE); fehlt der Monatskurs noch, wird die Rechnung mit vorlaeufigem
   Status freigegeben und spaeter abgeglichen. Die Kunden-Steuerart "§ 13b" entfaellt (Reverse Charge nur je
   Tatbestand). `app/finance/tax_resolver.py` (Steuerfreiheit aus dem Land der Anschrift) wird entfernt.

## Folgen

Wave B bindet Partnerstatus, § 24 und VIES an; C die Warenbewegung und Nachweise; D Konten/UStVA/DATEV; E Snapshot
und Fremdwaehrung; F Nummern. Jede Wave ergaenzt diese ADR oder eine eigene.
