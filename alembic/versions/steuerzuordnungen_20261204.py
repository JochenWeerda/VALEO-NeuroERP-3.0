"""Zuordnung Steuerkategorie -> Konten, UStVA-Kennzahlen, DATEV-BU je Mandant, versioniert mit Freigabe (Wave D).

Revision ID: steuerzuordnungen_20261204
Revises: fuhrpark_drucker_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitte 9 und 10: Kategorie, Satz, UStVA-Mapping,
Sachkonto und DATEV-BU-Schluessel sind eigene Objekte; Kontenrahmen (SKR03, SKR04, individuell), Gueltigkeit,
Version und Freigabestatus; keine stillschweigenden Standardkonten; produktiv erst vollstaendig und freigegeben.

Die Tabelle entsteht leer; die SKR03-Vorlage legt ``app/finance/steuerfindung/zuordnungen.py`` je Mandant als
**Entwurf** an (``richte_vorlage_ein``) - fachlich freigeben muss ein Mensch.
"""
from __future__ import annotations

from alembic import op

revision = "steuerzuordnungen_20261204"
down_revision = "fuhrpark_drucker_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.steuerzuordnungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            kontenrahmen varchar(20) NOT NULL,
            kategorie varchar(48) NOT NULL,
            richtung varchar(8) NOT NULL CHECK (richtung IN ('verkauf', 'einkauf')),
            gueltig_von date NOT NULL,
            gueltig_bis date,
            erloes_konto varchar(20),
            aufwand_konto varchar(20),
            steuer_konto varchar(20),
            vorsteuer_konto varchar(20),
            kz_bemessung varchar(4),
            kz_steuer varchar(4),
            kz_vorsteuer varchar(4),
            datev_bu varchar(4),
            steuerschluessel varchar(2),
            quelle text NOT NULL,
            hinweis text,
            freigabe varchar(12) NOT NULL DEFAULT 'entwurf' CHECK (freigabe IN ('entwurf', 'freigegeben', 'gesperrt')),
            freigegeben_von varchar(64),
            freigegeben_am timestamptz,
            freigabe_grund text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_steuerzuordnung UNIQUE (tenant_id, kontenrahmen, kategorie, richtung, gueltig_von),
            CONSTRAINT ck_steuerzuordnung_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von)
        )
    """)
    op.execute("""
        ALTER TABLE domain_erp.steuerzuordnungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.steuerzuordnungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.steuerzuordnungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.steuerzuordnungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.steuerzuordnungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.steuerzuordnungen")
