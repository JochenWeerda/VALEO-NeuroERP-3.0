"""Pflanzenschutz-Fristen je Kennnummer (ADR artikelvarianten-katalogquellen-20261215, Punkt 23; Schritt K2).

Die BVL-API liefert Kennnummer, Zulassungsende und - fuer abgelaufene Mittel - die Aufbrauchfrist; die
Abverkaufsfrist und den Widerruf nicht. ``domain_shared.psm_fristen`` haelt je Mandant und Kennnummer, was aus
Widerrufs- oder Ablaufbescheid erfasst wurde (Abverkaufsfrist, Aufbrauchfrist, Widerruf) mit Quelle und Fundstelle.
Die Wirkung im Verkaufsbeleg rechnet ``app/services/psm_fristen.py`` aus Katalog und Fristen.

Revision ID: psm_fristen_20261215
Revises: artikel_kennungen_20261215
"""
from __future__ import annotations

from alembic import op

revision = "psm_fristen_20261215"
down_revision = "artikel_kennungen_20261215"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.psm_fristen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            kennnummer varchar(20) NOT NULL CONSTRAINT ck_psm_fristen_kennnummer
                CHECK (kennnummer = btrim(kennnummer) AND length(kennnummer) > 0),
            abverkauf_bis date,
            aufbrauch_bis date,
            widerrufen_am date,
            quelle varchar(10) NOT NULL CONSTRAINT ck_psm_fristen_quelle
                CHECK (quelle IN ('bvl', 'bescheid', 'manuell')),
            fundstelle text,
            bemerkung text,
            erfasst_von varchar(120) NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_psm_fristen_inhalt CHECK (
                abverkauf_bis IS NOT NULL OR aufbrauch_bis IS NOT NULL OR widerrufen_am IS NOT NULL),
            CONSTRAINT ck_psm_fristen_folge CHECK (
                abverkauf_bis IS NULL OR aufbrauch_bis IS NULL OR aufbrauch_bis >= abverkauf_bis),
            CONSTRAINT ck_psm_fristen_bescheid CHECK (quelle <> 'bescheid' OR fundstelle IS NOT NULL),
            CONSTRAINT uq_psm_fristen UNIQUE (tenant_id, kennnummer)
        );
        COMMENT ON TABLE domain_shared.psm_fristen IS
            'Abverkaufs-/Aufbrauchfrist und Widerruf je Pflanzenschutz-Kennnummer aus Bescheid oder Erfassung '
            '(ADR artikelvarianten-katalogquellen-20261215, Punkt 23). 15.12.2026.';
        ALTER TABLE domain_shared.psm_fristen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.psm_fristen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.psm_fristen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.psm_fristen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.psm_fristen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_shared.psm_fristen")
