"""Satelliten von public.kunden bekommen den Mandanten und Zeilensicherheit (M4 CR-01, 26.12.2026).

Seit ``kunden_mandant_20261226`` traegt ``public.kunden`` den Mandanten. Die neun Satelliten (adressen, aggregates,
allgemein_erweitert, ansprechpartner, crm360, external_refs, geo, milchvieh_profil, zahlung) hingen nur ueber
``kunden_nr`` am Kunden, ohne eigenen Mandanten und ohne Zeilensicherheit (rls-domain-matrix: Ursache ``position``);
jeder Leser musste die Grenze ueber den Join auf ``public.kunden`` selbst ziehen.

Je Satellit:

1. ``tenant_id`` aus dem Kunden uebernommen. Ein Satellit ohne Kunden (in der gewachsenen Datenbank fehlen
   Fremdschluessel) blockiert die Migration - Herkunft klaeren, nicht pauschal zuordnen.
2. ``NOT NULL``, Vorgabe ``public.rls_current_tenant()``; ohne Kontext (Skripte, Eigentuemer) setzt ein Trigger den
   Mandanten des Kunden - ein Schreiber muss nichts nachtragen.
3. Fremdschluessel ``(kunden_nr, tenant_id)`` auf ``public.kunden`` statt nur ``kunden_nr`` (ON DELETE CASCADE wie
   bisher): Fremdschluesselpruefungen umgehen die Zeilensicherheit, erst der Mandant im Schluessel verhindert einen
   Satelliten unter dem Kunden eines anderen Mandanten.
4. Zeilensicherheit wie die uebrigen Mandantentabellen.

Revision ID: kunden_satelliten_mandant_20261226
Revises: lieferanten_abgleichstoleranzen_20261226
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "kunden_satelliten_mandant_20261226"
down_revision = "lieferanten_abgleichstoleranzen_20261226"
branch_labels = None
depends_on = None

# DDL je Satellit ausgeschrieben (statisch auswertbar, vor_push/Migrations-Gate).


def _keine_verwaisten(bind, tabelle: str, anzahl: int) -> None:
    if anzahl:
        raise RuntimeError(f"{tabelle}: {anzahl} Zeilen ohne Kunden in public.kunden; Herkunft klaeren, "
                           "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)")


def _einspaltigen_fk_entfernen(bind, tabelle: str) -> None:
    """Bisheriger Fremdschluessel nur auf kunden_nr (Name in gewachsenen Datenbanken verschieden)."""
    namen = bind.execute(sa.text(
        "SELECT k.conname FROM pg_constraint k JOIN pg_attribute a ON a.attrelid = k.conrelid "
        "AND a.attnum = k.conkey[1] WHERE k.contype = 'f' AND k.conrelid = to_regclass(:c) "
        "AND k.confrelid = 'public.kunden'::regclass AND cardinality(k.conkey) = 1 AND a.attname = 'kunden_nr'"),
        {"c": tabelle}).scalars().all()
    for name in namen:
        op.drop_constraint(name, tabelle.split(".")[1], schema="public", type_="foreignkey")


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("LOCK TABLE public.kunden, public.kunden_adressen, public.kunden_aggregates, public.kunden_allgemein_erweitert, public.kunden_ansprechpartner, public.kunden_crm360, public.kunden_external_refs, public.kunden_geo, public.kunden_milchvieh_profil, public.kunden_zahlung IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        ALTER TABLE public.kunden_adressen ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_adressen s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_adressen", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_adressen WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_aggregates ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_aggregates s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_aggregates", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_aggregates WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_allgemein_erweitert ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_allgemein_erweitert s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_allgemein_erweitert", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_allgemein_erweitert WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_ansprechpartner ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_ansprechpartner s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_ansprechpartner", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_ansprechpartner WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_crm360 ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_crm360 s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_crm360", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_crm360 WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_external_refs ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_external_refs s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_external_refs", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_external_refs WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_geo ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_geo s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_geo", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_geo WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_milchvieh_profil ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_milchvieh_profil s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_milchvieh_profil", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_milchvieh_profil WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden_zahlung ADD COLUMN IF NOT EXISTS tenant_id varchar(64);
        UPDATE public.kunden_zahlung s SET tenant_id = k.tenant_id FROM public.kunden k WHERE k.kunden_nr = s.kunden_nr;
    """)
    _keine_verwaisten(bind, "public.kunden_zahlung", bind.execute(sa.text(
        "SELECT count(*) FROM public.kunden_zahlung WHERE tenant_id IS NULL")).scalar())
    op.execute("""
        ALTER TABLE public.kunden ADD CONSTRAINT uq_kunden_kunden_nr_tenant UNIQUE (kunden_nr, tenant_id);
        CREATE OR REPLACE FUNCTION public.kunden_satellit_mandant() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            -- Vorgabe ist der Kontext (rls_current_tenant); ohne Kontext gilt der Mandant des Kunden.
            IF NEW.tenant_id IS NULL THEN
                SELECT k.tenant_id INTO NEW.tenant_id FROM public.kunden k WHERE k.kunden_nr = NEW.kunden_nr;
            END IF;
            RETURN NEW;
        END $$;
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_adressen")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_adressen
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_adressen_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_adressen_tenant ON public.kunden_adressen (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_adressen_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_adressen
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_adressen.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_adressen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_adressen FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_adressen FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_adressen FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_adressen FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_aggregates")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_aggregates
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_aggregates_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_aggregates_tenant ON public.kunden_aggregates (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_aggregates_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_aggregates
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_aggregates.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_aggregates ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_aggregates FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_aggregates FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_aggregates FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_aggregates FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_allgemein_erweitert")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_allgemein_erweitert
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_allgemein_erweitert_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_allgemein_erweitert_tenant ON public.kunden_allgemein_erweitert (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_allgemein_erweitert_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_allgemein_erweitert
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_allgemein_erweitert.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_allgemein_erweitert ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_allgemein_erweitert FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_allgemein_erweitert FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_allgemein_erweitert FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_allgemein_erweitert FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_ansprechpartner")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_ansprechpartner
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_ansprechpartner_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_ansprechpartner_tenant ON public.kunden_ansprechpartner (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_ansprechpartner_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_ansprechpartner
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_ansprechpartner.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_ansprechpartner ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_ansprechpartner FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_ansprechpartner FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_ansprechpartner FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_ansprechpartner FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_crm360")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_crm360
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_crm360_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_crm360_tenant ON public.kunden_crm360 (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_crm360_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_crm360
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_crm360.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_crm360 ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_crm360 FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_crm360 FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_crm360 FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_crm360 FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_external_refs")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_external_refs
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_external_refs_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_external_refs_tenant ON public.kunden_external_refs (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_external_refs_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_external_refs
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_external_refs.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_external_refs ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_external_refs FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_external_refs FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_external_refs FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_external_refs FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_geo")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_geo
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_geo_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_geo_tenant ON public.kunden_geo (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_geo_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_geo
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_geo.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_geo ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_geo FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_geo FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_geo FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_geo FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_milchvieh_profil")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_milchvieh_profil
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_milchvieh_profil_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_milchvieh_profil_tenant ON public.kunden_milchvieh_profil (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_milchvieh_profil_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_milchvieh_profil
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_milchvieh_profil.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_milchvieh_profil ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_milchvieh_profil FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_milchvieh_profil FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_milchvieh_profil FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_milchvieh_profil FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)
    _einspaltigen_fk_entfernen(bind, "public.kunden_zahlung")
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt.
    op.execute("""
        ALTER TABLE public.kunden_zahlung
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_zahlung_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id)
                REFERENCES public.kunden (kunden_nr, tenant_id) ON DELETE CASCADE;
        CREATE INDEX IF NOT EXISTS ix_kunden_zahlung_tenant ON public.kunden_zahlung (tenant_id, kunden_nr);
        CREATE TRIGGER trg_kunden_zahlung_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON public.kunden_zahlung
            FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
        COMMENT ON COLUMN public.kunden_zahlung.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        ALTER TABLE public.kunden_zahlung ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden_zahlung FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden_zahlung FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden_zahlung FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden_zahlung FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_adressen;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_adressen;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_adressen;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_adressen;
        ALTER TABLE public.kunden_adressen DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_adressen DROP CONSTRAINT IF EXISTS fk_kunden_adressen_kunden_nr_tenant;
        ALTER TABLE public.kunden_adressen ADD CONSTRAINT kunden_adressen_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_adressen_mandant ON public.kunden_adressen;
        DROP INDEX IF EXISTS public.ix_kunden_adressen_tenant;
        ALTER TABLE public.kunden_adressen DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_aggregates;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_aggregates;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_aggregates;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_aggregates;
        ALTER TABLE public.kunden_aggregates DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_aggregates DROP CONSTRAINT IF EXISTS fk_kunden_aggregates_kunden_nr_tenant;
        ALTER TABLE public.kunden_aggregates ADD CONSTRAINT kunden_aggregates_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_aggregates_mandant ON public.kunden_aggregates;
        DROP INDEX IF EXISTS public.ix_kunden_aggregates_tenant;
        ALTER TABLE public.kunden_aggregates DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_allgemein_erweitert;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_allgemein_erweitert;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_allgemein_erweitert;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_allgemein_erweitert;
        ALTER TABLE public.kunden_allgemein_erweitert DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_allgemein_erweitert DROP CONSTRAINT IF EXISTS fk_kunden_allgemein_erweitert_kunden_nr_tenant;
        ALTER TABLE public.kunden_allgemein_erweitert ADD CONSTRAINT kunden_allgemein_erweitert_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_allgemein_erweitert_mandant ON public.kunden_allgemein_erweitert;
        DROP INDEX IF EXISTS public.ix_kunden_allgemein_erweitert_tenant;
        ALTER TABLE public.kunden_allgemein_erweitert DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_ansprechpartner;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_ansprechpartner;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_ansprechpartner;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_ansprechpartner;
        ALTER TABLE public.kunden_ansprechpartner DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_ansprechpartner DROP CONSTRAINT IF EXISTS fk_kunden_ansprechpartner_kunden_nr_tenant;
        ALTER TABLE public.kunden_ansprechpartner ADD CONSTRAINT kunden_ansprechpartner_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_ansprechpartner_mandant ON public.kunden_ansprechpartner;
        DROP INDEX IF EXISTS public.ix_kunden_ansprechpartner_tenant;
        ALTER TABLE public.kunden_ansprechpartner DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_crm360;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_crm360;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_crm360;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_crm360;
        ALTER TABLE public.kunden_crm360 DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_crm360 DROP CONSTRAINT IF EXISTS fk_kunden_crm360_kunden_nr_tenant;
        ALTER TABLE public.kunden_crm360 ADD CONSTRAINT kunden_crm360_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_crm360_mandant ON public.kunden_crm360;
        DROP INDEX IF EXISTS public.ix_kunden_crm360_tenant;
        ALTER TABLE public.kunden_crm360 DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_external_refs;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_external_refs;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_external_refs;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_external_refs;
        ALTER TABLE public.kunden_external_refs DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_external_refs DROP CONSTRAINT IF EXISTS fk_kunden_external_refs_kunden_nr_tenant;
        ALTER TABLE public.kunden_external_refs ADD CONSTRAINT kunden_external_refs_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_external_refs_mandant ON public.kunden_external_refs;
        DROP INDEX IF EXISTS public.ix_kunden_external_refs_tenant;
        ALTER TABLE public.kunden_external_refs DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_geo;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_geo;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_geo;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_geo;
        ALTER TABLE public.kunden_geo DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_geo DROP CONSTRAINT IF EXISTS fk_kunden_geo_kunden_nr_tenant;
        ALTER TABLE public.kunden_geo ADD CONSTRAINT kunden_geo_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_geo_mandant ON public.kunden_geo;
        DROP INDEX IF EXISTS public.ix_kunden_geo_tenant;
        ALTER TABLE public.kunden_geo DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_milchvieh_profil;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_milchvieh_profil;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_milchvieh_profil;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_milchvieh_profil;
        ALTER TABLE public.kunden_milchvieh_profil DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_milchvieh_profil DROP CONSTRAINT IF EXISTS fk_kunden_milchvieh_profil_kunden_nr_tenant;
        ALTER TABLE public.kunden_milchvieh_profil ADD CONSTRAINT kunden_milchvieh_profil_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_milchvieh_profil_mandant ON public.kunden_milchvieh_profil;
        DROP INDEX IF EXISTS public.ix_kunden_milchvieh_profil_tenant;
        ALTER TABLE public.kunden_milchvieh_profil DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden_zahlung;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden_zahlung;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden_zahlung;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden_zahlung;
        ALTER TABLE public.kunden_zahlung DISABLE ROW LEVEL SECURITY;
        ALTER TABLE public.kunden_zahlung DROP CONSTRAINT IF EXISTS fk_kunden_zahlung_kunden_nr_tenant;
        ALTER TABLE public.kunden_zahlung ADD CONSTRAINT kunden_zahlung_kunden_nr_fkey FOREIGN KEY (kunden_nr)
            REFERENCES public.kunden (kunden_nr) ON DELETE CASCADE;
        DROP TRIGGER IF EXISTS trg_kunden_zahlung_mandant ON public.kunden_zahlung;
        DROP INDEX IF EXISTS public.ix_kunden_zahlung_tenant;
        ALTER TABLE public.kunden_zahlung DROP COLUMN IF EXISTS tenant_id;
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.kunden_satellit_mandant();
        ALTER TABLE public.kunden DROP CONSTRAINT IF EXISTS uq_kunden_kunden_nr_tenant;
    """)
