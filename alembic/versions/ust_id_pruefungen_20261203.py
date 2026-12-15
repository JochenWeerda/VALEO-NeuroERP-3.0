"""Pruefprotokoll der USt-IdNr. (VIES/BZSt) je Mandant (03.12.2026, Steuer-Wave B).

Revision ID: ust_id_pruefungen_20261203
Revises: partner_steuerstatus_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitt 6: jede Pruefung einer auslaendischen
EU-USt-IdNr. wird festgehalten - gepruefte und anfragende Nummer, Zeitpunkt, Provider, Status, Transaktionsreferenz,
qualifiziertes Ergebnis, Belegreferenz und die naechste (risikobasierte) Wiederholung. Ein technischer Ausfall ist ein
eigener Status (``SERVICE_UNAVAILABLE``), nie "ungueltig" und nie automatisch "gueltig".
"""
from __future__ import annotations

from alembic import op

revision = "ust_id_pruefungen_20261203"
down_revision = "partner_steuerstatus_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_crm.ust_id_pruefungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            partner_id varchar(64),
            geprueft_ust_id varchar(20) NOT NULL,
            anfragende_ust_id varchar(20),
            geprueft_am timestamptz NOT NULL DEFAULT now(),
            provider varchar(10) NOT NULL CHECK (provider IN ('VIES', 'BZST')),
            status varchar(24) NOT NULL CHECK (status IN ('NOT_CHECKED', 'VALID', 'INVALID', 'QUALIFIED_MATCH',
                'QUALIFIED_MISMATCH', 'SERVICE_UNAVAILABLE', 'REVIEW_REQUIRED')),
            transaktionsreferenz varchar(64),
            qualifiziert jsonb,
            fehler text,
            beleg_referenz varchar(64),
            naechste_pruefung date
        )
    """)
    op.execute("CREATE INDEX ix_ust_id_pruefungen_nummer ON domain_crm.ust_id_pruefungen "
               "(tenant_id, geprueft_ust_id, geprueft_am DESC)")
    op.execute("""
        ALTER TABLE domain_crm.ust_id_pruefungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_crm.ust_id_pruefungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_crm.ust_id_pruefungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_crm.ust_id_pruefungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_crm.ust_id_pruefungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_crm.ust_id_pruefungen")
