"""Branchenvorlage Kontenrahmen, Uebernahme je Mandant und versionierte Berichtszuordnung (Finanz-Wave D4a).

Revision ID: kontenplan_vorlage_20261204
Revises: steuerzuordnungen_20261204

Entscheidung 04.12.2026: Ein historischer Kontenplan wird als **mandantenunabhaengige, versionierte Branchenvorlage**
("Agrarhandel und Agrargenossenschaften") gefuehrt. In einen Mandanten gelangt er nur durch eine ausdrueckliche,
berechtigte Uebernahme; ein Entwurf der Vorlage nur in Testmandanten. Bestehende Konten werden nie ueberschrieben.

* ``kontenrahmen_vorlagen`` / ``kontenrahmen_vorlage_konten`` - gemeinsame Referenzdaten ohne Mandant (wie
  Sanktionsliste oder Bewertungssysteme). Geschrieben nur vom Betreiber (Werkzeug ``scripts/kontenplan_vorlage_import.py``),
  die Anwendung liest sie nur. Aktiva-, Passiva- und GuV-Code getrennt, Quellzeile, Pruefstatus.
* ``konto_berichtszuordnungen`` - die vom Mandanten gewaehlte Zuordnung je Sachkonto mit Gueltigkeit, Quelle,
  Freigabe und Ausweisverfahren ``ausweis``: ``fest`` (eine Bilanzseite), ``wechsel`` (Einzelkonto, Soll-Saldo aktiv,
  Haben-Saldo passiv) oder ``personenkonten`` (Sammelkonto brutto je Personenkonto - Saldierungsverbot § 246 Abs. 2 HGB);
  die beiden letzten nur mit Aktiva- und Passiva-Code.
* ``kontenplan_uebernahmen`` - Protokoll jeder Uebernahme (angelegte Konten, Zuordnungen, Uebersprungenes mit Grund).
  Nur Anfuegen: ein Trigger lehnt Aendern und Loeschen ab.

Historische Berichtscodes sind weder DATEV-BU noch UStVA-Kennzahl noch E-Bilanz-Element. Die Tabellen entstehen leer;
Inhalte des betrieblichen Kontenplans gehoeren nicht ins Repository.
"""
from __future__ import annotations

from alembic import op

revision = "kontenplan_vorlage_20261204"
down_revision = "steuerzuordnungen_20261204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.kontenrahmen_vorlagen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            schluessel varchar(40) NOT NULL,
            name text NOT NULL,
            version integer NOT NULL,
            kontenrahmen varchar(20) NOT NULL,
            quelle text NOT NULL,
            quelle_stand date,
            pruefsumme varchar(64) NOT NULL UNIQUE,
            zeilen integer NOT NULL,
            status varchar(12) NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf', 'freigegeben', 'gesperrt')),
            freigegeben_von varchar(64),
            freigegeben_am timestamptz,
            freigabe_grund text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_kontenrahmen_vorlage_version UNIQUE (schluessel, version)
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.kontenrahmen_vorlage_konten (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            vorlage_id varchar(36) NOT NULL REFERENCES domain_erp.kontenrahmen_vorlagen(id) ON DELETE CASCADE,
            konto varchar(20) NOT NULL,
            bezeichnung text NOT NULL,
            aktiva_code varchar(12),
            passiva_code varchar(12),
            guv_code varchar(12),
            quelle_zeile integer NOT NULL,
            pruefstatus varchar(24) NOT NULL CHECK (pruefstatus IN ('geprueft', 'offen', 'konflikt')),
            hinweis text,
            CONSTRAINT uq_kontenrahmen_vorlage_konto UNIQUE (vorlage_id, konto)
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
            ausweis varchar(16) NOT NULL DEFAULT 'fest' CHECK (ausweis IN ('fest', 'wechsel', 'personenkonten')),
            gueltig_von date NOT NULL,
            gueltig_bis date,
            quelle varchar(16) NOT NULL CHECK (quelle IN ('vorlage', 'kanzlei', 'manuell')),
            vorlage_id varchar(36) REFERENCES domain_erp.kontenrahmen_vorlagen(id) ON DELETE SET NULL,
            freigabe varchar(12) NOT NULL DEFAULT 'entwurf' CHECK (freigabe IN ('entwurf', 'freigegeben', 'gesperrt')),
            freigegeben_von varchar(64),
            freigegeben_am timestamptz,
            freigabe_grund text,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_konto_berichtszuordnung UNIQUE (tenant_id, konto, gueltig_von),
            CONSTRAINT ck_konto_berichtszuordnung_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
            CONSTRAINT ck_konto_berichtszuordnung_ausweis CHECK (
                ausweis = 'fest' OR (aktiva_code IS NOT NULL AND passiva_code IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.kontenplan_uebernahmen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            vorlage_id varchar(36) NOT NULL REFERENCES domain_erp.kontenrahmen_vorlagen(id),
            gueltig_von date NOT NULL,
            gewaehlt integer NOT NULL,
            konten_angelegt jsonb NOT NULL DEFAULT '[]'::jsonb,
            zuordnungen jsonb NOT NULL DEFAULT '[]'::jsonb,
            uebersprungen jsonb NOT NULL DEFAULT '[]'::jsonb,
            ausgefuehrt_von varchar(64),
            created_at timestamptz NOT NULL DEFAULT now()
        )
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
    op.execute("""
        ALTER TABLE domain_erp.kontenplan_uebernahmen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.kontenplan_uebernahmen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.kontenplan_uebernahmen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.kontenplan_uebernahmen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.kontenplan_uebernahmen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    # Das Protokoll wird nur angefuegt: Aendern und Loeschen lehnt der Trigger ab (auch fuer den eigenen Mandanten).
    op.execute("""
        CREATE FUNCTION domain_erp.kontenplan_uebernahmen_unveraenderlich() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Das Uebernahmeprotokoll ist unveraenderlich.';
        END;
        $$;
        CREATE TRIGGER trg_kontenplan_uebernahmen_unveraenderlich
            BEFORE UPDATE OR DELETE ON domain_erp.kontenplan_uebernahmen
            FOR EACH ROW EXECUTE FUNCTION domain_erp.kontenplan_uebernahmen_unveraenderlich();
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.kontenplan_uebernahmen")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.kontenplan_uebernahmen_unveraenderlich()")
    op.execute("DROP TABLE IF EXISTS domain_erp.konto_berichtszuordnungen")
    op.execute("DROP TABLE IF EXISTS domain_erp.kontenrahmen_vorlage_konten")
    op.execute("DROP TABLE IF EXISTS domain_erp.kontenrahmen_vorlagen")
