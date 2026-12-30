"""Zeilenschutz fuer die Verkaufschancen ``domain_crm.crm_opportunities``.

Die Verkaufschancen (Lead-Qualifizierung, Chancenliste, CRM-Berichte, 360-Grad-Ansicht) tragen ``tenant_id`` schon
NOT NULL, standen aber ohne RLS; einziger Grund der Ausnahme war "dienst". Kein Dienst unter ``services/*`` liest
die Tabelle (die Matrix ordnete sie ueber Wortsuche zu), alle Leser laufen ueber die Haupt-App mit
``app.tenant_id`` und filtern nach Mandant. Je Befehl eine Policy wie die uebrigen CRM-Tabellen
(``rls_domain_crm_20261027``), Vorgabe ``tenant_id`` aus dem Kontext.

Eine Chance mit Platzhalter-Mandant ('', 'default', 'system') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_crm_opportunities_20261229"
down_revision = "rls_crm_customers_20261229"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.crm_opportunities"):
        return

    op.execute("LOCK TABLE domain_crm.crm_opportunities IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_crm.crm_opportunities WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_crm.crm_opportunities: {offen} Chancen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_crm.crm_opportunities ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.crm_opportunities ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.crm_opportunities")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.crm_opportunities FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.crm_opportunities FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.crm_opportunities FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.crm_opportunities FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.crm_opportunities"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.crm_opportunities")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.crm_opportunities")
    op.execute("ALTER TABLE domain_crm.crm_opportunities DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.crm_opportunities ALTER COLUMN tenant_id DROP DEFAULT")
