"""Artikelbezogene Pflichtdokumente (ADR artikelvarianten-katalogquellen-20261215, Punkt 31; Schritt D1).

``domain_inventory.artikel_pflichtdokumente`` fuehrt Unterlagen, die dem Anwender mit der Ware ohnehin mitzugeben
sind: Sicherheitsdatenblatt, Gebrauchsanleitung, Kennzeichnung, Anwendungsbestimmungen, Gefahrgutangaben. Die Datei
liegt unveraendert in der Datenbank (PDF, bis 10 MB), weil sie unveraendert an Belege geheftet wird - ein Verweis auf
ein externes DMS koennte sich aendern oder fehlen:

* ``sha256`` muss der Pruefsumme des Inhalts entsprechen, ``groesse`` seiner Laenge (Datenbankregel).
* Inhalt, Pruefsumme, Dateiname, Dokumentart und Artikel aendert keine Aktualisierung (Trigger); aenderbar sind nur
  ``gueltig_bis`` (Fassung beenden) und ``beilage_belegarten``.
* Eine neue Fassung beendet die laufende derselben Dokumentart (Dienst); je Artikel und Dokumentart laeuft hoechstens
  eine Fassung (Teilindex).
* ``beilage_belegarten`` sagt, welchen Belegarten die Fassung beim Versand beiliegt (Standard Lieferschein).

Revision ID: artikel_pflichtdokumente_20261217
Revises: katalog_pdf_20261216
"""
from __future__ import annotations

from alembic import op

revision = "artikel_pflichtdokumente_20261217"
down_revision = "katalog_pdf_20261216"
branch_labels = None
depends_on = None

ARTEN = ("sicherheitsdatenblatt", "gebrauchsanleitung", "kennzeichnung", "anwendungsbestimmungen", "gefahrgut")
BELEGARTEN = ("sales_offer", "sales_order", "sales_delivery", "sales_invoice", "sales_credit_memo")
_ARTEN_SQL = "(" + ", ".join(f"'{a}'" for a in ARTEN) + ")"
_BELEGARTEN_SQL = "ARRAY[" + ", ".join(f"'{b}'" for b in BELEGARTEN) + "]::text[]"


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE domain_inventory.artikel_pflichtdokumente (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            artikel_id varchar NOT NULL,
            dokumentart varchar(30) NOT NULL CONSTRAINT ck_pflichtdokumente_art CHECK (dokumentart IN {_ARTEN_SQL}),
            bezeichnung varchar(200) NOT NULL CONSTRAINT ck_pflichtdokumente_bezeichnung
                CHECK (length(btrim(bezeichnung)) > 0),
            fassung varchar(80),
            dateiname varchar(255) NOT NULL CONSTRAINT ck_pflichtdokumente_dateiname
                CHECK (dateiname ~* '^[^/\\\\]+\\.pdf$'),
            mime_type varchar(40) NOT NULL DEFAULT 'application/pdf'
                CONSTRAINT ck_pflichtdokumente_mime CHECK (mime_type = 'application/pdf'),
            inhalt bytea NOT NULL,
            groesse integer NOT NULL,
            sha256 char(64) NOT NULL,
            gueltig_ab date NOT NULL,
            gueltig_bis date,
            beilage_belegarten text[] NOT NULL DEFAULT ARRAY['sales_delivery']::text[],
            quelle varchar(500),
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_pflichtdokumente_groesse CHECK (groesse = octet_length(inhalt)
                                                          AND groesse BETWEEN 5 AND 10485760),
            CONSTRAINT ck_pflichtdokumente_pdf CHECK (substring(inhalt FROM 1 FOR 5) = '\\x255044462d'::bytea),
            CONSTRAINT ck_pflichtdokumente_sha256 CHECK (sha256 = encode(sha256(inhalt), 'hex')),
            CONSTRAINT ck_pflichtdokumente_gueltigkeit CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_ab),
            CONSTRAINT ck_pflichtdokumente_belegarten CHECK (beilage_belegarten <@ {_BELEGARTEN_SQL}),
            CONSTRAINT fk_pflichtdokumente_artikel FOREIGN KEY (artikel_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE CASCADE
        );
        CREATE UNIQUE INDEX uq_pflichtdokumente_laufend ON domain_inventory.artikel_pflichtdokumente
            (tenant_id, artikel_id, dokumentart) WHERE gueltig_bis IS NULL;
        CREATE UNIQUE INDEX uq_pflichtdokumente_inhalt ON domain_inventory.artikel_pflichtdokumente
            (tenant_id, artikel_id, dokumentart, sha256);
        CREATE INDEX ix_pflichtdokumente_artikel ON domain_inventory.artikel_pflichtdokumente (artikel_id, tenant_id);
        COMMENT ON TABLE domain_inventory.artikel_pflichtdokumente IS
            'Pflichtdokumente je Artikel (SDB, Gebrauchsanleitung, Kennzeichnung ...), unveraendert gespeichert und '
            'Belegen beigelegt (ADR artikelvarianten-katalogquellen-20261215, Punkt 31). 17.12.2026.';

        CREATE FUNCTION domain_inventory.pflichtdokument_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.inhalt IS DISTINCT FROM OLD.inhalt OR NEW.sha256 IS DISTINCT FROM OLD.sha256
               OR NEW.groesse IS DISTINCT FROM OLD.groesse OR NEW.dateiname IS DISTINCT FROM OLD.dateiname
               OR NEW.dokumentart IS DISTINCT FROM OLD.dokumentart OR NEW.artikel_id IS DISTINCT FROM OLD.artikel_id
               OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.gueltig_ab IS DISTINCT FROM OLD.gueltig_ab
               OR NEW.angelegt_von IS DISTINCT FROM OLD.angelegt_von
               OR NEW.angelegt_am IS DISTINCT FROM OLD.angelegt_am THEN
                RAISE EXCEPTION 'Pflichtdokument % ist unveraenderlich; eine neue Fassung anlegen.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_pflichtdokument_unveraendert BEFORE UPDATE ON domain_inventory.artikel_pflichtdokumente
            FOR EACH ROW EXECUTE FUNCTION domain_inventory.pflichtdokument_unveraendert();

        ALTER TABLE domain_inventory.artikel_pflichtdokumente ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_inventory.artikel_pflichtdokumente FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_inventory.artikel_pflichtdokumente FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_inventory.artikel_pflichtdokumente FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_inventory.artikel_pflichtdokumente FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    # Zurueck nur ohne hinterlegte Dokumente: die Dateien gibt es sonst nirgends.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_inventory.artikel_pflichtdokumente) THEN
                RAISE EXCEPTION 'Pflichtdokumente vorhanden - Downgrade wuerde sie loeschen.';
            END IF;
        END $$;
        DROP TABLE domain_inventory.artikel_pflichtdokumente;
        DROP FUNCTION domain_inventory.pflichtdokument_unveraendert();
    """)
