"""Datenquellen- und Lizenzregister, Importlaeufe und Katalogeintraege (ADR artikelvarianten-katalogquellen-20261215, K1).

Nutzerentscheidung 15.12.2026 (Plan-Paket 2.4): Externe Katalogdaten sind Referenzdaten, nie automatisch
Handelsartikel. Fehlende Datenrechte sperren nur die produktive Freischaltung einer Quelle, nicht die Entwicklung.

* ``domain_shared.katalog_quellen`` (global): je Quelle Zugriff, Lizenz, kommerzielle Nutzung, Speicherung,
  Weitergabe, Pflicht-Quellenangabe und Rechtsklaerung. Die Rechtelage ist fuer alle Mandanten dieselbe.
* ``domain_shared.katalog_quellen_freigaben``: Freischaltung je Mandant. Ein Trigger laesst sie nur zu, wenn die
  Quelle kommerziell nutzbar UND speicherbar ist - oder, bei einer Mandantenquelle (Hersteller-/Lieferantenliste),
  wenn der Mandant sein Nutzungsrecht aus der Lieferbeziehung bestaetigt.
* ``domain_shared.katalog_importlaeufe``: je Lauf Stand der Quelle, SHA-256 der Rohdaten und Zaehler. Ein echter
  (nicht synthetischer) Lauf setzt eine aktive Freischaltung voraus - ebenfalls per Trigger.
* ``domain_shared.katalog_eintraege``: die normalisierten Referenzsaetze je Mandant, Quelle, Typ und externer ID.

Die Registerzeilen geben die am 15.12.2026 gelesene Rechtelage wieder (Tabelle in der ADR).

Revision ID: katalog_register_20261215
Revises: funktionale_gruppen_20261215
"""
from __future__ import annotations

from alembic import op

revision = "katalog_register_20261215"
down_revision = "funktionale_gruppen_20261215"
branch_labels = None
depends_on = None

_RECHT = "('ja', 'nein', 'ungeklaert')"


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


