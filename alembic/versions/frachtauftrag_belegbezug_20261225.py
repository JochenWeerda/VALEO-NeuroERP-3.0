"""Frachtauftrag mit Belegbezug, Gewicht und Frachtpreis (M4 LO-05, 25.12.2026).

Bis hierhin entstand ein Frachtauftrag nur von Hand; der Bezug zum Einkaufslieferschein war eine freie Belegnummer,
Gewicht und Preis gab es nicht. ``public.einkauf_frachtauftraege`` bekommt:

* ``lieferschein_id`` - der Einkaufslieferschein, aus dem der Auftrag abgeleitet ist; je Lieferschein und Mandant
  hoechstens ein Frachtauftrag (Teilindex).
* ``gewicht_kg`` und ``fracht_preis`` - nicht negativ (Pruefbedingungen).

Revision ID: frachtauftrag_belegbezug_20261225
Revises: kunden_unterlagen_20261224
"""
from __future__ import annotations

from alembic import op

revision = "frachtauftrag_belegbezug_20261225"
down_revision = "kunden_unterlagen_20261224"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE public.einkauf_frachtauftraege
            ADD COLUMN IF NOT EXISTS lieferschein_id text,
            ADD COLUMN IF NOT EXISTS gewicht_kg numeric(14, 3),
            ADD COLUMN IF NOT EXISTS fracht_preis numeric(14, 2)
    """)
    op.execute("""
        ALTER TABLE public.einkauf_frachtauftraege
            ADD CONSTRAINT ck_einkauf_frachtauftrag_gewicht CHECK (gewicht_kg IS NULL OR gewicht_kg >= 0),
            ADD CONSTRAINT ck_einkauf_frachtauftrag_preis CHECK (fracht_preis IS NULL OR fracht_preis >= 0)
    """)
    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_einkauf_frachtauftrag_lieferschein
            ON public.einkauf_frachtauftraege (tenant_id, lieferschein_id)
            WHERE lieferschein_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.uq_einkauf_frachtauftrag_lieferschein")
    op.execute("""
        ALTER TABLE public.einkauf_frachtauftraege
            DROP CONSTRAINT IF EXISTS ck_einkauf_frachtauftrag_preis,
            DROP CONSTRAINT IF EXISTS ck_einkauf_frachtauftrag_gewicht,
            DROP COLUMN IF EXISTS fracht_preis,
            DROP COLUMN IF EXISTS gewicht_kg,
            DROP COLUMN IF EXISTS lieferschein_id
    """)
