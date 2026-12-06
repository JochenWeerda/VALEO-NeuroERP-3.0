"""Vollständiger Belegnachweis gespeicherter Drei-Wege-Abgleiche."""
from alembic import op

revision = "match_belegnachweis_20261206"
down_revision = "gutschrift_vorsteuerkorrektur_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_procurement.procurement_match_results
            ADD COLUMN wareneingang_ids text[],
            ADD COLUMN eingangsrechnung_ids text[],
            ADD CONSTRAINT ck_match_belegnachweis_vollstaendig CHECK (
                (wareneingang_ids IS NULL AND eingangsrechnung_ids IS NULL)
                OR (
                    wareneingang_ids IS NOT NULL AND eingangsrechnung_ids IS NOT NULL
                    AND array_position(wareneingang_ids, NULL) IS NULL
                    AND array_position(eingangsrechnung_ids, NULL) IS NULL
                    AND gr_id IS NOT DISTINCT FROM CASE
                        WHEN cardinality(wareneingang_ids) = 1 THEN wareneingang_ids[1] END
                    AND ap_invoice_id IS NOT DISTINCT FROM CASE
                        WHEN cardinality(eingangsrechnung_ids) = 1 THEN eingangsrechnung_ids[1] END
                )
            )
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_procurement.procurement_match_results
            DROP COLUMN wareneingang_ids, DROP COLUMN eingangsrechnung_ids
    """)
