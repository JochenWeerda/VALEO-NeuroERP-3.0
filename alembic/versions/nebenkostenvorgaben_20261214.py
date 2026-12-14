"""Kalkulatorische Nebenkostenvorgaben je Artikel oder Warengruppe (Spec preisbezug-saatguteinheiten-20261210, PR 3).

Der Einstandspreis besteht aus normiertem EK plus Beschaffungsnebenkosten (Spec 1.2). Tatsaechliche Nebenkosten kommen
aus Belegen (D-Positionen, PR 2). Fuer die Kalkulation ohne Beleg - Artikelmaske, Angebot, Auftrag - braucht es
**Vorgaben**: Fracht 15 EUR/t fuer Duenger lose, Maut 0,80 EUR/dt usw.

Eine Vorgabe gilt fuer genau einen Artikel **oder** eine Warengruppe; die Vorgabe am Artikel ersetzt die gleiche Art
der Warengruppe. Je Ziel und Art gibt es hoechstens eine aktive Vorgabe. Vorgaben werden deaktiviert, nicht geloescht.
"""
from alembic import op

revision = "nebenkostenvorgaben_20261214"
down_revision = "preisbezug_position_20261214"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_inventory.nebenkostenvorgaben (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar,
            warengruppe_id text,
            art varchar(60) NOT NULL CHECK (btrim(art) <> ''),
            betrag numeric(18, 4) NOT NULL CHECK (betrag >= 0),
            einheit varchar(10) NOT NULL CHECK (btrim(einheit) <> ''),
            bezugsmenge numeric(18, 4) NOT NULL DEFAULT 1 CHECK (bezugsmenge > 0),
            aktiv boolean NOT NULL DEFAULT true,
            bemerkung text,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            geaendert_am timestamptz,
            CONSTRAINT ck_nebenkostenvorgaben_ziel CHECK ((artikel_id IS NULL) <> (warengruppe_id IS NULL)),
            CONSTRAINT fk_nebenkostenvorgaben_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_nebenkostenvorgaben_warengruppe FOREIGN KEY (warengruppe_id, tenant_id)
                REFERENCES domain_shared.warengruppen (id, tenant_id) ON DELETE CASCADE
        );
        COMMENT ON TABLE domain_inventory.nebenkostenvorgaben IS
            'Kalkulatorische Beschaffungsnebenkosten (Fracht, Maut ...) je Artikel oder Warengruppe: betrag EUR je '
            'bezugsmenge einheit. Artikel ersetzt Warengruppe je Art. Spec preisbezug-saatguteinheiten-20261210, PR 3.';
        CREATE UNIQUE INDEX uq_nebenkostenvorgaben_artikel_art ON domain_inventory.nebenkostenvorgaben
            (tenant_id, artikel_id, lower(art)) WHERE aktiv AND artikel_id IS NOT NULL;
        CREATE UNIQUE INDEX uq_nebenkostenvorgaben_warengruppe_art ON domain_inventory.nebenkostenvorgaben
            (tenant_id, warengruppe_id, lower(art)) WHERE aktiv AND warengruppe_id IS NOT NULL;
        ALTER TABLE domain_inventory.nebenkostenvorgaben ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.nebenkostenvorgaben FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.nebenkostenvorgaben FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.nebenkostenvorgaben FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.nebenkostenvorgaben FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_inventory.nebenkostenvorgaben")
