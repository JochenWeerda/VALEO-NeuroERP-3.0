"""Zeilenschutz fuer den Kontenplan ``domain_erp.chart_of_accounts``: eigene Konten plus gemeinsamer Kontenrahmen.

Der Kontenplan trug ``tenant_id`` nullbar und stand ohne RLS. Er fuehrt zwei Arten von Zeilen: die Konten eines
Mandanten und die gemeinsamen Konten des Standardkontenrahmens mit Mandant ``'system'`` (SKR03, Gutscheinkonto; aus
``erp_kontenrahmen_skr03_20260927`` und ``erp_gutscheinkonto_20260928``). Die Steuerfindung liest beide
(``app/finance/steuerschluessel.py``: ``tenant_id IN (:tid, 'system')``, das eigene Konto geht vor); alle uebrigen
Wege filtern nach dem eigenen Mandanten. Die Gruende der Ausnahme waren Fehlzuordnungen ("dienst" ueber den
Klassennamen, "standardmandant" ueber Aufbewahrungsregeln in ``app/finance/router.py``) - "referenzdaten" ist echt.

Form ``getrennt_system`` wie bei den gemeinsamen Buchungsvorlagen (Nutzerentscheidung 27.10.2026, die Vorlagen
verweisen auf diesen Kontenrahmen): SELECT eigene und ``'system'``-Zeilen, INSERT/UPDATE/DELETE nur eigene. Ein
Mandant kann den gemeinsamen Kontenrahmen also lesen, aber weder aendern noch loeschen noch eine Zeile auf
``'system'`` setzen; gemeinsame Konten kommen nur ueber Migrationen oder ``valeo_system``. Begruendung in
docs/admin/rls-exceptions.json -> system_lesbar.

``tenant_id`` wird NOT NULL mit der Vorgabe aus dem Kontext. Ein Konto ohne Mandant oder mit Platzhalter
('', 'default', 'legacy-unassigned') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_erp_kontenrahmen_20261229"
down_revision = "rls_crm_leads_20261229"
branch_labels = None
depends_on = None

# destruktiv: SET NOT NULL auf tenant_id erst, wenn kein Konto ohne Mandanten mehr da ist; sonst haelt die Migration
# vorher an, es geht kein Wert verloren.


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_erp.chart_of_accounts"):
        return

    op.execute("LOCK TABLE domain_erp.chart_of_accounts IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_erp.chart_of_accounts "
        "WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'legacy-unassigned')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_erp.chart_of_accounts: {offen} Konten ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_erp.chart_of_accounts ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_erp.chart_of_accounts ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_erp.chart_of_accounts ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_erp.chart_of_accounts")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_erp.chart_of_accounts FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant() "
        "OR (tenant_id = 'system' AND public.rls_current_tenant() IS NOT NULL))"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_erp.chart_of_accounts FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_erp.chart_of_accounts FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_erp.chart_of_accounts FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_erp.chart_of_accounts"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_erp.chart_of_accounts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_erp.chart_of_accounts")
    op.execute("ALTER TABLE domain_erp.chart_of_accounts DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_erp.chart_of_accounts ALTER COLUMN tenant_id DROP DEFAULT")
    op.execute("ALTER TABLE domain_erp.chart_of_accounts ALTER COLUMN tenant_id DROP NOT NULL")
