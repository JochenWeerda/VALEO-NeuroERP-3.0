"""Zeilenschutz fuer die Tabellen der Dienste: Buchungsperioden und Lager/Wareneingang.

``public.finance_accounting_periods`` (Backend und ``services/finance``) und die vier Tabellen des Inventar-Dienstes
(``public.inventory_warehouses``, ``_locations``, ``_goods_receipts``, ``_goods_receipt_lines``) standen ohne RLS
(Ausnahmegrund "dienst"): Die Dienste verbinden sich als ``valeo_app``, setzten aber ``app.tenant_id`` nicht und
nahmen den Mandanten ungeprueft aus der Kopfzeile. Seit ``auth_shared.tenant`` kommt der Mandant aus dem Token und
geht in jede Transaktion; damit koennen die Policies greifen.

Lagerplaetze und Wareneingangspositionen hatten keine Mandantenspalte. Sie bekommen den Mandanten von Lager bzw.
Wareneingang (nachgezogen, NOT NULL, Vorgabe aus dem Kontext) und haengen ueber Verbundschluessel an Lager,
Lagerplatz und Wareneingang - FK-Pruefungen umgehen RLS, nur der Verbundschluessel verhindert eine Position unter
dem Beleg oder Lager eines anderen Mandanten. Die bisherigen Fremdschluessel bleiben (das ORM fuehrt sie).

``_zeilenschutz_inventar`` ist eine Kopie aus ``services/inventory/alembic/versions/inventory_0002_mandant_rls.py``
(der Dienst fuehrt die Tabellen); ``tests/test_inventory_service_shape.py`` haelt beide gleich. Wer zuerst laeuft,
legt an, der andere findet alles vor.

Eine Zeile ohne eindeutigen Mandanten haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf den neuen tenant_id-Spalten erst nach dem Nachziehen vom Lager bzw. Wareneingang;
# eine Zeile ohne eindeutigen Mandanten haelt die Migration vorher an (_pruefen), es geht kein Wert verloren. Der
# Downgrade entfernt die Spalten wieder; sie sind aus Lager und Wareneingang ableitbar.

import sqlalchemy as sa

from alembic import op

revision = "rls_dienst_tabellen_20261231"
down_revision = "rls_shared_users_20261230"
branch_labels = None
depends_on = None

_PERIODEN = "public.finance_accounting_periods"


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def _pruefen(bind, tabelle: str, bedingung: str) -> None:
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM " + tabelle + " WHERE " + bedingung  # nosec B608  # reviewed-safe: Tabelle und Bedingung sind Code-Literale
    )).scalar()
    if offen:
        raise RuntimeError(
            f"{tabelle}: {offen} Zeilen ohne eindeutigen Mandanten; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )


def _policies(tabelle: str) -> None:
    op.execute("ALTER TABLE " + tabelle + " ENABLE ROW LEVEL SECURITY")
    for befehl in ("select", "insert", "update", "delete"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_" + befehl + " ON " + tabelle)
    op.execute(
        "CREATE POLICY tenant_isolation_select ON " + tabelle + " FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON " + tabelle + " FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON " + tabelle + " FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON " + tabelle + " FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def _policies_entfernen(tabelle: str) -> None:
    for befehl in ("select", "insert", "update", "delete"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_" + befehl + " ON " + tabelle)
    op.execute("ALTER TABLE " + tabelle + " DISABLE ROW LEVEL SECURITY")


def _zeilenschutz_inventar() -> None:
    bind = op.get_bind()
    tabellen = ("public.inventory_warehouses", "public.inventory_locations",
                "public.inventory_goods_receipts", "public.inventory_goods_receipt_lines")
    if not all(_vorhanden(bind, t) for t in tabellen):
        return
    if bind.execute(sa.text("SELECT to_regprocedure('public.rls_current_tenant()')")).scalar() is None:
        # Eigene Dienstdatenbank ohne Backend-Kern: dieselbe Funktion wie rls_kern (fail-closed ohne Kontext).
        op.execute(
            "CREATE FUNCTION public.rls_current_tenant() RETURNS text LANGUAGE sql STABLE PARALLEL SAFE "
            "AS $$ SELECT NULLIF(current_setting('app.tenant_id', true), '') $$"
        )
    for t in tabellen:
        op.execute("LOCK TABLE " + t + " IN SHARE ROW EXCLUSIVE MODE")
    for t in ("public.inventory_warehouses", "public.inventory_goods_receipts"):
        _pruefen(bind, t, "tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')")

    op.execute("ALTER TABLE public.inventory_warehouses DROP CONSTRAINT IF EXISTS uq_inventory_warehouses_id_tenant")
    op.execute("ALTER TABLE public.inventory_warehouses ADD CONSTRAINT uq_inventory_warehouses_id_tenant UNIQUE (id, tenant_id)")
    op.execute("ALTER TABLE public.inventory_goods_receipts DROP CONSTRAINT IF EXISTS uq_inventory_goods_receipts_id_tenant")
    op.execute(
        "ALTER TABLE public.inventory_goods_receipts ADD CONSTRAINT uq_inventory_goods_receipts_id_tenant "
        "UNIQUE (id, tenant_id)"
    )

    op.execute("ALTER TABLE public.inventory_locations ADD COLUMN IF NOT EXISTS tenant_id character varying(64)")
    op.execute(
        "UPDATE public.inventory_locations c SET tenant_id = w.tenant_id "
        "FROM public.inventory_warehouses w WHERE w.id = c.warehouse_id AND c.tenant_id IS NULL"
    )
    _pruefen(bind, "public.inventory_locations", "tenant_id IS NULL")
    op.execute("ALTER TABLE public.inventory_locations ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE public.inventory_locations ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE public.inventory_locations DROP CONSTRAINT IF EXISTS uq_inventory_locations_id_tenant")
    op.execute("ALTER TABLE public.inventory_locations ADD CONSTRAINT uq_inventory_locations_id_tenant UNIQUE (id, tenant_id)")
    op.execute("ALTER TABLE public.inventory_locations DROP CONSTRAINT IF EXISTS fk_inventory_locations_warehouse_tenant")
    op.execute(
        "ALTER TABLE public.inventory_locations ADD CONSTRAINT fk_inventory_locations_warehouse_tenant "
        "FOREIGN KEY (warehouse_id, tenant_id) REFERENCES public.inventory_warehouses (id, tenant_id)"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_inventory_locations_tenant_id ON public.inventory_locations (tenant_id)")

    op.execute("ALTER TABLE public.inventory_goods_receipt_lines ADD COLUMN IF NOT EXISTS tenant_id character varying(64)")
    op.execute(
        "UPDATE public.inventory_goods_receipt_lines c SET tenant_id = g.tenant_id "
        "FROM public.inventory_goods_receipts g WHERE g.id = c.goods_receipt_id AND c.tenant_id IS NULL"
    )
    _pruefen(
        bind, "public.inventory_goods_receipt_lines c",
        "c.tenant_id IS NULL "
        "OR NOT EXISTS (SELECT 1 FROM public.inventory_warehouses w WHERE w.id = c.warehouse_id AND w.tenant_id = c.tenant_id) "
        "OR NOT EXISTS (SELECT 1 FROM public.inventory_locations l WHERE l.id = c.location_id AND l.tenant_id = c.tenant_id)",
    )
    op.execute("ALTER TABLE public.inventory_goods_receipt_lines ALTER COLUMN tenant_id SET NOT NULL")
    op.execute(
        "ALTER TABLE public.inventory_goods_receipt_lines ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()"
    )
    for name, spalte, ziel in (
        ("fk_inventory_gr_lines_receipt_tenant", "goods_receipt_id", "public.inventory_goods_receipts"),
        ("fk_inventory_gr_lines_warehouse_tenant", "warehouse_id", "public.inventory_warehouses"),
        ("fk_inventory_gr_lines_location_tenant", "location_id", "public.inventory_locations"),
    ):
        op.execute("ALTER TABLE public.inventory_goods_receipt_lines DROP CONSTRAINT IF EXISTS " + name)
        op.execute(
            "ALTER TABLE public.inventory_goods_receipt_lines ADD CONSTRAINT " + name + " "
            "FOREIGN KEY (" + spalte + ", tenant_id) REFERENCES " + ziel + " (id, tenant_id)"
        )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_inventory_goods_receipt_lines_tenant_id "
        "ON public.inventory_goods_receipt_lines (tenant_id)"
    )

    for t in tabellen:
        _policies(t)


def upgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, _PERIODEN):
        op.execute("LOCK TABLE " + _PERIODEN + " IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, _PERIODEN, "tenant_id IS NULL OR tenant_id IN ('', 'default', 'system', 'legacy-unassigned')")
        _policies(_PERIODEN)
    _zeilenschutz_inventar()


def downgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "public.inventory_goods_receipt_lines"):
        _policies_entfernen("public.inventory_goods_receipt_lines")
        for name in ("fk_inventory_gr_lines_receipt_tenant", "fk_inventory_gr_lines_warehouse_tenant",
                     "fk_inventory_gr_lines_location_tenant"):
            op.execute("ALTER TABLE public.inventory_goods_receipt_lines DROP CONSTRAINT IF EXISTS " + name)
        op.execute("DROP INDEX IF EXISTS public.ix_inventory_goods_receipt_lines_tenant_id")
        op.execute("ALTER TABLE public.inventory_goods_receipt_lines DROP COLUMN IF EXISTS tenant_id")
    if _vorhanden(bind, "public.inventory_locations"):
        _policies_entfernen("public.inventory_locations")
        op.execute("ALTER TABLE public.inventory_locations DROP CONSTRAINT IF EXISTS fk_inventory_locations_warehouse_tenant")
        op.execute("ALTER TABLE public.inventory_locations DROP CONSTRAINT IF EXISTS uq_inventory_locations_id_tenant")
        op.execute("DROP INDEX IF EXISTS public.ix_inventory_locations_tenant_id")
        op.execute("ALTER TABLE public.inventory_locations DROP COLUMN IF EXISTS tenant_id")
    if _vorhanden(bind, "public.inventory_goods_receipts"):
        _policies_entfernen("public.inventory_goods_receipts")
        op.execute("ALTER TABLE public.inventory_goods_receipts DROP CONSTRAINT IF EXISTS uq_inventory_goods_receipts_id_tenant")
    if _vorhanden(bind, "public.inventory_warehouses"):
        _policies_entfernen("public.inventory_warehouses")
        op.execute("ALTER TABLE public.inventory_warehouses DROP CONSTRAINT IF EXISTS uq_inventory_warehouses_id_tenant")
    if _vorhanden(bind, _PERIODEN):
        _policies_entfernen(_PERIODEN)
