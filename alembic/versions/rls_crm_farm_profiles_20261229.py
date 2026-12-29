"""Zeilenschutz fuer die Betriebsprofile ``domain_crm.farm_profiles``.

Die Tabelle trug ``tenant_id`` nullbar und stand ohne RLS. Die Betriebsprofil-Wege der Haupt-App reichen an crm-core
weiter (eigene Tabelle ``crm_core_farm_profiles``); in der Haupt-App schreibt nur das Repository
``FarmProfileRepositoryImpl``, das kein Weg aufruft. Der Grund "standardmandant" stammte aus einem Kommentar zum
frueheren Rueckfall und aus crm-core, der Grund "dienst" aus dem Klassennamen ``FarmProfile``.

``tenant_id`` wird NOT NULL mit der Vorgabe aus dem Kontext; je Befehl eine Policy. Ein Profil ohne eindeutigen
Mandanten ('', 'default', 'system', 'legacy-unassigned' oder NULL) haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_crm_farm_profiles_20261229"
down_revision = "rls_ops_chargen_20261229"
branch_labels = None
depends_on = None

# destruktiv: SET NOT NULL auf tenant_id erst, wenn kein Profil ohne eindeutigen Mandanten mehr da ist; sonst haelt
# die Migration vorher an, es geht kein Wert verloren.


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.farm_profiles"):
        return

    op.execute("LOCK TABLE domain_crm.farm_profiles IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_crm.farm_profiles "
        "WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_crm.farm_profiles: {offen} Betriebsprofile ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_crm.farm_profiles ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_crm.farm_profiles ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.farm_profiles ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.farm_profiles")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.farm_profiles FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.farm_profiles FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.farm_profiles FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.farm_profiles FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.farm_profiles"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.farm_profiles")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.farm_profiles")
    op.execute("ALTER TABLE domain_crm.farm_profiles DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.farm_profiles ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_crm.farm_profiles ALTER COLUMN tenant_id DROP NOT NULL")
