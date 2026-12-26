"""Frachtabrechnung ueber mehrere Touren und Gutschrift an den Spediteur (M4 LO-10, 26.12.2026).

Bis hierhin bezog sich eine Spediteur-Rechnung auf genau eine Tour (``carrier_invoices.tour_id`` Pflicht), und eine
Gutschrift (Abrechnung der Fracht durch den Auftraggeber, ``§ 14 Abs. 2 Satz 2 UStG``) gab es nicht. Neu:

* ``carrier_invoices.belegart`` - ``rechnung`` (Eingangsrechnung des Spediteurs) oder ``gutschrift`` (vom Mandanten
  ausgestellt); ``steuersatz`` des Belegs; ``tour_id`` wird optional (Sammelabrechnung).
* ``domain_logistics.carrier_invoice_tours`` - die Touren eines Belegs mit ihrem Nettoanteil. Je Tour hoechstens ein
  Sammel- oder Gutschriftsbeleg (eindeutig je Mandant): eine Tour wird nicht doppelt abgerechnet.

Revision ID: frachtabrechnung_20261226
Revises: mahlbuchung_20261225
"""
from __future__ import annotations

from alembic import op

revision = "frachtabrechnung_20261226"
down_revision = "mahlbuchung_20261225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_logistics.carrier_invoices
            ADD COLUMN IF NOT EXISTS belegart varchar(12) NOT NULL DEFAULT 'rechnung',
            ADD COLUMN IF NOT EXISTS steuersatz numeric(5, 2),
            ALTER COLUMN tour_id DROP NOT NULL;
        ALTER TABLE domain_logistics.carrier_invoices
            ADD CONSTRAINT ck_carrier_invoices_belegart CHECK (belegart IN ('rechnung', 'gutschrift')),
            ADD CONSTRAINT ck_carrier_invoices_steuersatz CHECK (steuersatz IS NULL OR (steuersatz >= 0 AND steuersatz <= 100));

        CREATE TABLE domain_logistics.carrier_invoice_tours (
            id varchar(36) NOT NULL,
            tenant_id varchar NOT NULL DEFAULT public.rls_current_tenant(),
            invoice_id varchar NOT NULL,
            tour_id varchar NOT NULL,
            net_amount_eur numeric(14, 2) NOT NULL CONSTRAINT ck_carrier_invoice_tours_netto CHECK (net_amount_eur > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_carrier_invoice_tours PRIMARY KEY (id),
            CONSTRAINT uq_carrier_invoice_tours_tour UNIQUE (tenant_id, tour_id),
            CONSTRAINT fk_carrier_invoice_tours_beleg FOREIGN KEY (invoice_id)
                REFERENCES domain_logistics.carrier_invoices (id) ON DELETE CASCADE,
            CONSTRAINT fk_carrier_invoice_tours_tour_id_tenant FOREIGN KEY (tour_id, tenant_id)
                REFERENCES domain_logistics.tours (id, tenant_id)
        );
        CREATE INDEX ix_carrier_invoice_tours_beleg ON domain_logistics.carrier_invoice_tours (tenant_id, invoice_id);
        COMMENT ON TABLE domain_logistics.carrier_invoice_tours IS
            'Touren einer Sammelabrechnung oder Gutschrift an den Spediteur mit Nettoanteil (LO-10, 26.12.2026).';

        ALTER TABLE domain_logistics.carrier_invoice_tours ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_logistics.carrier_invoice_tours FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_logistics.carrier_invoice_tours FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_logistics.carrier_invoice_tours FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_logistics.carrier_invoice_tours FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    # tour_id bleibt optional: Sammelbelege ohne Einzeltour werden beim Zurueckrollen nicht geloescht.
    op.execute("""
        DROP TABLE IF EXISTS domain_logistics.carrier_invoice_tours;
        ALTER TABLE domain_logistics.carrier_invoices
            DROP CONSTRAINT IF EXISTS ck_carrier_invoices_steuersatz,
            DROP CONSTRAINT IF EXISTS ck_carrier_invoices_belegart,
            DROP COLUMN IF EXISTS steuersatz,
            DROP COLUMN IF EXISTS belegart;
    """)
