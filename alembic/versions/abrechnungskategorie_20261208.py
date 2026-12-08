"""Abrechnungskategorie A-D und Fibu-Behandlung je Position der Ernteabrechnung (08.12.2026).

Generisches Mengen-/Qualitaetsabrechnungsmodell (``app/core/abrechnungskategorien.py``): die berechneten Positionen
tragen Kategorie (A physisch, B Abrechnungsmenge, C Preis-/Qualitaetskorrektur, D Dienstleistung/Nebenkosten) und
Behandlung - reproduzierbar mit Formel und Regelversion. Rein additiv; leer fuer Summen- und Altpositionen.
"""
from alembic import op

revision = "abrechnungskategorie_20261208"
down_revision = "we_re_abzug_20261208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.harvest_acceptance_positions
            ADD COLUMN kategorie char(1) CHECK (kategorie IN ('A', 'B', 'C', 'D')),
            ADD COLUMN behandlung text CHECK (behandlung IN ('menge', 'anschaffungspreiskorrektur',
                'erloesschmaelerung', 'anschaffungsnebenkosten', 'dienstleistung')),
            ADD CONSTRAINT ck_harvest_position_kategorie_behandlung CHECK (
                kategorie IS NULL AND behandlung IS NULL
                OR kategorie IN ('A', 'B') AND behandlung = 'menge'
                OR kategorie = 'C' AND behandlung IN ('anschaffungspreiskorrektur', 'erloesschmaelerung')
                OR kategorie = 'D' AND behandlung IN ('anschaffungsnebenkosten', 'dienstleistung'));
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.harvest_acceptance_positions
            DROP CONSTRAINT ck_harvest_position_kategorie_behandlung, DROP COLUMN behandlung, DROP COLUMN kategorie;
    """)
