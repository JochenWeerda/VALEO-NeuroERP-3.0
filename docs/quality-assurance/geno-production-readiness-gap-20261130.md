---
title: Genossenschaftliche Finanzbuchhaltung - Production-Readiness-Gap-Analyse
type: reference
audience: [entwickler, fachbereich]
owner: Claude Code
status: aktiv
last_reviewed: 2026-11-30
version: 1.0.0
description: Evidenzbasierter Stand der eG-Ergebnisverwendung (ADR-087) gegen die Produktionsvorgaben vom 30.11.2026 - je Bereich implementiert, getestet, integrationsfaehig, produktionsreif.
---

# Genossenschaftliche Finanzbuchhaltung - Production-Readiness-Gap-Analyse (30.11.2026)

Grundlage: fachliche Vorgaben des Produktverantwortlichen vom 30.11.2026 (Dividendenzuschreibung, Tax Engine,
KapESt-Anmeldung, BZSt, SEPA, Release Gate) gegen den Code auf `main` nach #251 und die offenen PRs #252
(DATEV) und dieses PR (Zufluss).

**Begriffe.** *Implementiert*: Code vorhanden. *Getestet*: automatischer Test gegen echte Datenbank bzw. rein.
*Integrationsfaehig*: an die zentralen Dienste angeschlossen (Journal, Zahlungslauf, Steuerkommunikation), nicht an
Insellogik. *Produktionsreif*: zusaetzlich fachlich (Pruefungsverband/Steuerberater) und technisch (Behoerde/Bank)
abgenommen. **Produktionsreif ist heute kein Bereich der Ausschuettung.**

## Uebersicht

