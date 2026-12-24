"""Unterlagen in der Kundenakte (M4 CRM-Paritaet "Unterlagen ablegen, ansehen und entfernen", 24.12.2026).

``domain_crm.kunden_unterlagen`` haelt PDF-Unterlagen eines Kunden (Vertraege, Nachweise, Schriftverkehr) unveraendert
in der Datenbank - wie die Pflichtdokumente der Artikel (artikel_pflichtdokumente_20261217):

* ``sha256`` entspricht der Pruefsumme des Inhalts, ``groesse`` seiner Laenge; nur PDF bis 10 MB (Datenbankregeln).
* Inhalt, Pruefsumme, Name, Art, Kunde und Herkunft aendert keine Aktualisierung (Trigger). Aenderbar ist allein das
  Entfernen, und das nur einmal: ``entfernt_am``/``entfernt_von``/``entfernt_grund`` gemeinsam, danach endgueltig.
* Entfernen blendet aus, statt zu loeschen: Geschaeftsbriefe und Vertraege sind aufbewahrungspflichtig
  (Paragraf 147 AO, Paragraf 257 HGB). Eine Loeschung nach Art. 17 DSGVO laeuft ueber den Loeschprozess, nicht hier.
* Dieselbe Datei liegt je Kunde nur einmal aktiv (Teilindex auf ``sha256``).

Revision ID: kunden_unterlagen_20261224
Revises: ustva_berichtigungskette_20261223
"""
from __future__ import annotations

from alembic import op

revision = "kunden_unterlagen_20261224"
down_revision = "ustva_berichtigungskette_20261223"
branch_labels = None
depends_on = None

ARTEN = ("vertrag", "nachweis", "schriftverkehr", "sonstiges")
_ARTEN_SQL = "(" + ", ".join(f"'{a}'" for a in ARTEN) + ")"


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_crm.kunden_unterlagen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            customer_id varchar NOT NULL,
            art varchar(20) NOT NULL CONSTRAINT ck_kunden_unterlagen_art CHECK (art IN {_ARTEN_SQL}),
            bezeichnung varchar(200) NOT NULL CONSTRAINT ck_kunden_unterlagen_bezeichnung
                CHECK (length(btrim(bezeichnung)) > 0),
            dateiname varchar(255) NOT NULL CONSTRAINT ck_kunden_unterlagen_dateiname
                CHECK (dateiname ~* '^[^/\\\\]+\\.pdf$'),
            inhalt bytea NOT NULL,
            groesse integer NOT NULL,
            sha256 char(64) NOT NULL,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            entfernt_am timestamptz,
            entfernt_von varchar(120),
            entfernt_grund varchar(300),
            CONSTRAINT ck_kunden_unterlagen_groesse CHECK (groesse = octet_length(inhalt)
                                                           AND groesse BETWEEN 5 AND 10485760),
            CONSTRAINT ck_kunden_unterlagen_pdf CHECK (substring(inhalt FROM 1 FOR 5) = '\\x255044462d'::bytea),
            CONSTRAINT ck_kunden_unterlagen_sha256 CHECK (sha256 = encode(sha256(inhalt), 'hex')),
            CONSTRAINT ck_kunden_unterlagen_entfernt CHECK (
                (entfernt_am IS NULL AND entfernt_von IS NULL AND entfernt_grund IS NULL)
                OR (entfernt_am IS NOT NULL AND entfernt_von IS NOT NULL
                    AND length(btrim(coalesce(entfernt_grund, ''))) > 0)),
            CONSTRAINT fk_kunden_unterlagen_kunde FOREIGN KEY (customer_id, tenant_id)
                REFERENCES domain_crm.customers (id, tenant_id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX uq_kunden_unterlagen_aktiv ON domain_crm.kunden_unterlagen
            (tenant_id, customer_id, sha256) WHERE entfernt_am IS NULL;
        CREATE INDEX ix_kunden_unterlagen_kunde ON domain_crm.kunden_unterlagen (tenant_id, customer_id);
        COMMENT ON TABLE domain_crm.kunden_unterlagen IS
            'PDF-Unterlagen der Kundenakte, unveraendert gespeichert; Entfernen blendet aus (Aufbewahrung). 24.12.2026.';

        CREATE FUNCTION domain_crm.kunden_unterlage_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.inhalt IS DISTINCT FROM OLD.inhalt OR NEW.sha256 IS DISTINCT FROM OLD.sha256
               OR NEW.groesse IS DISTINCT FROM OLD.groesse OR NEW.dateiname IS DISTINCT FROM OLD.dateiname
               OR NEW.bezeichnung IS DISTINCT FROM OLD.bezeichnung OR NEW.art IS DISTINCT FROM OLD.art
               OR NEW.customer_id IS DISTINCT FROM OLD.customer_id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
               OR NEW.angelegt_von IS DISTINCT FROM OLD.angelegt_von
               OR NEW.angelegt_am IS DISTINCT FROM OLD.angelegt_am THEN
                RAISE EXCEPTION 'Unterlage % ist unveraenderlich.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            IF OLD.entfernt_am IS NOT NULL THEN
                RAISE EXCEPTION 'Unterlage % ist bereits entfernt.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_kunden_unterlage_unveraendert BEFORE UPDATE ON domain_crm.kunden_unterlagen
            FOR EACH ROW EXECUTE FUNCTION domain_crm.kunden_unterlage_unveraendert();

        ALTER TABLE domain_crm.kunden_unterlagen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_crm.kunden_unterlagen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_crm.kunden_unterlagen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_crm.kunden_unterlagen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_crm.kunden_unterlagen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    # Zurueck nur ohne abgelegte Unterlagen: die Dateien gibt es sonst nirgends.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_crm.kunden_unterlagen) THEN
                RAISE EXCEPTION 'Kundenunterlagen vorhanden - Downgrade wuerde sie loeschen.';
            END IF;
        END $$;
        DROP TABLE domain_crm.kunden_unterlagen;
        DROP FUNCTION domain_crm.kunden_unterlage_unveraendert();
    """)
