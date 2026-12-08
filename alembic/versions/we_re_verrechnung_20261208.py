"""WE/RE-Verrechnung (Z2d-2, 08.12.2026): welche Rechnungsposition welche Lieferposition mit welcher Menge und welchem
Betrag verrechnet hat. Verhindert die doppelte Verrechnung derselben Lieferung, traegt kumulierte Mengen und macht den
Storno einer Eingangsrechnung umkehrbar (aufgehoben). Dazu Status ``erledigt`` fuer eine Klaerungsposition, die die
Rechnung abschliesst (nie gebucht, also nichts zu verrechnen). Rein additiv.
"""
from alembic import op

revision = "we_re_verrechnung_20261208"
down_revision = "we_re_20261208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_erp.we_re_positionen DROP CONSTRAINT we_re_positionen_status_check;
        ALTER TABLE domain_erp.we_re_positionen ADD CONSTRAINT we_re_positionen_status_check CHECK (status IN (
            'gebucht', 'teilverrechnet', 'verrechnet', 'klaerung', 'erledigt', 'storniert'));
        DO $$
        DECLARE regel text;
        BEGIN
            SELECT conname INTO regel FROM pg_constraint
            WHERE conrelid = 'domain_erp.we_re_positionen'::regclass AND contype = 'c'
              AND pg_get_constraintdef(oid) LIKE '%preisquelle%keine%';
            EXECUTE format('ALTER TABLE domain_erp.we_re_positionen DROP CONSTRAINT %I', regel);
        END $$;
        ALTER TABLE domain_erp.we_re_positionen ADD CONSTRAINT ck_we_re_ohne_preis_nie_gebucht
            CHECK (preisquelle <> 'keine' OR status IN ('klaerung', 'erledigt'));

        -- Aufloesung einer Klaerung (Review 08.12.2026): nachvollziehbar, wer wann mit welchem frueheren Grund.
        ALTER TABLE domain_erp.we_re_positionen
            ADD COLUMN aufgeloest_von text,
            ADD COLUMN aufgeloest_am timestamptz,
            ADD COLUMN frueherer_klaerungsgrund text,
            ADD CONSTRAINT ck_we_re_aufloesung_vollstaendig
                CHECK ((aufgeloest_am IS NULL) = (aufgeloest_von IS NULL));

        CREATE TABLE domain_erp.we_re_verrechnungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL REFERENCES domain_shared.tenants(id),
            position_id varchar(36) NOT NULL REFERENCES domain_erp.we_re_positionen(id),
            rechnung_id varchar(36) NOT NULL,
            rechnung_position_id varchar(36) NOT NULL,
            rechnung_nr text NOT NULL,
            menge numeric(18, 6) NOT NULL CHECK (menge > 0),
            betrag numeric(18, 2) NOT NULL CHECK (betrag >= 0),
            journal_entry_id varchar(36) NOT NULL,
            aufgehoben boolean NOT NULL DEFAULT false,
            aufgehoben_durch varchar(36),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CHECK (NOT aufgehoben OR aufgehoben_durch IS NOT NULL)
        );
        CREATE UNIQUE INDEX ux_we_re_verrechnung_einmal ON domain_erp.we_re_verrechnungen
            (tenant_id, position_id, rechnung_position_id) WHERE NOT aufgehoben;
        CREATE INDEX ix_we_re_verrechnung_journal ON domain_erp.we_re_verrechnungen(tenant_id, journal_entry_id);
        ALTER TABLE domain_erp.we_re_verrechnungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.we_re_verrechnungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.we_re_verrechnungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.we_re_verrechnungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.we_re_verrechnungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_erp.we_re_verrechnungen;
        ALTER TABLE domain_erp.we_re_positionen DROP CONSTRAINT ck_we_re_aufloesung_vollstaendig,
            DROP COLUMN aufgeloest_von, DROP COLUMN aufgeloest_am, DROP COLUMN frueherer_klaerungsgrund;
        ALTER TABLE domain_erp.we_re_positionen DROP CONSTRAINT ck_we_re_ohne_preis_nie_gebucht;
        ALTER TABLE domain_erp.we_re_positionen ADD CONSTRAINT we_re_positionen_check2
            CHECK (preisquelle <> 'keine' OR status = 'klaerung');
        ALTER TABLE domain_erp.we_re_positionen DROP CONSTRAINT we_re_positionen_status_check;
        ALTER TABLE domain_erp.we_re_positionen ADD CONSTRAINT we_re_positionen_status_check CHECK (status IN (
            'gebucht', 'teilverrechnet', 'verrechnet', 'klaerung', 'storniert'));
    """)