_QUELLEN = [
    # schluessel, bezeichnung, anbieter, zugriffsart, fundstelle, lizenz, lizenz_fundstelle,
    # kommerziell, speicherung, weitergabe, quellenangabe, mandantenquelle, rechtsklaerung
    ("bvl_psm", "Pflanzenschutzmittel-Zulassungen (PSM-API)",
     "Bundesamt fuer Verbraucherschutz und Lebensmittelsicherheit (BVL)", "api", "https://psm-api.bvl.bund.de/",
     "Nutzungsbedingungen fuer die PSM-API Version 1.0 vom 21.03.2024: Nutzung fuer jeden kommerziellen oder "
     "nichtkommerziellen Zweck, unentgeltlich nach Paragraf 10 Datennutzungsgesetz; Datenvorhaltung empfohlen.",
     "https://www.bvl.bund.de/infopsm", "ja", "ja", "ja",
     "BUNDESAMT FUER VERBRAUCHERSCHUTZ UND LEBENSMITTELSICHERHEIT (BVL) {jahr}: https://psm-api.bvl.bund.de/, {stand}",
     False, "Nutzungsbedingungen PSM-API v1.0 (21.03.2024) gelesen; Quellenangabe bei Veroeffentlichung fuer Dritte."),
    ("stv_vertragssorten", "Vertragssortenliste (Lizenz- und Nachbaugebuehren)",
     "Saatgut-Treuhandverwaltungs GmbH (STV)", "web",
     "https://www.stv-bonn.de/inhalt/nachbauerklaerung/vertragssortenliste",
     "Keine Lizenz- oder Nutzungsangabe auf der Website (Impressum nur Haftungsausschluss).", None,
     "ungeklaert", "ungeklaert", "ungeklaert", None, False, "Anfrage bei der STV offen."),
    ("bsa_sorten", "Beschreibende Sortenliste und Sorteninformationen", "Bundessortenamt", "datei",
     "https://www.bundessortenamt.de/bsa/sorten/beschreibende-sortenlisten",
     "Impressum: Weiterverwendung bedarf, soweit nicht anders vermerkt, der vorherigen Zustimmung des Urhebers.",
     "https://www.bundessortenamt.de/bsa/impressum", "nein", "nein", "nein", None, False,
     "Zustimmung des Bundessortenamts einholen."),
    ("eu_sorten", "Gemeinsame Sortenkataloge (Plant Variety Portal)", "Europaeische Kommission", "datei",
     "https://ec.europa.eu/food/plant-variety-portal/",
     "CC BY 4.0 nach Kommissionsbeschluss 2011/833/EU, sofern nicht anders angegeben; Drittrechte ausgenommen.",
     "https://commission.europa.eu/legal-notice_en", "ungeklaert", "ja", "ungeklaert",
     "Quelle: Europaeische Kommission, Plant Variety Portal (CC BY 4.0), {stand}", False,
     "Drittrechte der nationalen Behoerden je Datensatz ungeklaert."),
    ("lwk_sortenempfehlung", "Sortenempfehlungen der Landessortenversuche", "Landwirtschaftskammern", "web",
     "https://www.landwirtschaftskammer.de/lsv/",
     "Impressum LWK NRW: Verwendung ohne ausdrueckliche Zustimmung des Autors nicht gestattet.",
     "https://www.landwirtschaftskammer.de/impressum.htm", "nein", "nein", "nein", None, False,
     "Zustimmung der jeweiligen Kammer einholen."),
    ("hersteller_liste", "Downloadlisten der Hersteller (Saatgut, Pflanzenschutz)", "Hersteller", "datei",
     "je Hersteller",
     "Website-Bedingungen erlauben meist nur persoenliche, nicht kommerzielle Nutzung; Recht aus der "
     "Lieferbeziehung des Mandanten.", None, "ungeklaert", "ungeklaert", "nein", None, True,
     "Nur Upload durch den Mandanten mit bestaetigtem Nutzungsrecht."),
    ("lieferant_preisliste", "Preis- und Artikellisten der Lieferanten", "Lieferanten", "datei", "je Lieferant",
     "Recht aus der Lieferbeziehung des Mandanten.", None, "ungeklaert", "ungeklaert", "nein", None, True,
     "Nur Upload durch den Mandanten mit bestaetigtem Nutzungsrecht."),
    ("gs1_gdsn", "Produktstammdaten (GS1/GDSN)", "GS1 Germany", "api", "https://www.gs1-germany.de/",
     "Lizenzpflichtiger Mitgliedszugang.", None, "nein", "nein", "nein", None, False,
     "Optionaler Konnektor; erst mit Lizenz."),
]


def _literal(wert: object) -> str:
    if wert is None:
        return "NULL"
    if isinstance(wert, bool):
        return "true" if wert else "false"
    return "'" + str(wert).replace("'", "''") + "'"


