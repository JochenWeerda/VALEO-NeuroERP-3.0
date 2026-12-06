# ADR-089: Organe und Beschlüsse - Governance-Kern statt Fachrecht als Organbeschluss

**Status:** Accepted (Entscheidungen des Produktverantwortlichen vom 01.12.2026 zu Schnitt 11; Review-Punkt B, P0)
**Datum:** 2026-12-01

## Kontext

Der Ergebnisverwendungslauf (ADR-087) kennt Beschlüsse nur als Felder des Laufs (`beschluss` als JSON mit Datum und
Beträgen). Jeder Schritt verlangt technisch `finance_admin`. Damit galt: **Wer den Schritt klickt, "beschließt".**
Ein Buchhalter konnte eine Dividende "beschließen", die keine Generalversammlung beschlossen hat; ein Prüfer fand
keinen Nachweis, welches Organ wann mit welcher Mehrheit worüber entschied.

Drei Ebenen werden deshalb getrennt: **Organstruktur** (wer gehört welchem Organ an), **Beschlussverfahren** (wie
ein Organ wirksam entscheidet) und **technische Berechtigung** (wer im System eine Fachaktion auslösen darf).

## Entscheidung

### 1. Governance-Kern, nicht genossenschaftliche Sonderlösung

Beschlussverwaltung ist ein wiederverwendbarer Kern (`app/governance/`, `app/services/governance_beschluss_service.py`,
Tabellen `domain_shared.governance_*`). Die Genossenschaft ist der erste Nutzer; Investitionen, Kreditaufnahmen,
Grundstücksgeschäfte, Prokura oder zustimmungspflichtige Verträge (§ 23 Abs. 1 a-l der Referenzsatzung) und andere
Rechtsformen folgen über weitere Gegenstände und Organarten. Konzeptionelle Entitäten und ihre Umsetzung:

| Konzept | Umsetzung |
| --- | --- |
| GovernanceBody | `governance_gremien` (Organ, gültig von/bis - historisiert) |
| GovernanceMandate | `governance_mandate` (Person, Partner-/Mitglieds-ID, Identität, Funktion, Wahlbezirk, Stimmrecht, Amtszeit, Bestellungsnachweis; nur das Amtsende ist einmal setzbar) |
| GovernanceMeeting | `governance_sitzungen` (Sitzung, gemeinsame Sitzung, Umlauf, Versammlung; Veranlasser, Widerspruch, Protokoll im Docflow-Archiv mit SHA-256) |
| Resolution | `governance_beschluesse` (unveränderlich bis auf den erlaubten Zustandswechsel) |
| ResolutionVote | `governance_abstimmungen` (je Organ getrennt, mitwirkende Mandate, nur anfügen) |
| ResolutionEvidence | Protokoll an der Sitzung; `governance_nachweise` (Prüfungsbericht, Nachtragsprüfung) |
| ResolutionPolicy | Abschnitt `governance` des Satzungsprofils, geladen durch `beschlussordnung.lade_beschlussordnung` |
| ResolutionExecution | `fuehre_aus` - Prozessreferenz, Buchungen, einmalig (Teilindex auf `EXECUTED`) |

Wiederverwendet werden das Satzungsprofil (Versionen, ADR-087), das Docflow-Archiv (`domain_docflow.document_*`),
Partner- und Mitgliederstamm (IDs am Mandat) und die Keycloak-Rollen für das technische Auslösen.

### 2. Vertreterversammlung: aus der Satzung, mandantenspezifisch und historisiert

Ob General- oder Vertreterversammlung zuständig ist, bestimmt die Satzung (`governance.member_body`,
§ 43a GenG). Eine Umstellung allein wegen der Mitgliederzahl gibt es nicht. Beide sind alternative Ausprägungen des
Mitgliederorgans: Steht `GENERAL_ASSEMBLY` in der Zuständigkeit, beschließt das Mitgliederorgan der am Beschlusstag
geltenden Satzungsversion. Vertreter, Amtszeiten, Wahlbezirke und Ersatzvertreter sind Mandate; ihre
Beschlussregeln stehen eigens im Profil. Nach einem Satzungswechsel bleiben frühere Organe und Mandate für frühere
Beschlüsse erhalten (Gremium mit `gueltig_bis`, Beschluss mit `satzungsprofil_id`).

