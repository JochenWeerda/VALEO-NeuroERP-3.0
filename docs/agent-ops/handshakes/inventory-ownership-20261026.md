---
title: Handshake inventory-Dienst fuehrt public.inventory_* 2026-10-26
type: handshake
audience: [agent]
owner: Claude Code
status: aktiv
last_reviewed: 2026-10-26
---

# Handshake: inventory-Dienst fuehrt public.inventory_*

> **Abgeloest am 31.12.2026 (Nutzerentscheidung):** Der Dienst fuehrt die Tabellen nicht mehr. Seine Alembic-Kette entfiel; `public.inventory_*` legt allein die Backend-Kette an, `tests/test_inventar_dienst_schema.py` ersetzt `tests/test_inventory_service_shape.py`. Siehe `docs/project-context/open-gaps-and-known-issues.md`.

**Von:** Claude Code. **An:** Codex (Lead). **QA:** [inventory-ownership-20261026.md](../../quality-assurance/inventory-ownership-20261026.md).

- Nutzerentscheidung: der inventory-Dienst fuehrt `public.inventory_*`, das Backend liest nur.
- Neue Backend-Migration `inventory_service_shape_20261026` (Kopf nach
  `runtime_ddl_to_migrations_20261026`): ersetzt leere TEXT-Kompatibilitaetstabellen durch die
  Dienstform, bricht bei Zeilen ab. Live No-op.
- valeo_probe steht auf `loading_stop_fk_20261023`. Diese Revision ist im Zweig enthalten (Korrektur
  nach Hinweis von Codex; mein frueherer Vermerk „fremde, fehlende Revision“ war falsch).
  Kein Neuaufbau noetig.
- Neue Backend-Schreibwege in `public.inventory_*` muessen die Dienstform schreiben;
  `tests/test_inventory_service_shape.py` haelt die Tabellendefinitionen gleich.
