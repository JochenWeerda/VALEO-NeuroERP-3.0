"""Agrar-Stammdaten je Mandant: Artikel- und Partienummern, Zeilenschutz fuer PSM, Duenger, Sachkunde, Futterprotokolle
und Reklamationen.

Eindeutigkeit: ``agrar_saatgut``, ``agrar_duenger``, ``agrar_psm`` und ``agrar_biostimulanzien`` fuehrten
``UNIQUE (artikelnummer)`` systemweit, ``agrar_partien`` ``UNIQUE (partie_number)``. Die Anlage prueft Dubletten je
Mandant, die Partienummer zaehlt je Mandant und Tag, der Proplanta-Import setzt die BVL-Nummer als Artikelnummer -
ein zweiter Mandant konnte dasselbe Mittel nie anlegen, und seine erste Partie des Tages scheiterte am Schluessel des
ersten (500). Jetzt ``UNIQUE (tenant_id, ...)`` wie bei Artikeln, Kunden und Konten.

Zeilenschutz: ``agrar_psm``, ``agrar_duenger``, ``agrar_sachkunde``, ``feeding_logs`` und ``domain_ops.reklamationen``
standen mit Ausnahmegrund "standardmandant" ohne RLS. Die Treffer waren das Wort "default" (Seed des
Entwicklungsmandanten, Katalog-Rueckfallgruppe, Workflow-Herkunft) und die Vorschrift, dass ein Payload-Mandant beim
Standardmandanten nicht geprueft wird - genommen wird dort ohnehin der Mandant der Anfrage. Jeder Weg filtert nach dem
geprueften Mandanten und laeuft mandantengebunden; der Proplanta-Import laeuft jetzt in ``tenant_scope``.
``tenant_id`` war schon NOT NULL; dazu die Vorgabe aus dem Kontext und je Befehl eine Policy.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL nur nach _pruefen (Zeilen ohne eindeutigen Mandanten halten an). Der Downgrade stellt die
# systemweiten Schluessel wieder her und scheitert, wenn inzwischen zwei Mandanten dieselbe Nummer fuehren - dann
# gibt es keinen verlustfreien Rueckweg.

import sqlalchemy as sa

from alembic import op

revision = "agrar_stammdaten_mandant_20270101"
down_revision = "rls_agrar_ernte_abrechnung_20261231"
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
    if _vorhanden(bind, "domain_agrar.agrar_saatgut"):
        op.execute("ALTER TABLE domain_agrar.agrar_saatgut DROP CONSTRAINT IF EXISTS agrar_saatgut_artikelnummer_key")
        op.execute("ALTER TABLE domain_agrar.agrar_saatgut DROP CONSTRAINT IF EXISTS uq_agrar_saatgut_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_saatgut ADD CONSTRAINT uq_agrar_saatgut_tenant_artikelnummer UNIQUE (tenant_id, artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_duenger"):
        op.execute("ALTER TABLE domain_agrar.agrar_duenger DROP CONSTRAINT IF EXISTS agrar_duenger_artikelnummer_key")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger DROP CONSTRAINT IF EXISTS uq_agrar_duenger_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ADD CONSTRAINT uq_agrar_duenger_tenant_artikelnummer UNIQUE (tenant_id, artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_psm"):
        op.execute("ALTER TABLE domain_agrar.agrar_psm DROP CONSTRAINT IF EXISTS agrar_psm_artikelnummer_key")
        op.execute("ALTER TABLE domain_agrar.agrar_psm DROP CONSTRAINT IF EXISTS uq_agrar_psm_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ADD CONSTRAINT uq_agrar_psm_tenant_artikelnummer UNIQUE (tenant_id, artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_biostimulanzien"):
        op.execute("ALTER TABLE domain_agrar.agrar_biostimulanzien DROP CONSTRAINT IF EXISTS agrar_biostimulanzien_artikelnummer_key")
        op.execute("ALTER TABLE domain_agrar.agrar_biostimulanzien DROP CONSTRAINT IF EXISTS uq_agrar_biostimulanzien_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_biostimulanzien ADD CONSTRAINT uq_agrar_biostimulanzien_tenant_artikelnummer UNIQUE (tenant_id, artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_partien"):
        op.execute("ALTER TABLE domain_agrar.agrar_partien DROP CONSTRAINT IF EXISTS agrar_partien_partie_number_key")
        op.execute("ALTER TABLE domain_agrar.agrar_partien DROP CONSTRAINT IF EXISTS uq_agrar_partien_tenant_partie_number")
        op.execute("ALTER TABLE domain_agrar.agrar_partien ADD CONSTRAINT uq_agrar_partien_tenant_partie_number UNIQUE (tenant_id, partie_number)")
    if _vorhanden(bind, "domain_agrar.agrar_psm"):
        op.execute("LOCK TABLE domain_agrar.agrar_psm IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_psm")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_psm")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_psm FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_psm FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_psm FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_psm FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_duenger"):
        op.execute("LOCK TABLE domain_agrar.agrar_duenger IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_duenger")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_duenger")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_duenger FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_duenger FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_duenger FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_duenger FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.agrar_sachkunde"):
        op.execute("LOCK TABLE domain_agrar.agrar_sachkunde IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.agrar_sachkunde")
        op.execute("ALTER TABLE domain_agrar.agrar_sachkunde ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.agrar_sachkunde ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.agrar_sachkunde ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_sachkunde")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.agrar_sachkunde FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.agrar_sachkunde FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.agrar_sachkunde FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.agrar_sachkunde FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_agrar.feeding_logs"):
        op.execute("LOCK TABLE domain_agrar.feeding_logs IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_agrar.feeding_logs")
        op.execute("ALTER TABLE domain_agrar.feeding_logs ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_agrar.feeding_logs ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_agrar.feeding_logs ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.feeding_logs")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_agrar.feeding_logs FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_agrar.feeding_logs FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_agrar.feeding_logs FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_agrar.feeding_logs FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )
    if _vorhanden(bind, "domain_ops.reklamationen"):
        op.execute("LOCK TABLE domain_ops.reklamationen IN SHARE ROW EXCLUSIVE MODE")
        _pruefen(bind, "domain_ops.reklamationen")
        op.execute("ALTER TABLE domain_ops.reklamationen ALTER COLUMN tenant_id SET NOT NULL")
        op.execute("ALTER TABLE domain_ops.reklamationen ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
        op.execute("ALTER TABLE domain_ops.reklamationen ENABLE ROW LEVEL SECURITY")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_ops.reklamationen")
        op.execute(
            "CREATE POLICY tenant_isolation_select ON domain_ops.reklamationen FOR SELECT "
            "USING (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_insert ON domain_ops.reklamationen FOR INSERT "
            "WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_update ON domain_ops.reklamationen FOR UPDATE "
            "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
        )
        op.execute(
            "CREATE POLICY tenant_isolation_delete ON domain_ops.reklamationen FOR DELETE "
            "USING (tenant_id = public.rls_current_tenant())"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _vorhanden(bind, "domain_ops.reklamationen"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_ops.reklamationen")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_ops.reklamationen")
        op.execute("ALTER TABLE domain_ops.reklamationen DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_ops.reklamationen ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_agrar.feeding_logs"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.feeding_logs")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.feeding_logs")
        op.execute("ALTER TABLE domain_agrar.feeding_logs DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.feeding_logs ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_agrar.agrar_sachkunde"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_sachkunde")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_sachkunde")
        op.execute("ALTER TABLE domain_agrar.agrar_sachkunde DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_sachkunde ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_agrar.agrar_duenger"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_duenger")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_duenger")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_agrar.agrar_psm"):
        op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_agrar.agrar_psm")
        op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_agrar.agrar_psm")
        op.execute("ALTER TABLE domain_agrar.agrar_psm DISABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ALTER COLUMN tenant_id DROP DEFAULT")
    if _vorhanden(bind, "domain_agrar.agrar_saatgut"):
        op.execute("ALTER TABLE domain_agrar.agrar_saatgut DROP CONSTRAINT IF EXISTS uq_agrar_saatgut_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_saatgut ADD CONSTRAINT agrar_saatgut_artikelnummer_key UNIQUE (artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_duenger"):
        op.execute("ALTER TABLE domain_agrar.agrar_duenger DROP CONSTRAINT IF EXISTS uq_agrar_duenger_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_duenger ADD CONSTRAINT agrar_duenger_artikelnummer_key UNIQUE (artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_psm"):
        op.execute("ALTER TABLE domain_agrar.agrar_psm DROP CONSTRAINT IF EXISTS uq_agrar_psm_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_psm ADD CONSTRAINT agrar_psm_artikelnummer_key UNIQUE (artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_biostimulanzien"):
        op.execute("ALTER TABLE domain_agrar.agrar_biostimulanzien DROP CONSTRAINT IF EXISTS uq_agrar_biostimulanzien_tenant_artikelnummer")
        op.execute("ALTER TABLE domain_agrar.agrar_biostimulanzien ADD CONSTRAINT agrar_biostimulanzien_artikelnummer_key UNIQUE (artikelnummer)")
    if _vorhanden(bind, "domain_agrar.agrar_partien"):
        op.execute("ALTER TABLE domain_agrar.agrar_partien DROP CONSTRAINT IF EXISTS uq_agrar_partien_tenant_partie_number")
        op.execute("ALTER TABLE domain_agrar.agrar_partien ADD CONSTRAINT agrar_partien_partie_number_key UNIQUE (partie_number)")
