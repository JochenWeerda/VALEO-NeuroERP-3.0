"""Alttabellen von ERS und Rechnungspruefung entfernen (Z2c-Abschluss, 26.12.2026).

Die Wege, die diese Tabellen schrieben, sind entfernt:

* ``domain_einkauf.procurement_ers_credits`` - "ERS-Gutschrift" des 3-Wege-Abgleichs (EK-07, PR #546); ersetzt durch
  die Rueckforderung als Docflow-``purchase_credit_memo``.
* ``domain_einkauf.ers_invoices``, ``domain_einkauf.ers_suppliers`` - Weg ``/einkauf/ers`` (PR #543); die Gutschrift
  laeuft ueber Docflow ``self_billing``.
* ``domain_einkauf.invoice_verification`` - Weg ``/einkauf/invoice-verification`` (PR #547); legte bei der Freigabe
  einen Kreditoren-OP ohne Buchung an. Die Einkaufs-KPI Preisabweichung liest die Ergebnisse des Drei-Wege-Abgleichs.

Kein Leser mehr in app/, modules/, services/, scripts/ oder dem Frontend. Plan: docs/specs/finanz/
z2-referenzanalyse-we-re.md, Ziel 2 ("Altwege samt Tabellen entfernen, Folgemigration mit Produktivmarke"); ADR
Entwicklungsphase ohne Produktivdaten (08.12.2026).

Schutz: Hat ein Mandant mit Produktivmarke (``system_properties.produktivstart``) Zeilen in einer der Tabellen, bricht
die Migration ab, statt zu loeschen. Der Rueckweg legt die Tabellen leer wieder an (Struktur und Zeilensicherheit wie
zuvor); Daten kehren nicht zurueck.

Revision ID: ers_alttabellen_entfernen_20261226
Revises: kunden_satelliten_mandant_20261226
"""
from alembic import op

revision = "ers_alttabellen_entfernen_20261226"
down_revision = "kunden_satelliten_mandant_20261226"
branch_labels = None
depends_on = None

# destruktiv: DROP TABLE procurement_ers_credits, ers_invoices, ers_suppliers, invoice_verification - ihre Schreib- und
# Lesewege sind entfernt (PR #543, #546, #547); Abbruch, wenn ein Mandant mit Produktivmarke darin Zeilen hat.


def upgrade() -> None:
    op.execute("""
        DO $$
        DECLARE
            tabelle text;
            produktiv text;
        BEGIN
            FOREACH tabelle IN ARRAY ARRAY['domain_einkauf.procurement_ers_credits', 'domain_einkauf.ers_invoices',
                                           'domain_einkauf.ers_suppliers', 'domain_einkauf.invoice_verification'] LOOP
                IF to_regclass(tabelle) IS NULL THEN
                    CONTINUE;
                END IF;
                EXECUTE format(
                    'SELECT string_agg(DISTINCT t.tenant_id::text, '', '') FROM %s t '
                    'JOIN domain_shared.system_properties p ON p.tenant_id::text = t.tenant_id::text '
                    'WHERE p.property_key = ''produktivstart'' AND coalesce(trim(p.property_value), '''') <> ''''',
                    tabelle) INTO produktiv;
                IF produktiv IS NOT NULL THEN
                    RAISE EXCEPTION '% nicht entfernt: Mandant(en) im Produktivbetrieb: %', tabelle, produktiv;
                END IF;
            END LOOP;
        END $$;
        DROP TABLE IF EXISTS domain_einkauf.procurement_ers_credits;
        DROP TABLE IF EXISTS domain_einkauf.ers_invoices;
        DROP TABLE IF EXISTS domain_einkauf.ers_suppliers;
        DROP TABLE IF EXISTS domain_einkauf.invoice_verification;
    """)


def downgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS domain_einkauf.procurement_ers_credits (
            id varchar(36) PRIMARY KEY,
            tenant_id varchar(36) NOT NULL,
            bestellnummer varchar(64) NOT NULL,
            gutschrift_nummer varchar(50) NOT NULL,
            betrag_netto numeric(12, 2) NOT NULL,
            grund text NOT NULL,
            ausnahme_code varchar(64),
            status varchar(20) NOT NULL DEFAULT 'entwurf',
            positionen_json jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            created_by text,
            CONSTRAINT procurement_ers_credits_betrag_ck CHECK (betrag_netto > 0),
            CONSTRAINT procurement_ers_credits_grund_ck CHECK (char_length(TRIM(BOTH FROM grund)) > 0)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS procurement_ers_credits_tenant_nr_uq
            ON domain_einkauf.procurement_ers_credits (tenant_id, gutschrift_nummer);
        CREATE INDEX IF NOT EXISTS procurement_ers_credits_tenant_po_idx
            ON domain_einkauf.procurement_ers_credits (tenant_id, bestellnummer, created_at DESC);

        CREATE TABLE IF NOT EXISTS domain_einkauf.ers_invoices (
            id bigserial PRIMARY KEY,
            gr_id text NOT NULL,
            supplier_id text NOT NULL,
            amount numeric(18, 4),
            status text NOT NULL DEFAULT 'ERSTELLT',
            auto_created_at timestamptz DEFAULT now(),
            tenant_id text NOT NULL
        );

        CREATE TABLE IF NOT EXISTS domain_einkauf.ers_suppliers (
            id bigserial PRIMARY KEY,
            supplier_id text NOT NULL,
            is_ers_qualified boolean NOT NULL DEFAULT false,
            ers_tolerance_percent numeric(10, 4) DEFAULT 2.0,
            tenant_id text NOT NULL,
            CONSTRAINT ers_suppliers_supplier_id_tenant_id_key UNIQUE (supplier_id, tenant_id)
        );

        CREATE TABLE IF NOT EXISTS domain_einkauf.invoice_verification (
            id bigserial PRIMARY KEY,
            po_id text NOT NULL,
            gr_id text NOT NULL,
            invoice_id text NOT NULL,
            match_status text NOT NULL DEFAULT 'OFFEN',
            po_amount numeric(18, 4),
            gr_amount numeric(18, 4),
            invoice_amount numeric(18, 4),
            variance_amount numeric(18, 4),
            variance_percent numeric(10, 4),
            tolerance_percent numeric(10, 4) DEFAULT 2.0,
            tenant_id text NOT NULL,
            created_at timestamptz DEFAULT now(),
            verified_at timestamptz,
            verified_by text,
            comment text
        );
        CREATE INDEX IF NOT EXISTS idx_inv_verif_tenant_status
            ON domain_einkauf.invoice_verification (tenant_id, match_status);
        CREATE INDEX IF NOT EXISTS idx_inv_verif_po_gr_invoice
            ON domain_einkauf.invoice_verification (po_id, gr_id, invoice_id);

        ALTER TABLE domain_einkauf.procurement_ers_credits ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_einkauf.procurement_ers_credits FOR SELECT
            USING (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_einkauf.procurement_ers_credits FOR INSERT
            WITH CHECK (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_einkauf.procurement_ers_credits FOR UPDATE
            USING (tenant_id::text = public.rls_current_tenant()) WITH CHECK (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_einkauf.procurement_ers_credits FOR DELETE
            USING (tenant_id::text = public.rls_current_tenant());

        ALTER TABLE domain_einkauf.ers_invoices ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_einkauf.ers_invoices FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_einkauf.ers_invoices FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_einkauf.ers_invoices FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_einkauf.ers_invoices FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        ALTER TABLE domain_einkauf.ers_suppliers ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_einkauf.ers_suppliers FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_einkauf.ers_suppliers FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_einkauf.ers_suppliers FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_einkauf.ers_suppliers FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        ALTER TABLE domain_einkauf.invoice_verification ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_einkauf.invoice_verification FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_einkauf.invoice_verification FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_einkauf.invoice_verification FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_einkauf.invoice_verification FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
