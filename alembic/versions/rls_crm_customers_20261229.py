"""Zeilenschutz fuer den Kundenstamm ``domain_crm.customers``.

Der Kundenstamm stand als Klasse B (``tenant_id`` nullbar) ohne RLS; die Ausnahme "dienst" wartete auf einen
Dienst unter ``services/*`` mit tokengebundener Identitaet. Einen solchen Leser gibt es nicht: ``services/crm-core``
fuehrt seine eigene Tabelle ``crm_core_customers`` (die Matrix ordnete ihn ueber den Klassennamen ``Customer`` zu).
Alle Zugriffe laufen ueber die Haupt-App mit ``app.tenant_id``; die bewusst mandantenuebergreifenden Wege
(Portal-Handelspartnerverzeichnis, Compliance-Monitor, Kunden-Abgleich) lesen ueber ``valeo_system`` (BYPASSRLS).

``tenant_id`` wird NOT NULL mit Vorgabe aus dem Kontext; je Befehl eine Policy wie die uebrigen CRM-Tabellen
(``rls_domain_crm_20261027``). Kinder haengen weiter ueber ihre bisherigen Schluessel; die Kontakte tragen seit
``rls_crm_contacts_20261229`` den Verbundschluessel ``(customer_id, tenant_id)``.

Ein Kunde ohne Mandanten oder mit Platzhalter ('', 'default', 'system') haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf tenant_id erst nach der Pruefung, dass kein Kunde ohne eindeutigen Mandanten ist;
# sonst haelt die Migration vorher an, es geht kein Wert verloren.

import sqlalchemy as sa

from alembic import op

revision = "rls_crm_customers_20261229"
down_revision = "rls_crm_contacts_20261229"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.customers"):
        return

    op.execute("LOCK TABLE domain_crm.customers IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_crm.customers WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_crm.customers: {offen} Kunden ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_crm.customers ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_crm.customers ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.customers ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.customers")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.customers FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.customers FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.customers FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.customers FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.customers"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.customers")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.customers")
    op.execute("ALTER TABLE domain_crm.customers DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.customers ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_crm.customers ALTER COLUMN tenant_id DROP NOT NULL")
