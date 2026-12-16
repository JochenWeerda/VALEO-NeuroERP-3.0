"""Herstellerkatalog-Framework, Teil b: Feldherkunft und Aenderungsvorschlaege (ADR Punkte 21, 22, 28, 30; K3b).

* ``artikel_feldherkunft``: je Artikel und uebernommenem Feld (``merkmal.<schluessel>``, ``kennung.<typ>``) die Quelle,
  die Dateiquelle, der Katalogeintrag, der Datenstand und der uebernommene Wert. Eine spaetere Aktualisierung schreibt
  ein Feld nur fort, wenn sein Wert noch der uebernommene ist (sonst wurde es von Hand gepflegt) und keine Quelle mit
  hoeherem Feldvorrang es haelt.
* ``artikel_aenderungsvorschlaege``: der Pruefkorb des Katalogs. Kaufmaennische Felder (Bezeichnung, Beschreibung)
  und von Hand gepflegte Felder aendert ein Katalog nie, er legt einen Vorschlag ab; ein Mensch uebernimmt oder lehnt
  ab. Je Artikel, Feld und Quelle hoechstens ein offener Vorschlag.

Revision ID: katalog_abgleich_20261216
Revises: katalog_dateiquellen_20261216
"""
from __future__ import annotations

from alembic import op

revision = "katalog_abgleich_20261216"
down_revision = "katalog_dateiquellen_20261216"
branch_labels = None
depends_on = None


def _rls(tabelle: str) -> str:
    return f"""
        ALTER TABLE {tabelle} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {tabelle} FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {tabelle} FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {tabelle} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {tabelle} FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """


_FELD = "CHECK (feld ~ '^(merkmal|kennung|feld)\\.[a-z0-9_]+$')"


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_inventory.artikel_feldherkunft (
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            feld varchar(80) NOT NULL CONSTRAINT ck_feldherkunft_feld {_FELD},
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            dateiquelle_id varchar(36),
            katalog_eintrag_id varchar(36),
            externe_id varchar(120) NOT NULL,
            quelle_stand varchar(80),
            wert jsonb,
            synthetisch boolean NOT NULL DEFAULT false,
            uebernommen_von varchar(120) NOT NULL,
            uebernommen_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_artikel_feldherkunft PRIMARY KEY (tenant_id, artikel_id, feld),
            CONSTRAINT fk_feldherkunft_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE
        );
        CREATE INDEX ix_feldherkunft_eintrag ON domain_inventory.artikel_feldherkunft (tenant_id, katalog_eintrag_id);
        COMMENT ON TABLE domain_inventory.artikel_feldherkunft IS
            'Herkunft aus einem Katalog uebernommener Artikelfelder (ADR Punkte 22, 28; K3b)';
        {_rls("domain_inventory.artikel_feldherkunft")}

        CREATE TABLE domain_inventory.artikel_aenderungsvorschlaege (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            feld varchar(80) NOT NULL CONSTRAINT ck_vorschlag_feld {_FELD},
            ist jsonb,
            soll jsonb NOT NULL,
            grund varchar(200) NOT NULL,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            katalog_eintrag_id varchar(36),
            externe_id varchar(120) NOT NULL,
            quelle_stand varchar(80),
            status varchar(12) NOT NULL DEFAULT 'offen' CONSTRAINT ck_vorschlag_status
                CHECK (status IN ('offen', 'uebernommen', 'abgelehnt')),
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            entschieden_von varchar(120),
            entschieden_am timestamptz,
            bemerkung varchar(500),
            CONSTRAINT ck_vorschlag_entscheidung CHECK ((status = 'offen') = (entschieden_am IS NULL)),
            CONSTRAINT fk_vorschlag_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX uq_vorschlag_offen ON domain_inventory.artikel_aenderungsvorschlaege
            (tenant_id, artikel_id, feld, quelle) WHERE status = 'offen';
        CREATE INDEX ix_vorschlag_status ON domain_inventory.artikel_aenderungsvorschlaege (tenant_id, status);
        COMMENT ON TABLE domain_inventory.artikel_aenderungsvorschlaege IS
            'Pruefkorb des Katalogs: Aenderungen an kaufmaennischen oder gepflegten Feldern (ADR Punkt 22; K3b)';
        {_rls("domain_inventory.artikel_aenderungsvorschlaege")}
    """)


def downgrade() -> None:
    # destruktiv: Feldherkunft und Vorschlaege entfallen mit ihren Tabellen.
    op.execute("""
        DROP TABLE domain_inventory.artikel_aenderungsvorschlaege;
        DROP TABLE domain_inventory.artikel_feldherkunft;
    """)
