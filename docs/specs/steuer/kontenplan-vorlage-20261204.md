---
title: Branchenvorlage Kontenrahmen - Import, Uebernahme je Mandant, Freigabe (Wave D4a)
status: accepted
owner: Claude Code
type: spec
last_reviewed: 2026-12-04
---

# Branchenvorlage Kontenrahmen "Agrarhandel und Agrargenossenschaften"

## Entscheidungen (Nutzer, 04.12.2026)

1. **Mandantenunabhaengige, versionierte Branchenvorlage.** Der historische L3-Kontenplan wird nicht fest eingebaut,
   sondern ist Ausgangspunkt einer wiederverwendbaren Vorlage fuer Agrarhandel und Agrargenossenschaften. In einen
   Mandanten gelangt sie nur durch eine ausdrueckliche, berechtigte Uebernahme; der erste Import nur in einen
   Testmandanten. Bestehende Konten werden nie automatisch ueberschrieben. Langfristig: eigener Branchenkontenrahmen
   "VALEO AGRAR" mit getrennten Zuordnungen fuer HGB-Bilanz, GuV, BWA, E-Bilanz und UStVA.
2. **Saldenabhaengiger Ausweis** fuer gekennzeichnete und freigegebene Wechselkonten (Soll-Saldo -> Aktivposition,
   Haben-Saldo -> Passivposition, Null -> kein Ausweis), unter Beachtung des Saldierungsverbots (§ 246 Abs. 2 HGB);
   debitorische Kreditoren und kreditorische Debitoren auf Personenkontenebene, keine pauschale Nettosaldierung von
   Sammelkonten. Umsetzung im Bilanzbericht: Wave D4b.
3. **BWA-Kontenzuordnung** als eigene, versionierte und konfigurierbare Zuordnung - keine ungepruefte Ableitung aus
   Kontonummern. Ein verifizierter L3-Export der BWA-Zuordnung liegt nicht vor; nicht belegte Zuordnungen sind
   fachlicher Entwurf. Umsetzung: Wave D5.

## Datenmodell

| Tabelle | Mandant | Inhalt |
|---|---|---|
| `kontenrahmen_vorlagen` | ohne (Referenzdaten) | Schluessel, Name, Version, Kontenrahmen, Quelle, Stand, Pruefsumme, Status (entwurf/freigegeben/gesperrt) |
| `kontenrahmen_vorlage_konten` | ohne | Konto (Text), Bezeichnung, Aktiva-/Passiva-/GuV-Code getrennt, Quellzeile, Pruefstatus |
| `konto_berichtszuordnungen` | ja, RLS | gewaehlte Zuordnung je Sachkonto, Gueltigkeit, Quelle (vorlage/kanzlei/manuell), Ausweisverfahren `ausweis` (fest/wechsel/personenkonten), Freigabe |
| `kontenplan_uebernahmen` | ja, RLS; Trigger lehnt Aendern und Loeschen ab | Protokoll: gewaehlt, angelegte Konten, Zuordnungen, Uebersprungenes mit Grund, wer, wann |

Testmandant: `domain_shared.tenants.settings.testmandant = true`. Eine Vorlage im Status `entwurf` geht nur in
Testmandanten, eine freigegebene in jeden Mandanten.

## Ablauf

1. **Probelauf** (schreibt nichts): `python scripts/kontenplan_vorlage_import.py --datei <Pfad ausserhalb des Repos>`
   oder `POST /api/v1/finance/kontenplan-vorlagen/probelauf`.
2. **Vorlage anlegen** (Betreiber): `... --datei <Pfad> --schreiben --stand JJJJ-MM-TT` - neue Version; dieselbe Datei
   ergibt dieselbe Version.
3. **Vergleich** je Mandant: `GET .../{vorlage_id}/vergleich` - Vorschlag, Konto im Kontenplan, bestehende Zuordnung,
   Status `neu`/`gleich`/`abweichend`.
4. **Uebernahme** (Finance-Admin): `POST .../{vorlage_id}/uebernehmen` mit den gewaehlten Konten - fehlende Sachkonten
   anlegen (Kontoart aus den Berichtscodes der Quelle), bestehende unveraendert, Zuordnung als Entwurf, Protokoll.
   Probeuebernahme aller konfliktfreien Konten in einen Testmandanten: `... --uebernehmen <id> --mandant <id> --ab ...`.
5. **Eigene Zuordnung** (Kanzlei/manuell) und **Freigabe** mit Begruendung; nur Freigegebenes wirkt in Berichten.
6. **Vorlage freigeben** (Betreiber, nach fachlicher Pruefung): `... --freigeben <id> --grund "..."`.

## Regeln beim Lesen

- Kontonummern bleiben Text; als Zahl gespeicherte Nummern werden auf die Kontolaenge (Standard 4) aufgefuellt.
- Die Aktiva-Spalte des L3-Exports enthaelt Aktiva- (1xxxx) und GuV-Codes (3xxxx); getrennt nach der ersten Ziffer.
  Andere Werte sind **Konflikt** und werden nicht umgedeutet oder uebernommen.
- Aktiva- und Passiva-Code: Pruefstatus `offen`, bei Uebernahme Ausweis `wechsel` als Vorschlag; Sammelkonten (Debitoren/Kreditoren) vor der Freigabe auf `personenkonten` stellen (Saldierungsverbot § 246 Abs. 2 HGB).
- Doppelte Kontonummer: beide Fundstellen sind Konflikt. Ohne Berichtscode: Konto wird nicht angelegt.
- Berichtscodes sind weder DATEV-BU noch UStVA-Kennzahl, ELSTER-Feld oder E-Bilanz-Element.

## Datenlage (04.12.2026)

Privater Probelauf des L3-Exports "Bilanz-Zuordnungen" (Stand 29.01.2019): 895 Zeilen, 849 geprueft, 45 offen (zwei
Bilanzseiten), 1 Konflikt (Konto 7777 mit Passiva-Code in der Aktiva-Spalte). Die BWA-Stammdaten (Zeilenaufbau)
liegen privat vor; eine Konto-zu-BWA-Zeile-Zuordnung nicht.

## Datenschutz

Das Repository ist oeffentlich. Kontenplan, Bezeichnungen, historische Betraege und Bankbezeichnungen gehoeren nicht
hinein - auch nicht in Fixtures oder Protokolle. Das Werkzeug lehnt Dateien im Repository ab und gibt nur Zahlen aus.
