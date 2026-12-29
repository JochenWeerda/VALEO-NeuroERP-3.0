"""Lead-Register ``crm_leads`` zieht von ``public`` nach ``domain_crm`` und steht unter RLS.

Das Register der Interessenten (Lead-Generierung, Lead-Maske, Interessenten-Umwandlung, DSGVO-Auskunft) lag als
einzige CRM-Fachtabelle noch im Schema ``public`` und ohne Zeilenschutz; die RLS-Ausnahme begruendete das mit
einem Dienst unter ``services/*``, der den Token nicht prueft - einen solchen Leser gibt es nicht mehr, alle Wege
laufen ueber die Haupt-App mit ``app.tenant_id`` (ADR-078: physische Domain-Verlagerung der Leads offen).

``ALTER TABLE ... SET SCHEMA`` nimmt Zeilen, Primaerschluessel, Indizes und Rechte mit; der Name bleibt
``crm_leads``, weil ``domain_crm.leads`` die Verkaufschance am Kunden ist. Danach bekommt ``tenant_id`` die
Vorgabe aus dem Kontext und je Befehl eine Policy wie die uebrigen CRM-Tabellen (``rls_domain_crm_20261027``).

Eine Zeile ohne Mandanten oder mit Platzhalter ('', 'default', 'system') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "crm_leads_domain_crm_20261228"
down_revision = "rls_artikel_kindtabellen_20261228"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "public.crm_leads"):
        return
    if _vorhanden(bind, "domain_crm.crm_leads"):
        raise RuntimeError("domain_crm.crm_leads besteht schon neben public.crm_leads; Bestand klaeren, nicht ueberschreiben")

    op.execute("LOCK TABLE public.crm_leads IN ACCESS EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM public.crm_leads WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"public.crm_leads: {offen} Zeilen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )

    op.execute("CREATE SCHEMA IF NOT EXISTS domain_crm")
    op.execute("ALTER TABLE public.crm_leads SET SCHEMA domain_crm")
    op.execute("ALTER TABLE domain_crm.crm_leads ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.crm_leads ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.crm_leads")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.crm_leads FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.crm_leads FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.crm_leads FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.crm_leads FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.crm_leads") or _vorhanden(bind, "public.crm_leads"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.crm_leads")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.crm_leads")
    op.execute("ALTER TABLE domain_crm.crm_leads DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.crm_leads ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_crm.crm_leads SET SCHEMA public")