| Bereich | Implementiert | Getestet | Integrationsfaehig | Produktionsreif | Beleg |
| --- | --- | --- | --- | --- | --- |
| Satzungsprofil, Rechenkern | ja | ja | ja | fachliche Pruefpunkte ADR-087 | `app/finance/satzungsprofil.py`, `app/finance/ergebnisverwendung.py`, `tests/test_genossenschaft_ergebnisverwendung.py` |
| Abweichendes Geschaeftsjahr | ja | ja | ja | nein (Maske prueft Jahre nicht) | `app/finance/geschaeftsjahr.py`, `tests/test_musterjahr_abschluss.py` |
| Lauf mit 14 Zustaenden, Vorweg-/GV-Buchung | ja | ja | ja (Journal) | nein (keine Organrollen) | `app/services/genossenschaft_ergebnisverwendung_service.py`, `tests/test_genossenschaft_ergebnisverwendung_lauf.py` |
| Mitglieder-Nebenbuch + Abstimmung | ja | ja | ja | nein (drei Mitgliedermodelle, feste Konten der Anteilsbewegung) | `app/services/genossenschaft_nebenbuch_service.py`, `tests/test_genossenschaft_nebenbuch.py` |
| Rueckverguetung, § 17 UStG, § 22 KStG | ja | ja | ja | nein (§ 22 vereinfacht) | `app/services/genossenschaft_rueckverguetung_service.py`, `tests/test_genossenschaft_rueckverguetung.py` |
| Verlustdeckung § 44 | ja | ja | ja | fachliche Pruefung Reihenfolge | `tests/test_genossenschaft_verlustdeckung.py` |
| Nettodividende zuschreiben | ja | ja | ja | siehe Tax Engine | `app/services/genossenschaft_mitgliederabrechnung_service.py`, `tests/test_genossenschaft_mitgliederabrechnung.py` |
| KapESt-Berechnung | teilweise | teilweise | - | nein | `app/finance/ergebnisverwendung.py::steuerabzug` |
| Steuerlicher Zufluss § 44 Abs. 2 | ja (dieser PR) | ja | - | nein | `zuflusstag`, `tests/test_genossenschaft_ergebnisverwendung.py` |
| KapESt-Anmeldung, Abfuehrung, Bescheinigung | **nein** | - | - | nein | - |
| BZSt: KiStAM, § 45d-Meldung | **nein** | - | - | nein | nur Merkmal "abgefragt" im Steuerprofil |
| Auszahlung ueber Zahlungslauf/SEPA | **nein** (direkte Bankbuchung) | - | nein | nein | `buche_auszahlung` bucht Bank direkt |
| DATEV-Journalexport | ja (#252) | ja | ja | nein (Kanzlei-Abnahme, EXTF) | `app/finance/datev_buchungssatz.py`, `tests/test_datev_buchungssaetze.py` |

## A. Dividendenzuschreibung - Vorgabe erfuellt, eine Grenze offen

* Zugeschrieben wird der **Nettobetrag nach Steuerabzug** (`teile_gutschrift(abzug.netto, ...)`); das Beispiel der
  Vorgabe (400,00 brutto -> 100,00 KapESt, 5,50 SolZ, 294,50 Zuschreibung, 0,00 Auszahlung) ergibt genau das
  (Rechnung `steuerabzug`, abgerundet auf den Cent).
* Eine **Bruttozuschreibung mit Steueruebernahme gibt es nicht** - es gibt keinen Pfad, auf dem die eG Steuer des
  Mitglieds traegt. So bleibt es; eine Freigabe dafuer waere eine eigene, dokumentierte steuerliche Entscheidung.
* Offen: Reicht die Zuschreibungsluecke nicht fuer die volle Nettodividende, wird der Rest ausgezahlt - fachlich
  richtig, aber noch ueber die direkte Bankbuchung (siehe E).

## B. Tax Engine

| Vorgabe | Stand |
| --- | --- |
| KapESt mit Kirchensteuer: e/(4+k), nicht 25 % + Aufschlag | **erfuellt** (`steuerabzug`, Test 9 %: 24,44 / 1,34 / 2,19 auf 100) |
| Amtliches Nullmerkmal vs. fehlendes Merkmal | **teilweise**: `kirchensteuermerkmal_abgefragt`; fehlt die Abfrage, rechnet der Lauf ohne KiSt und meldet es. Es gibt keine amtliche Rueckmeldung (KiStAM), also keinen Nachweis des Nullmerkmals. |
| Freistellungsauftrag kalenderjaehrlich | **teilweise**: Verbrauch je Kalenderjahr des Zuflusses ueber alle Ausschuettungen der eG (`_steuerprofil`); mit diesem PR nach dem gesetzlichen Zuflusstag. |
| NV-Bescheinigung auf Gueltigkeit | **erfuellt** fuer das Ablaufdatum (`nv_bescheinigung_bis` >= Zufluss); kein Nachweisdokument. |
| Natuerliche/juristische Personen, Betriebsvermoegen | **fehlt**: jedes Mitglied wird wie eine natuerliche Person im Privatvermoegen behandelt (Abstandnahme § 44a Abs. 4/5 EStG nicht abgebildet). |
| Befreiung nur mit gueltigem Nachweis | teilweise (NV-Datum, FSA-Betrag); kein Belegarchiv. |
| Amtliche Rundung | Cent abgerundet - **Pruefpunkt** (ADR-087). |
| Steuerberechnung versioniert und reproduzierbar | **fehlt**: die Abrechnung speichert Ergebnisse, nicht das verwendete Steuerprofil und die Rechenversion. |

## C. KapESt-Anmeldung (§§ 44, 45a EStG) - fehlt

Nichts davon ist implementiert: Anmeldungsentwurf, Frist (bei Gewinnausschuettungen Abfuehrung im Zeitpunkt des
Zuflusses, § 44 Abs. 1 Satz 5 EStG), Plausibilitaet, Vier-Augen-Freigabe, Uebertragungsstatus, Korrektur,
Steuerzahlung, Abstimmung gegen die Steuerkonten, Steuerbescheinigung. Gebucht wird nur die Verbindlichkeit auf den
Rollen `kapitalertragsteuer`, `solidaritaetszuschlag`, `kirchensteuer`.

Plan: kontrollierter **manueller Meldeworkflow** (vollstaendige Anmeldedaten, Pflicht-Upload des
Uebertragungsprotokolls, keine simulierte erfolgreiche Uebertragung) im zentralen Finance-Bereich, nicht im
Genossenschaftsmodul; ERiC erst nach Lizenzpruefung.

## D. BZSt - fehlt

KiStAM-Regel-/Anlassabfrage, Historisierung amtlicher Rueckmeldungen, § 45d-Meldung, Zugriffsschutz sensibler
Steuermerkmale (heute nur Finanzrollen) - nicht vorhanden. Uebergang: dokumentiertes manuelles Verfahren.

## E. Treasury und SEPA - zentraler Weg vorhanden, nicht angeschlossen

* Vorhanden: Zahlungslaeufe mit Vier-Augen-Freigabe (`domain_erp.payment_runs`, `app/services/payment_run_freigabe.py`),
  SEPA-XML **pain.001.001.03** (`app/services/sepa_xml_generator.py`; ein zweiter Generator gleicher Version in
  `app/finance/export_sepa.py` - Dublette), camt.053.001.02-Import (`app/api/v1/endpoints/bank_statement_import.py`).
* Fehlt: Anschluss der Mitgliederauszahlung (heute **direkte Bankbuchung** in `buche_auszahlung` - verstoesst gegen
  die Vorgabe "Export ist keine Zahlung"), pain.001.001.09 mit bankabhaengiger Version, Schemavalidierung,
  pain.002, camt.054, Dublettenpruefung, Rueckläufer, Wiederanlauf.
* Plan: Die Auszahlung erzeugt nur noch Zahlungsposten des bestehenden Zahlungslaufs; die Verbindlichkeit bleibt
  bis zum abgestimmten Bankereignis offen. Kein zweiter Payment Service.

## F. Release Gate

Vorhanden (Tests oben): Nettozuschreibung, Teilzuschreibung, KiSt 9 %, fehlendes Profil, FSA, NV, Zufluss,
doppelte Buchungslaeufe, Periodensperre, Abstimmung Hauptbuch/Nebenbuch. Fehlen: KiSt 8 % im Lauf, abgelaufene NV,
FSA ueber mehrere Ausschuettungen, Anmeldung/Korrektur, SEPA-Schema, Bankablehnung/Teilausfuehrung/Wiederanlauf,
Abstimmung Bank und Steuerverbindlichkeiten, Property-based Tests (Brutto = Netto + Zuschreibung + Steuern ist
heute DB-Bedingung je Abrechnungszeile, `ck_geno_abrechnung_summe`).

## Reihenfolge

1. Zuflusstag nach § 44 Abs. 2 EStG (dieser PR).
2. Auszahlung ueber den bestehenden Zahlungslauf statt Bankbuchung; SEPA-Dublette aufloesen, pain.001.001.09.
3. Steuerprofil-Snapshot je Abrechnung (reproduzierbar), Personenart und Abstandnahme.
4. KapESt-Anmeldung als manueller Meldeworkflow mit Frist, Freigabe, Nachweis, Korrektur; Steuerbescheinigung.
5. BZSt-Uebergangsverfahren dokumentieren; KiStAM/§ 45d nach Klaerung des Zugangs.
