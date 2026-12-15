"""Vorsteuerkorrektur nach Widerspruch gegen eine Gutschrift: Verweis auf die Korrekturbuchung (Steuer-Wave D3d).

Revision ID: gutschrift_vorsteuerkorrektur_20261206
Revises: datev_journalexport_20261206

§ 14 Abs. 2 Satz 3 UStG: Mit dem wirksamen Widerspruch verliert die Gutschrift ihre Wirkung als Rechnung - ex nunc
(BFH XI R 41/20); die Vorsteuer wird im Voranmeldungszeitraum des Widerspruchs berichtigt (Abschn. 14.3 Abs. 4 UStAE,
BFH XI R 25/11). Die Korrektur ist eine eigene gebuchte Journalbuchung; die Gutschrift und ihre Buchung bleiben
unveraendert. ``vorsteuer_korrektur_journal_id`` haelt den Bezug fest (nullbar: Altbestand, nicht gebuchte Gutschrift).
"""
from __future__ import annotations

from alembic import op

revision = "gutschrift_vorsteuerkorrektur_20261206"
down_revision = "datev_journalexport_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_finance.self_billing_invoices "
               "ADD COLUMN IF NOT EXISTS vorsteuer_korrektur_journal_id varchar(36)")


def downgrade() -> None:
    op.execute("ALTER TABLE domain_finance.self_billing_invoices DROP COLUMN IF EXISTS vorsteuer_korrektur_journal_id")
