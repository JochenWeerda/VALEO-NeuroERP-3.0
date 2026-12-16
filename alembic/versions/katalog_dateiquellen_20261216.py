"""Herstellerkatalog-Framework, Teil a: Dateiquellen, Feldzuordnung, Versionserkennung (ADR Punkte 29-30, Schritt K3a).

* ``katalog_dateiquellen``: je Mandant und Datei einer Registerquelle (Herstellerliste, Lieferantenpreisliste ...)
  Format (CSV, Excel, JSON, XML), Eintragstyp, Feldzuordnung (Zielfeld -> Spalte/Pfad), Leseeinstellungen,
  Wirtschaftsjahr mit Saisonzeitraum, Aktualisierungsintervall und Benachrichtigung. Konfiguration statt Import je
  Hersteller.
* ``katalog_importlaeufe``: Bezug zur Dateiquelle, Dateiname, SHA-256 der Datei, Zahl fehlerhafter Zeilen; neuer Status
  ``unveraendert`` - gleiche Datei (bzw. gleicher Stand und gleiche Rohdaten) schreibt nichts, bleibt aber
  protokolliert (Punkt 29).
* ``katalog_eintraege``: Bezug zur Dateiquelle; eindeutig je Mandant, Quelle, Dateiquelle (NULL = API-Quelle),
  Eintragstyp und externer Nummer - zwei Hersteller duerfen dieselbe Artikelnummer fuehren.

Revision ID: katalog_dateiquellen_20261216
Revises: chargen_in_lots_20261216
"""
from __future__ import annotations

from alembic import op

