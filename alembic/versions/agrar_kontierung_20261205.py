"""Freigegebene mandantenspezifische AGRAR-Kontierungsregeln, Wave D4d."""
from alembic import op

revision = "agrar_kontierung_20261205"
down_revision = "berichtsschemata_20261205"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.agrar_kontierungsregeln (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL REFERENCES domain_shared.tenants(id),
            katalogversion integer NOT NULL CHECK (katalogversion = 1),
            artikelgruppe varchar(80) NOT NULL CHECK (trim(artikelgruppe) <> ''),
            belegart varchar(80) NOT NULL CHECK (trim(belegart) <> ''),
            rolle varchar(40) NOT NULL,
            sparte varchar(40) NOT NULL,
            konto_id varchar(36) NOT NULL,
            gueltig_von date NOT NULL,
            gueltig_bis date NOT NULL CHECK (gueltig_bis >= gueltig_von),
            freigegeben_von text NOT NULL CHECK (trim(freigegeben_von) <> ''),
            freigabegrund text NOT NULL CHECK (trim(freigabegrund) <> ''),
            freigegeben_am timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, konto_id, id),
            FOREIGN KEY (konto_id, tenant_id) REFERENCES domain_erp.chart_of_accounts(id, tenant_id)
        )
    """)
    op.execute("""
        CREATE EXTENSION IF NOT EXISTS btree_gist;
        ALTER TABLE domain_erp.agrar_kontierungsregeln ADD CONSTRAINT agrar_regel_eindeutig
        EXCLUDE USING gist (tenant_id WITH =, artikelgruppe WITH =, belegart WITH =,
            rolle WITH =, daterange(gueltig_von, gueltig_bis, '[]') WITH &&);
        ALTER TABLE domain_erp.agrar_kontierungsregeln ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.agrar_kontierungsregeln FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.agrar_kontierungsregeln FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        ALTER TABLE domain_erp.journal_entry_lines ADD COLUMN agrar_regel_id varchar(36),
            ADD CONSTRAINT fk_journal_agrar_regel FOREIGN KEY (tenant_id, account_id, agrar_regel_id)
                REFERENCES domain_erp.agrar_kontierungsregeln(tenant_id, konto_id, id),
            ADD CONSTRAINT ck_journal_agrar_mandant CHECK (agrar_regel_id IS NULL OR tenant_id IS NOT NULL);
        CREATE FUNCTION domain_erp.agrar_regel_behalten() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Freigegebene AGRAR-Kontierungsregel ist unveraenderlich'; END;
        $$;
        CREATE TRIGGER agrar_regel_behalten BEFORE UPDATE OR DELETE ON domain_erp.agrar_kontierungsregeln
            FOR EACH ROW EXECUTE FUNCTION domain_erp.agrar_regel_behalten();
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.journal_entry_lines DROP COLUMN agrar_regel_id")
    op.execute("DROP TABLE domain_erp.agrar_kontierungsregeln")
    op.execute("DROP FUNCTION domain_erp.agrar_regel_behalten()")
