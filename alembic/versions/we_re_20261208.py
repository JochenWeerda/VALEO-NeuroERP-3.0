"""WE/RE-Verpflichtungen (Z2d, Nutzerentscheidung 08.12.2026): bestaetigte Streckenlieferung ohne Rechnung.

Eine Zeile je bestaetigter Lieferposition (Docflow ``goods_receipt`` einer Direktlieferung). Bei Lieferung wird
Wareneinsatz an WE/RE gebucht (kein eigener Bestand, keine Vorsteuer); die Eingangsrechnung verrechnet die Position.
Bewertung mit Herkunft und Regelversion; ohne belastbaren Preis oder freigegebenes Konto bleibt die Position als
Klaerung sichtbar und ungebucht. Dazu die Kontierungsrolle ``we_re`` (warenfuehrende Sparten). Rein additiv.
"""
from alembic import op

revision = "we_re_20261208"
down_revision = "auszifferung_journal_20261208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_erp.kontierungsregeln_agrar DROP CONSTRAINT ck_kontierung_rolle_v1;
        ALTER TABLE domain_erp.kontierungsregeln_agrar ADD CONSTRAINT ck_kontierung_rolle_v1 CHECK (
            rolle IN ('umsatz', 'erloesschmaelerung', 'direkte_kosten') OR
            (rolle IN ('bestand', 'wareneinsatz', 'we_re') AND sparte NOT IN ('dienstleistungen', 'logistik')));

        CREATE TABLE domain_erp.we_re_positionen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL REFERENCES domain_shared.tenants(id),
            lieferung_id varchar(36) NOT NULL,
            lieferung_position_id varchar(36) NOT NULL,
            lieferung_nr text NOT NULL,
            bestellung_id varchar(36),
            kontrakt_nr text,
            lieferant_id text,
            artikel_nr text NOT NULL,
            liefer_datum date NOT NULL,
            menge numeric(18, 6) NOT NULL CHECK (menge > 0),
            einheit text NOT NULL,
            preis numeric(18, 6),
            preisquelle text NOT NULL CHECK (preisquelle IN (
                'kontraktpreis', 'bestellpreis', 'preisformel', 'vorlaeufiger_abrechnungspreis', 'schaetzung',
                'keine')),
            preisherkunft text,
            regelversion text NOT NULL,
            betrag numeric(18, 2),
            verrechnet numeric(18, 2) NOT NULL DEFAULT 0,
            status text NOT NULL CHECK (status IN ('gebucht', 'teilverrechnet', 'verrechnet', 'klaerung', 'storniert')),
            klaerung_grund text,
            wareneinsatz_konto text,
            we_re_konto text,
            journal_entry_id varchar(36),
            erfasst_von text NOT NULL CHECK (trim(erfasst_von) <> ''),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, lieferung_position_id),
            CHECK (status <> 'klaerung' OR (klaerung_grund IS NOT NULL AND journal_entry_id IS NULL)),
            CHECK (status NOT IN ('gebucht', 'teilverrechnet', 'verrechnet')
                   OR (journal_entry_id IS NOT NULL AND betrag IS NOT NULL AND betrag > 0)),
            CHECK (preisquelle <> 'keine' OR status = 'klaerung'),
            CHECK (verrechnet >= 0 AND (betrag IS NULL OR verrechnet <= betrag))
        );
        CREATE INDEX ix_we_re_offen ON domain_erp.we_re_positionen(tenant_id, status, liefer_datum);
        CREATE INDEX ix_we_re_lieferung ON domain_erp.we_re_positionen(tenant_id, lieferung_id);
        ALTER TABLE domain_erp.we_re_positionen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.we_re_positionen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.we_re_positionen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.we_re_positionen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.we_re_positionen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_erp.we_re_positionen;
        ALTER TABLE domain_erp.kontierungsregeln_agrar DROP CONSTRAINT ck_kontierung_rolle_v1;
        ALTER TABLE domain_erp.kontierungsregeln_agrar ADD CONSTRAINT ck_kontierung_rolle_v1 CHECK (
            rolle IN ('umsatz', 'erloesschmaelerung', 'direkte_kosten') OR
            (rolle IN ('bestand', 'wareneinsatz') AND sparte NOT IN ('dienstleistungen', 'logistik')));
    """)
