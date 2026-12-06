"""Ergebnisverwendungslauf einer Genossenschaft mit Zustaenden und Protokoll (M3, 29.11.2026, ADR-087).

Revision ID: geno_ergebnisverwendung_lauf_20261129
Revises: geno_satzung_kontenrollen_20261129

- ``domain_shared.geno_ergebnisverwendungen``: ein Lauf je Mandant und Geschaeftsjahr; Zustand (14 Zustaende),
  Eingaben, Vorschlag und Beschluss als JSON, Belege der Buchungen.
- ``domain_shared.geno_ergebnisverwendung_protokoll``: jeder Zustandswechsel mit Akteur und Zeit (Audit Trail).

DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "geno_ergebnisverwendung_lauf_20261129"
down_revision = "geno_satzung_kontenrollen_20261129"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.geno_ergebnisverwendungen (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            geschaeftsjahr integer NOT NULL,
            profil_version integer NOT NULL,
            status text NOT NULL CHECK (status IN (
                'ENTWURF', 'BERECHNET', 'GEPRUEFT', 'RV_BESCHLOSSEN', 'RV_GEBUCHT', 'AUFGESTELLT', 'AR_GEPRUEFT',
                'VORGESCHLAGEN', 'FESTGESTELLT', 'BESCHLOSSEN', 'GEBUCHT', 'ABGERECHNET', 'AUSGEZAHLT', 'ARCHIVIERT')),
            eingaben jsonb,
            vorschlag jsonb,
            beschluss jsonb,
            rueckverguetung_journal_id text,
            vorweg_journal_id text,
            beschluss_journal_id text,
            angelegt_von text NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            geaendert_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_geno_ergebnisverwendung_jahr UNIQUE (tenant_id, geschaeftsjahr),
            CONSTRAINT uq_geno_ergebnisverwendung_mandant UNIQUE (id, tenant_id),
            CONSTRAINT fk_geno_ergebnisverwendung_profil FOREIGN KEY (tenant_id, profil_version)
                REFERENCES domain_shared.geno_satzungsprofile (tenant_id, version)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.geno_ergebnisverwendung_protokoll (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            lauf_id text NOT NULL,
            aktion text NOT NULL,
            von_status text,
            nach_status text NOT NULL,
            akteur text NOT NULL,
            zeitpunkt timestamptz NOT NULL DEFAULT now(),
            bemerkung text,
            CONSTRAINT fk_geno_ev_protokoll_lauf FOREIGN KEY (lauf_id, tenant_id)
                REFERENCES domain_shared.geno_ergebnisverwendungen (id, tenant_id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ix_geno_ev_protokoll_lauf ON domain_shared.geno_ergebnisverwendung_protokoll "
               "(tenant_id, lauf_id, zeitpunkt)")
    op.execute("""
        ALTER TABLE domain_shared.geno_ergebnisverwendungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_ergebnisverwendungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_ergebnisverwendungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_ergebnisverwendungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_ergebnisverwendungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_ergebnisverwendung_protokoll ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_ergebnisverwendung_protokoll FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_ergebnisverwendung_protokoll FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_ergebnisverwendung_protokoll FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_ergebnisverwendung_protokoll FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_ergebnisverwendung_protokoll")
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_ergebnisverwendungen")