def upgrade() -> None:
    werte = ",\n            ".join("(" + ", ".join(_literal(w) for w in zeile) + ", DATE '2026-12-15')"
                                    for zeile in _QUELLEN)
    op.execute(f"""
        CREATE TABLE domain_shared.katalog_quellen (
            schluessel varchar(40) PRIMARY KEY
                CONSTRAINT ck_katalog_quellen_schluessel CHECK (schluessel ~ '^[a-z][a-z0-9_]*$'),
            bezeichnung varchar(160) NOT NULL,
            anbieter varchar(160) NOT NULL,
            zugriffsart varchar(10) NOT NULL CONSTRAINT ck_katalog_quellen_zugriff
                CHECK (zugriffsart IN ('api', 'datei', 'web')),
            fundstelle text NOT NULL,
            lizenz text NOT NULL,
            lizenz_fundstelle text,
            kommerziell varchar(10) NOT NULL CONSTRAINT ck_katalog_quellen_kommerziell CHECK (kommerziell IN {_RECHT}),
            speicherung varchar(10) NOT NULL CONSTRAINT ck_katalog_quellen_speicherung CHECK (speicherung IN {_RECHT}),
            weitergabe varchar(10) NOT NULL CONSTRAINT ck_katalog_quellen_weitergabe CHECK (weitergabe IN {_RECHT}),
            quellenangabe text,
            mandantenquelle boolean NOT NULL DEFAULT false,
            rechtsklaerung text,
            geprueft_am date NOT NULL,
            aktualisiert_am timestamptz NOT NULL DEFAULT now()
        );
        COMMENT ON TABLE domain_shared.katalog_quellen IS
            'Datenquellen- und Lizenzregister (ADR artikelvarianten-katalogquellen-20261215, K1); global, '
            'die Rechtelage gilt fuer alle Mandanten. 15.12.2026.';
        INSERT INTO domain_shared.katalog_quellen (schluessel, bezeichnung, anbieter, zugriffsart, fundstelle, lizenz,
            lizenz_fundstelle, kommerziell, speicherung, weitergabe, quellenangabe, mandantenquelle, rechtsklaerung,
            geprueft_am)
        VALUES
            {werte};

        CREATE TABLE domain_shared.katalog_quellen_freigaben (
            tenant_id varchar(64) NOT NULL,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            aktiv boolean NOT NULL DEFAULT true,
            nutzungsrecht_bestaetigt boolean NOT NULL DEFAULT false,
            bemerkung text,
            freigegeben_von varchar(120) NOT NULL,
            freigegeben_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_katalog_quellen_freigaben PRIMARY KEY (tenant_id, quelle)
        );
        COMMENT ON TABLE domain_shared.katalog_quellen_freigaben IS
            'Produktive Freischaltung einer Katalogquelle je Mandant; nur bei geklaerten Rechten (Trigger). 15.12.2026.';
        {_rls("domain_shared.katalog_quellen_freigaben")}

        CREATE FUNCTION domain_shared.katalog_freigabe_pruefen() RETURNS trigger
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
        CREATE TRIGGER tr_katalog_freigabe_pruefen BEFORE INSERT OR UPDATE ON domain_shared.katalog_quellen_freigaben
            FOR EACH ROW EXECUTE FUNCTION domain_shared.katalog_freigabe_pruefen();

        CREATE TABLE domain_shared.katalog_importlaeufe (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            synthetisch boolean NOT NULL DEFAULT false,
            status varchar(10) NOT NULL DEFAULT 'laufend'
                CONSTRAINT ck_katalog_importlaeufe_status CHECK (status IN ('laufend', 'fertig', 'fehler')),
            quelle_stand varchar(80),
            pruefsumme char(64) CONSTRAINT ck_katalog_importlaeufe_pruefsumme CHECK (pruefsumme ~ '^[0-9a-f]{{64}}$'),
            anzahl_neu integer NOT NULL DEFAULT 0 CHECK (anzahl_neu >= 0),
            anzahl_geaendert integer NOT NULL DEFAULT 0 CHECK (anzahl_geaendert >= 0),
            anzahl_unveraendert integer NOT NULL DEFAULT 0 CHECK (anzahl_unveraendert >= 0),
            anzahl_entfallen integer NOT NULL DEFAULT 0 CHECK (anzahl_entfallen >= 0),
            fehler text,
            gestartet_von varchar(120) NOT NULL,
            gestartet_am timestamptz NOT NULL DEFAULT clock_timestamp(),
            beendet_am timestamptz,
            CONSTRAINT uq_katalog_importlaeufe_bezug UNIQUE (id, tenant_id),
            CONSTRAINT ck_katalog_importlaeufe_fertig CHECK (status <> 'fertig' OR (pruefsumme IS NOT NULL AND beendet_am IS NOT NULL))
        );
        CREATE INDEX ix_katalog_importlaeufe_quelle ON domain_shared.katalog_importlaeufe (tenant_id, quelle, gestartet_am DESC);
        COMMENT ON TABLE domain_shared.katalog_importlaeufe IS
            'Protokollierte Katalogimporte mit SHA-256 der Rohdaten; echter Lauf nur mit aktiver Freischaltung. 15.12.2026.';
        {_rls("domain_shared.katalog_importlaeufe")}

        CREATE FUNCTION domain_shared.katalog_importlauf_pruefen() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT NEW.synthetisch AND NOT EXISTS (
                SELECT 1 FROM domain_shared.katalog_quellen_freigaben f
                WHERE f.tenant_id = NEW.tenant_id AND f.quelle = NEW.quelle AND f.aktiv
            ) THEN
                RAISE EXCEPTION 'Katalogquelle % fuer Mandant % nicht freigeschaltet', NEW.quelle, NEW.tenant_id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER tr_katalog_importlauf_pruefen BEFORE INSERT ON domain_shared.katalog_importlaeufe
            FOR EACH ROW EXECUTE FUNCTION domain_shared.katalog_importlauf_pruefen();

        CREATE TABLE domain_shared.katalog_eintraege (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            quelle varchar(40) NOT NULL REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            eintragstyp varchar(20) NOT NULL CONSTRAINT ck_katalog_eintraege_typ
                CHECK (eintragstyp IN ('psm_mittel', 'sorte', 'produkt', 'preis')),
            externe_id varchar(80) NOT NULL CONSTRAINT ck_katalog_eintraege_externe_id
                CHECK (length(btrim(externe_id)) > 0),
            bezeichnung varchar(255) NOT NULL,
            daten jsonb NOT NULL CONSTRAINT ck_katalog_eintraege_daten CHECK (jsonb_typeof(daten) = 'object'),
            pruefsumme char(64) NOT NULL CONSTRAINT ck_katalog_eintraege_pruefsumme CHECK (pruefsumme ~ '^[0-9a-f]{{64}}$'),
            gueltig_bis date,
            status varchar(12) NOT NULL CONSTRAINT ck_katalog_eintraege_status
                CHECK (status IN ('aktiv', 'abgelaufen', 'widerrufen', 'entfallen')),
            synthetisch boolean NOT NULL DEFAULT false,
            erster_lauf_id varchar(36) NOT NULL,
            letzter_lauf_id varchar(36) NOT NULL,
            aktualisiert_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_katalog_eintraege UNIQUE (tenant_id, quelle, eintragstyp, externe_id),
            CONSTRAINT fk_katalog_eintraege_erster_lauf FOREIGN KEY (erster_lauf_id, tenant_id)
                REFERENCES domain_shared.katalog_importlaeufe (id, tenant_id) ON DELETE RESTRICT,
            CONSTRAINT fk_katalog_eintraege_letzter_lauf FOREIGN KEY (letzter_lauf_id, tenant_id)
                REFERENCES domain_shared.katalog_importlaeufe (id, tenant_id) ON DELETE RESTRICT
        );
        CREATE INDEX ix_katalog_eintraege_suche ON domain_shared.katalog_eintraege (tenant_id, quelle, status);
        CREATE INDEX ix_katalog_eintraege_letzter_lauf ON domain_shared.katalog_eintraege (letzter_lauf_id, tenant_id);
        CREATE INDEX ix_katalog_eintraege_erster_lauf ON domain_shared.katalog_eintraege (erster_lauf_id, tenant_id);
        COMMENT ON TABLE domain_shared.katalog_eintraege IS
            'Externe Referenzdaten je Mandant und Quelle; nicht bebuchbar, nie automatisch Handelsartikel. 15.12.2026.';
        {_rls("domain_shared.katalog_eintraege")}
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_shared.katalog_eintraege")
    op.execute("DROP TABLE domain_shared.katalog_importlaeufe")
    op.execute("DROP FUNCTION domain_shared.katalog_importlauf_pruefen()")
    op.execute("DROP TABLE domain_shared.katalog_quellen_freigaben")
    op.execute("DROP FUNCTION domain_shared.katalog_freigabe_pruefen()")
    op.execute("DROP TABLE domain_shared.katalog_quellen")
