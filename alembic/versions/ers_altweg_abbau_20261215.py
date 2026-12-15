"""ERS: Altweg der Gutschrift entfernen (Plan 15.12.2026, Paket 1, PR 2; Entscheidung 10.12. ERS ueber Docflow).

Die Gutschrift im Gutschriftsverfahren ist seit #376 ein gebuchter DocFlow-Beleg (``purchase_invoice``, Quelle
``self_billing``); Widerspruch und Beanstandung stehen in ``domain_docflow.gutschrift_einwaende``, die E-Rechnung 389
erzeugt die Belegmaske (#377). Der Altbeleg ``domain_finance.self_billing_invoices`` mit ``dispute_records`` und der
Verweis ``harvest_acceptances.advance_invoice_id`` haben keinen Leser und keinen Schreiber mehr.

Revision ID: ers_altweg_abbau_20261215
Revises: artikel_merkmale_einort_20261215
"""
from alembic import op

revision = "ers_altweg_abbau_20261215"
down_revision = "artikel_merkmale_einort_20261215"
branch_labels = None
depends_on = None


# destruktiv: self_billing_invoices und dispute_records sind der Altbeleg der Gutschrift (Entscheidung 10.12.2026:
# ERS ueber Docflow); Entwicklungsphase ohne Produktivdaten, die Tabellen sind leer und kein Code liest sie mehr.
# advance_invoice_id verwies nur auf den Altbeleg und wurde nie geschrieben. Der Rueckweg legt alles wieder an.
def upgrade() -> None:
    op.execute("ALTER TABLE domain_inventory.harvest_acceptances "
               "DROP CONSTRAINT IF EXISTS harvest_acceptances_advance_invoice_id_fkey")
    op.execute("ALTER TABLE domain_inventory.harvest_acceptances DROP COLUMN IF EXISTS advance_invoice_id")
    op.execute("DROP TABLE IF EXISTS domain_finance.dispute_records")
    op.execute("DROP TABLE IF EXISTS domain_finance.self_billing_invoices")


def _rls(tabelle: str) -> str:
    return f"""
        ALTER TABLE {tabelle} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {tabelle} FOR SELECT
            USING ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {tabelle} FOR INSERT
            WITH CHECK ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {tabelle} FOR UPDATE
            USING ((tenant_id)::text = public.rls_current_tenant())
            WITH CHECK ((tenant_id)::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {tabelle} FOR DELETE
            USING ((tenant_id)::text = public.rls_current_tenant());
    """


def downgrade() -> None:
    op.execute("""
        CREATE TABLE domain_finance.self_billing_invoices (
            id varchar NOT NULL CONSTRAINT pk_self_billing_invoices PRIMARY KEY,
            tenant_id varchar NOT NULL REFERENCES domain_shared.tenants(id),
            harvest_acceptance_id varchar REFERENCES domain_inventory.harvest_acceptances(id) ON DELETE SET NULL,
            invoice_number varchar(50) NOT NULL CONSTRAINT uq_self_billing_invoices_invoice_number UNIQUE,
            provisional_invoice_number varchar(50),
            status varchar(20) NOT NULL DEFAULT 'draft',
            dispute_status varchar(20),
            dispute_reason text,
            dispute_date timestamptz,
            dispute_user_id varchar(64),
            total_net_amount_eur numeric(15,2) NOT NULL,
            total_vat_amount_eur numeric(15,2) NOT NULL,
            total_gross_amount_eur numeric(15,2) NOT NULL,
            vat_rate_percent numeric(5,2) NOT NULL,
            einvoice_xml text,
            einvoice_pdf bytea,
            einvoice_sent_at timestamptz,
            einvoice_received_at timestamptz,
            mandatory_texts jsonb,
            created_at timestamptz DEFAULT now(),
            created_by varchar(64),
            updated_at timestamptz,
            updated_by varchar(64),
            docflow_header_id varchar,
            journal_entry_id varchar,
            taxation_type varchar(20),
            tax_context jsonb,
            widerspruch_am timestamptz,
            widerspruch_grund text,
            widerspruch_von varchar(64),
            vorsteuer_korrektur varchar(10) NOT NULL DEFAULT 'keine'
                CONSTRAINT ck_vorsteuer_korrektur CHECK (vorsteuer_korrektur IN ('keine', 'offen', 'erledigt')),
            vorsteuer_korrektur_journal_id varchar(36)
        );
        CREATE INDEX ix_self_billing_invoices_harvest_acceptance_id
            ON domain_finance.self_billing_invoices (harvest_acceptance_id);
        CREATE INDEX ix_self_billing_invoices_status ON domain_finance.self_billing_invoices (status);
        CREATE INDEX ix_self_billing_invoices_tenant_id ON domain_finance.self_billing_invoices (tenant_id);
        CREATE INDEX ix_self_billing_invoices_docflow_header_id
            ON domain_finance.self_billing_invoices (docflow_header_id);
        CREATE INDEX ix_self_billing_invoices_journal_entry_id
            ON domain_finance.self_billing_invoices (journal_entry_id);
        CREATE UNIQUE INDEX uq_self_billing_invoices_tenant_ha_booked
            ON domain_finance.self_billing_invoices (tenant_id, harvest_acceptance_id)
            WHERE harvest_acceptance_id IS NOT NULL AND journal_entry_id IS NOT NULL;
        CREATE UNIQUE INDEX uq_self_billing_invoices_tenant_ha_open
            ON domain_finance.self_billing_invoices (tenant_id, harvest_acceptance_id)
            WHERE harvest_acceptance_id IS NOT NULL AND status <> 'cancelled';

        CREATE TABLE domain_finance.dispute_records (
            id varchar NOT NULL CONSTRAINT pk_dispute_records PRIMARY KEY,
            tenant_id varchar NOT NULL REFERENCES domain_shared.tenants(id),
            invoice_id varchar NOT NULL REFERENCES domain_finance.self_billing_invoices(id) ON DELETE CASCADE,
            dispute_type varchar(30),
            dispute_reason text NOT NULL,
            disputed_amount_eur numeric(15,2),
            status varchar(20) NOT NULL DEFAULT 'raised',
            resolution_notes text,
            resolved_by varchar(64),
            resolved_at timestamptz,
            created_at timestamptz DEFAULT now(),
            created_by varchar(64),
            updated_at timestamptz,
            updated_by varchar(64)
        );
        CREATE INDEX ix_dispute_records_invoice_id ON domain_finance.dispute_records (invoice_id);
        CREATE INDEX ix_dispute_records_status ON domain_finance.dispute_records (status);
        CREATE INDEX ix_dispute_records_tenant_id ON domain_finance.dispute_records (tenant_id);

        ALTER TABLE domain_inventory.harvest_acceptances ADD COLUMN advance_invoice_id varchar
            CONSTRAINT harvest_acceptances_advance_invoice_id_fkey
            REFERENCES domain_finance.self_billing_invoices(id) ON DELETE SET NULL;
    """)
    op.execute(_rls("domain_finance.self_billing_invoices"))
    op.execute(_rls("domain_finance.dispute_records"))
