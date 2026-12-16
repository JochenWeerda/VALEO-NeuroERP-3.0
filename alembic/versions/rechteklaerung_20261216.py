"""Rechteklaerungs-Register (ADR artikelvarianten-katalogquellen-20261215, Punkte 27-29; Schritt R1).

* ``katalog_quellen`` bekommt den Rechtestatus (``open_data`` ... ``revoked``), die Einzelrechte automatisierter Abruf,
  Verarbeitung (einschliesslich KI-Extraktion) und Veraenderung sowie die Kennung der Datenlizenz. Das Register fuehrt
  ausschliesslich Datenlizenzen; die Softwarelizenz des Projekts beruehrt sie nicht.
* Je Datensatz eine Zeile: Das Bundessortenamt bekommt Sortenzulassung (``NLI.sgml``) und Sortenschutz
  (``PBR.sgml``) als eigene Quellen - laut GovData-Metadaten amtliches Werk (``dcat-ap.de/def/licenses/officialWork``,
  am 16.12.2026 gelesen). Die Beschreibende Sortenliste (``bsa_sorten``) bleibt zustimmungspflichtig.
* Freischaltbar ist eine Quelle nur mit Status ``open_data`` oder ``permission_granted`` und den fuer den Import
  noetigen Einzelrechten (kommerziell, Speicherung, automatisierter Abruf). Wird eine Quelle ``revoked`` oder
  ``restricted``, endet jede Freischaltung (Trigger).
* ``katalog_rechteanfragen``: Anfragen an Rechteinhaber (Organisation, nie eine Person) mit Wiedervorlage, Antwort
  und Nachweisdokument im DMS (``domain_ops.ops_dokumente``).

Revision ID: rechteklaerung_20261216
Revises: artikel_einheiten_rollen_20261216
"""
from __future__ import annotations

from alembic import op

revision = "rechteklaerung_20261216"
down_revision = "artikel_einheiten_rollen_20261216"
branch_labels = None
depends_on = None

STATUS = ("open_data", "permission_required", "permission_requested", "permission_granted", "contract_required",
          "restricted", "revoked")
_STATUS_SQL = "(" + ", ".join(f"'{s}'" for s in STATUS) + ")"

# schluessel: (rechtestatus, abruf, verarbeitung, veraenderung, datenlizenz_kennung)
_BESTAND = {
    "bvl_psm": ("open_data", "ja", "ja", "ja", "bvl-psm-api-nutzungsbedingungen-1.0"),
    "stv_vertragssorten": ("permission_required", "ungeklaert", "ungeklaert", "ungeklaert", None),
    "bsa_sorten": ("permission_required", "nein", "nein", "nein", None),
    "eu_sorten": ("restricted", "ungeklaert", "ja", "ja", "CC-BY-4.0"),
    "lwk_sortenempfehlung": ("permission_required", "nein", "nein", "nein", None),
    "hersteller_liste": ("restricted", "nein", "ungeklaert", "nein", None),
    "lieferant_preisliste": ("permission_required", "nein", "ungeklaert", "nein", None),
    "gs1_gdsn": ("contract_required", "nein", "nein", "nein", None),
}

_BSA_LIZENZ = ("Amtliches Werk nach Paragraf 5 Abs. 1 UrhG: GovData-Metadaten dct:license = "
               "http://dcat-ap.de/def/licenses/officialWork (gelesen 16.12.2026). Grundsatz offener Nutzung nach "
               "Paragraf 4 DNG. Personenbezogene Angaben (Zuechter <731>, Vertreter <740>) werden nicht gespeichert.")
_NEU = [
    ("bsa_sortenzulassung", "Sortenzulassung (UPOV-Format, NLI.sgml)",
     "https://www.bundessortenamt.de/Downloads/Opendata/NLI.sgml",
     "https://www.govdata.de/suche/daten/sortenzulassung",
     "Bundessortenamt, Sortenzulassung (Open Data, amtliches Werk) {jahr}: "
     "https://www.bundessortenamt.de/Downloads/Opendata/NLI.sgml, {stand}"),
    ("bsa_sortenschutz", "Sortenschutz (UPOV-Format, PBR.sgml)",
     "https://www.bundessortenamt.de/Downloads/Opendata/PBR.sgml",
     "https://www.govdata.de/suche/daten/sortenschutz",
     "Bundessortenamt, Sortenschutz (Open Data, amtliches Werk) {jahr}: "
     "https://www.bundessortenamt.de/Downloads/Opendata/PBR.sgml, {stand}"),
]


def _lit(wert: object) -> str:
    return "NULL" if wert is None else "'" + str(wert).replace("'", "''") + "'"


