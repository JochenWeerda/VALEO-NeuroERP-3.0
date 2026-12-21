"""PSM-Abgabe mit Sachkundepruefung (Paragraf 23 Abs. 1 PflSchG; Schritt P1, Auftrag 17.12.2026).

Mittel, die nur fuer die berufliche Anwendung zugelassen sind, duerfen nur an Erwerber mit Sachkundenachweis
(Paragraf 9 Abs. 1 PflSchG) abgegeben werden; der Abgebende hat sich den Nachweis "in geeigneter Weise vorlegen zu
lassen". Die Leitlinie der Laender (11/2015) verlangt eine nachvollziehbare Dokumentation je Entscheidung; bei
Stammkunden genuegt ein Registereintrag, empfohlen ist die erneute Vorlage mindestens alle drei Jahre.

* ``psm_sachkundenachweise``: Register je Kunde - die sachkundige Person des Betriebs oder ein Dienstleister
  (Lohnunternehmer), Nummer, ausstellende Stelle, Vorlage (wann, von wem geprueft, Ausweis gesehen), Wiedervorlage
  nach drei Jahren, optional die Kopie des Nachweises (PDF). Keine Ausweiskopie (Datensparsamkeit).
* ``psm_abgabepruefungen``: je Abgabebeleg die Pruefentscheidung (Registereintrag oder Vorlage am Tresen, Abholer,
  Vollmacht), unveraenderlich.

``domain_ops.ops_sachkunde_register`` (Kunde als Freitext, ohne Vorlage und Wiedervorlage) entfaellt; Liste und
Compliance-Weg lesen das neue Register.

Revision ID: psm_sachkunde_abgabe_20261217
Revises: agrar_parallelstamm_ohne_preise_20261217
"""
from __future__ import annotations

from alembic import op

revision = "psm_sachkunde_abgabe_20261217"
down_revision = "agrar_parallelstamm_ohne_preise_20261217"
branch_labels = None
depends_on = None

_TABELLEN = ("psm_sachkundenachweise", "psm_abgabepruefungen")


