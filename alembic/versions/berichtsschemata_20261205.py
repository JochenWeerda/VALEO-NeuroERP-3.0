"""Berichts-Engine: versionierte Berichtsschemata, Zeilen, Kontenselektoren, Berichtslaeufe (Finanz-Wave D4c).

Revision ID: berichtsschemata_20261205
Revises: kontenplan_vorlage_20261204

Vorgabe ``docs/specs/steuer/valeo-agrar-architektur.md`` (D4c) und Nutzerentscheidung 04.12.2026: BWA, GuV und
interne Auswertungen sind eigene, versionierte und konfigurierbare Schemata - keine ungepruefte Ableitung aus
Kontonummern. Je Mandant (RLS), mit Freigabe und Gueltigkeit.

* ``berichtsschemata`` - stabiler Schluessel, Typ, Version, Status, Gueltigkeit, Quelle, Freigabe.
* ``berichtszeilen`` - Zeilencode, Bezeichnung, Reihenfolge, Art (``konten``, ``formel``, ``ueberschrift``),
  Formel (deklarativ, kein eval), Vorzeichen der Darstellung, Bezugszeile fuer Prozentwerte.
* ``berichtszeilen_selektoren`` - Kontenbereich (von/bis, Text gleicher Laenge), Saldo-Bedingung (alle/soll/haben)
  und Herkunft der Zuordnung (entwurf/l3/kanzlei/manuell).
* ``berichtslaeufe`` - Ergebnis jedes Laufs mit Schema-Version und Zeitraum; nur Anfuegen (Trigger).
"""
from __future__ import annotations

from alembic import op

