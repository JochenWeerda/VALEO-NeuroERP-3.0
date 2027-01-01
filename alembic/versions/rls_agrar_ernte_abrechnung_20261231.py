"""Zeilenschutz fuer Ernteannahme und Erzeugerabrechnung in ``domain_agrar``.

``harvest_acceptances`` (Sammelabrechnung, mobile Erfassung, QS-Charge, Workflow-Trigger),
``agrar_selbstabrechnungen`` mit ``agrar_selbstabrechnung_status_log``, ``agrar_trocknung_abrechnungen`` und
``agrar_partie_links`` standen ohne RLS (Ausnahmegrund "mandant_nullbar": ``tenant_id`` war nullbar). Jeder
Schreibweg setzt den Mandanten aus dem geprueften Kontext, kein Weg schreibt eine Zeile ohne Mandanten, jeder Leser
laeuft in einer mandantengebundenen Sitzung (Haupt-App, Scheduler ueber ``tenant_scope``). Die Sammelabrechnung las
eine Annahme nur ueber ihre ID (``_load_harvest_row``) - auch die eines anderen Mandanten.

``tenant_id`` wird NOT NULL mit der Vorgabe aus dem Kontext; je Befehl eine Policy. Die Positionstabellen tragen
ihren Mandanten schon selbst; ein Verbundschluessel entfaellt, weil sie keinen Fremdschluessel auf den Kopf haben.
Eine Zeile ohne eindeutigen Mandanten ('', 'default', 'system', 'legacy-unassigned' oder NULL) haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf tenant_id erst, wenn keine Zeile ohne eindeutigen Mandanten mehr da ist; sonst haelt
# die Migration vorher an (_pruefen), es geht kein Wert verloren.

import sqlalchemy as sa

from alembic import op

revision = "rls_agrar_ernte_abrechnung_20261231"
down_revision = "rls_inventar_bestand_20261231"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def _pruefen(bind, tabelle: str) -> None:
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM " + tabelle + " WHERE tenant_id IS NULL "  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
        "OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"{tabelle}: {offen} Zeilen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )


def upgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_agrar.harvest_acceptances"):
        op.execute("LOCK TABLE domain_agrar.harvest_acceptances IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.harvest_acceptances")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.harvest_acceptances")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.harvest_acceptances FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.harvest_acceptances FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.harvest_acceptances FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.harvest_acceptances FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_selbstabrechnungen"):
        op.execute("LOCK TABLE domain_agrar.agrar_selbstabrechnungen IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_selbstabrechnungen")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnungen")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_selbstabrechnungen FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnungen FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_selbstabrechnungen FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnungen FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_selbstabrechnung_status_log"):
        op.execute("LOCK TABLE domain_agrar.agrar_selbstabrechnung_status_log IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_selbstabrechnung_status_log FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnung_status_log FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_selbstabrechnung_status_log FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnung_status_log FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_trocknung_abrechnungen"):
        op.execute("LOCK TABLE domain_agrar.agrar_trocknung_abrechnungen IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_trocknung_abrechnungen FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_trocknung_abrechnungen FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_trocknung_abrechnungen FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_trocknung_abrechnungen FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_partie_links"):
        op.execute("LOCK TABLE domain_agrar.agrar_partie_links IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_partie_links")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_partie_links")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_partie_links FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_partie_links FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_partie_links FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_partie_links FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_agrar.harvest_acceptances"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.harvest_acceptances")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.harvest_acceptances")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances ALTER COLUMN tenant_id DROP DEFAULT")
        op.execute("ALTER TABLE domain_agrar.harvest_acceptances ALTER COLUMN tenant_id DROP NOT NULL")
    if _vorhanden(bind, "domain_agrar.agrar_selbstabrechnungen"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnungen")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen ALTER COLUMN tenant_id DROP DEFAULT")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnungen ALTER COLUMN tenant_id DROP NOT NULL")
    if _vorhanden(bind, "domain_agrar.agrar_selbstabrechnung_status_log"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_selbstabrechnung_status_log")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log ALTER COLUMN tenant_id DROP DEFAULT")
        op.execute("ALTER TABLE domain_agrar.agrar_selbstabrechnung_status_log ALTER COLUMN tenant_id DROP NOT NULL")
    if _vorhanden(bind, "domain_agrar.agrar_trocknung_abrechnungen"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_trocknung_abrechnungen")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen ALTER COLUMN tenant_id DROP DEFAULT")
        op.execute("ALTER TABLE domain_agrar.agrar_trocknung_abrechnungen ALTER COLUMN tenant_id DROP NOT NULL")
    if _vorhanden(bind, "domain_agrar.agrar_partie_links"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_partie_links")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_partie_links")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links ALTER COLUMN tenant_id DROP DEFAULT")
        op.execute("ALTER TABLE domain_agrar.agrar_partie_links ALTER COLUMN tenant_id DROP NOT NULL")