def _rls(schema: str, tabelle: str) -> str:
    return f"""
        ALTER TABLE {schema}.{tabelle} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON {schema}.{tabelle} FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON {schema}.{tabelle} FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON {schema}.{tabelle} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON {schema}.{tabelle} FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_agrar.psm_sachkundenachweise (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            customer_id varchar NOT NULL,
            rolle varchar(20) NOT NULL CONSTRAINT ck_psm_sachkunde_rolle CHECK (rolle IN ('betrieb', 'dienstleister')),
            inhaber_name varchar(200) NOT NULL CONSTRAINT ck_psm_sachkunde_name CHECK (btrim(inhaber_name) <> ''),
            dienstleister_firma varchar(200),
            nachweis_nr varchar(60) NOT NULL CONSTRAINT ck_psm_sachkunde_nr CHECK (btrim(nachweis_nr) <> ''),
            ausstellende_stelle varchar(200) NOT NULL
                CONSTRAINT ck_psm_sachkunde_stelle CHECK (btrim(ausstellende_stelle) <> ''),
            vorgelegt_am date NOT NULL,
            ausweis_geprueft boolean NOT NULL,
            geprueft_von varchar(120) NOT NULL,
            wiedervorlage_am date GENERATED ALWAYS AS ((vorgelegt_am + interval '3 years')::date) STORED,
            kopie bytea,
            kopie_sha256 char(64),
            beendet_am date,
            beendet_grund varchar(300),
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_psm_sachkunde_dienstleister CHECK ((rolle = 'dienstleister') = (dienstleister_firma IS NOT NULL)),
            CONSTRAINT ck_psm_sachkunde_kopie CHECK (
                (kopie IS NULL AND kopie_sha256 IS NULL) OR (kopie IS NOT NULL
                AND octet_length(kopie) BETWEEN 5 AND 10485760 AND substring(kopie FROM 1 FOR 5) = '\\x255044462d'::bytea
                AND kopie_sha256 = encode(sha256(kopie), 'hex'))),
            CONSTRAINT ck_psm_sachkunde_ende CHECK ((beendet_am IS NULL) = (beendet_grund IS NULL)
                AND (beendet_am IS NULL OR beendet_am >= vorgelegt_am)),
            CONSTRAINT fk_psm_sachkunde_kunde FOREIGN KEY (customer_id, tenant_id)
                REFERENCES domain_crm.customers (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT uq_psm_sachkunde_id_tenant UNIQUE (id, tenant_id)
        );
        CREATE UNIQUE INDEX uq_psm_sachkunde_laufend ON domain_agrar.psm_sachkundenachweise
            (tenant_id, customer_id, nachweis_nr) WHERE beendet_am IS NULL;
        CREATE INDEX ix_psm_sachkunde_kunde ON domain_agrar.psm_sachkundenachweise (tenant_id, customer_id);
        COMMENT ON TABLE domain_agrar.psm_sachkundenachweise IS
            'Sachkundenachweise der Erwerber je Kunde (Paragraf 23 Abs. 1 PflSchG, Leitlinie der Laender 11/2015). '
            'Rechtsgrundlage der Verarbeitung: Art. 6 Abs. 1 lit. c DSGVO. 17.12.2026.';

        CREATE TABLE domain_agrar.psm_abgabepruefungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            header_id varchar NOT NULL,
            grundlage varchar(20) NOT NULL CONSTRAINT ck_psm_abgabe_grundlage CHECK (grundlage IN ('register', 'vorlage')),
            nachweis_id varchar(36),
            inhaber_name varchar(200) NOT NULL,
            nachweis_nr varchar(60) NOT NULL,
            ausstellende_stelle varchar(200) NOT NULL,
            ausweis_geprueft boolean NOT NULL,
            abholer varchar(20) CONSTRAINT ck_psm_abgabe_abholer
                CHECK (abholer IN ('erwerber', 'angehoerige_mitarbeiter', 'beauftragter', 'zustellung')),
            vollmacht_geprueft boolean NOT NULL DEFAULT false,
            kennnummern text[] NOT NULL,
            geprueft_von varchar(120) NOT NULL,
            geprueft_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_psm_abgabe_register CHECK ((grundlage = 'register') = (nachweis_id IS NOT NULL)),
            CONSTRAINT ck_psm_abgabe_vorlage CHECK (grundlage = 'register' OR abholer IS NOT NULL),
            CONSTRAINT ck_psm_abgabe_vollmacht CHECK (abholer IS DISTINCT FROM 'beauftragter' OR vollmacht_geprueft),
            CONSTRAINT ck_psm_abgabe_mittel CHECK (cardinality(kennnummern) > 0),
            CONSTRAINT fk_psm_abgabe_beleg FOREIGN KEY (header_id, tenant_id)
                REFERENCES domain_docflow.document_headers (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_psm_abgabe_nachweis FOREIGN KEY (nachweis_id, tenant_id)
                REFERENCES domain_agrar.psm_sachkundenachweise (id, tenant_id),
            CONSTRAINT uq_psm_abgabe_beleg UNIQUE (tenant_id, header_id)
        );
        COMMENT ON TABLE domain_agrar.psm_abgabepruefungen IS
            'Pruefentscheidung je Abgabebeleg mit Profi-Pflanzenschutzmitteln (Paragraf 23 Abs. 1 PflSchG); '
            'unveraenderlich. 17.12.2026.';

        CREATE FUNCTION domain_agrar.psm_sachkunde_unveraendert() RETURNS trigger LANGUAGE plpgsql AS $f$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Sachkundenachweise werden beendet, nicht geloescht.';
            END IF;
            IF (NEW.customer_id, NEW.rolle, NEW.inhaber_name, NEW.dienstleister_firma, NEW.nachweis_nr,
                NEW.ausstellende_stelle, NEW.vorgelegt_am, NEW.ausweis_geprueft, NEW.geprueft_von)
               IS DISTINCT FROM
               (OLD.customer_id, OLD.rolle, OLD.inhaber_name, OLD.dienstleister_firma, OLD.nachweis_nr,
                OLD.ausstellende_stelle, OLD.vorgelegt_am, OLD.ausweis_geprueft, OLD.geprueft_von)
               OR (OLD.beendet_am IS NOT NULL AND NEW.beendet_am IS DISTINCT FROM OLD.beendet_am)
               OR (OLD.kopie IS NOT NULL AND NEW.kopie IS DISTINCT FROM OLD.kopie) THEN
                RAISE EXCEPTION 'Ein vorgelegter Sachkundenachweis bleibt unveraendert; neue Vorlage = neuer Eintrag.';
            END IF;
            RETURN NEW;
        END $f$;
        CREATE TRIGGER trg_psm_sachkunde_unveraendert BEFORE UPDATE OR DELETE ON domain_agrar.psm_sachkundenachweise
            FOR EACH ROW WHEN (pg_trigger_depth() = 0) EXECUTE FUNCTION domain_agrar.psm_sachkunde_unveraendert();

        CREATE FUNCTION domain_agrar.psm_abgabe_unveraendert() RETURNS trigger LANGUAGE plpgsql AS $f$
        BEGIN
            RAISE EXCEPTION 'Eine Abgabepruefung ist Nachweis gegenueber der Behoerde und bleibt unveraendert.';
        END $f$;
        CREATE TRIGGER trg_psm_abgabe_unveraendert BEFORE UPDATE ON domain_agrar.psm_abgabepruefungen
            FOR EACH ROW EXECUTE FUNCTION domain_agrar.psm_abgabe_unveraendert();
    """)
    for tabelle in _TABELLEN:
        op.execute(_rls("domain_agrar", tabelle))
    # destruktiv: ops_sachkunde_register fuehrte den Kunden als Freitext ohne Vorlage/Wiedervorlage; Entwicklungsphase
    # ohne Produktivdaten, das neue Register ersetzt es (Auftrag 17.12.2026, Schritt P1).
    op.execute("DROP TABLE IF EXISTS domain_ops.ops_sachkunde_register")


