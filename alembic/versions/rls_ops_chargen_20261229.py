"""Zeilenschutz fuer die Chargen ``domain_ops.ops_chargen``.

Die Chargen tragen ``tenant_id`` NOT NULL, aber mit der Vorgabe ``'legacy-unassigned'``: eine Zeile ohne Mandant im
Befehl landete still in einem Platzhalter-Mandanten, den kein Anwender sieht. Die Gruende der Ausnahme waren
Fehlzuordnungen der Matrix ("dienst" ueber den Klassennamen, "referenzdaten"/"standardmandant" ueber Zeilen in
denselben Dateien, die Kontenrahmen und Reklamationen betreffen). Alle Leser laufen ueber die Haupt-App mit
``app.tenant_id``; kein Hintergrundjob liest sie.

1. Zuordnung des Bestands: Zeilen mit ``'legacy-unassigned'`` sind mandantenloser Altbestand (die Artikel-ID fuehrt
   auf keinen Artikel) und gehen nach der Nutzerentscheidung vom 28.10.2026 einmalig an den Mandanten
   ``00000000-0000-0000-0000-000000000001`` (Default Tenant). Fehlt dieser Mandant, bricht die Migration ab. Andere
   Platzhalter ('', 'default', 'system') sind von der Entscheidung nicht gedeckt und halten die Migration an.
2. Vorgabe ``public.rls_current_tenant()`` statt ``'legacy-unassigned'``; kein Code-Rueckfall auf einen Mandanten.
3. Zeilensicherheit wie die uebrigen Mandantentabellen, je Befehl eine Policy.

Der Downgrade stellt Vorgabe und Schutz zurueck, nicht die Zuordnung des Altbestands.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_ops_chargen_20261229"
down_revision = "rls_silos_touren_20261229"
branch_labels = None
depends_on = None

#: Nutzerentscheidung 28.10.2026 (Altbestand -> Default Tenant), nur fuer diese einmalige Zuordnung.
ALTBESTAND_MANDANT = "00000000-0000-0000-0000-000000000001"


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_ops.ops_chargen"):
        return

    op.execute("LOCK TABLE domain_ops.ops_chargen IN SHARE ROW EXCLUSIVE MODE")
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_ops.ops_chargen WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_ops.ops_chargen: {offen} Chargen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    altbestand = bind.execute(sa.text(
        "SELECT count(*) FROM domain_ops.ops_chargen WHERE tenant_id = 'legacy-unassigned'"
    )).scalar()
    if altbestand:
        if not bind.execute(sa.text("SELECT 1 FROM domain_shared.tenants WHERE id = :t"),
                            {"t": ALTBESTAND_MANDANT}).first():
            raise RuntimeError(f"{altbestand} Chargen mit 'legacy-unassigned' und Mandant {ALTBESTAND_MANDANT} fehlt")
        bind.execute(sa.text("UPDATE domain_ops.ops_chargen SET tenant_id = :t WHERE tenant_id = 'legacy-unassigned'"),
                     {"t": ALTBESTAND_MANDANT})
    op.execute("ALTER TABLE domain_ops.ops_chargen ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_ops.ops_chargen ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_ops.ops_chargen")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_ops.ops_chargen FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_ops.ops_chargen FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_ops.ops_chargen FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_ops.ops_chargen FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_ops.ops_chargen"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_ops.ops_chargen")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_ops.ops_chargen")
    op.execute("ALTER TABLE domain_ops.ops_chargen DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_ops.ops_chargen ALTER COLUMN tenant_id SET DEFAULT 'legacy-unassigned'")
