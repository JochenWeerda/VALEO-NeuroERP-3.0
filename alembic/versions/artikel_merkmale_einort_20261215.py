"""Artikelmerkmale je an einem Ort (Plan 15.12.2026, Paket 2.1; Coverage-Matrix Artikelmodell Abschnitt 6).

- Chargenpflicht: ``chargenpflicht`` fuehrt (Maske, Belegposition, FEFO); ``chargen_nr_erforderlich`` war die zweite
  Spalte derselben Sache.
- Bio: ``bio_kennzeichnung`` fuehrt (Maske, Portal-Shop); ``bioware`` war die zweite Spalte.
- Alternative EAN: ``alt_ean_code`` am Artikel (wie L3 "alternative EAN"); die Tabelle ``article_alternative_eans``
  legte nur ``create_all`` an, keine Migration, und niemand las sie.

Gesetzte Werte der entfallenden Spalten gehen vorher in die fuehrende ueber (ODER), damit nichts verloren geht.

Revision ID: artikel_merkmale_einort_20261215
Revises: artikel_redundanzen_20261214
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "artikel_merkmale_einort_20261215"
down_revision = "artikel_redundanzen_20261214"
branch_labels = None
depends_on = None

_ARTIKEL = "domain_inventory.articles"

# destruktiv: chargen_nr_erforderlich/bioware sind Zweitspalten von chargenpflicht/bio_kennzeichnung (Werte vorher per
# ODER uebernommen); article_alternative_eans legte nur create_all an, niemand las oder schrieb sie. Entwicklungsphase
# ohne Produktivdaten (Entscheidung 08.12.2026).


def upgrade() -> None:
    op.execute(f"UPDATE {_ARTIKEL} SET chargenpflicht = TRUE WHERE chargen_nr_erforderlich AND NOT chargenpflicht")
    op.execute(f"UPDATE {_ARTIKEL} SET bio_kennzeichnung = TRUE WHERE bioware AND NOT bio_kennzeichnung")
    op.drop_column("articles", "chargen_nr_erforderlich", schema="domain_inventory")
    op.drop_column("articles", "bioware", schema="domain_inventory")
    op.execute("DROP TABLE IF EXISTS domain_inventory.article_alternative_eans")


def downgrade() -> None:
    op.add_column("articles", sa.Column("bioware", sa.Boolean(), nullable=True, server_default=sa.text("false")),
                  schema="domain_inventory")
    op.add_column("articles", sa.Column("chargen_nr_erforderlich", sa.Boolean(), nullable=True,
                                        server_default=sa.text("false")), schema="domain_inventory")
    op.execute(f"UPDATE {_ARTIKEL} SET chargen_nr_erforderlich = chargenpflicht, bioware = bio_kennzeichnung")
