"""Mandant und Zeilenschutz fuer die Artikel-Untertabellen Analysen und Druckeinstellungen.

``domain_inventory.article_analyses`` und ``domain_inventory.article_print_settings`` entstanden bis 27.12.2026
nur ueber ``create_all`` und haben keine Mandantenspalte: Sie gehoerten nur ueber den Artikel zum Mandanten und
standen ohne RLS (open-gaps "Modelltabellen ohne Migration"). Wie die Artikel-Kinder des RLS-Slices Inventory
(``rls_domain_inventory_20261027``) bekommen sie den Mandanten vom Artikel (nachgezogen, NOT NULL, Vorgabe aus
dem Kontext), haengen ueber ``(article_id, tenant_id)`` am Artikel - FK-Pruefungen umgehen RLS, nur der
Verbundschluessel verhindert eine Zeile unter dem Artikel eines anderen Mandanten - und erhalten je Befehl eine
Policy.

Eine Zeile, deren Artikel keinen eindeutigen Mandanten hat, haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf der neuen tenant_id erst nach dem Nachziehen vom Artikel; eine Zeile ohne eindeutigen
# Mandanten haelt die Migration vorher an (_pruefen), es geht kein Wert verloren.

import sqlalchemy as sa

from alembic import op

revision = "rls_artikel_kindtabellen_20261228"
down_revision = "kundenstamm_altlasten_entfernt_20261228"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def _pruefen(bind, tabelle: str) -> None:
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM " + tabelle + " WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"  # nosec B608  # reviewed-safe: Tabellenname ist ein Code-Literal
    )).scalar()
    if offen:
        raise RuntimeError(
            f"{tabelle}: {offen} Zeilen ohne eindeutigen Mandanten ueber den Artikel; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )


def upgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_inventory.articles"):
        return

    if _vorhanden(bind, "domain_inventory.article_analyses"):
        op.execute("LOCK TABLE domain_inventory.articles, domain_inventory.article_analyses IN SHARE ROW EXCLUSIVE MODE")
        op.execute("ALTER TABLE domain_inventory.article_analyses ADD COLUMN IF NOT EXISTS tenant_id character varying")
        op.execute(
            "UPDATE domain_inventory.article_analyses c SET tenant_id = a.tenant_id "
            "FROM domain_inventory.articles a WHERE a.id = c.article_id AND c.tenant_id IS NULL"
        )
        _pruefen(bind, "domain_inventory.article_analyses")
        op.execute("ALTER TABLE domain_inventory.article_analyses ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_inventory.article_analyses ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_inventory.article_analyses DROP CONSTRAINT IF EXISTS article_analyses_article_id_fkey")
        op.execute(
            "ALTER TABLE domain_inventory.article_analyses ADD CONSTRAINT fk_article_analyses_article_id_tenant "
            "FOREIGN KEY (article_id, tenant_id) REFERENCES domain_inventory.articles (id, tenant_id)"
        )
        op.execute("CREATE INDEX IF NOT EXISTS ix_article_analyses_tenant_id ON domain_inventory.article_analyses (tenant_id)")
        op.execute("ALTER TABLE domain_inventory.article_analyses ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.article_analyses")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_inventory.article_analyses FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_inventory.article_analyses FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_inventory.article_analyses FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_inventory.article_analyses FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )

    if _vorhanden(bind, "domain_inventory.article_print_settings"):
        op.execute("LOCK TABLE domain_inventory.articles, domain_inventory.article_print_settings IN SHARE ROW EXCLUSIVE MODE")
        op.execute("ALTER TABLE domain_inventory.article_print_settings ADD COLUMN IF NOT EXISTS tenant_id character varying")
        op.execute(
            "UPDATE domain_inventory.article_print_settings c SET tenant_id = a.tenant_id "
            "FROM domain_inventory.articles a WHERE a.id = c.article_id AND c.tenant_id IS NULL"
        )
        _pruefen(bind, "domain_inventory.article_print_settings")
        op.execute("ALTER TABLE domain_inventory.article_print_settings ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_inventory.article_print_settings ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_inventory.article_print_settings DROP CONSTRAINT IF EXISTS article_print_settings_article_id_fkey")
        op.execute(
            "ALTER TABLE domain_inventory.article_print_settings ADD CONSTRAINT fk_article_print_settings_article_id_tenant "
            "FOREIGN KEY (article_id, tenant_id) REFERENCES domain_inventory.articles (id, tenant_id)"
        )
        op.execute("CREATE INDEX IF NOT EXISTS ix_article_print_settings_tenant_id ON domain_inventory.article_print_settings (tenant_id)")
        op.execute("ALTER TABLE domain_inventory.article_print_settings ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.article_print_settings")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_inventory.article_print_settings FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_inventory.article_print_settings FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_inventory.article_print_settings FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_inventory.article_print_settings FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_inventory.article_analyses"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.article_analyses")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.article_analyses")
        op.execute("ALTER TABLE domain_inventory.article_analyses DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_inventory.article_analyses DROP CONSTRAINT IF EXISTS fk_article_analyses_article_id_tenant")
        op.execute(
            "ALTER TABLE domain_inventory.article_analyses ADD CONSTRAINT article_analyses_article_id_fkey "
            "FOREIGN KEY (article_id) REFERENCES domain_inventory.articles (id)"
        )
        op.execute("DROP INDEX IF EXISTS domain_inventory.ix_article_analyses_tenant_id")
        op.execute("ALTER TABLE domain_inventory.article_analyses DROP COLUMN IF EXISTS tenant_id")
    if _vorhanden(bind, "domain_inventory.article_print_settings"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_inventory.article_print_settings")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_inventory.article_print_settings")
        op.execute("ALTER TABLE domain_inventory.article_print_settings DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_inventory.article_print_settings DROP CONSTRAINT IF EXISTS fk_article_print_settings_article_id_tenant")
        op.execute(
            "ALTER TABLE domain_inventory.article_print_settings ADD CONSTRAINT article_print_settings_article_id_fkey "
            "FOREIGN KEY (article_id) REFERENCES domain_inventory.articles (id)"
        )
        op.execute("DROP INDEX IF EXISTS domain_inventory.ix_article_print_settings_tenant_id")
        op.execute("ALTER TABLE domain_inventory.article_print_settings DROP COLUMN IF EXISTS tenant_id")
