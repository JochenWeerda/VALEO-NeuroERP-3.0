"""WE/RE-Mengenabzug bei Schlussabrechnung (Z2c, 08.12.2026).

Eine Eingangsrechnung bzw. Gutschrift mit ``lieferabschluss.schlussabrechnung = ja`` schliesst die Lieferung ab: die
nicht berechnete Restmenge der WE/RE-Position (Feuchte, Besatz, Gewichtsdifferenz) wird als **Abzug** verrechnet - WE/RE
an Wareneinsatz der Lieferung. Die Verrechnungszeile traegt Art und Grund. Rein additiv.
"""
from alembic import op

revision = "we_re_abzug_20261208"
down_revision = "strecke_altstruktur_entfernen_20261208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_erp.we_re_verrechnungen
            ADD COLUMN art text NOT NULL DEFAULT 'rechnung' CHECK (art IN ('rechnung', 'abzug')),
            ADD COLUMN abzugsgrund text,
            ADD CONSTRAINT ck_we_re_abzug_begruendet CHECK (art <> 'abzug' OR coalesce(trim(abzugsgrund), '') <> '');
        DROP INDEX domain_erp.ux_we_re_verrechnung_einmal;
        CREATE UNIQUE INDEX ux_we_re_verrechnung_einmal ON domain_erp.we_re_verrechnungen
            (tenant_id, position_id, rechnung_position_id, art) WHERE NOT aufgehoben;
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX domain_erp.ux_we_re_verrechnung_einmal;
        CREATE UNIQUE INDEX ux_we_re_verrechnung_einmal ON domain_erp.we_re_verrechnungen
            (tenant_id, position_id, rechnung_position_id) WHERE NOT aufgehoben;
        ALTER TABLE domain_erp.we_re_verrechnungen DROP CONSTRAINT ck_we_re_abzug_begruendet,
            DROP COLUMN abzugsgrund, DROP COLUMN art;
    """)
