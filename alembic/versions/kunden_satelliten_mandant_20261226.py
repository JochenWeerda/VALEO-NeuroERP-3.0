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

KUNDEN = "public.kunden"
SATELLITEN = tuple(f"public.kunden_{name}" for name in (
    "adressen", "aggregates", "allgemein_erweitert", "ansprechpartner", "crm360", "external_refs", "geo",
    "milchvieh_profil", "zahlung",
))
OWN = "tenant_id = public.rls_current_tenant()"
POLICIES = tuple(f"tenant_isolation_{kind}" for kind in ("select", "insert", "update", "delete"))

_TRIGGER_FN = """
CREATE OR REPLACE FUNCTION public.kunden_satellit_mandant() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- Vorgabe ist der Kontext (rls_current_tenant); ohne Kontext gilt der Mandant des Kunden (CR-01, 26.12.2026).
    IF NEW.tenant_id IS NULL THEN
        SELECT k.tenant_id INTO NEW.tenant_id FROM public.kunden k WHERE k.kunden_nr = NEW.kunden_nr;
    END IF;
    RETURN NEW;
END $$
"""


def _name(table: str) -> str:
    return table.split(".")[1]


def _exists(bind, table: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": table}).scalar() is not None


def _einspaltige_fks(bind, child: str) -> list[str]:
    return list(bind.execute(sa.text(
        "SELECT k.conname FROM pg_constraint k JOIN pg_attribute a ON a.attrelid = k.conrelid "
        "AND a.attnum = k.conkey[1] WHERE k.contype = 'f' AND k.conrelid = to_regclass(:c) "
        "AND k.confrelid = to_regclass(:p) AND cardinality(k.conkey) = 1 AND a.attname = 'kunden_nr'"),
        {"c": child, "p": KUNDEN}).scalars())


def upgrade() -> None:
    bind = op.get_bind()
    satelliten = [t for t in SATELLITEN if _exists(bind, t)]
    op.execute(f"LOCK TABLE {', '.join([KUNDEN, *satelliten])} IN ACCESS EXCLUSIVE MODE")
    for tabelle in satelliten:
        op.execute(f"ALTER TABLE {tabelle} ADD COLUMN IF NOT EXISTS tenant_id varchar(64)")
        op.execute(f"UPDATE {tabelle} s SET tenant_id = k.tenant_id FROM {KUNDEN} k WHERE k.kunden_nr = s.kunden_nr")
        verwaist = bind.execute(sa.text(f"SELECT count(*) FROM {tabelle} WHERE tenant_id IS NULL")).scalar()
        if verwaist:
            raise RuntimeError(f"{tabelle}: {verwaist} Zeilen ohne Kunden in public.kunden; Herkunft klaeren, "
                               "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)")
    op.execute(f"ALTER TABLE {KUNDEN} ADD CONSTRAINT uq_kunden_kunden_nr_tenant UNIQUE (kunden_nr, tenant_id)")
    op.execute(_TRIGGER_FN)
    for tabelle in satelliten:
        name = _name(tabelle)
        # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile aus dem Kunden gefuellt
        # (verwaiste Zeilen brechen ab); neue Zeilen bekommen den Mandanten aus Kontext oder Kunde.
        op.execute(f"""
            ALTER TABLE {tabelle}
                ALTER COLUMN tenant_id SET NOT NULL,
                ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant();
            CREATE INDEX IF NOT EXISTS ix_{name}_tenant ON {tabelle} (tenant_id, kunden_nr);
            CREATE TRIGGER trg_{name}_mandant BEFORE INSERT OR UPDATE OF kunden_nr ON {tabelle}
                FOR EACH ROW EXECUTE FUNCTION public.kunden_satellit_mandant();
            COMMENT ON COLUMN {tabelle}.tenant_id IS 'Mandant des Kunden (CR-01, 26.12.2026).';
        """)
        for alt in _einspaltige_fks(bind, tabelle):
            op.execute(f"ALTER TABLE {tabelle} DROP CONSTRAINT {alt}")
        op.execute(f"ALTER TABLE {tabelle} ADD CONSTRAINT fk_{name}_kunden_nr_tenant FOREIGN KEY (kunden_nr, tenant_id) "
                   f"REFERENCES {KUNDEN} (kunden_nr, tenant_id) ON DELETE CASCADE")
        op.execute(f"ALTER TABLE {tabelle} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation_select ON {tabelle} FOR SELECT USING ({OWN})")
        op.execute(f"CREATE POLICY tenant_isolation_insert ON {tabelle} FOR INSERT WITH CHECK ({OWN})")
        op.execute(f"CREATE POLICY tenant_isolation_update ON {tabelle} FOR UPDATE USING ({OWN}) WITH CHECK ({OWN})")
        op.execute(f"CREATE POLICY tenant_isolation_delete ON {tabelle} FOR DELETE USING ({OWN})")


def downgrade() -> None:
    bind = op.get_bind()
    for tabelle in SATELLITEN:
        if not _exists(bind, tabelle):
            continue
        name = _name(tabelle)
        for policy in POLICIES:
            op.execute(f"DROP POLICY IF EXISTS {policy} ON {tabelle}")
        op.execute(f"""
            ALTER TABLE {tabelle} DISABLE ROW LEVEL SECURITY;
            ALTER TABLE {tabelle} DROP CONSTRAINT IF EXISTS fk_{name}_kunden_nr_tenant;
            ALTER TABLE {tabelle} ADD CONSTRAINT {name}_kunden_nr_fkey FOREIGN KEY (kunden_nr)
                REFERENCES {KUNDEN} (kunden_nr) ON DELETE CASCADE;
            DROP TRIGGER IF EXISTS trg_{name}_mandant ON {tabelle};
            DROP INDEX IF EXISTS public.ix_{name}_tenant;
            ALTER TABLE {tabelle} DROP COLUMN IF EXISTS tenant_id;
        """)
    op.execute("DROP FUNCTION IF EXISTS public.kunden_satellit_mandant()")
    op.execute(f"ALTER TABLE {KUNDEN} DROP CONSTRAINT IF EXISTS uq_kunden_kunden_nr_tenant")
