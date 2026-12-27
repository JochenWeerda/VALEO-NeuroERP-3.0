"""Unterlagen fuer das Kundenportal: Zertifikate, Merkblaetter und Rundschreiben des Mandanten, dazu die Freigabe von
Unterlagen der Kundenakte ins Portal (Auftrag 27.12.2026: Downloads wie im Downloadcenter des Landhandels -
QS-, REDcert- und VLOG-Zertifikate, Qualitaetsstandards zur Ernte, Verbandsmerkblatt).

``domain_portal.mandant_unterlagen`` haelt PDF-Unterlagen, die allen Kunden des Mandanten im Portal zustehen. Wie
``domain_crm.kunden_unterlagen`` (kunden_unterlagen_20261224):

* Inhalt, Pruefsumme, Groesse, Name, Art und Angaben zur Unterlage aendert keine Aktualisierung (Trigger); eine
  neue Fassung ist eine neue Zeile. Aenderbar ist allein das Zurueckziehen, und das nur einmal
  (``zurueckgezogen_am``/``_von``/``_grund`` gemeinsam).
* Zurueckziehen blendet im Portal aus, statt zu loeschen: was ein Kunde zu welcher Zeit gesehen hat, bleibt belegbar.
* Ein Zertifikat traegt System, Nummer und Gueltigkeit (gueltig_bis ab gueltig_von); Merkblaetter und Rundschreiben
  koennen einem Erntejahr zugeordnet sein.

``domain_crm.kunden_unterlagen`` bekommt die Freigabe ins Portal: ``portal_sichtbar`` mit ``portal_freigabe_von``/
``_am`` (wer hat wann freigegeben oder zurueckgenommen). Bis heute lieferte ``/portal/dokumente`` bewusst nichts
(TENANT-DOC-001): keine Unterlage war einem Kunden gesichert zugeordnet. Die Kundenakte ist es.

Revision ID: portal_unterlagen_20261227
Revises: pos_kassenbewegung_lfd_20261227
"""
from __future__ import annotations

from alembic import op

revision = "portal_unterlagen_20261227"
down_revision = "pos_kassenbewegung_lfd_20261227"
branch_labels = None
depends_on = None

