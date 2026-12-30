"""Zeilenschutz fuer den Saatgut-Katalog ``domain_agrar.agrar_saatgut``.

Der Saatgut-Katalog (Saatgutberatung, Portal-Feldbuch, Agrar-Saatgut-Weg) traegt ``tenant_id`` NOT NULL, stand
aber ohne RLS. Die Gruende der Ausnahme waren Fehlzuordnungen der Matrix: "dienst" ueber den Klassennamen
``Saatgut`` (kein Dienst unter ``services/*`` liest die Tabelle) und "standardmandant" ueber Zeilen, die Artikel
und Lager betreffen. Alle Leser laufen ueber die Haupt-App mit ``app.tenant_id`` und filtern nach Mandant.
Vorgabe ``tenant_id`` aus dem Kontext, je Befehl eine Policy.

Ein Eintrag mit Platzhalter-Mandant ('', 'default', 'system') haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_agrar_saatgut_20261229"
down_revision = "rls_crm_opportunities_20261229"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_agrar.agrar_saatgut"):
        return

    op.execute("LOCK TABLE domain_agrar.agrar_saatgut IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_agrar.agrar_saatgut WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_agrar.agrar_saatgut: {offen} Eintraege ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_agrar.agrar_saatgut ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_agrar.agrar_saatgut ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_saatgut")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_saatgut FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_saatgut FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_saatgut FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_saatgut FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_agrar.agrar_saatgut"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_saatgut")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_saatgut")
    op.execute("ALTER TABLE domain_agrar.agrar_saatgut DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_agrar.agrar_saatgut ALTER COLUMN tenant_id DROP DEFAULT")
