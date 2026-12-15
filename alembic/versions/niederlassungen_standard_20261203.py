"""Systemniederlassungen je Mandant: 0 Hauptgeschaeftsstelle, 10 Strecke, 11 Vorkaeufe (03.12.2026).

Revision ID: niederlassungen_standard_20261203
Revises: beleg_artikel_indizes_20261203

Nutzervorgabe 03.12.2026: Jeder Beleg traegt eine Niederlassung; die Nummer bestimmt die Art (``app/core/
niederlassungen.py``). Ein Beleg ohne Angabe gehoert zur Hauptgeschaeftsstelle 0 - die muss es also geben. Belegte
Nummern bleiben unberuehrt (``ON CONFLICT DO NOTHING``).
"""
from __future__ import annotations

from alembic import op

revision = "niederlassungen_standard_20261203"
down_revision = "beleg_artikel_indizes_20261203"
branch_labels = None
depends_on = None

_SYSTEM = ((0, "Hauptgeschäftsstelle"), (10, "Strecke"), (11, "Vorkäufe"))
_MARKE = '{"angelegt_durch": "niederlassungen_standard_20261203"}'


def upgrade() -> None:
    for nummer, name in _SYSTEM:
        op.execute(
            "INSERT INTO domain_shared.branches (id, tenant_id, branch_number, name, address, is_active, created_at, "
            f"updated_at) SELECT gen_random_uuid()::text, t.id, {nummer}, '{name}', '{_MARKE}'::jsonb, TRUE, now(), "
            "now() FROM domain_shared.tenants t ON CONFLICT (tenant_id, branch_number) DO NOTHING")


def downgrade() -> None:
    op.execute("DELETE FROM domain_shared.branches WHERE address ->> 'angelegt_durch' = "
               "'niederlassungen_standard_20261203'")
