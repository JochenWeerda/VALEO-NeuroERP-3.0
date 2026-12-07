"""ZM: nachtraegliche Entgeltaenderungen getrennt von Berichtigungen (UStAE 18a.4 / 18a.5).

Entgeltaenderung (§ 17 UStG, z. B. Bonus, Skonto, Rabatt per Gutschrift): Meldung im Zeitraum der Aenderung, als
Differenzbetrag, auch negativ. Berichtigung (§ 18a Abs. 10 UStG): im urspruenglichen Zeitraum; dazu haelt die
Berichtigung jetzt fest, wann der Fehler erkannt wurde (Monatsfrist). Rein additiv.
"""
from alembic import op

revision = "zm_entgeltaenderungen_20261207"
down_revision = "zm_meldestaende_20261206"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.zm_entgeltaenderungen (
            tenant_id varchar(64) NOT NULL,
            aenderung_position_id varchar(36) NOT NULL,
            position_id varchar(36) NOT NULL,
            ust_id varchar(20) NOT NULL,
            meldeart text NOT NULL CHECK (meldeart IN ('lieferung', 'leistung', 'dreieck')),
            geaendert_am date NOT NULL,
            meldemonat varchar(7) NOT NULL,
            differenz numeric(18, 2) NOT NULL CHECK (differenz <> 0),
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            bearbeiter text NOT NULL CHECK (trim(bearbeiter) <> ''),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, aenderung_position_id),
            FOREIGN KEY (tenant_id, aenderung_position_id) REFERENCES domain_docflow.document_items(tenant_id, id),
            FOREIGN KEY (tenant_id, position_id) REFERENCES domain_erp.zm_belegnachweise(tenant_id, position_id)
        );
        CREATE INDEX ix_zm_entgeltaenderung_monat ON domain_erp.zm_entgeltaenderungen(tenant_id, meldemonat);
        CREATE INDEX ix_zm_entgeltaenderung_position ON domain_erp.zm_entgeltaenderungen(tenant_id, position_id);
        ALTER TABLE domain_erp.zm_entgeltaenderungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.zm_entgeltaenderungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.zm_entgeltaenderungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.zm_entgeltaenderungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.zm_entgeltaenderungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE TRIGGER zm_entgeltaenderung_festschreiben BEFORE UPDATE OR DELETE ON domain_erp.zm_entgeltaenderungen
            FOR EACH ROW EXECUTE FUNCTION domain_erp.zm_belegnachweis_festschreiben();
        ALTER TABLE domain_erp.zm_belegberichtigungen ADD COLUMN erkannt_am date;
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.zm_belegberichtigungen DROP COLUMN erkannt_am")
    op.execute("DROP TABLE domain_erp.zm_entgeltaenderungen")
