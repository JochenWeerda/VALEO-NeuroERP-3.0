"""Steuerliche Nachweise je Beleg: Gelangens- und Ausfuhrnachweis mit Frist (03.12.2026, Steuer-Wave C).

Revision ID: steuernachweise_20261203
Revises: steuerfall_merkmale_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitte 5 und 7: Der Nachweis einer steuerfreien
innergemeinschaftlichen Lieferung (§§ 17a-17d UStDV) bzw. Ausfuhr (Ausgangsvermerk, MRN) kommt meist erst nach der
Lieferung. Er wird je Beleg verfolgt - Status, Frist, Verantwortlicher, Eskalation, Referenz -, statt die Rechnung zu
sperren (Verhaeltnismaessigkeit). Das Register der Gelangensbestaetigungen (Bestaetigungslink an den Empfaenger)
bleibt; eine dort bestaetigte Gelangensbestaetigung gilt als Nachweis.
"""
from __future__ import annotations

from alembic import op

revision = "steuernachweise_20261203"
down_revision = "steuerfall_merkmale_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_compliance.steuernachweise (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            header_id varchar(64) NOT NULL,
            beleg_nr varchar(64) NOT NULL,
            art varchar(24) NOT NULL CHECK (art IN ('gelangensnachweis', 'ausfuhrnachweis')),
            status varchar(12) NOT NULL DEFAULT 'ausstehend' CHECK (status IN ('ausstehend', 'liegt_vor')),
            frist date NOT NULL,
            verantwortlich varchar(64),
            referenz varchar(64),
            erhalten_am date,
            eskaliert_am date,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_steuernachweis_beleg UNIQUE (tenant_id, header_id, art)
        )
    """)
    op.execute("CREATE INDEX ix_steuernachweise_offen ON domain_compliance.steuernachweise (tenant_id, status, frist)")
    op.execute("""
        ALTER TABLE domain_compliance.steuernachweise ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_compliance.steuernachweise FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_compliance.steuernachweise FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_compliance.steuernachweise FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_compliance.steuernachweise FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_compliance.steuernachweise")
