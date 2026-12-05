"""Berechnungsquelle im UStVA-Snapshot speichern."""
from alembic import op

revision = "ustva_quelle_20261206"
down_revision = "kontenplan_vorlage_20261204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_erp.vat_returns ADD COLUMN berechnungsquelle text NOT NULL DEFAULT 'steuerschluessel'
            CHECK (berechnungsquelle IN ('steuerschluessel', 'steuerzuordnungen'))
    """)


    op.execute("""
        CREATE TABLE domain_erp.ustva_quellenfreigaben (
            tenant_id varchar(36) PRIMARY KEY REFERENCES domain_shared.tenants(id),
            ab_monat varchar(7) NOT NULL,
            bearbeiter text NOT NULL,
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            freigegeben_am timestamptz NOT NULL DEFAULT now()
        );
        ALTER TABLE domain_erp.ustva_quellenfreigaben ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.ustva_quellenfreigaben FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.ustva_quellenfreigaben FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.ustva_quellenfreigaben FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.ustva_quellenfreigaben FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_erp.ustva_quellenfreigaben")
    op.execute("ALTER TABLE domain_erp.vat_returns DROP COLUMN berechnungsquelle")
