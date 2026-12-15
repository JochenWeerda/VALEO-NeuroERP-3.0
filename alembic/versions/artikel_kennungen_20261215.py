"""Artikelkennungen als eigene Tabelle (ADR artikelvarianten-katalogquellen-20261215, Punkt 8; Schritt A1).

``domain_inventory.artikel_kennungen`` traegt je Artikel beliebig viele Kennungen: GTIN/EAN (mehrere je Artikel und
je Verpackungseinheit), Herstellernummer, BVL-Kennnummer eines Pflanzenschutzmittels, STV-Zahlencode einer Sorte,
Sonstige - optional mit Aussteller (Partnernummer) und Gueltigkeit. Eine GTIN gehoert im Mandanten genau einem
Artikel; die Pruefziffer prueft die Datenbank (``domain_inventory.gtin_gueltig``). Je Artikel hoechstens eine
Haupt-GTIN.

Die Spalten ``articles.ean_code``, ``alt_ean_code`` und ``barcode`` gehen in die Tabelle ueber und entfallen
(Entwicklungsphase ohne Produktivdaten, Entscheidung 08.12.2026): gueltige GTIN als ``gtin`` (``ean_code`` als
Haupt-GTIN), alles andere als ``sonstige``. Die Volltextsuche des Artikels liest sie nicht mehr; Codes findet die
Kennungssuche (Scan, Artikelsuche).

Revision ID: artikel_kennungen_20261215
Revises: katalog_register_20261215
"""
from __future__ import annotations

from alembic import op

revision = "artikel_kennungen_20261215"
down_revision = "katalog_register_20261215"
branch_labels = None
depends_on = None

TYPEN = ("gtin", "herstellernummer", "bvl_kennnummer", "stv_zahlencode", "sonstige")
_TYPEN_SQL = "(" + ", ".join(f"'{t}'" for t in TYPEN) + ")"


