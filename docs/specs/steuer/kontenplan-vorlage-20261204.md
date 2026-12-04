---
title: Kontenplan-Vorlage je Mandant - privater Import, Auswahl, Freigabe (Wave D4a)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-04
---

# Kontenplan-Vorlage je Mandant

Ein historischer Kontenplan (z. B. L3-Export "Bilanz-Zuordnungen": Sachkonto, Bilanz-Aktiva, Bilanz-Passiva,
Bezeichnung) ist ein **optionaler Vorschlag** fuer die Ersteinrichtung. Der Mandant uebernimmt ihn ganz, waehlt
einzelne Konten oder behaelt seinen Kontenplan; eine abweichende Kanzleizuordnung ist eine gueltige Entscheidung.

## Ablauf

1. **Probelauf** - zaehlt und prueft, schreibt nichts. Lokal:
   `python scripts/kontenplan_vorlage_import.py --datei <Pfad ausserhalb des Repositorys>`;
   in der Anwendung `POST /api/v1/finance/kontenplan-vorlagen/probelauf` (Upload).
2. **Import als Vorlage** - `POST /api/v1/finance/kontenplan-vorlagen` (Finance-Admin) oder das Werkzeug mit
   `--mandant <id> --schreiben`. Dieselbe Datei (Pruefsumme) ergibt dieselbe Vorlage.
3. **Vergleich** - `GET .../{vorlage_id}/vergleich`: je Konto Vorschlag, Konto im Kontenplan, bestehende Zuordnung,
   Status `neu`, `gleich` oder `abweichend`.
4. **Auswahl** - `POST .../{vorlage_id}/uebernehmen` mit den gewaehlten Konten und Gueltigkeitsbeginn: Entwurf.
   Konflikte der Quelle und freigegebene Zuordnungen werden nicht ueberschrieben.
5. **Eigene Zuordnung** (Kanzlei/manuell) - `POST .../zuordnungen`.
6. **Freigabe** - `POST .../zuordnungen/freigeben` mit Begruendung (Finance-Admin). Nur freigegebene Zuordnungen
   wirken in Berichten (`aktuell`).

## Regeln beim Lesen

- Kontonummern bleiben Text; als Zahl gespeicherte Nummern werden auf die Kontolaenge (Standard 4) aufgefuellt.
- Die Aktiva-Spalte des L3-Exports enthaelt Aktiva-Codes (1xxxx) und GuV-Codes (3xxxx); getrennt nach der ersten
  Ziffer. Andere Werte sind **Konflikt** und werden nicht umgedeutet.
- Aktiva- und Passiva-Code zugleich: Pruefstatus `offen` - der Ausweis je Saldo folgt erst aus einer bestaetigten
  Berichtsregel (Wave D4b).
- Doppelte Kontonummer: beide Fundstellen sind Konflikt.
- Berichtscodes sind weder DATEV-BU noch UStVA-Kennzahl, ELSTER-Feld oder E-Bilanz-Element.

## Datenschutz

Das Repository ist oeffentlich. Kontenplan, Bezeichnungen, historische Betraege und Bankbezeichnungen gehoeren nicht
hinein - auch nicht in Fixtures oder Protokolle. Das Werkzeug lehnt Dateien im Repository ab und gibt nur Zahlen aus.
