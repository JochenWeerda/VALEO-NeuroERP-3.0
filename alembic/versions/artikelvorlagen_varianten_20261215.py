"""Merkmale, Artikelvorlagen, Varianten und Aenderungsprotokoll (ADR artikelvarianten-katalogquellen-20261215, A2a).

Entscheidungen 1-6 und 15 der ADR:

* ``merkmal_definitionen`` - typisierte Merkmale mit Merkmalsart (Identitaet, Spezifikation, Information,
  Regulatorik). Istwerte (Analyse, Keimfaehigkeit, TKG) sind keine Merkmale, sondern Sache der Charge.
* ``artikel_vorlagen`` - nicht bebuchbare Vorlage genau einer Warengruppe; ``vorlage_merkmale`` (Regel fest,
  vorbelegt oder je Variante, Pflicht, Wert) und ``vorlage_vorbelegungen`` (Felder des Artikels, fest oder vorbelegt).
* ``articles.vorlage_id`` macht einen Handelsartikel zur Variante; ``identitaet_schluessel`` (SHA-256 ueber die
  Identitaetsmerkmale) ist je Vorlage eindeutig - keine kartesische Erzeugung, keine doppelte Kombination.
* ``artikel_merkmalwerte`` - Werte je Artikel mit Herkunft.
* ``artikel_aenderungen`` - Aenderungsprotokoll (Feld, alt, neu, Akteur, Zeitpunkt, Grund, Quelle); nur anfuegen,
  ein Trigger weist Aendern und Loeschen ab.

Revision ID: artikelvorlagen_varianten_20261215
Revises: psm_fristen_20261215
"""
from __future__ import annotations

from alembic import op

revision = "artikelvorlagen_varianten_20261215"
down_revision = "psm_fristen_20261215"
branch_labels = None
depends_on = None

VORBELEGBARE_FELDER = ("unit", "category", "mengeneinheitengruppe_id", "steuerschluessel_verkauf",
                       "steuerschluessel_einkauf", "chargenpflicht", "qs_pruefung_erforderlich", "gefahrgutklasse")
_FELDER_SQL = "(" + ", ".join(f"'{f}'" for f in VORBELEGBARE_FELDER) + ")"

_TABELLEN = ("merkmal_definitionen", "artikel_vorlagen", "vorlage_merkmale", "vorlage_vorbelegungen",
             "artikel_merkmalwerte", "artikel_aenderungen")


