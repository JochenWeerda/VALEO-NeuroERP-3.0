---
title: Migrations- und Schema-Drift-Gate
status: accepted
owner: Claude Code
type: reference
last_reviewed: 2026-12-06
---

# Migrations- und Schema-Drift-Gate

Anlass: Am 06.12.2026 wurde die Entwicklungsdatenbank `valeo_neuro_erp` ueber 45 Migrationen nachgezogen. Vorher
waren destruktive Schritte, Dubletten und Drift nur durch Lesen der Migrationen und Abfragen erkennbar. Das Gate macht
sie im Pull Request sichtbar.

## Pruefungen

| Pruefung | Skript | Wo | Wirkung |
|---|---|---|---|
| Destruktive Schritte | `scripts/check_migration_safety.py` | CI (Pull Request), vor_push | `DROP TABLE/COLUMN/SCHEMA`, Typaenderung, `SET NOT NULL`, `DELETE`, `TRUNCATE`, `RENAME` in `upgrade()` neuer Migrationen nur mit `# destruktiv: <Begruendung>`; leeres `downgrade()` nur mit `# irreversibel: <Begruendung>`; Aenderung einer gemergten Migration nur mit `# nachtrag-erlaubt: <Begruendung>` |
| Roundtrip | `scripts/check_migration_roundtrip.py` | CI (Pull Request) | neue Migrationen auf der frisch migrierten Datenbank zurueck- und wieder einspielen |
| Schema-Regeln | `scripts/generate_schema_constraints.py --check` | CI, vor_push | PK, UNIQUE, FK, CHECK, Ausschluss und Indizes des rein migrierten Schemas gleich `docs/admin/schema-constraints.json`; bei Drift laedt die CI den frischen Schnappschuss als Artefakt `fresh-schema-constraints` hoch |
| Fibu-Integration | `tests/test_fibu_integration.py` | CI, vor_push (betroffene Tests) | Vorlage -> Uebernahme -> Freigabe -> Buchungen -> Bilanzausweis = Jahresabschluss -> BWA mit SuSa-Abstimmung -> UStVA mit Steuerjournal -> Periodensperre |

In der CI laufen Roundtrip und Regel-Schnappschuss direkt nach `scripts/init_db.py --nur-migrationen`, also bevor
`create_all` und Seeds weitere Tabellen anlegen - damit entspricht die CI-Datenbank dem Pruefstand `valeo_probe`.

## Drift einer gewachsenen Datenbank (kein Gate)

```bash
python scripts/generate_schema_constraints.py --gegen postgresql://.../valeo_neuro_erp   # Regeln, die dort fehlen
python scripts/check_schema_drift.py ...                                                 # Tabellen, Spalten, Typen
```

Vor einer Migration einer gewachsenen Datenbank: Sicherung (`pg_dump -Fc`), statische Pruefung der ausstehenden
Migrationen, Dublettenpruefung fuer jede fehlende Eindeutigkeit, fehlende Regeln nur nachziehen, wenn die Daten sie
erfuellen. Fremdschluessel nicht blind anlegen (verwaiste Zeilen).

## Stand Entwicklungsdatenbank (06.12.2026)

Sicherung vor der Migration: `C:\Users\Jochen\valeo_sicherungen\valeo_neuro_erp_vor_migration_20261206.dump`.
45 Migrationen eingespielt. Vorher nachgezogen (0 Dubletten): 12 Eindeutigkeiten, `tenants.settings` text -> jsonb.
Entfernt durch die Altspeicher-Migrationen (laut Entscheidung 10.11. Testdaten): 3 Lieferscheine, 14 Bestellungen,
14 Altauftraege, 2 Abschluss-Checklisten. Verbleibende Drift: 40 Fremdschluessel, 42 Tabellen nur im frischen Schema,
79 nur in der Dev-Datenbank.
