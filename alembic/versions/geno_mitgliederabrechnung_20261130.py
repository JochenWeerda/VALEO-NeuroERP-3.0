"""Steuerprofile und Mitgliederabrechnungen der Genossenschaft (M3, 30.11.2026, ADR-087, Schnitt 6).

Revision ID: geno_mitgliederabrechnung_20261130
Revises: geno_nebenbuch_20261130

- ``domain_shared.geno_steuerprofile``: je Mitglied ab einem Datum Kirchensteuersatz (0/8/9 %), Freistellungsauftrag,
  NV-Bescheinigung und ob das Kirchensteuermerkmal abgefragt ist. Eine Aenderung ist eine neue Zeile.
- ``domain_shared.geno_mitgliederabrechnungen``: je Lauf, Mitglied und Art (Dividende, Rückvergütung) Basis, Satz,
  Brutto, Steuerabzug, Netto, Zuschreibung zum Geschaeftsguthaben und Auszahlung - die Einzelabrechnung, aus der die
  Buchung summiert wird.

DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "geno_mitgliederabrechnung_20261130"
down_revision = "geno_nebenbuch_20261130"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.geno_steuerprofile (
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            mitglieds_id varchar(36) NOT NULL REFERENCES domain_shared.genossenschaft_mitglieder (id),
            gueltig_ab date NOT NULL,
            kirchensteuersatz numeric(4, 3) NOT NULL DEFAULT 0 CHECK (kirchensteuersatz IN (0, 0.08, 0.09)),
            freistellungsauftrag numeric(10, 2) NOT NULL DEFAULT 0 CHECK (freistellungsauftrag >= 0),
            nv_bescheinigung_bis date,
            kirchensteuermerkmal_abgefragt boolean NOT NULL DEFAULT false,
            erfasst_von text NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, mitglieds_id, gueltig_ab)
        )
    """)
    op.execute("""
        CREATE TABLE domain_shared.geno_mitgliederabrechnungen (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            lauf_id text NOT NULL,
            mitglieds_id varchar(36) NOT NULL REFERENCES domain_shared.genossenschaft_mitglieder (id),
            art text NOT NULL CHECK (art IN ('DIVIDENDE', 'RUECKVERGUETUNG')),
            zufluss_datum date NOT NULL,
            basis numeric(14, 2) NOT NULL,
            satz numeric(8, 6) NOT NULL,
            brutto numeric(14, 2) NOT NULL CHECK (brutto > 0),
            freigestellt numeric(14, 2) NOT NULL DEFAULT 0,
            kapitalertragsteuer numeric(14, 2) NOT NULL DEFAULT 0,
            solidaritaetszuschlag numeric(14, 2) NOT NULL DEFAULT 0,
            kirchensteuer numeric(14, 2) NOT NULL DEFAULT 0,
            netto numeric(14, 2) NOT NULL,
            zuschreibung numeric(14, 2) NOT NULL CHECK (zuschreibung >= 0),
            auszahlung numeric(14, 2) NOT NULL CHECK (auszahlung >= 0),
            hinweis text,
            CONSTRAINT ck_geno_abrechnung_summe CHECK (
                netto = brutto - kapitalertragsteuer - solidaritaetszuschlag - kirchensteuer
                AND zuschreibung + auszahlung = netto),
            CONSTRAINT uq_geno_abrechnung UNIQUE (lauf_id, mitglieds_id, art),
            CONSTRAINT fk_geno_abrechnung_lauf FOREIGN KEY (lauf_id, tenant_id)
                REFERENCES domain_shared.geno_ergebnisverwendungen (id, tenant_id) ON DELETE CASCADE
        )
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_steuerprofile ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_steuerprofile FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_steuerprofile FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_steuerprofile FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_steuerprofile FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_mitgliederabrechnungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_mitgliederabrechnungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_mitgliederabrechnungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_mitgliederabrechnungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_mitgliederabrechnungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_mitgliederabrechnungen")
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_steuerprofile")
