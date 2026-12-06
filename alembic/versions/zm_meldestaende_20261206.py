"""Unveränderliche ZM-Berichtigungen und Meldestände."""
from alembic import op

revision = "zm_meldestaende_20261206"
down_revision = "zm_belegnachweise_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.zm_belegberichtigungen (
            tenant_id varchar(64) NOT NULL,
            position_id varchar(36) NOT NULL,
            version integer NOT NULL CHECK (version > 0),
            ust_id varchar(20) NOT NULL,
            meldeart text NOT NULL CHECK (meldeart IN ('lieferung', 'leistung', 'dreieck')),
            meldemonat varchar(7) NOT NULL,
            bemessungsgrundlage numeric(18, 2) NOT NULL,
            nachweisreferenz varchar(120) NOT NULL,
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            bearbeiter text NOT NULL CHECK (trim(bearbeiter) <> ''),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, position_id, version),
            FOREIGN KEY (tenant_id, position_id) REFERENCES domain_erp.zm_belegnachweise(tenant_id, position_id)
        );
        CREATE TABLE domain_erp.zm_meldestaende (
            id varchar(36) PRIMARY KEY,
            tenant_id varchar(64) NOT NULL REFERENCES domain_shared.tenants(id),
            zeitraum varchar(7) NOT NULL,
            version integer NOT NULL CHECK (version > 0),
            vorversion_id varchar(36),
            bestaetigte_positionen jsonb NOT NULL,
            zeilen jsonb NOT NULL,
            aenderungen jsonb NOT NULL,
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            bearbeiter text NOT NULL CHECK (trim(bearbeiter) <> ''),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, zeitraum, version),
            UNIQUE (tenant_id, zeitraum, id),
            FOREIGN KEY (tenant_id, zeitraum, vorversion_id)
                REFERENCES domain_erp.zm_meldestaende(tenant_id, zeitraum, id),
            CHECK ((version = 1) = (vorversion_id IS NULL))
        );
        ALTER TABLE domain_erp.zm_belegberichtigungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.zm_belegberichtigungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.zm_belegberichtigungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.zm_belegberichtigungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.zm_belegberichtigungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        ALTER TABLE domain_erp.zm_meldestaende ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.zm_meldestaende FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.zm_meldestaende FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.zm_meldestaende FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.zm_meldestaende FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE TRIGGER zm_belegberichtigung_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.zm_belegberichtigungen
            FOR EACH ROW EXECUTE FUNCTION domain_erp.zm_belegnachweis_festschreiben();
        CREATE TRIGGER zm_meldestand_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.zm_meldestaende
            FOR EACH ROW EXECUTE FUNCTION domain_erp.zm_belegnachweis_festschreiben();
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_erp.zm_meldestaende")
    op.execute("DROP TABLE domain_erp.zm_belegberichtigungen")