Die Referenzsatzung (RWG Niedersachsen Mitte eG) sieht **keine** Vertreterversammlung vor (§ 13: Vorstand,
Aufsichtsrat, Generalversammlung; § 30 q: deren Einführung beschlösse die Generalversammlung).

### 3. Rückvergütung: gemeinsame Sitzung, getrennte Abstimmung, ein Nachweis

Referenzsatzung § 23 Abs. 1 j, § 42a Abs. 1: Vorstand und Aufsichtsrat beraten gemeinsam und beschließen in getrennter
Abstimmung **vor Erstellung der Bilanz**. Beschlussfähig, wenn mehr als die Hälfte der Mitglieder des Vorstands
**und** mehr als die Hälfte der Mitglieder des Aufsichtsrats mitwirken (§ 23 Abs. 5); abgelehnt, wenn der Antrag nicht
die Mehrheit sowohl im Vorstand als auch im Aufsichtsrat findet (§ 23 Abs. 6); ein gemeinsames Protokoll mit den
Ergebnissen der getrennten Abstimmungen (§ 23 Abs. 7).

Verfahren: `JOINT_SESSION_SEPARATE_VOTES` (Standard), `CIRCULAR_RESOLUTION` (nur vom Vorsitzenden des Aufsichtsrats
oder seinem Stellvertreter veranlasst und ohne Widerspruch eines Mitglieds, § 23 Abs. 3), `SEPARATE_ORGAN_RESOLUTIONS`
nur, wo die Mandantensatzung es zulässt, `SINGLE_ORGAN_RESOLUTION` für alleinige Zuständigkeiten. Stimmen werden nie
zusammengezählt.

Mehrheit in jedem Organ: Mehrheit der gültig abgegebenen Stimmen; Enthaltungen und ungültige Stimmen zählen nicht;
Stimmengleichheit gilt als Ablehnung (§ 19 Abs. 2, § 25 Abs. 2, § 31 Abs. 1, § 33 Abs. 2). Die Generalversammlung
hat kein Quorum; Feststellung, Gewinnverwendung und Verlustdeckung beschließt sie mit einfacher Mehrheit (§§ 30 c, 31,
43, 44).

### 4. Treasury und Prüfungsverband: Fachrollen, keine Organfunktionen

| Klasse | Funktionen |
| --- | --- |
| `LEGAL_ORGAN` | Vorstand, Aufsichtsrat, Generalversammlung, Vertreterversammlung |
| `BUSINESS_ROLE` | Finanzbuchhaltung, Treasury, Controlling, Geschäftsführung ohne Organstellung, Beschlussverwaltung |
| `EXTERNAL_ASSURANCE_ROLE` | Prüfungsverband, genossenschaftlicher Prüfer, Wirtschaftsprüfer, Steuerberater |
| `TECHNICAL_ROLE` | Systemadministration, KI-Agent (technische Dienstidentität) |

Nur Organe stimmen ab (`governance_gremien.organ` lässt nichts anderes zu). Externe Prüfrollen hinterlegen Nachweise
(`weise_nach` prüft die Klasse); sie erhalten keine Stimmrechte und keine Buchungsrechte. Mandanten- und
auftragsbezogene Prüfungszugänge (Dokumentenzugriff) folgen mit den Masken.

### 5. Gefasst ist nicht wirksam

`DRAFT -> PROPOSED -> VOTED | REJECTED`; `VOTED -> PENDING_EFFECTIVENESS | EFFECTIVE`; `PENDING_EFFECTIVENESS -> EFFECTIVE`;
`EFFECTIVE -> EXECUTED`; `VOTED | PENDING_EFFECTIVENESS | EFFECTIVE -> REVOKED | SUPERSEDED` (nur durch einen
Folgebeschluss, der den alten ausdrücklich aufhebt oder ersetzt - erst wenn er selbst wirksam wird).

Wirksam wird ein gefasster Beschluss erst, wenn
* zu jeder Abstimmung das Protokoll archiviert ist (Docflow, SHA-256),
* eine **zweite Person** ihn bestätigt, die am Beschlusstag Vorsitz oder Stellvertretung in Vorstand oder
  Aufsichtsrat innehat (Referenzannahme: § 23 Abs. 4, § 25 Abs. 1; je Satzung anpassbar), und
