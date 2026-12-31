"""Bestand, Partien, Bewegungen und EPCIS-Ereignisse des Inventar-Dienstes: angelegt und unter RLS.

``public.inventory_lots``, ``_stock_items``, ``_transactions`` und ``_epcis_events`` legte nur die Kette des Dienstes
an (``inventory_0001``). Eine Datenbank, die nur die Backend-Kette faehrt (Pruefstand, Neuinstallation), kannte sie
nicht; damit fehlten sie dem RLS-Inventar, und ``inventory_epcis_events`` fuehrte ``tenant_id`` ohne Zeilenschutz.
Die ``_create_*``-Funktionen sind Kopien aus ``services/inventory/alembic/versions/inventory_0001_baseline.py``; eine
vorhandene Tabelle bleibt unberuehrt.

Partien, Bestaende und Bewegungen hatten keinen Mandanten. Der Bestand bekommt den Mandanten seines Lagers, die
Partie den ihres Bestands (sonst ihrer EPCIS-Ereignisse, nur wenn eindeutig), die Bewegung den ihres Bestands.
Verbundschluessel halten Lager, Lagerplatz, Partie und Bestand im selben Mandanten - FK-Pruefungen umgehen RLS.
Vorher fand ein Wareneingang die Partie eines anderen Mandanten ueber Artikel und Partienummer und buchte darauf.

``_zeilenschutz_bestand`` und seine Helfer sind wortgleich in ``services/inventory/alembic/versions/
inventory_0003_bestand_rls.py`` (``tests/test_inventory_service_shape.py``). Wer zuerst laeuft, legt an.

Eine Zeile ohne eindeutigen Mandanten haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf den neuen tenant_id-Spalten erst nach dem Nachziehen vom Lager, Bestand bzw. Ereignis;
# eine Zeile ohne eindeutigen Mandanten haelt die Migration vorher an (_pruefen), es geht kein Wert verloren. Der
# Downgrade nimmt Schutz und Spalten zurueck, die Tabellen bleiben (sie koennen Zeilen des Dienstes halten).

import sqlalchemy as sa

from alembic import op

revision = "rls_inventar_bestand_20261231"
down_revision = "rls_dienst_tabellen_20261231"
branch_labels = None
depends_on = None


def _create_inventory_lots() -> None:
    op.create_table('inventory_lots',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('sku', sa.String(length=64), nullable=False),
    sa.Column('lot_number', sa.String(length=64), nullable=False),
    sa.Column('production_date', sa.DateTime(), nullable=True),
    sa.Column('expiry_date', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )


def _create_inventory_epcis_events() -> None:
    op.create_table('inventory_epcis_events',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('tenant_id', sa.String(length=64), nullable=False),
    sa.Column('event_key', sa.String(length=128), nullable=True),
    sa.Column('event_type', sa.Enum('OBJECT', 'AGGREGATION', 'TRANSFORMATION', 'TRANSACTION', name='epcis_event_type'), nullable=False),
    sa.Column('event_time', sa.DateTime(), nullable=False),
    sa.Column('biz_step', sa.String(length=128), nullable=True),
    sa.Column('read_point', sa.String(length=128), nullable=True),
    sa.Column('lot_id', sa.UUID(), nullable=True),
    sa.Column('sku', sa.String(length=64), nullable=True),
    sa.Column('quantity', sa.Numeric(precision=16, scale=3), nullable=True),
    sa.Column('extensions', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['lot_id'], ['inventory_lots.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_inventory_epcis_events_event_key'), 'inventory_epcis_events', ['event_key'], unique=True)
    op.create_index(op.f('ix_inventory_epcis_events_event_time'), 'inventory_epcis_events', ['event_time'], unique=False)
    op.create_index(op.f('ix_inventory_epcis_events_tenant_id'), 'inventory_epcis_events', ['tenant_id'], unique=False)


def _create_inventory_stock_items() -> None:
    op.create_table('inventory_stock_items',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('warehouse_id', sa.UUID(), nullable=False),
    sa.Column('location_id', sa.UUID(), nullable=False),
    sa.Column('lot_id', sa.UUID(), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=16, scale=3), nullable=False),
    sa.Column('reserved_quantity', sa.Numeric(precision=16, scale=3), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['location_id'], ['inventory_locations.id'], ),
    sa.ForeignKeyConstraint(['lot_id'], ['inventory_lots.id'], ),
    sa.ForeignKeyConstraint(['warehouse_id'], ['inventory_warehouses.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_inventory_stock_items_location_id'), 'inventory_stock_items', ['location_id'], unique=False)
    op.create_index(op.f('ix_inventory_stock_items_lot_id'), 'inventory_stock_items', ['lot_id'], unique=False)
    op.create_index(op.f('ix_inventory_stock_items_warehouse_id'), 'inventory_stock_items', ['warehouse_id'], unique=False)


def _create_inventory_transactions() -> None:
    op.create_table('inventory_transactions',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('stock_item_id', sa.UUID(), nullable=False),
    sa.Column('transaction_type', sa.Enum('RECEIPT', 'TRANSFER', 'ADJUSTMENT', name='inventory_transaction_type'), nullable=False),
    sa.Column('quantity', sa.Numeric(precision=16, scale=3), nullable=False),
    sa.Column('reference', sa.String(length=128), nullable=True),
    sa.Column('from_location_id', sa.UUID(), nullable=True),
    sa.Column('to_location_id', sa.UUID(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['from_location_id'], ['inventory_locations.id'], ),
    sa.ForeignKeyConstraint(['stock_item_id'], ['inventory_stock_items.id'], ),
    sa.ForeignKeyConstraint(['to_location_id'], ['inventory_locations.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_inventory_transactions_stock_item_id'), 'inventory_transactions', ['stock_item_id'], unique=False)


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


def _mandant_spalte(bind, tabelle: str, nachziehen: str, pruefung: str) -> None:
    """tenant_id anlegen, aus der Elterntabelle nachziehen, pruefen; NOT NULL mit Vorgabe aus dem Kontext."""
    op.execute("ALTER TABLE " + tabelle + " ADD COLUMN IF NOT EXISTS tenant_id character varying(64)")
    op.execute(sa.text(nachziehen))
    _pruefen(bind, tabelle + " c", pruefung)
    op.execute("ALTER TABLE " + tabelle + " ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE " + tabelle + " ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    name = tabelle.split(".")[1]
    op.execute("CREATE INDEX IF NOT EXISTS ix_" + name + "_tenant_id ON " + tabelle + " (tenant_id)")


def _verbund(tabelle: str, name: str, spalte: str, ziel: str) -> None:
    """Verbundschluessel (spalte, tenant_id) -> ziel (id, tenant_id); FK-Pruefungen umgehen RLS."""
    op.execute("ALTER TABLE " + tabelle + " DROP CONSTRAINT IF EXISTS " + name)
    op.execute(
        "ALTER TABLE " + tabelle + " ADD CONSTRAINT " + name + " "
        "FOREIGN KEY (" + spalte + ", tenant_id) REFERENCES " + ziel + " (id, tenant_id)"
    )


def _eindeutig(tabelle: str) -> None:
    name = "uq_" + tabelle.split(".")[1] + "_id_tenant"
    op.execute("ALTER TABLE " + tabelle + " DROP CONSTRAINT IF EXISTS " + name)
    op.execute("ALTER TABLE " + tabelle + " ADD CONSTRAINT " + name + " UNIQUE (id, tenant_id)")


def _zeilenschutz_bestand() -> None:
    bind = op.get_bind()
    tabellen = ("public.inventory_lots", "public.inventory_stock_items",
                "public.inventory_transactions", "public.inventory_epcis_events")
    eltern = ("public.inventory_warehouses", "public.inventory_locations")
    if not all(_vorhanden(bind, t) for t in tabellen + eltern):
        return
    for t in tabellen:
        op.execute("LOCK TABLE " + t + " IN SHARE ROW EXCLUSIVE MODE")

    # Bestand: Mandant des Lagers; der Lagerplatz muss demselben Mandanten gehoeren.
    _mandant_spalte(
        bind, "public.inventory_stock_items",
        "UPDATE public.inventory_stock_items c SET tenant_id = w.tenant_id "
        "FROM public.inventory_warehouses w WHERE w.id = c.warehouse_id AND c.tenant_id IS NULL",
        "c.tenant_id IS NULL "
        "OR NOT EXISTS (SELECT 1 FROM public.inventory_locations l WHERE l.id = c.location_id AND l.tenant_id = c.tenant_id)",
    )
    _eindeutig("public.inventory_stock_items")

    # Partie: Mandant ihres Bestands, sonst ihrer EPCIS-Ereignisse - nur wenn er eindeutig ist.
    _mandant_spalte(
        bind, "public.inventory_lots",
        "UPDATE public.inventory_lots c SET tenant_id = q.tenant_id FROM ("
        " SELECT lot_id, min(tenant_id) AS tenant_id FROM ("
        "  SELECT lot_id, tenant_id FROM public.inventory_stock_items"
        "  UNION SELECT lot_id, tenant_id FROM public.inventory_epcis_events WHERE lot_id IS NOT NULL"
        " ) a GROUP BY lot_id HAVING count(DISTINCT tenant_id) = 1"
        ") q WHERE q.lot_id = c.id AND c.tenant_id IS NULL",
        "c.tenant_id IS NULL",
    )
    _eindeutig("public.inventory_lots")
    _verbund("public.inventory_stock_items", "fk_inventory_stock_items_warehouse_tenant", "warehouse_id",
             "public.inventory_warehouses")
    _verbund("public.inventory_stock_items", "fk_inventory_stock_items_location_tenant", "location_id",
             "public.inventory_locations")
    _verbund("public.inventory_stock_items", "fk_inventory_stock_items_lot_tenant", "lot_id", "public.inventory_lots")

    # Bewegung: Mandant des Bestands; Von- und Nach-Lagerplatz muessen ihm gehoeren.
    _mandant_spalte(
        bind, "public.inventory_transactions",
        "UPDATE public.inventory_transactions c SET tenant_id = s.tenant_id "
        "FROM public.inventory_stock_items s WHERE s.id = c.stock_item_id AND c.tenant_id IS NULL",
        "c.tenant_id IS NULL "
        "OR (c.from_location_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.inventory_locations l "
        "WHERE l.id = c.from_location_id AND l.tenant_id = c.tenant_id)) "
        "OR (c.to_location_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.inventory_locations l "
        "WHERE l.id = c.to_location_id AND l.tenant_id = c.tenant_id))",
    )
    _verbund("public.inventory_transactions", "fk_inventory_transactions_stock_item_tenant", "stock_item_id",
             "public.inventory_stock_items")
    _verbund("public.inventory_transactions", "fk_inventory_transactions_from_location_tenant", "from_location_id",
             "public.inventory_locations")
    _verbund("public.inventory_transactions", "fk_inventory_transactions_to_location_tenant", "to_location_id",
             "public.inventory_locations")

    # EPCIS-Ereignis: fuehrte tenant_id schon (Vorgabe 'default'); die Partie muss demselben Mandanten gehoeren.
    _pruefen(
        bind, "public.inventory_epcis_events c",
        "c.tenant_id IS NULL OR c.tenant_id IN ('', 'default', 'system', 'legacy-unassigned') "
        "OR (c.lot_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM public.inventory_lots l "
        "WHERE l.id = c.lot_id AND l.tenant_id = c.tenant_id))",
    )
    op.execute("ALTER TABLE public.inventory_epcis_events ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    _verbund("public.inventory_epcis_events", "fk_inventory_epcis_events_lot_tenant", "lot_id", "public.inventory_lots")

    for t in tabellen:
        _policies(t)


_TABELLEN = (
    ("public.inventory_lots", _create_inventory_lots),
    ("public.inventory_epcis_events", _create_inventory_epcis_events),
    ("public.inventory_stock_items", _create_inventory_stock_items),
    ("public.inventory_transactions", _create_inventory_transactions),
)


def upgrade() -> None:
    bind = op.get_bind()
    for tabelle, anlegen in _TABELLEN:
        if not _vorhanden(bind, tabelle):
            anlegen()
    _zeilenschutz_bestand()


def downgrade() -> None:
    bind = op.get_bind()
    for tabelle, schluessel in (
        ("public.inventory_epcis_events", ("fk_inventory_epcis_events_lot_tenant",)),
        ("public.inventory_transactions", ("fk_inventory_transactions_stock_item_tenant",
                                           "fk_inventory_transactions_from_location_tenant",
                                           "fk_inventory_transactions_to_location_tenant")),
        ("public.inventory_stock_items", ("fk_inventory_stock_items_warehouse_tenant",
                                          "fk_inventory_stock_items_location_tenant",
                                          "fk_inventory_stock_items_lot_tenant", "uq_inventory_stock_items_id_tenant")),
        ("public.inventory_lots", ("uq_inventory_lots_id_tenant",)),
    ):
        if not _vorhanden(bind, tabelle):
            continue
        for befehl in ("select", "insert", "update", "delete"):
            op.execute("DROP POLICY IF EXISTS tenant_isolation_" + befehl + " ON " + tabelle)
        op.execute("ALTER TABLE " + tabelle + " DISABLE ROW LEVEL SECURITY")
        for name in schluessel:
            op.execute("ALTER TABLE " + tabelle + " DROP CONSTRAINT IF EXISTS " + name)
    if _vorhanden(bind, "public.inventory_epcis_events"):
        op.execute("ALTER TABLE public.inventory_epcis_events ALTER COLUMN tenant_id DROP DEFAULT")
    for tabelle in ("public.inventory_transactions", "public.inventory_stock_items", "public.inventory_lots"):
        if _vorhanden(bind, tabelle):
            op.execute("DROP INDEX IF EXISTS public.ix_" + tabelle.split(".")[1] + "_tenant_id")
            op.execute("ALTER TABLE " + tabelle + " DROP COLUMN IF EXISTS tenant_id")
