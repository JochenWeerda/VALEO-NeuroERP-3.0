"""Kundenerklaerungen: Erklaerungsarten je Mandant und die abgegebenen Erklaerungen je Kunde (Auftrag 27.12.2026).

Vorbild sind die Erfassungs- und Erklaerungsschreiben eines Landhandels: Selbsterklaerung nachhaltige Biomasse
(REDcert) je Erntejahr, Angaben zur Umsatzbesteuerung (ohne sie keine ordnungsgemaesse Gutschrift), Erklaerung zum
angelieferten Erntegut (Sortenschutz) und Qualitaetsvereinbarung. Entscheidung des Nutzers 27.12.2026:

* Rueckgabe beides: elektronisch im Portal bestaetigen oder den Vordruck unterschrieben als Scan bzw. auf Papier
  abgeben, der Innendienst erfasst den Eingang.
* Fehlende Erklaerung je Art einstellbar: ``hinweis`` (Hinweis an Annahme und Abrechnung) oder ``sperre`` (die
  endgueltige Abrechnung mit Gutschrift wird verweigert). Standard wie in den Schreiben: Biomasse und Umsatzsteuer
  sperren, Sortenschutz und Qualitaet weisen hin.

``domain_portal.erklaerungsarten`` - eine Zeile je Fassung. Wortlaut, Vordrucktyp, Gueltigkeit und Wirkung aendert
keine Aktualisierung; eine neue Fassung loest die alte ab (``abgeloest_am``/``_von`` einmal). ``erneut_einholen``
sagt, ob Erklaerungen frueherer Fassungen weiter gelten. Den Wortlaut stellt der Mandant (eigene Schreiben), das
System liefert nur die Felder je Vordrucktyp.

``domain_portal.kundenerklaerungen`` - die abgegebene Erklaerung mit Fassung, Pruefsumme des bestaetigten
Wortlauts, Angaben, Eingangsweg, Unterzeichner und beim Scan der Datei. Unveraenderlich bis auf den einmaligen
Widerruf (``widerrufen_am``/``_von``/``_grund``).

Revision ID: kundenerklaerungen_20261227
Revises: portal_unterlagen_20261227
"""
from __future__ import annotations

from alembic import op

revision = "kundenerklaerungen_20261227"
down_revision = "portal_unterlagen_20261227"
branch_labels = None
depends_on = None

# Als Literal (kein f-String): vor_push liest die Tabellennamen statisch aus dem DDL.