* bei Feststellung, Gewinnverwendung oder Verlustdeckung kein Prüfungsbericht über einen **anderen** Abschluss
  vorliegt - sonst wartet er auf die Nachtragsprüfung des festgestellten Abschlusses (§ 48 Abs. 2 GenG; Vergleich
  über den Abschluss-Hash).

Die technische Zweitbestätigung ersetzt weder Abstimmung noch Prüfungsnachweis - sie dokumentiert sie.

### 6. Sicherheitsvertrag der Ausführung

Ein wirksamer Beschluss allein genügt nicht. Ausgeführt wird nur mit technischer Berechtigung (Zugang), im
Mandantenkontext, im zulässigen Prozesszustand (Lauf), mit **genau** dem beschlossenen Inhalt (kanonisches JSON,
SHA-256 - weicht ein Betrag oder eine Berechnungsgrundlage ab, ist die Ausführung gesperrt und ein neuer Beschluss
nötig), durch eine andere Person als die erfassende, einmal (wiederholter Aufruf liefert die erste Ausführung) und mit
Ereignisprotokoll. KI-Agenten dürfen Beschlüsse vorbereiten, simulieren und dokumentieren, aber keine erfassen,
bestätigen oder ersetzen (`forbiddenForAgents` in den Masken).

Datenbankseitig: Inhalt, Gegenstand, Verfahren, Satzungsversion und Hash sind per Trigger unveränderlich, erlaubt ist
nur der Zustandswechsel der Tabelle oben; Abstimmungen, Nachweise und Ereignisse sind nur anfügbar; Beschlüsse,
Sitzungen und Mandate werden nicht gelöscht. Die Trigger gelten auch für den Tabelleneigentümer. RLS je Befehl.

## Abgrenzung

* Keine Abstimmung im System (keine Online-Generalversammlung); erfasst wird das Ergebnis einer Sitzung.
* Keine qualifizierte elektronische Signatur; das Protokoll ist archiviert und gehasht.
* Befangenheit (§ 19 Abs. 5, § 25 Abs. 6) wird über die Liste der Mitwirkenden abgebildet: Befangene wirken nicht mit.

## Umsetzung (je ein PR)

1. **Kern** (dieser PR): Regelwerk, Migration, Dienst, Abnahmetests gegen den Prüfstand.
2. **Lauf**: Beschlussschritte der Ergebnisverwendung nehmen eine Beschluss-ID statt Datum und Beträgen; der Lauf
   prüft Wirksamkeit und Inhalt vor dem Buchen und vermerkt die Ausführung; Funktionstrennung Beschluss
   erfassen/Verwendung buchen und Mitglieder abrechnen/auszahlen; Musterjahrtest mit Beschlüssen.
3. **Masken und Zugänge**: Studio-Masken Organe/Mandate, Sitzungen, Beschlüsse; REST, MCP und CLI über die
   Maskenlaufzeit (Vorschau ohne Wirkung, ADR-088); Prüfungszugang für externe Rollen.

## Fachliche Prüfpunkte

* § 39 Satz 4 Referenzsatzung (Verwendung anderer Ergebnisrücklagen durch Vorstand und Aufsichtsrat) neben § 44 Abs. 1
  (Verlustdeckung durch die Generalversammlung): Braucht eine Verlustdeckung aus anderen Ergebnisrücklagen zusätzlich
  einen gemeinsamen Beschluss? Mit Prüfungsverband klären; bis dahin verlangt das System nur den Beschluss der
  Generalversammlung.
* Wer bestätigt GV-Beschlüsse? Referenzannahme: Vorsitz von Aufsichtsrat oder Vorstand (Versammlungsleitung § 29,
  Niederschrift § 35 Abs. 2).

## Konsequenzen

* Zu jeder Buchung führt ein Weg zum Beschluss, zum Organ, zur getrennten Abstimmung, zum Protokoll und zur
  Satzungsversion.
* Ein Satzungsprofil ohne Abschnitt `governance` trägt keine Beschlüsse; Mandanten legen dafür eine neue
  Satzungsversion an (ADR-087: Versionen sind unveränderlich).
* Die REST-/Maskenwege der Beschlussschritte ändern im Lauf-PR ihren Rumpf.
