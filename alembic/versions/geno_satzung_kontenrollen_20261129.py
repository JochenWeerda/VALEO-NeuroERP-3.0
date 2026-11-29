"""Satzungsprofile und Kontenrollen einer Genossenschaft (M3, 29.11.2026, ADR-087).

Revision ID: geno_satzung_kontenrollen_20261129
Revises: mandantenantrag_20261126

- ``domain_shared.geno_satzungsprofile``: je Mandant versionierte Satzungsregeln der Ergebnisverwendung als JSON
  (geprueft von ``app.finance.satzungsprofil.lade_profil``). Eine Version wird nie geaendert - eine Satzungsaenderung
  ist eine neue Version mit eigenem Gueltigkeitsbeginn (Trigger verweigert UPDATE, GoBD Rz. 107 ff.).
- ``domain_shared.geno_kontenrollen``: je Mandant das Konto einer fachlichen Rolle (gesetzliche Ruecklage,
  Dividendenverbindlichkeit ...). Die Kontoart prueft der Dienst gegen den Kontenplan.

Beide mandantengebunden mit getrennter Policy je Befehl. DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "geno_satzung_kontenrollen_20261129"
down_revision = "mandantenantrag_20261126"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.geno_satzungsprofile (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            version integer NOT NULL CHECK (version > 0),
            gueltig_ab date NOT NULL,
            profil jsonb NOT NULL CHECK (jsonb_typeof(profil) = 'object'),
            beschluss_datum date,
            beschluss_organ text CHECK (beschluss_organ IS NULL OR beschluss_organ IN
                ('GENERAL_ASSEMBLY', 'BOARD_AND_SUPERVISORY_BOARD')),
            quelle text NOT NULL CHECK (length(btrim(quelle)) > 0),
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_geno_satzungsprofil_version UNIQUE (tenant_id, version),
            CONSTRAINT uq_geno_satzungsprofil_gueltig UNIQUE (tenant_id, gueltig_ab)
        )
    """)
    op.execute("""
        CREATE FUNCTION domain_shared.geno_satzungsprofil_unveraenderlich() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Satzungsprofil-Versionen sind unveraenderlich - eine Aenderung ist eine neue Version';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER tr_geno_satzungsprofil_unveraenderlich BEFORE UPDATE ON domain_shared.geno_satzungsprofile
        FOR EACH ROW EXECUTE FUNCTION domain_shared.geno_satzungsprofil_unveraenderlich()
    """)
    op.execute("""
        CREATE TABLE domain_shared.geno_kontenrollen (
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            rolle text NOT NULL CHECK (rolle ~ '^[a-z][a-z_]*$'),
            account_number varchar(20) NOT NULL,
            geaendert_von text NOT NULL,
            geaendert_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, rolle)
        )
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_satzungsprofile ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_satzungsprofile FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_satzungsprofile FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_satzungsprofile FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_satzungsprofile FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_kontenrollen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_kontenrollen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_kontenrollen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_kontenrollen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_kontenrollen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_kontenrollen")
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_satzungsprofile")
    op.execute("DROP FUNCTION IF EXISTS domain_shared.geno_satzungsprofil_unveraenderlich()")