def _suche(zusatz: str) -> str:
    return f"""
CREATE OR REPLACE FUNCTION domain_inventory.articles_search_vector_update()
RETURNS trigger AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('german', coalesce(NEW.article_number, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.name, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.suchbegriff, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.short_description, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(NEW.matchcode2, '')), 'B') ||{zusatz}
        setweight(to_tsvector('german', coalesce(NEW.description, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.hersteller, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.warengruppe, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.description2, '')), 'D') ||
        setweight(to_tsvector('german', coalesce(NEW.kunden_artikelnummer, '')), 'D');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


_SUCHE_ALT = _suche("""
        setweight(to_tsvector('german', coalesce(NEW.barcode, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(NEW.ean_code, '')), 'D') ||
        setweight(to_tsvector('german', coalesce(NEW.alt_ean_code, '')), 'D') ||""")


def upgrade() -> None:
    op.execute(f"""
        CREATE FUNCTION domain_inventory.gtin_gueltig(code text) RETURNS boolean
        LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
            SELECT CASE WHEN code ~ '^([0-9]{{8}}|[0-9]{{12,14}})$' THEN (
                SELECT (10 - sum(substr(lpad(code, 14, '0'), i, 1)::int * CASE WHEN i % 2 = 1 THEN 3 ELSE 1 END)
                        % 10) % 10
                FROM generate_series(1, 13) AS i
            ) = right(code, 1)::int ELSE false END
        $$;
        COMMENT ON FUNCTION domain_inventory.gtin_gueltig(text) IS
            'GTIN-8/12/13/14 mit gueltiger Pruefziffer (Modulo 10, Gewichte 3/1 von rechts). 15.12.2026.';

        CREATE TABLE domain_inventory.artikel_kennungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            typ varchar(20) NOT NULL CONSTRAINT ck_artikel_kennungen_typ CHECK (typ IN {_TYPEN_SQL}),
            code varchar(80) NOT NULL CONSTRAINT ck_artikel_kennungen_code
                CHECK (code = btrim(code) AND length(code) > 0),
            mengeneinheit varchar(20),
            aussteller_nr varchar(40),
            hauptkennung boolean NOT NULL DEFAULT false,
            gueltig_ab date,
            gueltig_bis date,
            bemerkung text,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_artikel_kennungen_gtin CHECK (typ <> 'gtin' OR domain_inventory.gtin_gueltig(code)),
            CONSTRAINT ck_artikel_kennungen_haupt CHECK (NOT hauptkennung OR typ = 'gtin'),
            CONSTRAINT ck_artikel_kennungen_gueltigkeit CHECK (gueltig_bis IS NULL OR gueltig_ab IS NULL
                                                              OR gueltig_bis >= gueltig_ab),
            CONSTRAINT fk_artikel_kennungen_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX uq_artikel_kennungen_gtin ON domain_inventory.artikel_kennungen (tenant_id, code)
            WHERE typ = 'gtin';
        CREATE UNIQUE INDEX uq_artikel_kennungen_artikel ON domain_inventory.artikel_kennungen
            (tenant_id, artikel_id, typ, code, coalesce(mengeneinheit, ''), coalesce(aussteller_nr, ''));
        CREATE UNIQUE INDEX uq_artikel_kennungen_haupt ON domain_inventory.artikel_kennungen (tenant_id, artikel_id)
            WHERE hauptkennung;
        CREATE INDEX ix_artikel_kennungen_code ON domain_inventory.artikel_kennungen (tenant_id, code);
        CREATE INDEX ix_artikel_kennungen_artikel ON domain_inventory.artikel_kennungen (artikel_id, tenant_id);
        COMMENT ON TABLE domain_inventory.artikel_kennungen IS
            'Kennungen je Artikel: GTIN (je Verpackung), Herstellernummer, BVL-Kennnummer, STV-Zahlencode, Sonstige '
            '(ADR artikelvarianten-katalogquellen-20261215, Punkt 8). 15.12.2026.';

        ALTER TABLE domain_inventory.artikel_kennungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.artikel_kennungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.artikel_kennungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.artikel_kennungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.artikel_kennungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        -- Werteuebernahme: je Artikel und Code eine Kennung; eine GTIN, die schon ein anderer Artikel traegt, wird
        -- sonstige (die Eindeutigkeit gilt erst ab hier).
        INSERT INTO domain_inventory.artikel_kennungen (tenant_id, artikel_id, typ, code, hauptkennung, bemerkung,
                                                        angelegt_von)
        SELECT DISTINCT ON (a.tenant_id, btrim(w.code))
               a.tenant_id, a.id, 'gtin', btrim(w.code), w.rang = 1, 'aus articles.' || w.spalte, 'migration'
        FROM domain_inventory.articles a
        CROSS JOIN LATERAL (VALUES (1, 'ean_code', a.ean_code), (2, 'alt_ean_code', a.alt_ean_code),
                                   (3, 'barcode', a.barcode)) AS w (rang, spalte, code)
        WHERE a.tenant_id IS NOT NULL AND domain_inventory.gtin_gueltig(btrim(w.code))
        ORDER BY a.tenant_id, btrim(w.code), w.rang, a.id;

        INSERT INTO domain_inventory.artikel_kennungen (tenant_id, artikel_id, typ, code, bemerkung, angelegt_von)
        SELECT DISTINCT a.tenant_id, a.id, 'sonstige', btrim(w.code), 'aus articles.' || w.spalte, 'migration'
        FROM domain_inventory.articles a
        CROSS JOIN LATERAL (VALUES ('ean_code', a.ean_code), ('alt_ean_code', a.alt_ean_code),
                                   ('barcode', a.barcode)) AS w (spalte, code)
        WHERE a.tenant_id IS NOT NULL AND length(btrim(coalesce(w.code, ''))) > 0
          AND NOT EXISTS (SELECT 1 FROM domain_inventory.artikel_kennungen k
                          WHERE k.tenant_id = a.tenant_id AND k.artikel_id = a.id AND k.code = btrim(w.code))
        ON CONFLICT DO NOTHING;

        -- Haupt-GTIN, wo ean_code keine gueltige GTIN war: die erste uebernommene GTIN des Artikels.
        UPDATE domain_inventory.artikel_kennungen k SET hauptkennung = true
        WHERE k.typ = 'gtin' AND k.id = (
            SELECT min(k2.id) FROM domain_inventory.artikel_kennungen k2
            WHERE k2.tenant_id = k.tenant_id AND k2.artikel_id = k.artikel_id AND k2.typ = 'gtin')
          AND NOT EXISTS (SELECT 1 FROM domain_inventory.artikel_kennungen k3
                          WHERE k3.tenant_id = k.tenant_id AND k3.artikel_id = k.artikel_id AND k3.hauptkennung);
    """)
    op.execute(_suche(""))
    # destruktiv: Die drei Spalten sind vollstaendig nach artikel_kennungen uebernommen (gueltige GTIN als gtin, Rest
    # als sonstige); kein Leser bleibt (ADR artikelvarianten-katalogquellen-20261215, A1). downgrade stellt sie wieder her.
    op.execute("ALTER TABLE domain_inventory.articles DROP COLUMN ean_code, DROP COLUMN alt_ean_code, "
               "DROP COLUMN barcode")


def downgrade() -> None:
    op.execute("ALTER TABLE domain_inventory.articles ADD COLUMN ean_code varchar(50), "
               "ADD COLUMN alt_ean_code varchar(50), ADD COLUMN barcode varchar(50)")
    op.execute("""
        UPDATE domain_inventory.articles a SET ean_code = k.code
        FROM domain_inventory.artikel_kennungen k
        WHERE k.tenant_id = a.tenant_id AND k.artikel_id = a.id AND k.hauptkennung
    """)
    op.execute(_SUCHE_ALT)
    op.execute("DROP TABLE domain_inventory.artikel_kennungen")
    op.execute("DROP FUNCTION domain_inventory.gtin_gueltig(text)")
