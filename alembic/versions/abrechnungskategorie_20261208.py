"""Abrechnungskategorie A-D und Fibu-Behandlung je Position der Ernteabrechnung (08.12.2026).

Generisches Mengen-/Qualitaetsabrechnungsmodell (``app/core/abrechnungskategorien.py``): die berechneten Positionen
tragen Kategorie (A physisch, B Abrechnungsmenge, C Preis-/Qualitaetskorrektur, D Dienstleistung/Nebenkosten) und
Behandlung - reproduzierbar mit Formel und Regelversion. Rein additiv; leer fuer Summen- und Altpositionen.

Dazu die Belegarten fuer **tatsaechlichen physischen Schwund** (Trocknung, Reinigung, Lager) im Bestandsregister:
eigene Warenbewegungen, getrennt vom kaufmaennischen Mengenabzug, der den Bestand nie aendert.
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
        INSERT INTO domain_inventory.inventory_movement_types (movement_type, direction, is_delta, note) VALUES
            ('schwund_trocknung', -1, true, 'Physischer Trocknungsschwund (Wasserverlust gemessen) - eigene Warenbewegung.'),
            ('schwund_reinigung', -1, true, 'Physischer Reinigungsabgang (Besatz/Bruch ausgesondert) - eigene Warenbewegung.'),
            ('schwund_lager', -1, true, 'Physischer Lagerschwund (Inventur-/Waagedifferenz begruendet) - eigene Warenbewegung.')
        ON CONFLICT (movement_type) DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM domain_inventory.inventory_movement_types
        WHERE movement_type IN ('schwund_trocknung', 'schwund_reinigung', 'schwund_lager');
        ALTER TABLE domain_inventory.harvest_acceptance_positions
            DROP CONSTRAINT ck_harvest_position_kategorie_behandlung, DROP COLUMN behandlung, DROP COLUMN kategorie;
    """)
