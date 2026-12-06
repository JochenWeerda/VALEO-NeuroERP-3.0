"""Mandantengebundene, wiederabrufbare DATEV-Journalexporte."""
from alembic import op

revision = "datev_journalexport_20261206"
down_revision = "ustva_quelle_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.datev_journalexporte (
            id varchar(36) PRIMARY KEY,
            tenant_id varchar(36) NOT NULL REFERENCES domain_shared.tenants(id),
            abrufschluessel varchar(100) NOT NULL,
            von varchar(7) NOT NULL,
            bis varchar(7) NOT NULL,
            snapshot jsonb NOT NULL,
            bearbeiter text NOT NULL,
            erstellt_am timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, abrufschluessel)
        );
        CREATE UNIQUE INDEX uq_datev_journal_tenant_id ON domain_erp.journal_entries (tenant_id, id);
        CREATE TABLE domain_erp.datev_journalexport_belege (
            tenant_id varchar(36) NOT NULL,
            beleg_id varchar(36) NOT NULL,
            export_id varchar(36) NOT NULL,
            PRIMARY KEY (tenant_id, beleg_id),
            FOREIGN KEY (tenant_id, export_id) REFERENCES domain_erp.datev_journalexporte(tenant_id, id),
            FOREIGN KEY (tenant_id, beleg_id) REFERENCES domain_erp.journal_entries(tenant_id, id)
        );
        ALTER TABLE domain_erp.datev_journalexporte ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.datev_journalexporte FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.datev_journalexporte FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.datev_journalexporte FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.datev_journalexporte FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        ALTER TABLE domain_erp.datev_journalexport_belege ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.datev_journalexport_belege FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.datev_journalexport_belege FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.datev_journalexport_belege FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.datev_journalexport_belege FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE FUNCTION domain_erp.datev_export_festschreiben() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'DATEV-Journalexporte sind unveraenderlich';
        END;
        $$;
        CREATE TRIGGER datev_export_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.datev_journalexporte
            FOR EACH ROW EXECUTE FUNCTION domain_erp.datev_export_festschreiben();
        CREATE TRIGGER datev_export_belege_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.datev_journalexport_belege
            FOR EACH ROW EXECUTE FUNCTION domain_erp.datev_export_festschreiben();
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_erp.datev_journalexport_belege")
    op.execute("DROP TABLE domain_erp.datev_journalexporte")
    op.execute("DROP FUNCTION domain_erp.datev_export_festschreiben()")
    op.execute("DROP INDEX domain_erp.uq_datev_journal_tenant_id")
