---
title: Entwicklungsphase ohne Produktivdaten - Altlasten beseitigen statt verwalten
status: accepted
owner: Claude Code
type: adr
last_reviewed: 2026-12-08
---

# Entwicklungsphase ohne Produktivdaten

**Status:** Accepted (Nutzervorgabe 08.12.2026, Architekturentscheidung Z2d)
**Datum:** 2026-12-08

## Kontext

VALEO NeuroERP 3.0 ist ausschließlich in Entwicklung und Test. Es gibt **keine historischen oder produktiven
Geschäftsvorfälle und keine produktiven Buchhaltungsdaten**. Mehrere Altwege (OP ohne Buchung, parallele
Buchungswege, Legacy-Router) haben fachlich falsche Testdaten erzeugt.

## Entscheidung

1. Fehlerhafte Testbuchungen und isoliert erzeugte offene Posten dürfen entfernt werden; kein Aufwand für die Migration
   fachlich falscher Testvorfälle ins Zielmodell.
2. Redundante Tabellen, veraltete Endpunkte und parallele Verarbeitungswege werden nach Abhängigkeitsprüfung
   **entfernt**, nicht durch Kompatibilitätsschichten erhalten. Fehlerhafte Datenmodelle werden grundlegend korrigiert.
3. Erhalten bleiben verwertbare Stammdaten, Kontenpläne, Konfigurationen und Referenzdaten. Testdaten sind
   reproduzierbar neu zu erzeugen.
4. Bereinigung nur über **Folgemigrationen**; gemergte Migrationen bleiben unverändert. Geprüft wird weiter frisch
   (Schema) und gewachsen (Daten), siehe CLAUDE.md „Prüfstand-Datenbank“.
5. **Schutz vor Ausführung im Produktivbetrieb:** destruktive Bereinigungen prüfen die Produktivmarke
   (`domain_shared.system_properties`, Schlüssel `produktivstart`). Mandanten mit dieser Marke werden **nie**
   bereinigt; die Migration bricht ab, statt zu löschen. Die Marke wird beim Go-live je Mandant gesetzt (M7/M8).
   Helfer: `app/core/produktivmarke.py`.
6. Unverändert gelten GoBD, Unveränderbarkeit gebuchter Sätze ab Produktivstart, Storno statt Löschen,
   Audit-Trail und Mandantentrennung.

## Konsequenzen

- Vor dem Entfernen eines Altwegs prüfen, ob damit eine **wirtschaftlich entstandene Verpflichtung oder Forderung
  unsichtbar** würde; dann zuerst den fachlich richtigen Ersatz bauen (Nutzervorgabe 08.12.2026, Strecke/WE/RE).
- Erste Anwendung: Z2d entfernt die buchungslosen Strecken-OPs und ersetzt sie durch WE/RE-Geschäftsvorfälle
  (`docs/specs/finanz/z2-referenzanalyse-we-re.md`).
