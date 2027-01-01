"""Zeilenschutz fuer API-Schluessel und ICS-Abo-Token.

``domain_shared.api_keys``, ``admin_api_keys`` und ``calendar_ics_tokens`` tragen ``tenant_id``, standen aber ohne RLS
(Ausnahmegrund "identitaet": Tabellenname nach Schluessel/Token). Geprueft am 01.01.2027:

- ``api_keys``: Lesen und Schreiben nur ueber die Adminmaske, immer mit dem angemeldeten Mandanten
  (``admin_core_service``); kein Nachschlagen vor der Mandantenbindung.
- ``admin_api_keys``: kein Leser und kein Schreiber im Code.
- ``calendar_ics_tokens``: Ausstellen mit dem angemeldeten Mandanten; der ungeschuetzte Feed schlaegt den Mandanten
  ueber den Token nach - das laeuft jetzt bewusst ueber ``valeo_system`` (``mandant_fuer_ics_token``).

Der Grund "standardmandant" beider Tabellen war ein Fehlalarm des Musters (``.get("origin", "default")``,
``user_ref: str = "default"``). Je Befehl eine Policy; eine Zeile mit Platzhalter-Mandant haelt die Migration an.
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "rls_schluessel_ics_token_20270101"
down_revision = "agrar_stammdaten_mandant_20270101"
branch_labels = None
depends_on = None

# tenant_id ist in allen drei Tabellen schon NOT NULL (Anlage-Migrationen); es wird nichts verengt.
AUFBAU = {
    "domain_shared.api_keys": (
        "LOCK TABLE domain_shared.api_keys IN SHARE ROW EXCLUSIVE MODE",
        "ALTER TABLE domain_shared.api_keys ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()",
        "ALTER TABLE domain_shared.api_keys ENABLE ROW LEVEL SECURITY",
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.api_keys",
        "CREATE POLICY tenant_isolation_select ON domain_shared.api_keys FOR SELECT USING (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.api_keys",
        "CREATE POLICY tenant_isolation_insert ON domain_shared.api_keys FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.api_keys",
        "CREATE POLICY tenant_isolation_update ON domain_shared.api_keys FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.api_keys",
        "CREATE POLICY tenant_isolation_delete ON domain_shared.api_keys FOR DELETE USING (tenant_id = public.rls_current_tenant())",
    ),
    "domain_shared.admin_api_keys": (
        "LOCK TABLE domain_shared.admin_api_keys IN SHARE ROW EXCLUSIVE MODE",
        "ALTER TABLE domain_shared.admin_api_keys ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()",
        "ALTER TABLE domain_shared.admin_api_keys ENABLE ROW LEVEL SECURITY",
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.admin_api_keys",
        "CREATE POLICY tenant_isolation_select ON domain_shared.admin_api_keys FOR SELECT USING (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.admin_api_keys",
        "CREATE POLICY tenant_isolation_insert ON domain_shared.admin_api_keys FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.admin_api_keys",
        "CREATE POLICY tenant_isolation_update ON domain_shared.admin_api_keys FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.admin_api_keys",
        "CREATE POLICY tenant_isolation_delete ON domain_shared.admin_api_keys FOR DELETE USING (tenant_id = public.rls_current_tenant())",
    ),
    "domain_shared.calendar_ics_tokens": (
        "LOCK TABLE domain_shared.calendar_ics_tokens IN SHARE ROW EXCLUSIVE MODE",
        "ALTER TABLE domain_shared.calendar_ics_tokens ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()",
        "ALTER TABLE domain_shared.calendar_ics_tokens ENABLE ROW LEVEL SECURITY",
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.calendar_ics_tokens",
        "CREATE POLICY tenant_isolation_select ON domain_shared.calendar_ics_tokens FOR SELECT USING (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.calendar_ics_tokens",
        "CREATE POLICY tenant_isolation_insert ON domain_shared.calendar_ics_tokens FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.calendar_ics_tokens",
        "CREATE POLICY tenant_isolation_update ON domain_shared.calendar_ics_tokens FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.calendar_ics_tokens",
        "CREATE POLICY tenant_isolation_delete ON domain_shared.calendar_ics_tokens FOR DELETE USING (tenant_id = public.rls_current_tenant())",
    ),
}

RUECKBAU = {
    "domain_shared.api_keys": (
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.api_keys",
        "ALTER TABLE domain_shared.api_keys DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE domain_shared.api_keys ALTER COLUMN tenant_id DROP DEFAULT",
    ),
    "domain_shared.admin_api_keys": (
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.admin_api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.admin_api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.admin_api_keys",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.admin_api_keys",
        "ALTER TABLE domain_shared.admin_api_keys DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE domain_shared.admin_api_keys ALTER COLUMN tenant_id DROP DEFAULT",
    ),
    "domain_shared.calendar_ics_tokens": (
        "DROP POLICY IF EXISTS tenant_isolation_select ON domain_shared.calendar_ics_tokens",
        "DROP POLICY IF EXISTS tenant_isolation_insert ON domain_shared.calendar_ics_tokens",
        "DROP POLICY IF EXISTS tenant_isolation_update ON domain_shared.calendar_ics_tokens",
        "DROP POLICY IF EXISTS tenant_isolation_delete ON domain_shared.calendar_ics_tokens",
        "ALTER TABLE domain_shared.calendar_ics_tokens DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE domain_shared.calendar_ics_tokens ALTER COLUMN tenant_id DROP DEFAULT",
    ),
}


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


_PRUEFUNG = {
    "domain_shared.api_keys": "SELECT count(*) FROM domain_shared.api_keys "
                              "WHERE tenant_id IN ('', 'default', 'system', 'legacy-unassigned')",
    "domain_shared.admin_api_keys": "SELECT count(*) FROM domain_shared.admin_api_keys "
                                    "WHERE tenant_id IN ('', 'default', 'system', 'legacy-unassigned')",
    "domain_shared.calendar_ics_tokens": "SELECT count(*) FROM domain_shared.calendar_ics_tokens "
                                         "WHERE tenant_id IN ('', 'default', 'system', 'legacy-unassigned')",
}


def upgrade() -> None:
    bind = op.get_bind()
    for tabelle, schritte in AUFBAU.items():
        if not _vorhanden(bind, tabelle):
            continue
        offen = bind.execute(sa.text(_PRUEFUNG[tabelle])).scalar()
        if offen:
            raise RuntimeError(f"{tabelle}: {offen} Zeilen ohne eindeutigen Mandanten; Herkunft klaeren, "
                               "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)")
        for schritt in schritte:
            op.execute(schritt)


def downgrade() -> None:
    bind = op.get_bind()
    for tabelle, schritte in RUECKBAU.items():
        if _vorhanden(bind, tabelle):
            for schritt in schritte:
                op.execute(schritt)
