"""Gutschriftsverfahren: Vereinbarung mit Gueltigkeit, steuerlicher Widerspruch (03.12.2026, Steuer-Wave B).

Revision ID: selbstfakturierung_20261203
Revises: ust_id_pruefungen_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitt 4 (§ 14 Abs. 2 Satz 2-3, § 14c, § 15 UStG,
Abschn. 14.3 UStAE):

- Die Selbstfakturierung braucht eine **vorherige** Vereinbarung; sie bekommt Vereinbarungsdatum, Gueltigkeit und
  Nachweis (``business_partner_billing_configs``).
- Der **Widerspruch** des Lieferanten gegen die Gutschrift ist kein kaufmaennischer Streitfall: Er nimmt ihr die
  Wirkung als Rechnung, der Vorsteuerabzug daraus ist zu korrigieren. Festgehalten am Gutschriftssatz
  (``self_billing_invoices``) - ohne das Dokument zu ueberschreiben.
"""
from __future__ import annotations

from alembic import op

revision = "selbstfakturierung_20261203"
down_revision = "ust_id_pruefungen_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_crm.business_partner_billing_configs
            ADD COLUMN gutschrift_vereinbart_am date,
            ADD COLUMN gutschrift_gueltig_ab date,
            ADD COLUMN gutschrift_gueltig_bis date,
            ADD COLUMN gutschrift_nachweis text,
            ADD CONSTRAINT ck_gutschrift_zeitraum
                CHECK (gutschrift_gueltig_bis IS NULL OR gutschrift_gueltig_ab IS NULL
                       OR gutschrift_gueltig_bis >= gutschrift_gueltig_ab)
    """)
    op.execute("""
        ALTER TABLE domain_finance.self_billing_invoices
            ADD COLUMN widerspruch_am timestamptz,
            ADD COLUMN widerspruch_grund text,
            ADD COLUMN widerspruch_von varchar(64),
            ADD COLUMN vorsteuer_korrektur varchar(10) NOT NULL DEFAULT 'keine',
            ADD CONSTRAINT ck_vorsteuer_korrektur CHECK (vorsteuer_korrektur IN ('keine', 'offen', 'erledigt'))
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_finance.self_billing_invoices
            DROP CONSTRAINT IF EXISTS ck_vorsteuer_korrektur,
            DROP COLUMN IF EXISTS vorsteuer_korrektur,
            DROP COLUMN IF EXISTS widerspruch_von,
            DROP COLUMN IF EXISTS widerspruch_grund,
            DROP COLUMN IF EXISTS widerspruch_am
    """)
    op.execute("""
        ALTER TABLE domain_crm.business_partner_billing_configs
            DROP CONSTRAINT IF EXISTS ck_gutschrift_zeitraum,
            DROP COLUMN IF EXISTS gutschrift_nachweis,
            DROP COLUMN IF EXISTS gutschrift_gueltig_bis,
            DROP COLUMN IF EXISTS gutschrift_gueltig_ab,
            DROP COLUMN IF EXISTS gutschrift_vereinbart_am
    """)
