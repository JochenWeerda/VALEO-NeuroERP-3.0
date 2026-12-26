"""Streckengeschaeft als eigene Akte ueber Einkaufs- und Verkaufsseite (M4 KS-14/KS-17, 26.12.2026).

Seit Z2d (08.12.2026) ist die Strecke die Docflow-Kette Verkaufsauftrag -> Streckenbestellung (``order_to_drop_ship``)
-> Wareneingang als Liefernachweis -> Eingangsrechnung, verkaufsseitig Lieferschein (Versandart direkt) -> Rechnung.
Es fehlte die eine Streckennummer ueber alle Belege und die Angaben, die nur die Strecke hat: Be- und Entladestelle,
Spedition, Tour und Fracht Soll. ``domain_logistics.streckengeschaefte`` traegt sie je Verkaufsauftrag; die Belege
selbst bleiben die Wahrheit, die Akte verweist nur auf den Auftrag.

Nummer ``STR-JJJJ-NNNN`` je Mandant. Bestehende Strecken bekommen ihre Akte hier (Nummer nach Auftragsdatum).

Revision ID: streckengeschaefte_20261226
Revises: kunden_mandant_20261226
"""
from __future__ import annotations

from alembic import op

revision = "streckengeschaefte_20261226"
down_revision = "kunden_mandant_20261226"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_logistics.streckengeschaefte (
            id varchar(36) NOT NULL,
            tenant_id varchar NOT NULL DEFAULT public.rls_current_tenant(),
            nummer varchar(20) NOT NULL,
            auftrag_id varchar NOT NULL,
            beladestelle text,
            entladestelle text,
            spedition varchar(64),
            tour_id text,
            fracht_soll_eur numeric(14, 2) CONSTRAINT ck_streckengeschaefte_fracht_soll CHECK (fracht_soll_eur >= 0),
            bemerkung text,
            created_at timestamptz NOT NULL DEFAULT now(),
            created_by varchar(120),
            updated_at timestamptz NOT NULL DEFAULT now(),
            updated_by varchar(120),
            CONSTRAINT pk_streckengeschaefte PRIMARY KEY (id),
            CONSTRAINT uq_streckengeschaefte_nummer UNIQUE (tenant_id, nummer),
            CONSTRAINT uq_streckengeschaefte_auftrag UNIQUE (tenant_id, auftrag_id),
            CONSTRAINT fk_streckengeschaefte_auftrag_id_tenant FOREIGN KEY (auftrag_id, tenant_id)
                REFERENCES domain_docflow.document_headers (id, tenant_id),
            CONSTRAINT fk_streckengeschaefte_tour_id_tenant FOREIGN KEY (tour_id, tenant_id)
                REFERENCES domain_logistics.tours (id, tenant_id)
        );
        COMMENT ON TABLE domain_logistics.streckengeschaefte IS
            'Streckengeschaeft je Verkaufsauftrag: Nummer, Be-/Entladestelle, Spedition, Tour, Fracht Soll (KS-14).';

        ALTER TABLE domain_logistics.streckengeschaefte ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_logistics.streckengeschaefte FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_logistics.streckengeschaefte FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_logistics.streckengeschaefte FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_logistics.streckengeschaefte FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        -- Bestehende Strecken: eine Akte je Auftrag mit Streckenbestellung, Nummer je Mandant und Jahr nach Datum
        INSERT INTO domain_logistics.streckengeschaefte (id, tenant_id, nummer, auftrag_id, created_by, updated_by)
        SELECT gen_random_uuid()::text, a.tenant_id,
               'STR-' || to_char(a.document_date, 'YYYY') || '-' || lpad(row_number() OVER (
                   PARTITION BY a.tenant_id, to_char(a.document_date, 'YYYY')
                   ORDER BY a.document_date, a.doc_number)::text, 4, '0'),
               a.id, 'migration', 'migration'
        FROM domain_docflow.document_headers a
        WHERE a.doc_type = 'sales_order' AND EXISTS (
            SELECT 1 FROM domain_docflow.document_header_links l
            WHERE l.tenant_id = a.tenant_id AND l.from_header_id = a.id AND l.relation_type = 'order_to_drop_ship');
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_logistics.streckengeschaefte")
