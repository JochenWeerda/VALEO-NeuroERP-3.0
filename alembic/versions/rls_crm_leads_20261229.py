"""Zeilenschutz fuer die Verkaufschancen am Kunden ``domain_crm.leads``.

Die Tabelle (Verkaufschance an einem ``customer_id``, ``interessent_service``, ``/crm/leads`` der Domain-API,
DSGVO-Loeschung) stand ohne RLS; ``tenant_id`` war auf einer frischen Datenbank nullbar, in der gewachsenen schon
NOT NULL, das ORM sagt NOT NULL. Alle Wege filtern nach dem geprueften Mandanten. Die Gruende der Ausnahme waren
Fehlzuordnungen: "dienst" ueber den Klassennamen ``Lead`` (crm-core fuehrt ``crm_core_leads``), "referenzdaten"/
"mandant_nullbar"/"standardmandant" ueber Zeilen in denselben Dateien, die Artikel, Partiebewegungen und Agenten
betreffen.

``tenant_id`` wird NOT NULL mit der Vorgabe aus dem Kontext; je Befehl eine Policy. Eine Verkaufschance ohne
eindeutigen Mandanten ('', 'default', 'system', 'legacy-unassigned' oder NULL) haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_crm_leads_20261229"
down_revision = "rls_crm_farm_profiles_20261229"
branch_labels = None
depends_on = None

# destruktiv: SET NOT NULL auf tenant_id erst, wenn keine Verkaufschance ohne eindeutigen Mandanten mehr da ist; sonst haelt
# die Migration vorher an, es geht kein Wert verloren.


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.leads"):
        return

    op.execute("LOCK TABLE domain_crm.leads IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_crm.leads "
        "WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_crm.leads: {offen} Verkaufschancen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_crm.leads ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_crm.leads ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.leads ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.leads")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.leads FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.leads FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.leads FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.leads FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.leads"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.leads")
    op.execute("ALTER TABLE domain_crm.leads DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.leads ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_crm.leads ALTER COLUMN tenant_id DROP NOT NULL")
