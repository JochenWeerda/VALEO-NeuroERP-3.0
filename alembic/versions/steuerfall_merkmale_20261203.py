"""Merkmale fuer die Steuerfindung am Artikel (03.12.2026, Steuer-Wave C).

Revision ID: steuerfall_merkmale_20261203
Revises: selbstfakturierung_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitt 3: § 24 UStG gilt nur fuer selbst erzeugte
land- und forstwirtschaftliche Erzeugnisse, nie fuer zugekaufte Handelsware eines pauschalierenden Landwirts. Der
Artikel sagt deshalb, ob er ein solches Urerzeugnis ist (Getreide, Raps, Kartoffeln, Holz ...) und ob es
forstwirtschaftlich ist (5,5 % statt 7,8 %). Standard: nein - ohne Merkmal kein § 24.
"""
from __future__ import annotations

from alembic import op

revision = "steuerfall_merkmale_20261203"
down_revision = "selbstfakturierung_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.articles
            ADD COLUMN urerzeugnis boolean NOT NULL DEFAULT FALSE,
            ADD COLUMN forstwirtschaftlich boolean NOT NULL DEFAULT FALSE
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.articles
            DROP COLUMN IF EXISTS forstwirtschaftlich,
            DROP COLUMN IF EXISTS urerzeugnis
    """)