revision = "katalog_dateiquellen_20261216"
down_revision = "chargen_in_lots_20261216"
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


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_shared.katalog_dateiquellen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            bezeichnung varchar(200) NOT NULL CONSTRAINT ck_dateiquellen_bezeichnung
                CHECK (length(btrim(bezeichnung)) > 0),
            anbieter varchar(200),
            format varchar(8) NOT NULL CONSTRAINT ck_dateiquellen_format CHECK (format IN ('csv', 'xlsx', 'json', 'xml')),
            eintragstyp varchar(20) NOT NULL CONSTRAINT ck_dateiquellen_typ
                CHECK (eintragstyp IN ('psm_mittel', 'sorte', 'produkt', 'preis')),
            feldzuordnung jsonb NOT NULL CONSTRAINT ck_dateiquellen_zuordnung
                CHECK (jsonb_typeof(feldzuordnung) = 'object' AND feldzuordnung ? 'externe_id'
                       AND feldzuordnung ? 'bezeichnung'),
            einstellungen jsonb NOT NULL DEFAULT '{{}}'::jsonb CONSTRAINT ck_dateiquellen_einstellungen
                CHECK (jsonb_typeof(einstellungen) = 'object'),
            wirtschaftsjahr varchar(7) CONSTRAINT ck_dateiquellen_wirtschaftsjahr
                CHECK (wirtschaftsjahr ~ '^[0-9]{{4}}/[0-9]{{2}}$'),
            saison_ab date,
            saison_bis date,
            intervall_tage integer CONSTRAINT ck_dateiquellen_intervall CHECK (intervall_tage BETWEEN 1 AND 366),
            benachrichtigen boolean NOT NULL DEFAULT false,
            aktiv boolean NOT NULL DEFAULT true,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            geaendert_von varchar(120),
            geaendert_am timestamptz,
            CONSTRAINT ck_dateiquellen_saison CHECK (saison_bis IS NULL OR saison_ab IS NULL OR saison_bis >= saison_ab),
            CONSTRAINT uq_katalog_dateiquellen_bezug UNIQUE (id, tenant_id),
            CONSTRAINT uq_katalog_dateiquellen_name UNIQUE (tenant_id, quelle, bezeichnung)
        );
        COMMENT ON TABLE domain_shared.katalog_dateiquellen IS
            'Konfigurierte Katalogdateien je Mandant (Format, Feldzuordnung, Wirtschaftsjahr, Intervall) - '
            'Herstellerkatalog-Framework K3a, ADR Punkt 30. 16.12.2026.';
        {_rls("domain_shared.katalog_dateiquellen")}

        ALTER TABLE domain_shared.katalog_importlaeufe
            ADD COLUMN dateiquelle_id varchar(36),
            ADD COLUMN datei_name varchar(255),
            ADD COLUMN datei_pruefsumme char(64) CONSTRAINT ck_katalog_importlaeufe_datei_pruefsumme
                CHECK (datei_pruefsumme ~ '^[0-9a-f]{{64}}$'),
            ADD COLUMN anzahl_fehlerhaft integer NOT NULL DEFAULT 0 CHECK (anzahl_fehlerhaft >= 0),
            ADD CONSTRAINT fk_katalog_importlaeufe_dateiquelle FOREIGN KEY (dateiquelle_id, tenant_id)
                REFERENCES domain_shared.katalog_dateiquellen (id, tenant_id) ON DELETE RESTRICT,
            DROP CONSTRAINT ck_katalog_importlaeufe_status,
            ALTER COLUMN status TYPE varchar(12),
            ADD CONSTRAINT ck_katalog_importlaeufe_status
                CHECK (status IN ('laufend', 'fertig', 'unveraendert', 'fehler'));
        CREATE INDEX ix_katalog_importlaeufe_dateiquelle ON domain_shared.katalog_importlaeufe
            (dateiquelle_id, tenant_id, gestartet_am DESC) WHERE dateiquelle_id IS NOT NULL;

        ALTER TABLE domain_shared.katalog_eintraege
            ADD COLUMN dateiquelle_id varchar(36),
            ADD CONSTRAINT fk_katalog_eintraege_dateiquelle FOREIGN KEY (dateiquelle_id, tenant_id)
                REFERENCES domain_shared.katalog_dateiquellen (id, tenant_id) ON DELETE RESTRICT,
            DROP CONSTRAINT uq_katalog_eintraege,
            ADD CONSTRAINT uq_katalog_eintraege UNIQUE NULLS NOT DISTINCT
                (tenant_id, quelle, dateiquelle_id, eintragstyp, externe_id);
        CREATE INDEX ix_katalog_eintraege_dateiquelle ON domain_shared.katalog_eintraege (dateiquelle_id, tenant_id)
            WHERE dateiquelle_id IS NOT NULL;
    """)


def downgrade() -> None:
    # destruktiv: Rueckbau K3a - Dateiquellen und ihre Eintraege und Laeufe entfallen
    op.execute("""
        DELETE FROM domain_shared.katalog_eintraege WHERE dateiquelle_id IS NOT NULL;
        DROP INDEX domain_shared.ix_katalog_eintraege_dateiquelle;
        ALTER TABLE domain_shared.katalog_eintraege
            DROP CONSTRAINT uq_katalog_eintraege,
            DROP CONSTRAINT fk_katalog_eintraege_dateiquelle,
            DROP COLUMN dateiquelle_id,
            ADD CONSTRAINT uq_katalog_eintraege UNIQUE (tenant_id, quelle, eintragstyp, externe_id);
        DELETE FROM domain_shared.katalog_importlaeufe l WHERE l.dateiquelle_id IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM domain_shared.katalog_eintraege e
                            WHERE e.erster_lauf_id = l.id OR e.letzter_lauf_id = l.id);
        UPDATE domain_shared.katalog_importlaeufe SET status = 'fertig' WHERE status = 'unveraendert';
        DROP INDEX domain_shared.ix_katalog_importlaeufe_dateiquelle;
        ALTER TABLE domain_shared.katalog_importlaeufe
            DROP CONSTRAINT ck_katalog_importlaeufe_status,
            ALTER COLUMN status TYPE varchar(10),
            ADD CONSTRAINT ck_katalog_importlaeufe_status CHECK (status IN ('laufend', 'fertig', 'fehler')),
            DROP CONSTRAINT fk_katalog_importlaeufe_dateiquelle,
            DROP COLUMN anzahl_fehlerhaft, DROP COLUMN datei_pruefsumme, DROP COLUMN datei_name,
            DROP COLUMN dateiquelle_id;
        DROP TABLE domain_shared.katalog_dateiquellen;
    """)
