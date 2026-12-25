"""Lieferavis mit Lieferschein, Tour und Zustellung (M4 LO-08, 25.12.2026).

Bis hierhin nannte ``domain_shared.lieferavise`` den Lieferschein nur als Freitext (``lieferschein_nr``), ohne Bezug
zum Beleg oder zur Tour; ein Abgleich nach der Zustellung war nicht moeglich. Neu:

* ``lieferschein_id`` - der Verkaufslieferschein (DocFlow ``sales_delivery``), aufgeloest beim Anlegen.
* ``tour_id`` - die Tour, deren Stopp den Lieferschein ausliefert (beim Anlegen oder spaetestens beim Abgleich).
* ``zugestellt_am`` - Zeitpunkt der Zustellung laut Tourstopp; gesetzt vom Abgleich, der das Avis abschliesst.

Revision ID: lieferavis_beleg_tour_20261225
Revises: frachtauftrag_belegbezug_20261225
"""
from __future__ import annotations

from alembic import op

revision = "lieferavis_beleg_tour_20261225"
down_revision = "frachtauftrag_belegbezug_20261225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.lieferavise
            ADD COLUMN IF NOT EXISTS lieferschein_id text,
            ADD COLUMN IF NOT EXISTS tour_id text,
            ADD COLUMN IF NOT EXISTS zugestellt_am timestamptz
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_lieferavise_lieferschein "
               "ON domain_shared.lieferavise (tenant_id, lieferschein_id) WHERE lieferschein_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS domain_shared.ix_lieferavise_lieferschein")
    op.execute("""
        ALTER TABLE domain_shared.lieferavise
            DROP COLUMN IF EXISTS zugestellt_am,
            DROP COLUMN IF EXISTS tour_id,
            DROP COLUMN IF EXISTS lieferschein_id
    """)
