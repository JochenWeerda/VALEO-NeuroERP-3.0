"""Auszifferung kennt ihre Zahlungsbuchung (Z2, 08.12.2026): journal_entry_id an domain_shared.op_auszifferungen.

Damit laesst sich eine Auszifferung sauber stornieren (Gegenbuchung der Zahlung, OP wieder offen). Rein additiv,
nullable - Altsaetze ohne Buchung bleiben, wie sie sind.
"""
from alembic import op

revision = "auszifferung_journal_20261208"
down_revision = "partner_bankverbindungen_20261207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_shared.op_auszifferungen ADD COLUMN journal_entry_id varchar(36)")


def downgrade() -> None:
    op.execute("ALTER TABLE domain_shared.op_auszifferungen DROP COLUMN journal_entry_id")