def upgrade() -> None:
    op.execute(r"""
        CREATE TABLE domain_portal.erklaerungsarten (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            schluessel varchar(60) NOT NULL CONSTRAINT ck_erklaerungsarten_schluessel
                CHECK (schluessel ~ '^[a-z][a-z0-9_]{1,59}$'),
            fassung integer NOT NULL CONSTRAINT ck_erklaerungsarten_fassung CHECK (fassung >= 1),
            bezeichnung varchar(200) NOT NULL CONSTRAINT ck_erklaerungsarten_bezeichnung
                CHECK (length(btrim(bezeichnung)) > 0),
            vordruck varchar(20) NOT NULL CONSTRAINT ck_erklaerungsarten_vordruck CHECK (vordruck IN ('biomasse', 'umsatzsteuer', 'sortenschutz', 'qualitaet', 'allgemein')),
            wortlaut text NOT NULL CONSTRAINT ck_erklaerungsarten_wortlaut
                CHECK (length(btrim(wortlaut)) >= 20 AND length(wortlaut) <= 20000),
            wortlaut_sha256 char(64) NOT NULL,
            gueltigkeit varchar(20) NOT NULL CONSTRAINT ck_erklaerungsarten_gueltigkeit
                CHECK (gueltigkeit IN ('bis_widerruf', 'erntejahr')),
            wirkung varchar(10) NOT NULL CONSTRAINT ck_erklaerungsarten_wirkung CHECK (wirkung IN ('hinweis', 'sperre')),
            erneut_einholen boolean NOT NULL DEFAULT false,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            abgeloest_am timestamptz,
            abgeloest_von varchar(120),
            CONSTRAINT uq_erklaerungsarten_fassung UNIQUE (tenant_id, schluessel, fassung),
            CONSTRAINT ck_erklaerungsarten_wortlaut_sha256 CHECK (
                wortlaut_sha256 = encode(sha256(convert_to(wortlaut, 'UTF8')), 'hex')),
            CONSTRAINT ck_erklaerungsarten_abgeloest CHECK ((abgeloest_am IS NULL) = (abgeloest_von IS NULL))
        );
        CREATE UNIQUE INDEX uq_erklaerungsarten_aktiv ON domain_portal.erklaerungsarten (tenant_id, schluessel)
            WHERE abgeloest_am IS NULL;
        COMMENT ON TABLE domain_portal.erklaerungsarten IS
            'Erklaerungsarten je Mandant, eine Zeile je Fassung (Wortlaut des Mandanten, Vordrucktyp, Gueltigkeit, '
            'Wirkung hinweis/sperre); neue Fassung loest ab. 27.12.2026.';

        CREATE FUNCTION domain_portal.erklaerungsart_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.tenant_id, NEW.schluessel, NEW.fassung, NEW.bezeichnung, NEW.vordruck, NEW.wortlaut,
                NEW.wortlaut_sha256, NEW.gueltigkeit, NEW.wirkung, NEW.erneut_einholen, NEW.angelegt_von,
                NEW.angelegt_am)
               IS DISTINCT FROM
               (OLD.tenant_id, OLD.schluessel, OLD.fassung, OLD.bezeichnung, OLD.vordruck, OLD.wortlaut,
                OLD.wortlaut_sha256, OLD.gueltigkeit, OLD.wirkung, OLD.erneut_einholen, OLD.angelegt_von,
                OLD.angelegt_am) THEN
                RAISE EXCEPTION 'Erklaerungsart % ist unveraenderlich - neue Fassung anlegen.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            IF OLD.abgeloest_am IS NOT NULL THEN
                RAISE EXCEPTION 'Erklaerungsart % ist bereits abgeloest.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_erklaerungsart_unveraendert BEFORE UPDATE ON domain_portal.erklaerungsarten
            FOR EACH ROW EXECUTE FUNCTION domain_portal.erklaerungsart_unveraendert();
        
        ALTER TABLE domain_portal.erklaerungsarten ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_portal.erklaerungsarten FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_portal.erklaerungsarten FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_portal.erklaerungsarten FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_portal.erklaerungsarten FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    

        CREATE TABLE domain_portal.kundenerklaerungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            customer_id varchar(255) NOT NULL,
            art_id varchar(36) NOT NULL REFERENCES domain_portal.erklaerungsarten (id),
            schluessel varchar(60) NOT NULL,
            fassung integer NOT NULL,
            wortlaut_sha256 char(64) NOT NULL,
            erntejahr smallint CONSTRAINT ck_kundenerklaerungen_erntejahr CHECK (erntejahr BETWEEN 2000 AND 2100),
            angaben jsonb NOT NULL DEFAULT '{}'::jsonb CONSTRAINT ck_kundenerklaerungen_angaben
                CHECK (jsonb_typeof(angaben) = 'object'),
            eingang varchar(10) NOT NULL CONSTRAINT ck_kundenerklaerungen_eingang CHECK (eingang IN ('portal', 'scan', 'papier')),
            unterzeichner varchar(200) NOT NULL CONSTRAINT ck_kundenerklaerungen_unterzeichner
                CHECK (length(btrim(unterzeichner)) > 0),
            erklaert_am date NOT NULL,
            erfasst_von varchar(120) NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            scan bytea,
            scan_dateiname varchar(255),
            scan_sha256 char(64),
            widerrufen_am timestamptz,
            widerrufen_von varchar(120),
            widerrufen_grund varchar(300),
            CONSTRAINT ck_kundenerklaerungen_scan CHECK (
                (eingang = 'scan') = (scan IS NOT NULL)
                AND (scan IS NULL) = (scan_sha256 IS NULL) AND (scan IS NULL) = (scan_dateiname IS NULL)),
            CONSTRAINT ck_kundenerklaerungen_scan_pdf CHECK (
                scan IS NULL OR (substring(scan FROM 1 FOR 5) = '\x255044462d'::bytea
                                 AND octet_length(scan) <= 10485760
                                 AND scan_sha256 = encode(sha256(scan), 'hex'))),
            CONSTRAINT ck_kundenerklaerungen_widerruf CHECK (
                (widerrufen_am IS NULL AND widerrufen_von IS NULL AND widerrufen_grund IS NULL)
                OR (widerrufen_am IS NOT NULL AND widerrufen_von IS NOT NULL
                    AND length(btrim(coalesce(widerrufen_grund, ''))) > 0))
        );
        CREATE INDEX ix_kundenerklaerungen_kunde ON domain_portal.kundenerklaerungen (tenant_id, customer_id, schluessel);
        COMMENT ON TABLE domain_portal.kundenerklaerungen IS
            'Abgegebene Kundenerklaerungen (Portal, Scan, Papier) mit Fassung und Pruefsumme des Wortlauts; '
            'unveraenderlich bis auf den Widerruf. 27.12.2026.';

        CREATE FUNCTION domain_portal.kundenerklaerung_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.tenant_id, NEW.customer_id, NEW.art_id, NEW.schluessel, NEW.fassung, NEW.wortlaut_sha256,
                NEW.erntejahr, NEW.angaben, NEW.eingang, NEW.unterzeichner, NEW.erklaert_am, NEW.erfasst_von,
                NEW.erfasst_am, NEW.scan, NEW.scan_dateiname, NEW.scan_sha256)
               IS DISTINCT FROM
               (OLD.tenant_id, OLD.customer_id, OLD.art_id, OLD.schluessel, OLD.fassung, OLD.wortlaut_sha256,
                OLD.erntejahr, OLD.angaben, OLD.eingang, OLD.unterzeichner, OLD.erklaert_am, OLD.erfasst_von,
                OLD.erfasst_am, OLD.scan, OLD.scan_dateiname, OLD.scan_sha256) THEN
                RAISE EXCEPTION 'Kundenerklaerung % ist unveraenderlich - widerrufen und neu abgeben.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            IF OLD.widerrufen_am IS NOT NULL THEN
                RAISE EXCEPTION 'Kundenerklaerung % ist bereits widerrufen.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_kundenerklaerung_unveraendert BEFORE UPDATE ON domain_portal.kundenerklaerungen
            FOR EACH ROW EXECUTE FUNCTION domain_portal.kundenerklaerung_unveraendert();
        CREATE FUNCTION domain_portal.kundenerklaerung_nicht_loeschen() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Kundenerklaerungen werden widerrufen, nicht geloescht.' USING ERRCODE = 'check_violation';
        END;
        $$;
        CREATE TRIGGER trg_kundenerklaerung_nicht_loeschen BEFORE DELETE ON domain_portal.kundenerklaerungen
            FOR EACH ROW EXECUTE FUNCTION domain_portal.kundenerklaerung_nicht_loeschen();
        
        ALTER TABLE domain_portal.kundenerklaerungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_portal.kundenerklaerungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_portal.kundenerklaerungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_portal.kundenerklaerungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_portal.kundenerklaerungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_portal.kundenerklaerungen)
               OR EXISTS (SELECT 1 FROM domain_portal.erklaerungsarten) THEN
                RAISE EXCEPTION 'Erklaerungen vorhanden - Downgrade wuerde Nachweise loeschen.';
            END IF;
        END $$;
        DROP TABLE domain_portal.kundenerklaerungen;
        DROP FUNCTION domain_portal.kundenerklaerung_unveraendert();
        DROP FUNCTION domain_portal.kundenerklaerung_nicht_loeschen();
        DROP TABLE domain_portal.erklaerungsarten;
        DROP FUNCTION domain_portal.erklaerungsart_unveraendert();
    """)
