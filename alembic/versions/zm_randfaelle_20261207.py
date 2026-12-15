"""ZM-Randfaelle nach Review 07.12.2026: Belegdatum neben dem Aenderungszeitpunkt, begruendete Fristausnahme.

Rein additiv. Bestehende Saetze bleiben unveraendert (beide Spalten nullable); neue Berichtigungen verlangen
``erkannt_am`` oder eine begruendete Ausnahme in der Anwendung.
"""
from alembic import op

revision = "zm_randfaelle_20261207"
down_revision = "zm_entgeltaenderungen_20261207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_erp.zm_entgeltaenderungen ADD COLUMN belegdatum date;
        ALTER TABLE domain_erp.zm_belegberichtigungen ADD COLUMN frist_ausnahme text;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.zm_belegberichtigungen DROP COLUMN frist_ausnahme")
    op.execute("ALTER TABLE domain_erp.zm_entgeltaenderungen DROP COLUMN belegdatum")
