"""Fristenkalender: fachlich freigegebene regionale Feiertagsregel je Frist, historisiert; Frist an der Berichtigung.

Entscheidung 07.12.2026: Standard bundesweit, regionale Feiertage nur mit bestaetigter Behoerdenzuordnung. Eine
Freigabe wird nie geaendert, sondern durch eine juengere ersetzt (gueltig_ab). Rein additiv.
"""
from alembic import op

revision = "fristen_kalender_20261207"
down_revision = "zm_randfaelle_20261207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.fristen_kalender (
            id varchar(36) PRIMARY KEY,
            tenant_id varchar(64) NOT NULL REFERENCES domain_shared.tenants(id),
            frist_art text NOT NULL CHECK (frist_art IN ('zm_berichtigung')),
            land varchar(2) CHECK (land IS NULL OR land IN ('BW', 'BY', 'BE', 'BB', 'HB', 'HH', 'HE', 'MV', 'NI', 'NW',
                                                            'RP', 'SL', 'SN', 'ST', 'SH', 'TH')),
            wiedervorlage_tage integer NOT NULL DEFAULT 7 CHECK (wiedervorlage_tage BETWEEN 0 AND 28),
            gueltig_ab date NOT NULL,
            regelversion text NOT NULL,
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 15),
            freigegeben_von text NOT NULL CHECK (trim(freigegeben_von) <> ''),
            freigegeben_am timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX ix_fristen_kalender_gueltig ON domain_erp.fristen_kalender(tenant_id, frist_art, gueltig_ab);
        ALTER TABLE domain_erp.fristen_kalender ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.fristen_kalender FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.fristen_kalender FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.fristen_kalender FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.fristen_kalender FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE FUNCTION domain_erp.fristen_kalender_festschreiben() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Fristenkalender-Freigabe ist unveraenderlich - neue Freigabe mit gueltig_ab anlegen';
        END;
        $$;
        CREATE TRIGGER fristen_kalender_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.fristen_kalender
            FOR EACH ROW EXECUTE FUNCTION domain_erp.fristen_kalender_festschreiben();
        ALTER TABLE domain_erp.zm_belegberichtigungen ADD COLUMN frist_bis date;
        ALTER TABLE domain_erp.zm_belegberichtigungen ADD COLUMN fristregel jsonb;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.zm_belegberichtigungen DROP COLUMN fristregel")
    op.execute("ALTER TABLE domain_erp.zm_belegberichtigungen DROP COLUMN frist_bis")
    op.execute("DROP TABLE domain_erp.fristen_kalender")
    op.execute("DROP FUNCTION domain_erp.fristen_kalender_festschreiben()")
