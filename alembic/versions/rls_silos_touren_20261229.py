"""Zeilenschutz fuer die Silos ``domain_inventory.silos`` und die Touren ``domain_log.log_touren``.

Beide tragen ``tenant_id`` NOT NULL, standen aber ohne RLS. Die Gruende der Ausnahme waren Fehlzuordnungen:
"dienst" ueber Klassennamen (``Silo``, ``Tour``; kein Dienst unter ``services/*`` liest die Tabellen, siehe die
geschaerfte Matrix) und "referenzdaten"/"mandant_nullbar" ueber Zeilen in denselben Dateien, die andere Tabellen
betreffen (Partiebewegungen, Frachttarife). Alle Leser laufen ueber die Haupt-App mit ``app.tenant_id`` und
filtern nach Mandant; kein Hintergrundjob liest sie. Vorgabe ``tenant_id`` aus dem Kontext, je Befehl eine Policy.

Die Positionstabellen der Tour (Stopps, Lieferscheine, Ereignisse) haben keinen eigenen Mandanten und bleiben
bis zur eigenen Umstellung zurueckgestellt (Grund "position").

Ein Eintrag mit Platzhalter-Mandant ('', 'default', 'system', 'legacy-unassigned') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_silos_touren_20261229"
down_revision = "rls_agrar_saatgut_20261229"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_inventory.silos"):
        op.execute("LOCK TABLE domain_inventory.silos IN SHARE ROW EXCLUSIVE MODE")
        offen = bind.execute(sa.text(
            "SELECT count(*) FROM domain_inventory.silos WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')"
        )).scalar()
        if offen:
            raise RuntimeError(
                f"domain_inventory.silos: {offen} Eintraege ohne eindeutigen Mandanten; Herkunft klaeren, "
                "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
            )
        op.execute("ALTER TABLE domain_inventory.silos ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_inventory.silos ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.silos")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_inventory.silos FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_inventory.silos FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_inventory.silos FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_inventory.silos FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_log.log_touren"):
        op.execute("LOCK TABLE domain_log.log_touren IN SHARE ROW EXCLUSIVE MODE")
        offen = bind.execute(sa.text(
            "SELECT count(*) FROM domain_log.log_touren WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')"
        )).scalar()
        if offen:
            raise RuntimeError(
                f"domain_log.log_touren: {offen} Eintraege ohne eindeutigen Mandanten; Herkunft klaeren, "
                "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
            )
        op.execute("ALTER TABLE domain_log.log_touren ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_log.log_touren ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_touren")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_log.log_touren FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_log.log_touren FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_log.log_touren FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_log.log_touren FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_inventory.silos"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.silos")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.silos")
        op.execute("ALTER TABLE domain_inventory.silos DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_inventory.silos ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_log.log_touren"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_touren")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_touren")
        op.execute("ALTER TABLE domain_log.log_touren DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_log.log_touren ALTER COLUMN tenant_id DROP DEFAULT")
