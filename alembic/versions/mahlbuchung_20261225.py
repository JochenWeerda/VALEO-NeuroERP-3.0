"""Mahlbuchung: eine Rohwarencharge vermahlen, mehrere Erzeugnisse mit Ausbeute zubuchen (M4 PM-08, 25.12.2026).

Bisher kannte die Produktion genau ein Erzeugnis je Auftrag (Mischfutter, PM-04); eine Muehle macht aus einer
Charge Getreide Mehl, Kleie und Nachmehl und verbraucht Verpackung. ``domain_inventory.mahlbuchungen`` haelt den
Vorgang: Rohware (Artikel, Charge, Menge), Erzeugnisse und Verpackung als Positionen mit den Lagerbewegungen,
Schwund als Rest der Massenbilanz und den Status (gebucht, storniert).

Revision ID: mahlbuchung_20261225
Revises: futter_etikett_pflichtangaben_20261225
"""
from __future__ import annotations

from alembic import op

revision = "mahlbuchung_20261225"
down_revision = "futter_etikett_pflichtangaben_20261225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_inventory.mahlbuchungen (
            id varchar(36) NOT NULL,
            tenant_id varchar(64) NOT NULL,
            nummer varchar(40) NOT NULL,
            warehouse_id varchar(64) NOT NULL,
            rohware_artikel_id varchar(36) NOT NULL,
            rohware_menge numeric(14, 3) NOT NULL CONSTRAINT ck_mahlbuchungen_menge CHECK (rohware_menge > 0),
            einheit varchar(10) NOT NULL,
            schwund_menge numeric(14, 3) NOT NULL CONSTRAINT ck_mahlbuchungen_schwund CHECK (schwund_menge >= 0),
            positionen jsonb NOT NULL,
            status varchar(20) NOT NULL DEFAULT 'gebucht'
                CONSTRAINT ck_mahlbuchungen_status CHECK (status IN ('gebucht', 'storniert')),
            buchungsdatum date NOT NULL,
            bemerkung text,
            gebucht_von varchar(120) NOT NULL,
            storniert_von varchar(120),
            storniert_am timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_mahlbuchungen PRIMARY KEY (id),
            CONSTRAINT uq_mahlbuchungen_nummer UNIQUE (nummer),
            CONSTRAINT fk_mahlbuchungen_rohware FOREIGN KEY (rohware_artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id)
        );
        CREATE INDEX ix_mahlbuchungen_tenant ON domain_inventory.mahlbuchungen (tenant_id, buchungsdatum DESC);
        COMMENT ON TABLE domain_inventory.mahlbuchungen IS
            'Mahlbuchung: Rohwarencharge -> mehrere Erzeugnisse mit Ausbeute, Verpackung, Schwund (PM-08, 25.12.2026).';

        ALTER TABLE domain_inventory.mahlbuchungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.mahlbuchungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.mahlbuchungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.mahlbuchungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.mahlbuchungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_inventory.mahlbuchungen")
