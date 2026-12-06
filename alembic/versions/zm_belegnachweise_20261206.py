"""Geprüfte Meldezeilen zur Zusammenfassenden Meldung je Belegposition."""
from alembic import op

revision = "zm_belegnachweise_20261206"
down_revision = "gutschrift_vorsteuerkorrektur_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE UNIQUE INDEX uq_zm_docflow_item_mandant
            ON domain_docflow.document_items (tenant_id, id);
        CREATE TABLE domain_erp.zm_belegnachweise (
            tenant_id varchar(64) NOT NULL,
            position_id varchar(36) NOT NULL,
            ust_id varchar(20) NOT NULL,
            meldeart text NOT NULL CHECK (meldeart IN ('lieferung', 'leistung', 'dreieck')),
            ausgefuehrt_am date NOT NULL,
            meldemonat varchar(7) NOT NULL,
            bemessungsgrundlage numeric(18, 2) NOT NULL,
            bearbeiter text NOT NULL CHECK (trim(bearbeiter) <> ''),
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, position_id),
            FOREIGN KEY (tenant_id, position_id) REFERENCES domain_docflow.document_items(tenant_id, id)
        );
        CREATE INDEX ix_zm_nachweis_monat ON domain_erp.zm_belegnachweise(tenant_id, meldemonat);
        ALTER TABLE domain_erp.zm_belegnachweise ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.zm_belegnachweise FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.zm_belegnachweise FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.zm_belegnachweise FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.zm_belegnachweise FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE FUNCTION domain_erp.zm_belegnachweis_festschreiben() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'ZM-Belegnachweis ist unveraenderlich';
        END;
        $$;
        CREATE TRIGGER zm_belegnachweis_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.zm_belegnachweise
            FOR EACH ROW EXECUTE FUNCTION domain_erp.zm_belegnachweis_festschreiben();
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_erp.zm_belegnachweise")
    op.execute("DROP FUNCTION domain_erp.zm_belegnachweis_festschreiben()")
    op.execute("DROP INDEX domain_docflow.uq_zm_docflow_item_mandant")
