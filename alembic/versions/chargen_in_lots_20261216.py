"""Chargen nur noch in ``inventory_lots`` (ADR artikelvarianten-katalogquellen-20261215, Schritt A3b, Punkt 14).

``domain_inventory.article_batches`` war eine zweite Chargentabelle neben ``inventory_lots`` (Charge mit MHD,
Anfangs- und Restmenge, Saatgutwerten, Rueckverfolgung). Bestand wird uebernommen - Chargennummer, MHD als Berliner
Kalendertag, Menge als Anfangs- und Restmenge, Einheit des Artikels, Herkunft ``article_batches`` -, dann entfaellt
die Tabelle. ``/articles/batches`` und die MHD-Abschreibung arbeiten auf ``inventory_lots``; die Altwege
``POST /lager/einlagerung`` und ``/lager/auslagerung`` (ohne Aufrufer, an der Bestandsbuchung vorbei) entfallen.

Revision ID: chargen_in_lots_20261216
Revises: rechteklaerung_20261216
"""
from __future__ import annotations

from alembic import op

revision = "chargen_in_lots_20261216"
down_revision = "rechteklaerung_20261216"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO domain_inventory.inventory_lots (id, tenant_id, article_id, warehouse_id, lot_number, mhd,
            initial_qty, current_qty, unit, status, created_at, herkunft)
        SELECT b.id, b.tenant_id, b.article_id, b.warehouse_id, b.batch_number,
               (b.expiry_date AT TIME ZONE 'Europe/Berlin')::date,
               coalesce(b.quantity, 0), coalesce(b.quantity, 0), coalesce(a.unit, 'kg'),
               'AKTIV',
               coalesce(b.created_at, now()), 'article_batches'
        FROM domain_inventory.article_batches b
        LEFT JOIN domain_inventory.articles a ON a.id = b.article_id AND a.tenant_id = b.tenant_id
        WHERE NOT EXISTS (SELECT 1 FROM domain_inventory.inventory_lots l WHERE l.id = b.id);
    """)
    # destruktiv: zweite Chargentabelle entfaellt, Bestand steht vorher in inventory_lots (A3b)
    op.execute("DROP TABLE domain_inventory.article_batches")


def downgrade() -> None:
    # Struktur wie vor A3b; die Chargen bleiben in inventory_lots.
    op.execute("""
        CREATE TABLE domain_inventory.article_batches (
            id varchar PRIMARY KEY,
            article_id varchar NOT NULL,
            batch_number varchar(50) NOT NULL,
            warehouse_id varchar NOT NULL,
            quantity numeric(12, 3) DEFAULT 0,
            expiry_date timestamptz,
            tenant_id varchar NOT NULL REFERENCES domain_shared.tenants (id),
            created_at timestamptz DEFAULT now(),
            CONSTRAINT fk_article_batches_article_id_tenant FOREIGN KEY (article_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id),
            CONSTRAINT fk_article_batches_warehouse_id_tenant FOREIGN KEY (warehouse_id, tenant_id)
                REFERENCES domain_inventory.warehouses (id, tenant_id)
        );
        CREATE INDEX ix_article_batches_article ON domain_inventory.article_batches (article_id);
        ALTER TABLE domain_inventory.article_batches ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.article_batches FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.article_batches FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.article_batches FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.article_batches FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
