# M3 Gap-Analyse: Architekturhaertung und genossenschaftliche Abschlussintegration (30.11.2026)

Grundlage: Vorgaben des Produktverantwortlichen vom 30.11.2026 (A-H). Stand `main` nach PR #251 plus PR #253
(Studio-Masken der Ergebnisverwendung, offen). Jede Zeile nennt Ist (mit Code-/Testreferenz) und was fehlt.

## A Preview/Execute (P0) - in diesem PR behoben, Rest offen

| Punkt | Ist | Luecke |
| --- | --- | --- |
| Vorschau ohne Wirkung | Bis heute je Weg; 128 von 342 Maskenaktionen ignorierten `_mode` (ADR-088). **Jetzt:** Schranke + nur lesende Transaktionen, `app/core/vorschau.py` | - |
| Keine Buchung/Zahlung/Beschluss/Outbox/externer Aufruf in der Vorschau | Schranke laesst nur Vertragswege durch; DB nur lesend | MCP-Werkzeuge (`mcp_execution_service.py`) laufen nicht ueber die Schranke |
| Execute prueft Rechte und Zustand erneut | `run_delegated_mask_action` prueft im Ausfuehrungsmodus erneut (`mask_action_runtime_service.py`) | Wege ausserhalb der Maskenlaufzeit: je Weg |
| Geaenderte Daten zwischen Vorschau und Ausfuehrung | Nur `requiresExpectedVersion` (versionierte Objekte) | Allgemeiner Vorschau-Fingerabdruck |
| Transaktional, idempotent, parallel geschuetzt | Maskenlaufzeit: Savepoint, Wiederholschluessel unter `pg_advisory_xact_lock` | Wege ohne Maskenlaufzeit: je Weg |
| Unveraenderbares Audit | `domain_crm.crm_action_audit_log`, keine Sperre gegen UPDATE/DELETE in den Migrationen | Append-only-Regel |
| Zentrale Vertragstests | **Neu:** `tests/test_vorschau_vertrag.py` (alle Maskenaktionen gegen den Pruefstand) | MCP-Vertrag |

## B Organrollen und Beschluesse (P0) - entschieden 01.12.2026 (ADR-089), Kern in Umsetzung

Entscheidungen: Mitgliederorgan aus der Satzung (keine Umstellung nach Mitgliederzahl); Rueckverguetung in gemeinsamer
Sitzung mit getrennter Abstimmung (Referenzsatzung § 23); Treasury und Pruefungsverband sind Fach- bzw. externe
Pruefrollen; Beschlussverwaltung als Governance-Kern; gefasst != wirksam (§ 48 Abs. 2 GenG).

| Punkt | Ist | Luecke |
| --- | --- | --- |
| Organfunktionen je Mandant | Rollenkatalog `config/keycloak/fachrollen.json`: nur `FINANCE_LESEN/BEARBEITEN/ADMIN`; alle Laufschritte `finance_admin` (`genossenschaft_ergebnisverwendung.py`) | Vorstand, Aufsichtsrat, General-/Vertreterversammlung, Treasury, Pruefer |
| Beschlussnachweis | Lauf speichert `beschluss` (JSON) mit Datum; Satzungsprofil kennt `beschluss_organ`; Protokoll nennt den Akteur | Eigenes Beschlussobjekt: Organ, Gegenstand, Satzungsversion, Abstimmungsergebnis, Protokoll-Dokument, Wirksamkeit, Verantwortliche, Geschaeftsjahr |
| Technische Freigabe != Organbeschluss | Nicht getrennt: wer den Schritt ausloest, "beschliesst" | Schritt verlangt einen erfassten, wirksamen Beschluss |
| Funktionstrennung | Nur "Pruefen" verlangt eine andere Person als "Berechnen" (`pruefe`, Service) | Weitere Paare (Beschlusserfassung/Buchung, Abrechnung/Auszahlung) |

## C Rueckverguetung je Sparte (P1)

