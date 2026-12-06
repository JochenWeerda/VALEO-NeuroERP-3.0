"""Versionierte Steuersaetze je Mandant fuer die Steuerfindung (03.12.2026, Wave A).

Revision ID: steuersaetze_20261203
Revises: niederlassungen_standard_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md``: Saetze sind zeitlich versioniert und nie fest
codiert (insbesondere § 24 UStG). Je Satzart (regel, ermaessigt, null, pauschal_24, forst_24) und Zeitraum ein Satz mit
Rechtsgrundlage, Quelle und Freigabestatus; mandantengetrennt wie jede Steuerkonfiguration. Die Saatwerte sind die in
der Vorgabe bestaetigten Saetze; fruehere Zeitraeume legt niemand stillschweigend an - die Steuerfindung meldet dann
Pruefbedarf.
"""
from __future__ import annotations

from alembic import op

revision = "steuersaetze_20261203"
down_revision = "niederlassungen_standard_20261203"
branch_labels = None
depends_on = None

#: (Satzart, Satz, gueltig_von, Rechtsgrundlage) - Quelle: Vorgabe 03.12.2026.
SAAT = (
    ("regel", "19", "2007-01-01", "§ 12 Abs. 1 UStG"),
    ("ermaessigt", "7", "1983-07-01", "§ 12 Abs. 2 UStG, Anlage 2"),
    ("null", "0", "2023-01-01", "§ 12 Abs. 3 UStG"),
    ("pauschal_24", "7.8", "2025-01-01", "§ 24 Abs. 1 Satz 1 Nr. 3 UStG"),
    ("forst_24", "5.5", "2025-01-01", "§ 24 Abs. 1 Satz 1 Nr. 1 UStG"),
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_erp.steuersaetze (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            satzart varchar(20) NOT NULL CHECK (satzart IN ('regel', 'ermaessigt', 'null', 'pauschal_24', 'forst_24')),
            land char(2) NOT NULL DEFAULT 'DE',
            satz numeric(5, 2) NOT NULL CHECK (satz >= 0 AND satz <= 100),
            gueltig_von date NOT NULL,
            gueltig_bis date,
            rechtsgrundlage text NOT NULL,
            quelle text NOT NULL,
            freigabe varchar(20) NOT NULL DEFAULT 'entwurf' CHECK (freigabe IN ('entwurf', 'freigegeben', 'gesperrt')),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_steuersatz_zeitraum UNIQUE (tenant_id, land, satzart, gueltig_von),
            CONSTRAINT ck_steuersatz_zeitraum CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von)
        )
    """)
    op.execute("""
        ALTER TABLE domain_erp.steuersaetze ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.steuersaetze FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.steuersaetze FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.steuersaetze FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.steuersaetze FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
    for satzart, satz, von, grundlage in SAAT:
        op.execute(
            "INSERT INTO domain_erp.steuersaetze (tenant_id, satzart, satz, gueltig_von, rechtsgrundlage, quelle, "
            f"freigabe) SELECT t.id, '{satzart}', {satz}, DATE '{von}', '{grundlage}', "
            "'Vorgabe Steuerfindung 03.12.2026', 'freigegeben' FROM domain_shared.tenants t "
            "ON CONFLICT DO NOTHING")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.steuersaetze")