def upgrade() -> None:
    bestand = "\n".join(
        f"UPDATE domain_shared.katalog_quellen SET rechtestatus = {_lit(s)}, abruf_automatisiert = {_lit(a)}, "
        f"verarbeitung = {_lit(v)}, veraenderung = {_lit(ve)}, datenlizenz_kennung = {_lit(k)}, "
        f"geprueft_am = DATE '2026-12-16' WHERE schluessel = {_lit(schl)};"
        for schl, (s, a, v, ve, k) in _BESTAND.items())
    neu = ",\n            ".join(
        f"({_lit(schl)}, {_lit(bez)}, 'Bundessortenamt', 'datei', {_lit(fund)}, {_lit(_BSA_LIZENZ)}, {_lit(lfund)}, "
        f"'ja', 'ja', 'ja', {_lit(angabe)}, false, 'Keine Zustimmung erforderlich (amtliches Werk).', "
        f"DATE '2026-12-16', 'open_data', 'ja', 'ja', 'ja', 'amtliches-werk-urhg-5-1')"
        for schl, bez, fund, lfund, angabe in _NEU)
    op.execute(f"""
        ALTER TABLE domain_shared.katalog_quellen
            ADD COLUMN rechtestatus varchar(24) NOT NULL DEFAULT 'permission_required'
                CONSTRAINT ck_katalog_quellen_rechtestatus CHECK (rechtestatus IN {_STATUS_SQL}),
            ADD COLUMN abruf_automatisiert varchar(10) NOT NULL DEFAULT 'ungeklaert'
                CONSTRAINT ck_katalog_quellen_abruf CHECK (abruf_automatisiert IN ('ja', 'nein', 'ungeklaert')),
            ADD COLUMN verarbeitung varchar(10) NOT NULL DEFAULT 'ungeklaert'
                CONSTRAINT ck_katalog_quellen_verarbeitung CHECK (verarbeitung IN ('ja', 'nein', 'ungeklaert')),
            ADD COLUMN veraenderung varchar(10) NOT NULL DEFAULT 'ungeklaert'
                CONSTRAINT ck_katalog_quellen_veraenderung CHECK (veraenderung IN ('ja', 'nein', 'ungeklaert')),
            ADD COLUMN datenlizenz_kennung varchar(60);
        COMMENT ON COLUMN domain_shared.katalog_quellen.rechtestatus IS
            'Rechteklaerung je Datensatz (ADR Punkt 27): open_data, permission_required, permission_requested, '
            'permission_granted, contract_required, restricted, revoked. Nur Datenlizenz, nie Softwarelizenz. 16.12.2026.';
        {bestand}
        INSERT INTO domain_shared.katalog_quellen (schluessel, bezeichnung, anbieter, zugriffsart, fundstelle, lizenz,
            lizenz_fundstelle, kommerziell, speicherung, weitergabe, quellenangabe, mandantenquelle, rechtsklaerung,
            geprueft_am, rechtestatus, abruf_automatisiert, verarbeitung, veraenderung, datenlizenz_kennung)
        VALUES
            {neu};

        CREATE OR REPLACE FUNCTION domain_shared.katalog_freigabe_pruefen() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            q domain_shared.katalog_quellen%ROWTYPE;
        BEGIN
            IF NOT NEW.aktiv THEN
                RETURN NEW;
            END IF;
            SELECT * INTO q FROM domain_shared.katalog_quellen WHERE schluessel = NEW.quelle;
            IF q.rechtestatus IN ('revoked', 'restricted') AND NOT q.mandantenquelle THEN
                RAISE EXCEPTION 'Katalogquelle %: Rechtestatus %', NEW.quelle, q.rechtestatus
                    USING ERRCODE = 'check_violation';
            END IF;
            IF q.mandantenquelle THEN
                IF NOT NEW.nutzungsrecht_bestaetigt THEN
                    RAISE EXCEPTION 'Katalogquelle %: Nutzungsrecht des Mandanten nicht bestaetigt', NEW.quelle
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSIF q.rechtestatus NOT IN ('open_data', 'permission_granted') OR q.kommerziell <> 'ja'
                  OR q.speicherung <> 'ja' OR q.abruf_automatisiert <> 'ja' THEN
                RAISE EXCEPTION 'Katalogquelle %: Rechte nicht geklaert (Status %, kommerziell %, Speicherung %, Abruf %)',
                    NEW.quelle, q.rechtestatus, q.kommerziell, q.speicherung, q.abruf_automatisiert
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;

        -- SECURITY DEFINER: ein Widerruf beendet die Freischaltungen aller Mandanten, die RLS-Sicht des
        -- ausloesenden Mandanten reicht dafuer nicht. Die Funktion schreibt nur aktiv=false (kein Lesen nach aussen).
        CREATE FUNCTION domain_shared.katalog_quelle_entzug() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, domain_shared AS $$
        BEGIN
            IF NEW.rechtestatus IN ('revoked', 'restricted') AND NEW.rechtestatus IS DISTINCT FROM OLD.rechtestatus
               AND NOT NEW.mandantenquelle THEN
                UPDATE domain_shared.katalog_quellen_freigaben SET aktiv = false,
                    bemerkung = 'Freischaltung beendet: Rechtestatus ' || NEW.rechtestatus,
                    freigegeben_am = now()
                WHERE quelle = NEW.schluessel AND aktiv;
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER tr_katalog_quelle_entzug AFTER UPDATE OF rechtestatus ON domain_shared.katalog_quellen
            FOR EACH ROW EXECUTE FUNCTION domain_shared.katalog_quelle_entzug();

        CREATE TABLE domain_shared.katalog_rechteanfragen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            adressat varchar(200) NOT NULL CONSTRAINT ck_rechteanfragen_adressat CHECK (length(btrim(adressat)) > 0),
            kanal varchar(12) NOT NULL CONSTRAINT ck_rechteanfragen_kanal
                CHECK (kanal IN ('email', 'brief', 'formular', 'telefon')),
            gegenstand text NOT NULL,
            status varchar(12) NOT NULL DEFAULT 'vorbereitet' CONSTRAINT ck_rechteanfragen_status
                CHECK (status IN ('vorbereitet', 'versendet', 'erteilt', 'abgelehnt', 'zurueckgezogen')),
            versendet_am date,
            wiedervorlage_am date,
            antwort_am date,
            antwort text,
            nachweis_mandant varchar(64),
            nachweis_dokument_id varchar(36),
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            geaendert_von varchar(120),
            geaendert_am timestamptz,
            CONSTRAINT ck_rechteanfragen_versendet CHECK (status = 'vorbereitet' OR status = 'zurueckgezogen'
                OR versendet_am IS NOT NULL),
            CONSTRAINT ck_rechteanfragen_erteilt CHECK (status <> 'erteilt'
                OR (nachweis_dokument_id IS NOT NULL AND nachweis_mandant IS NOT NULL AND antwort_am IS NOT NULL)),
            CONSTRAINT ck_rechteanfragen_antwort CHECK (status NOT IN ('erteilt', 'abgelehnt') OR antwort_am IS NOT NULL)
        );
        CREATE INDEX ix_rechteanfragen_offen ON domain_shared.katalog_rechteanfragen (wiedervorlage_am)
            WHERE status IN ('vorbereitet', 'versendet');
        COMMENT ON TABLE domain_shared.katalog_rechteanfragen IS
            'Anfragen an Rechteinhaber von Katalogquellen mit Wiedervorlage und Nachweis im DMS (ADR Punkt 27); '
            'global wie das Register, Adressat ist eine Organisation, nie eine Person. 16.12.2026.';
    """)


