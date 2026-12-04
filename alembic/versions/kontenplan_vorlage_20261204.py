"""Kontenplan-Vorlage je Mandant und versionierte Berichtszuordnung der Sachkonten (Finanz-Wave D4a).

Revision ID: kontenplan_vorlage_20261204
Revises: steuerzuordnungen_20261204

Vorgabe 04.12.2026 (Finanzbuchhaltung, Abschn. 4/7/8/22): Ein historischer Kontenplan dient als **optionaler
Vorschlag** fuer die Ersteinrichtung. Jeder Mandant kann ihn ganz uebernehmen, einzelne Konten waehlen oder seinen
Kontenplan behalten; eine abweichende Kanzleizuordnung ist eine gueltige Mandantenentscheidung.

* ``kontenplan_vorlagen`` - eine importierte Quelle je Mandant (Pruefsumme der Datei: derselbe Import zweimal ergibt
  dieselbe Vorlage).
* ``kontenplan_vorlage_konten`` - die Zeilen der Quelle unveraendert: Konto als Text (fuehrende Nullen), Aktiva-,
  Passiva- und GuV-Code getrennt, Quellzeile, Pruefstatus.
* ``konto_berichtszuordnungen`` - die vom Mandanten gewaehlte Zuordnung je Sachkonto mit Gueltigkeit, Quelle und
  Freigabe. Historische Berichtscodes sind weder DATEV-BU noch UStVA-Kennzahl noch E-Bilanz-Element.

Die Tabellen entstehen leer. Inhalte des betrieblichen Kontenplans gehoeren nicht ins Repository.
"""
from __future__ import annotations

from alembic import op

revision = "kontenplan_vorlage_20261204"
down_revision = "steuerzuordnungen_20261204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.kontenplan_vorlagen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            name text NOT NULL,
            kontenrahmen varchar(20) NOT NULL,
            quelle text NOT NULL,
            quelle_stand date,
            pruefsumme varchar(64) NOT NULL,
            zeilen integer NOT NULL,
            importiert_von varchar(64),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_kontenplan_vorlage UNIQUE (tenant_id, pruefsumme)
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.kontenplan_vorlage_konten (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            vorlage_id varchar(36) NOT NULL REFERENCES domain_erp.kontenplan_vorlagen(id) ON DELETE CASCADE,
            konto varchar(20) NOT NULL,
            bezeichnung text NOT NULL,
            aktiva_code varchar(12),
            passiva_code varchar(12),
            guv_code varchar(12),
            quelle_zeile integer NOT NULL,
            pruefstatus varchar(24) NOT NULL CHECK (pruefstatus IN ('geprueft', 'offen', 'konflikt')),
            hinweis text,
            CONSTRAINT uq_kontenplan_vorlage_konto UNIQUE (vorlage_id, konto)
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.konto_berichtszuordnungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            konto varchar(20) NOT NULL,
            aktiva_code varchar(12),
            passiva_code varchar(12),
            guv_code varchar(12),
            gueltig_von date NOT NULL,
            gueltig_bis date,
            quelle varchar(16) NOT NULL CHECK (quelle IN ('vorlage', 'kanzlei', 'manuell')),
            vorlage_id varchar(36) REFERENCES domain_erp.kontenplan_vorlagen(id) ON DELETE SET NULL,
            freigabe varchar(12) NOT NULL DEFAULT 'entwurf' CHECK (freigabe IN ('entwurf', 'freigegeben', 'gesperrt')),
            freigegeben_von varchar(64),
            freigegeben_am timestamptz,
            freigabe_grund text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_konto_berichtszuordnung UNIQUE (tenant_id, konto, gueltig_von),
            CONSTRAINT ck_konto_berichtszuordnung_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von)
        )
    """)
    op.execute("""
        ALTER TABLE domain_erp.kontenplan_vorlagen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.kontenplan_vorlagen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.kontenplan_vorlagen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.kontenplan_vorlagen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.kontenplan_vorlagen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_erp.kontenplan_vorlage_konten ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.kontenplan_vorlage_konten FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.kontenplan_vorlage_konten FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.kontenplan_vorlage_konten FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.kontenplan_vorlage_konten FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_erp.konto_berichtszuordnungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.konto_berichtszuordnungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.konto_berichtszuordnungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.konto_berichtszuordnungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.konto_berichtszuordnungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.konto_berichtszuordnungen")
    op.execute("DROP TABLE IF EXISTS domain_erp.kontenplan_vorlage_konten")
    op.execute("DROP TABLE IF EXISTS domain_erp.kontenplan_vorlagen")