def downgrade() -> None:
    op.execute("""
        DO $d$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_agrar.psm_sachkundenachweise)
               OR EXISTS (SELECT 1 FROM domain_agrar.psm_abgabepruefungen) THEN
                RAISE EXCEPTION 'Sachkundenachweise oder Abgabepruefungen vorhanden - Rueckbau verweigert.';
            END IF;
        END $d$;
        DROP TABLE domain_agrar.psm_abgabepruefungen;
        DROP TABLE domain_agrar.psm_sachkundenachweise;
        DROP FUNCTION domain_agrar.psm_abgabe_unveraendert();
        DROP FUNCTION domain_agrar.psm_sachkunde_unveraendert();
        CREATE TABLE domain_ops.ops_sachkunde_register (
            id varchar NOT NULL CONSTRAINT pk_ops_sachkunde_register PRIMARY KEY,
            kunde varchar(255) NOT NULL,
            kundennr varchar(80) NOT NULL,
            nachweis_nr varchar(120) NOT NULL,
            ausstellungsdatum timestamptz,
            gueltig_bis timestamptz,
            ausstellende_stelle varchar(255),
            status varchar(30) DEFAULT 'gueltig',
            created_at timestamptz DEFAULT now(),
            updated_at timestamptz DEFAULT now(),
            tenant_id varchar(120) NOT NULL DEFAULT public.rls_current_tenant()
        );
        CREATE INDEX ix_ops_sachkunde_register_created_at ON domain_ops.ops_sachkunde_register (created_at);
        CREATE INDEX ix_ops_sachkunde_register_tenant_id ON domain_ops.ops_sachkunde_register (tenant_id);
    """)
    op.execute(_rls("domain_ops", "ops_sachkunde_register"))