def downgrade() -> None:
    # destruktiv: Rueckbau R1 - Rechteanfragen, BSA-Datensaetze und Rechtestatus entfallen
    op.execute("""
        DROP TABLE domain_shared.katalog_rechteanfragen;
        DROP TRIGGER tr_katalog_quelle_entzug ON domain_shared.katalog_quellen;
        DROP FUNCTION domain_shared.katalog_quelle_entzug();
        CREATE OR REPLACE FUNCTION domain_shared.katalog_freigabe_pruefen() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            q domain_shared.katalog_quellen%ROWTYPE;
        BEGIN
            IF NOT NEW.aktiv THEN
                RETURN NEW;
            END IF;
            SELECT * INTO q FROM domain_shared.katalog_quellen WHERE schluessel = NEW.quelle;
            IF q.mandantenquelle THEN
                IF NOT NEW.nutzungsrecht_bestaetigt THEN
                    RAISE EXCEPTION 'Katalogquelle %: Nutzungsrecht des Mandanten nicht bestaetigt', NEW.quelle
                        USING ERRCODE = 'check_violation';
                END IF;
            ELSIF q.kommerziell <> 'ja' OR q.speicherung <> 'ja' THEN
                RAISE EXCEPTION 'Katalogquelle %: Rechte nicht geklaert (kommerziell %, Speicherung %)',
                    NEW.quelle, q.kommerziell, q.speicherung USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        DELETE FROM domain_shared.katalog_quellen WHERE schluessel IN ('bsa_sortenzulassung', 'bsa_sortenschutz');
        ALTER TABLE domain_shared.katalog_quellen
            DROP COLUMN datenlizenz_kennung, DROP COLUMN veraenderung, DROP COLUMN verarbeitung,
            DROP COLUMN abruf_automatisiert, DROP COLUMN rechtestatus;
    """)