# Als Literal (kein f-String): vor_push liest die Tabellennamen statisch aus dem DDL.


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_portal.mandant_unterlagen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            art varchar(20) NOT NULL CONSTRAINT ck_mandant_unterlagen_art CHECK (art IN ('zertifikat', 'merkblatt', 'rundschreiben')),
            bezeichnung varchar(200) NOT NULL CONSTRAINT ck_mandant_unterlagen_bezeichnung
                CHECK (length(btrim(bezeichnung)) > 0),
            system varchar(80),
            nummer varchar(80),
            aussteller varchar(200),
            gueltig_von date,
            gueltig_bis date,
            erntejahr smallint CONSTRAINT ck_mandant_unterlagen_erntejahr CHECK (erntejahr BETWEEN 2000 AND 2100),
            dateiname varchar(255) NOT NULL CONSTRAINT ck_mandant_unterlagen_dateiname
                CHECK (dateiname ~* '^[^/\\\\]+\\.pdf$'),
            inhalt bytea NOT NULL,
            groesse integer NOT NULL,
            sha256 char(64) NOT NULL,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            zurueckgezogen_am timestamptz,
            zurueckgezogen_von varchar(120),
            zurueckgezogen_grund varchar(300),
            CONSTRAINT ck_mandant_unterlagen_groesse CHECK (groesse = octet_length(inhalt)
                                                            AND groesse BETWEEN 5 AND 10485760),
            CONSTRAINT ck_mandant_unterlagen_pdf CHECK (substring(inhalt FROM 1 FOR 5) = '\\x255044462d'::bytea),
            CONSTRAINT ck_mandant_unterlagen_sha256 CHECK (sha256 = encode(sha256(inhalt), 'hex')),
            CONSTRAINT ck_mandant_unterlagen_gueltigkeit CHECK (
                gueltig_bis IS NULL OR gueltig_von IS NULL OR gueltig_bis >= gueltig_von),
            CONSTRAINT ck_mandant_unterlagen_zertifikat CHECK (
                art <> 'zertifikat' OR (length(btrim(coalesce(system, ''))) > 0 AND gueltig_bis IS NOT NULL)),
            CONSTRAINT ck_mandant_unterlagen_zurueckgezogen CHECK (
                (zurueckgezogen_am IS NULL AND zurueckgezogen_von IS NULL AND zurueckgezogen_grund IS NULL)
                OR (zurueckgezogen_am IS NOT NULL AND zurueckgezogen_von IS NOT NULL
                    AND length(btrim(coalesce(zurueckgezogen_grund, ''))) > 0))
        );
        CREATE UNIQUE INDEX uq_mandant_unterlagen_aktiv ON domain_portal.mandant_unterlagen (tenant_id, sha256)
            WHERE zurueckgezogen_am IS NULL;
        CREATE INDEX ix_mandant_unterlagen_mandant ON domain_portal.mandant_unterlagen (tenant_id, art);
        COMMENT ON TABLE domain_portal.mandant_unterlagen IS
            'PDF-Unterlagen des Mandanten fuer alle Kunden im Portal (Zertifikate, Merkblaetter, Rundschreiben); '
            'unveraendert gespeichert, Zurueckziehen blendet aus. 27.12.2026.';

        CREATE FUNCTION domain_portal.mandant_unterlage_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.inhalt, NEW.sha256, NEW.groesse, NEW.dateiname, NEW.bezeichnung, NEW.art, NEW.system,
                NEW.nummer, NEW.aussteller, NEW.gueltig_von, NEW.gueltig_bis, NEW.erntejahr, NEW.tenant_id,
                NEW.angelegt_von, NEW.angelegt_am)
               IS DISTINCT FROM
               (OLD.inhalt, OLD.sha256, OLD.groesse, OLD.dateiname, OLD.bezeichnung, OLD.art, OLD.system,
                OLD.nummer, OLD.aussteller, OLD.gueltig_von, OLD.gueltig_bis, OLD.erntejahr, OLD.tenant_id,
                OLD.angelegt_von, OLD.angelegt_am) THEN
                RAISE EXCEPTION 'Portalunterlage % ist unveraenderlich - neue Fassung ablegen.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            IF OLD.zurueckgezogen_am IS NOT NULL THEN
                RAISE EXCEPTION 'Portalunterlage % ist bereits zurueckgezogen.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_mandant_unterlage_unveraendert BEFORE UPDATE ON domain_portal.mandant_unterlagen
            FOR EACH ROW EXECUTE FUNCTION domain_portal.mandant_unterlage_unveraendert();

        ALTER TABLE domain_portal.mandant_unterlagen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_portal.mandant_unterlagen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_portal.mandant_unterlagen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_portal.mandant_unterlagen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_portal.mandant_unterlagen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        ALTER TABLE domain_crm.kunden_unterlagen
            ADD COLUMN portal_sichtbar boolean NOT NULL DEFAULT false,
            ADD COLUMN portal_freigabe_von varchar(120),
            ADD COLUMN portal_freigabe_am timestamptz,
            ADD CONSTRAINT ck_kunden_unterlagen_portal CHECK (
                (portal_freigabe_am IS NULL) = (portal_freigabe_von IS NULL)
                AND (NOT portal_sichtbar OR portal_freigabe_am IS NOT NULL));
        COMMENT ON COLUMN domain_crm.kunden_unterlagen.portal_sichtbar IS
            'Im Kundenportal sichtbar (freigegeben vom Innendienst, portal_freigabe_von/_am). 27.12.2026.';
    """)


def downgrade() -> None:
    # Zurueck nur ohne Portalunterlagen: die Dateien gibt es sonst nirgends.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_portal.mandant_unterlagen) THEN
                RAISE EXCEPTION 'Portalunterlagen vorhanden - Downgrade wuerde sie loeschen.';
            END IF;
        END $$;
        ALTER TABLE domain_crm.kunden_unterlagen DROP CONSTRAINT ck_kunden_unterlagen_portal,
            DROP COLUMN portal_freigabe_am, DROP COLUMN portal_freigabe_von, DROP COLUMN portal_sichtbar;
        DROP TABLE domain_portal.mandant_unterlagen;
        DROP FUNCTION domain_portal.mandant_unterlage_unveraendert();
    """)