revision = "berichtsschemata_20261205"
down_revision = "kontenplan_vorlage_20261204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.berichtsschemata (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            schluessel varchar(60) NOT NULL,
            typ varchar(12) NOT NULL CHECK (typ IN ('bwa', 'guv', 'bilanz', 'intern')),
            version integer NOT NULL,
            name text NOT NULL,
            status varchar(12) NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf', 'freigegeben', 'gesperrt')),
            gueltig_von date NOT NULL,
            gueltig_bis date,
            quelle text NOT NULL,
            freigegeben_von varchar(64),
            freigegeben_am timestamptz,
            freigabe_grund text,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, id, version),
            CONSTRAINT uq_berichtsschema_version UNIQUE (tenant_id, schluessel, version),
            CONSTRAINT ck_berichtsschema_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von)
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.berichtszeilen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            schema_id varchar(36) NOT NULL,
            FOREIGN KEY (tenant_id, schema_id) REFERENCES domain_erp.berichtsschemata(tenant_id, id) ON DELETE CASCADE,
            UNIQUE (tenant_id, id),
            zeile varchar(20) NOT NULL,
            bezeichnung text NOT NULL,
            reihenfolge integer NOT NULL,
            art varchar(12) NOT NULL CHECK (art IN ('konten', 'formel', 'ueberschrift')),
            formel text,
            vorzeichen smallint NOT NULL DEFAULT 1 CHECK (vorzeichen IN (1, -1)),
            bezug_zeile varchar(20),
            CONSTRAINT uq_berichtszeile UNIQUE (schema_id, zeile),
            CONSTRAINT ck_berichtszeile_formel CHECK ((art = 'formel') = (formel IS NOT NULL))
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.berichtszeilen_selektoren (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            zeile_id varchar(36) NOT NULL,
            FOREIGN KEY (tenant_id, zeile_id) REFERENCES domain_erp.berichtszeilen(tenant_id, id) ON DELETE CASCADE,
            konto_von varchar(20) NOT NULL,
            konto_bis varchar(20) NOT NULL,
            bedingung varchar(8) NOT NULL DEFAULT 'alle' CHECK (bedingung IN ('alle', 'soll', 'haben')),
            herkunft varchar(12) NOT NULL CHECK (herkunft IN ('entwurf', 'l3', 'kanzlei', 'manuell')),
            CONSTRAINT ck_selektor_bereich CHECK (konto_von <= konto_bis AND length(konto_von) = length(konto_bis))
        )
    """)
    op.execute("""
        CREATE TABLE domain_erp.berichtslaeufe (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            schema_id varchar(36) NOT NULL,
            FOREIGN KEY (tenant_id, schema_id, schema_version)
                REFERENCES domain_erp.berichtsschemata(tenant_id, id, version),
            schema_version integer NOT NULL,
            von varchar(7) NOT NULL,
            bis varchar(7) NOT NULL,
            ergebnis jsonb NOT NULL,
            ausgefuehrt_von varchar(64),
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        ALTER TABLE domain_erp.berichtsschemata ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.berichtsschemata FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.berichtsschemata FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.berichtsschemata FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.berichtsschemata FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_erp.berichtszeilen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.berichtszeilen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.berichtszeilen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.berichtszeilen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.berichtszeilen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_erp.berichtszeilen_selektoren ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.berichtszeilen_selektoren FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.berichtszeilen_selektoren FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.berichtszeilen_selektoren FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.berichtszeilen_selektoren FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        ALTER TABLE domain_erp.berichtslaeufe ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.berichtslaeufe FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.berichtslaeufe FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.berichtslaeufe FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.berichtslaeufe FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    op.execute("""
        CREATE FUNCTION domain_erp.berichtsentwurf_pruefen() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            eintrag record;
            zustand text;
        BEGIN
            IF TG_TABLE_NAME = 'berichtsschemata' THEN
                IF OLD.status <> 'entwurf' THEN
                    RAISE EXCEPTION 'Freigegebenes Berichtsschema ist unveraenderlich';
                END IF;
            ELSE
                IF TG_OP = 'UPDATE' THEN
                    IF TG_TABLE_NAME = 'berichtszeilen' THEN
                        IF (OLD.tenant_id, OLD.schema_id) IS DISTINCT FROM (NEW.tenant_id, NEW.schema_id) THEN
                            RAISE EXCEPTION 'Schemawechsel unzulaessig';
                        END IF;
                    ELSIF (OLD.tenant_id, OLD.zeile_id) IS DISTINCT FROM (NEW.tenant_id, NEW.zeile_id) THEN
                        RAISE EXCEPTION 'Zeilenwechsel unzulaessig';
                    END IF;
                END IF;
                IF TG_OP = 'DELETE' THEN eintrag := OLD; ELSE eintrag := NEW; END IF;
                IF TG_TABLE_NAME = 'berichtszeilen' THEN
                    SELECT status INTO zustand FROM domain_erp.berichtsschemata
                    WHERE id = eintrag.schema_id AND tenant_id = eintrag.tenant_id FOR UPDATE;
                ELSE
                    SELECT s.status INTO zustand FROM domain_erp.berichtsschemata s
                    JOIN domain_erp.berichtszeilen z ON (z.tenant_id, z.schema_id) = (s.tenant_id, s.id)
                    WHERE z.id = eintrag.zeile_id AND z.tenant_id = eintrag.tenant_id FOR UPDATE OF s;
                END IF;
                IF zustand IS NULL AND TG_OP = 'DELETE' THEN RETURN OLD; END IF;
                IF zustand IS DISTINCT FROM 'entwurf' THEN
                    RAISE EXCEPTION 'Berichtsposition braucht eigenen Schemaentwurf';
                END IF;
            END IF;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER berichtsschema_schutz BEFORE UPDATE OR DELETE ON domain_erp.berichtsschemata
            FOR EACH ROW EXECUTE FUNCTION domain_erp.berichtsentwurf_pruefen();
        CREATE TRIGGER berichtszeile_schutz BEFORE INSERT OR UPDATE OR DELETE ON domain_erp.berichtszeilen
            FOR EACH ROW EXECUTE FUNCTION domain_erp.berichtsentwurf_pruefen();
        CREATE TRIGGER berichtsselektor_schutz BEFORE INSERT OR UPDATE OR DELETE ON domain_erp.berichtszeilen_selektoren
            FOR EACH ROW EXECUTE FUNCTION domain_erp.berichtsentwurf_pruefen();
    """)
    # Berichtslaeufe werden nur angefuegt: Aendern und Loeschen lehnt der Trigger ab.
    op.execute("""
        CREATE FUNCTION domain_erp.berichtslaeufe_unveraenderlich() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Berichtslaeufe sind unveraenderlich.';
        END;
        $$;
        CREATE TRIGGER trg_berichtslaeufe_unveraenderlich
            BEFORE UPDATE OR DELETE ON domain_erp.berichtslaeufe
            FOR EACH ROW EXECUTE FUNCTION domain_erp.berichtslaeufe_unveraenderlich();
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.berichtslaeufe")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.berichtslaeufe_unveraenderlich()")
    op.execute("DROP TABLE IF EXISTS domain_erp.berichtszeilen_selektoren")
    op.execute("DROP TABLE IF EXISTS domain_erp.berichtszeilen")
    op.execute("DROP TABLE IF EXISTS domain_erp.berichtsschemata")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.berichtsentwurf_pruefen()")