def _rls(tabelle: str) -> str:
    t = f"domain_inventory.{tabelle}"
    return f"""
        ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {t} FOR SELECT USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {t} FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {t} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {t} FOR DELETE USING (tenant_id = public.rls_current_tenant());
    """


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_inventory.merkmal_definitionen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            schluessel varchar(60) NOT NULL CONSTRAINT ck_merkmal_schluessel CHECK (schluessel ~ '^[a-z][a-z0-9_]*$'),
            bezeichnung varchar(120) NOT NULL,
            datentyp varchar(15) NOT NULL CONSTRAINT ck_merkmal_datentyp
                CHECK (datentyp IN ('text', 'zahl', 'zahl_einheit', 'auswahl', 'janein', 'datum', 'referenz')),
            einheit varchar(20),
            auswahlwerte jsonb,
            referenz_auf varchar(20) CONSTRAINT ck_merkmal_referenz CHECK (referenz_auf IN ('sorte', 'zulassung')),
            merkmalsart varchar(15) NOT NULL CONSTRAINT ck_merkmal_art
                CHECK (merkmalsart IN ('identitaet', 'spezifikation', 'information', 'regulatorik')),
            aktiv boolean NOT NULL DEFAULT true,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_merkmal_schluessel UNIQUE (tenant_id, schluessel),
            CONSTRAINT uq_merkmal_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT ck_merkmal_einheit CHECK ((datentyp = 'zahl_einheit') = (einheit IS NOT NULL)),
            CONSTRAINT ck_merkmal_auswahl CHECK ((datentyp = 'auswahl') = (auswahlwerte IS NOT NULL)
                AND (auswahlwerte IS NULL OR (jsonb_typeof(auswahlwerte) = 'array'
                                              AND jsonb_array_length(auswahlwerte) > 0))),
            CONSTRAINT ck_merkmal_referenzziel CHECK ((datentyp = 'referenz') = (referenz_auf IS NOT NULL))
        );

        CREATE TABLE domain_inventory.artikel_vorlagen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            warengruppe_id text NOT NULL,
            bezeichnung varchar(120) NOT NULL CONSTRAINT ck_vorlage_bezeichnung CHECK (length(btrim(bezeichnung)) > 0),
            aktiv boolean NOT NULL DEFAULT true,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_vorlage_bezeichnung UNIQUE (tenant_id, bezeichnung),
            CONSTRAINT uq_vorlage_id_tenant UNIQUE (id, tenant_id),
            CONSTRAINT fk_vorlage_warengruppe FOREIGN KEY (warengruppe_id, tenant_id)
                REFERENCES domain_shared.warengruppen (id, tenant_id) ON DELETE RESTRICT
        );

        CREATE TABLE domain_inventory.vorlage_merkmale (
            tenant_id varchar(64) NOT NULL,
            vorlage_id varchar(36) NOT NULL,
            merkmal_id varchar(36) NOT NULL,
            regel varchar(12) NOT NULL CONSTRAINT ck_vorlage_merkmal_regel
                CHECK (regel IN ('fest', 'vorbelegt', 'je_variante')),
            pflicht boolean NOT NULL DEFAULT false,
            wert jsonb,
            reihenfolge integer NOT NULL DEFAULT 0,
            CONSTRAINT pk_vorlage_merkmale PRIMARY KEY (vorlage_id, merkmal_id),
            CONSTRAINT ck_vorlage_merkmal_wert CHECK ((regel = 'je_variante') = (wert IS NULL)),
            CONSTRAINT fk_vorlage_merkmal_vorlage FOREIGN KEY (vorlage_id, tenant_id)
                REFERENCES domain_inventory.artikel_vorlagen (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_vorlage_merkmal_merkmal FOREIGN KEY (merkmal_id, tenant_id)
                REFERENCES domain_inventory.merkmal_definitionen (id, tenant_id) ON DELETE RESTRICT
        );

        CREATE TABLE domain_inventory.vorlage_vorbelegungen (
            tenant_id varchar(64) NOT NULL,
            vorlage_id varchar(36) NOT NULL,
            feld varchar(40) NOT NULL CONSTRAINT ck_vorbelegung_feld CHECK (feld IN {_FELDER_SQL}),
            wert jsonb NOT NULL,
            regel varchar(12) NOT NULL CONSTRAINT ck_vorbelegung_regel CHECK (regel IN ('fest', 'vorbelegt')),
            CONSTRAINT pk_vorlage_vorbelegungen PRIMARY KEY (vorlage_id, feld),
            CONSTRAINT fk_vorbelegung_vorlage FOREIGN KEY (vorlage_id, tenant_id)
                REFERENCES domain_inventory.artikel_vorlagen (id, tenant_id) ON DELETE CASCADE
        );

        ALTER TABLE domain_inventory.articles
            ADD COLUMN vorlage_id varchar(36),
            ADD COLUMN identitaet_schluessel char(64),
            ADD CONSTRAINT fk_articles_vorlage FOREIGN KEY (vorlage_id, tenant_id)
                REFERENCES domain_inventory.artikel_vorlagen (id, tenant_id) ON DELETE RESTRICT,
            ADD CONSTRAINT ck_articles_variante CHECK ((vorlage_id IS NULL) = (identitaet_schluessel IS NULL));
        CREATE UNIQUE INDEX uq_articles_variante_identitaet ON domain_inventory.articles
            (tenant_id, vorlage_id, identitaet_schluessel) WHERE vorlage_id IS NOT NULL;
        COMMENT ON COLUMN domain_inventory.articles.vorlage_id IS
            'Variante dieser Artikelvorlage; ohne Vorlage ist der Artikel ein Hauptartikel (ADR A2a, 15.12.2026)';

        CREATE TABLE domain_inventory.artikel_merkmalwerte (
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            merkmal_id varchar(36) NOT NULL,
            wert jsonb NOT NULL,
            quelle varchar(10) NOT NULL DEFAULT 'hand' CONSTRAINT ck_merkmalwert_quelle
                CHECK (quelle IN ('hand', 'vorlage', 'import', 'katalog')),
            geaendert_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_artikel_merkmalwerte PRIMARY KEY (artikel_id, merkmal_id),
            CONSTRAINT fk_merkmalwert_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_merkmalwert_merkmal FOREIGN KEY (merkmal_id, tenant_id)
                REFERENCES domain_inventory.merkmal_definitionen (id, tenant_id) ON DELETE RESTRICT
        );
        CREATE INDEX ix_merkmalwerte_merkmal ON domain_inventory.artikel_merkmalwerte (merkmal_id, tenant_id);
        CREATE INDEX ix_vorlage_merkmale_merkmal ON domain_inventory.vorlage_merkmale (merkmal_id, tenant_id);

        CREATE TABLE domain_inventory.artikel_aenderungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            objekt_typ varchar(12) NOT NULL CONSTRAINT ck_aenderung_objekt
                CHECK (objekt_typ IN ('artikel', 'vorlage', 'kennung', 'umrechnung', 'katalog')),
            objekt_id varchar(64) NOT NULL,
            feld varchar(80) NOT NULL,
            alt jsonb,
            neu jsonb,
            grund text,
            quelle varchar(10) NOT NULL CONSTRAINT ck_aenderung_quelle
                CHECK (quelle IN ('hand', 'import', 'katalog', 'vorlage')),
            akteur varchar(120) NOT NULL,
            zeitpunkt timestamptz NOT NULL DEFAULT clock_timestamp()
        );
        CREATE INDEX ix_artikel_aenderungen_objekt ON domain_inventory.artikel_aenderungen
            (tenant_id, objekt_typ, objekt_id, zeitpunkt DESC);
        CREATE FUNCTION domain_inventory.artikel_aenderungen_unveraenderbar() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Aenderungsprotokoll ist unveraenderbar (nur anfuegen)' USING ERRCODE = 'check_violation';
        END $$;
        CREATE TRIGGER tr_artikel_aenderungen_unveraenderbar BEFORE UPDATE OR DELETE
            ON domain_inventory.artikel_aenderungen FOR EACH ROW
            EXECUTE FUNCTION domain_inventory.artikel_aenderungen_unveraenderbar();
    """)
    for tabelle in _TABELLEN:
        op.execute(_rls(tabelle))
    op.execute("""
        COMMENT ON TABLE domain_inventory.merkmal_definitionen IS 'Typisierte Artikelmerkmale mit Merkmalsart (ADR A2a)';
        COMMENT ON TABLE domain_inventory.artikel_vorlagen IS 'Nicht bebuchbare Artikelvorlage je Warengruppe (ADR A2a)';
        COMMENT ON TABLE domain_inventory.vorlage_merkmale IS 'Merkmale der Vorlage mit Vererbungsregel (ADR A2a)';
        COMMENT ON TABLE domain_inventory.vorlage_vorbelegungen IS 'Feldvorbelegungen der Vorlage, fest/vorbelegt (A2a)';
        COMMENT ON TABLE domain_inventory.artikel_merkmalwerte IS 'Merkmalwerte je Artikel mit Herkunft (ADR A2a)';
        COMMENT ON TABLE domain_inventory.artikel_aenderungen IS 'Aenderungsprotokoll Artikelstamm, nur anfuegen (A2a)';
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_inventory.artikel_aenderungen")
    op.execute("DROP FUNCTION domain_inventory.artikel_aenderungen_unveraenderbar()")
    op.execute("DROP TABLE domain_inventory.artikel_merkmalwerte")
    op.execute("DROP INDEX domain_inventory.uq_articles_variante_identitaet")
    op.execute("ALTER TABLE domain_inventory.articles DROP CONSTRAINT ck_articles_variante, "
               "DROP CONSTRAINT fk_articles_vorlage, DROP COLUMN identitaet_schluessel, DROP COLUMN vorlage_id")
    op.execute("DROP TABLE domain_inventory.vorlage_vorbelegungen")
    op.execute("DROP TABLE domain_inventory.vorlage_merkmale")
    op.execute("DROP TABLE domain_inventory.artikel_vorlagen")
    op.execute("DROP TABLE domain_inventory.merkmal_definitionen")
