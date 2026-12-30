"""Mandant und Zeilenschutz fuer die Positionstabellen der Tour: Stopps, Lieferscheine, Ereignisse.

``domain_log.log_tour_stops``, ``log_tour_delivery_notes`` und ``log_tour_events`` hatten keine Mandantenspalte:
Sie gehoerten nur ueber die Tour (``domain_log.log_touren``, seit ``rls_silos_touren_20261229`` unter RLS) zum
Mandanten und standen ohne RLS (Ausnahmegrund "position"). Ein Stopp liess sich ueber seine ID lesen, ohne dass die
Tour dem Mandanten gehoert.

Wie die Artikel-Kinder (``rls_artikel_kindtabellen_20261228``) bekommen sie den Mandanten von der Tour (nachgezogen,
NOT NULL, Vorgabe aus dem Kontext) und haengen zusaetzlich ueber ``(tour_id, tenant_id)`` an der Tour - FK-Pruefungen
umgehen RLS, nur der Verbundschluessel verhindert eine Position unter der Tour eines anderen Mandanten. Der bisherige
Fremdschluessel auf ``tour_id`` bleibt (das ORM fuehrt ihn). Je Befehl eine Policy.

Eine Position ohne eindeutigen Mandanten ueber die Tour haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf der neuen tenant_id erst nach dem Nachziehen von der Tour; eine Zeile ohne eindeutigen
# Mandanten haelt die Migration vorher an (_pruefen), es geht kein Wert verloren. Der Downgrade entfernt die Spalte
# wieder; sie ist aus der Tour ableitbar.

import sqlalchemy as sa

from alembic import op

revision = "rls_tour_positionen_20261230"
down_revision = "rls_erp_kontenrahmen_20261229"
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
            f"{tabelle}: {offen} Zeilen ohne eindeutigen Mandanten ueber die Tour; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_log.log_touren"):
        return
    op.execute("LOCK TABLE domain_log.log_touren IN SHARE ROW EXCLUSIVE MODE")
    op.execute("ALTER TABLE domain_log.log_touren DROP CONSTRAINT IF EXISTS uq_log_touren_id_tenant")
    op.execute("ALTER TABLE domain_log.log_touren ADD CONSTRAINT uq_log_touren_id_tenant UNIQUE (id, tenant_id)")
    if _vorhanden(bind, "domain_log.log_tour_stops"):
        op.execute("LOCK TABLE domain_log.log_tour_stops IN SHARE ROW EXCLUSIVE MODE")
        op.execute("ALTER TABLE domain_log.log_tour_stops ADD COLUMN IF NOT EXISTS tenant_id character varying(120)")
        op.execute(
            "UPDATE domain_log.log_tour_stops c SET tenant_id = t.tenant_id "
            "FROM domain_log.log_touren t WHERE t.id = c.tour_id AND c.tenant_id IS NULL"
        )
        _pruefen(bind, "domain_log.log_tour_stops")
        op.execute("ALTER TABLE domain_log.log_tour_stops ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_log.log_tour_stops ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_log.log_tour_stops DROP CONSTRAINT IF EXISTS fk_log_tour_stops_tour_tenant")
        op.execute(
            "ALTER TABLE domain_log.log_tour_stops ADD CONSTRAINT fk_log_tour_stops_tour_tenant "
            "FOREIGN KEY (tour_id, tenant_id) REFERENCES domain_log.log_touren (id, tenant_id) ON DELETE CASCADE"
        )
        op.execute("CREATE INDEX IF NOT EXISTS ix_log_tour_stops_tenant_id ON domain_log.log_tour_stops (tenant_id)")
        op.execute("ALTER TABLE domain_log.log_tour_stops ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_stops")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_log.log_tour_stops FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_log.log_tour_stops FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_log.log_tour_stops FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_log.log_tour_stops FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_log.log_tour_delivery_notes"):
        op.execute("LOCK TABLE domain_log.log_tour_delivery_notes IN SHARE ROW EXCLUSIVE MODE")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes ADD COLUMN IF NOT EXISTS tenant_id character varying(120)")
        op.execute(
            "UPDATE domain_log.log_tour_delivery_notes c SET tenant_id = t.tenant_id "
            "FROM domain_log.log_touren t WHERE t.id = c.tour_id AND c.tenant_id IS NULL"
        )
        _pruefen(bind, "domain_log.log_tour_delivery_notes")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes DROP CONSTRAINT IF EXISTS fk_log_tour_delivery_notes_tour_tenant")
        op.execute(
            "ALTER TABLE domain_log.log_tour_delivery_notes ADD CONSTRAINT fk_log_tour_delivery_notes_tour_tenant "
            "FOREIGN KEY (tour_id, tenant_id) REFERENCES domain_log.log_touren (id, tenant_id) ON DELETE CASCADE"
        )
        op.execute("CREATE INDEX IF NOT EXISTS ix_log_tour_delivery_notes_tenant_id ON domain_log.log_tour_delivery_notes (tenant_id)")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_delivery_notes")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_log.log_tour_delivery_notes FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_log.log_tour_delivery_notes FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_log.log_tour_delivery_notes FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_log.log_tour_delivery_notes FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_log.log_tour_events"):
        op.execute("LOCK TABLE domain_log.log_tour_events IN SHARE ROW EXCLUSIVE MODE")
        op.execute("ALTER TABLE domain_log.log_tour_events ADD COLUMN IF NOT EXISTS tenant_id character varying(120)")
        op.execute(
            "UPDATE domain_log.log_tour_events c SET tenant_id = t.tenant_id "
            "FROM domain_log.log_touren t WHERE t.id = c.tour_id AND c.tenant_id IS NULL"
        )
        _pruefen(bind, "domain_log.log_tour_events")
        op.execute("ALTER TABLE domain_log.log_tour_events ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_log.log_tour_events ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_log.log_tour_events DROP CONSTRAINT IF EXISTS fk_log_tour_events_tour_tenant")
        op.execute(
            "ALTER TABLE domain_log.log_tour_events ADD CONSTRAINT fk_log_tour_events_tour_tenant "
            "FOREIGN KEY (tour_id, tenant_id) REFERENCES domain_log.log_touren (id, tenant_id) ON DELETE CASCADE"
        )
        op.execute("CREATE INDEX IF NOT EXISTS ix_log_tour_events_tenant_id ON domain_log.log_tour_events (tenant_id)")
        op.execute("ALTER TABLE domain_log.log_tour_events ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_events")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_log.log_tour_events FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_log.log_tour_events FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_log.log_tour_events FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_log.log_tour_events FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_log.log_touren"):
        return
    if _vorhanden(bind, "domain_log.log_tour_events"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_events")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_events")
        op.execute("ALTER TABLE domain_log.log_tour_events DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_log.log_tour_events DROP CONSTRAINT IF EXISTS fk_log_tour_events_tour_tenant")
        op.execute("DROP INDEX IF EXISTS domain_log.ix_log_tour_events_tenant_id")
        op.execute("ALTER TABLE domain_log.log_tour_events DROP COLUMN IF EXISTS tenant_id")
    if _vorhanden(bind, "domain_log.log_tour_delivery_notes"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_delivery_notes")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_delivery_notes")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes DROP CONSTRAINT IF EXISTS fk_log_tour_delivery_notes_tour_tenant")
        op.execute("DROP INDEX IF EXISTS domain_log.ix_log_tour_delivery_notes_tenant_id")
        op.execute("ALTER TABLE domain_log.log_tour_delivery_notes DROP COLUMN IF EXISTS tenant_id")
    if _vorhanden(bind, "domain_log.log_tour_stops"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_log.log_tour_stops")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_log.log_tour_stops")
        op.execute("ALTER TABLE domain_log.log_tour_stops DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_log.log_tour_stops DROP CONSTRAINT IF EXISTS fk_log_tour_stops_tour_tenant")
        op.execute("DROP INDEX IF EXISTS domain_log.ix_log_tour_stops_tenant_id")
        op.execute("ALTER TABLE domain_log.log_tour_stops DROP COLUMN IF EXISTS tenant_id")
    op.execute("ALTER TABLE domain_log.log_touren DROP CONSTRAINT IF EXISTS uq_log_touren_id_tenant")