Ist: `beschliesse_rueckverguetung(sparten=...)` mit `art` BEZUG/ABSATZ, Konten, einheitlichem Satz; Hoechstbetrag
§ 22 KStG vereinfacht; USt-Korrektur aus dem Originalbeleg (Schnitt 5). Luecke: Sparten-Dialog in der Maske (heute
nur Nachweis-Weg), weitere steuerlich qualifizierte Sparten, gespeicherter Berechnungsnachweis je Sparte im Beschluss.

## D Mitgliederabrechnung (P2)

Ist: `domain_shared.geno_mitgliederabrechnungen` (Migration `geno_mitgliederabrechnung_20261130`) mit Betraegen, ohne
Empfaengerdaten; Maske zeigt die Mitglieds-ID. Luecke: Name/Firma, Mitgliedsnummer und Status aus dem Partnerstamm
anzeigen; zum Abrechnungszeitpunkt massgebliche Empfaengerdaten in der Abrechnung festhalten.

## E Entwicklungsumgebung (P1)

Ist: Worktrees haben kein `node_modules`; der Commit-Hook (`scripts/run-staged-checks.cjs`) loest ESLint aus dem
Worktree auf und scheitert ohne Junction auf einen fremden Baum (30.11.: `wt-depsec` unvollstaendig). Lockfile:
`pnpm-lock.yaml` im Wurzelverzeichnis. Luecke: Bootstrap-Skript je Worktree (`pnpm install --frozen-lockfile`),
dokumentiert und in CI gleich geprueft.

## F Schnitt 9 Musterjahr (P0)

Ist: ein Gewinnjahr bis zur gebuchten Verwendung (`tests/test_genossenschaft_ergebnisverwendung_lauf.py`), Verlustjahr
getrennt (`tests/test_genossenschaft_verlustdeckung.py`), Saldenvortrag fuer abweichende Geschaeftsjahre
(`f8d654b54`), DATEV-Export allgemein (`app/services/finance_datev_service.py`). Luecke: drei Jahre in Folge
(Gewinn mit Rueckverguetung und Dividende, Verlust mit Deckung, Erholung mit Wiederauffuellung der Guthaben) mit
Rücklagen- und Mitgliederkapitalspiegel, KapESt-Verbindlichkeit, DATEV-Export, Perioden-/Abschlusssperren,
Wiederanlauf, parallelen Buchungsversuchen und Mandantentrennung.

## G Production Gates

SEPA-Grundlage vorhanden (`finance_sepa_service.py`, `sepa_xml_generator.py`), Auszahlung des Laufs noch ohne
Zahlungslauf. KapESt-Anmeldung, BZSt-Meldungen und ERiC fehlen; ERiC wird als optionale, separat lizenzierte
Laufzeit angebunden, ohne Bibliotheken im Repository.

## Schnittfolge (M3)

| Schnitt | Inhalt | Stand |
| --- | --- | --- |
| 8 | Studio-Masken der Ergebnisverwendung | PR #253 |
| 10a | Vorschau ohne Wirkung: Schranke, nur lesend, Vertragstest (ADR-088) | PR #254 |
| 9 | Musterjahr ueber drei Jahre, DATEV, Saldenvortrag | PR #255 |
| 10b | MCP-Vertrag, Vorschau-Fingerabdruck, Append-only-Audit | |
| 11a | Governance-Kern: Organe, Mandate, Sitzungen, Beschluesse (ADR-089) | dieser PR |
| 11b | Lauf verlangt wirksamen Beschluss, Funktionstrennung, Musterjahr mit Beschluessen | |
| 11c | Masken, REST/MCP/CLI, Pruefungszugang | |
| 12 | Rueckverguetungsdialog je Sparte, Mitgliederabrechnung mit Partnerstamm | |
| 13 | SEPA-Auszahlung, KapESt-Anmeldung, BZSt, ERiC optional | |
| 14 | Production Readiness, Mehrjahresabnahme | |
| - | Worktree-Bootstrap (E) | eigener kleiner PR |
