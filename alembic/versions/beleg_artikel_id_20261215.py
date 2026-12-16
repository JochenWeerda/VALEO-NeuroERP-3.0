"""Belegposition referenziert den Artikel ueber die ID, mit Merkmal-Abbild (ADR artikelvarianten-katalogquellen-20261215,
Punkt 13; A2b).

* ``document_items.article_id`` - Fremdschluessel auf ``articles (id, tenant_id)``; die Artikelnummer bleibt Anzeige und
  Abbild. Freie Textzeilen (ohne Artikelnummer) tragen keine ID.
* ``document_items.artikel_abbild`` - Vorlage und Merkmalwerte des Artikels zum Zeitpunkt der Erfassung.
* Ein Trigger loest beides bei Anlage und bei Wechsel der Artikelnummer auf - so gilt es fuer jeden Schreibweg
  (Anlage, Bearbeiten, Umwandeln, Kopieren). Nach der Buchung sind ID und Abbild festgeschrieben, wie Preis- und
  Saatgutabbild.
* Bestand: vorhandene Positionen bekommen die ID ueber ihre Artikelnummer; ein Abbild entsteht fuer sie nicht (es gab
  damals keine Merkmale).

Revision ID: beleg_artikel_id_20261215
Revises: artikelvorlagen_varianten_20261215
"""
from __future__ import annotations

from alembic import op

revision = "beleg_artikel_id_20261215"
down_revision = "artikelvorlagen_varianten_20261215"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_docflow.document_items
            ADD COLUMN article_id varchar,
            ADD COLUMN artikel_abbild jsonb;
        COMMENT ON COLUMN domain_docflow.document_items.article_id IS
            'Artikel-ID (ADR A2b); article_number bleibt Anzeige und Abbild. Freie Textzeilen ohne ID';
        COMMENT ON COLUMN domain_docflow.document_items.artikel_abbild IS
            'Vorlage und Merkmalwerte des Artikels bei Erfassung (ADR A2b)';

        UPDATE domain_docflow.document_items i SET article_id = a.id
          FROM domain_inventory.articles a
         WHERE a.tenant_id = i.tenant_id AND a.article_number = i.article_number AND i.article_id IS NULL;

        ALTER TABLE domain_docflow.document_items
            ADD CONSTRAINT fk_document_items_article FOREIGN KEY (article_id, tenant_id)
                REFERENCES domain_inventory.articles (id, tenant_id) ON DELETE RESTRICT;
        CREATE INDEX ix_document_items_article ON domain_docflow.document_items (tenant_id, article_id)
            WHERE article_id IS NOT NULL;

        CREATE FUNCTION domain_docflow.position_artikel_aufloesen() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            art record;
            werte jsonb;
        BEGIN
            IF TG_OP = 'UPDATE' AND NEW.article_number IS NOT DISTINCT FROM OLD.article_number THEN
                RETURN NEW;
            END IF;
            IF NEW.article_number IS NULL OR btrim(NEW.article_number) = '' THEN
                NEW.article_id := NULL;
                NEW.artikel_abbild := NULL;
                RETURN NEW;
            END IF;
            SELECT a.id, a.vorlage_id INTO art FROM domain_inventory.articles a
             WHERE a.tenant_id = NEW.tenant_id AND a.article_number = NEW.article_number;
            IF NOT FOUND THEN
                NEW.article_id := NULL;
                NEW.artikel_abbild := NULL;
                RETURN NEW;
            END IF;
            NEW.article_id := art.id;
            SELECT jsonb_object_agg(m.schluessel, w.wert ORDER BY m.schluessel) INTO werte
              FROM domain_inventory.artikel_merkmalwerte w
              JOIN domain_inventory.merkmal_definitionen m ON m.id = w.merkmal_id AND m.tenant_id = w.tenant_id
             WHERE w.tenant_id = NEW.tenant_id AND w.artikel_id = art.id;
            NEW.artikel_abbild := CASE WHEN art.vorlage_id IS NULL AND werte IS NULL THEN NULL
                                       ELSE jsonb_build_object('vorlage_id', art.vorlage_id,
                                                               'merkmale', coalesce(werte, '{}'::jsonb)) END;
            RETURN NEW;
        END $$;
        CREATE TRIGGER trg_position_artikel_aufloesen BEFORE INSERT OR UPDATE OF article_number
            ON domain_docflow.document_items FOR EACH ROW
            EXECUTE FUNCTION domain_docflow.position_artikel_aufloesen();

        CREATE FUNCTION domain_docflow.artikel_abbild_sperre() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.article_id IS DISTINCT FROM OLD.article_id OR NEW.artikel_abbild IS DISTINCT FROM OLD.artikel_abbild)
               AND domain_docflow.gebinde_position_gebucht(OLD.header_id, OLD.tenant_id) THEN
                RAISE EXCEPTION 'Artikelbezug einer gebuchten Belegposition ist festgeschrieben (Position %)', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        -- BEFORE-Trigger laufen alphabetisch: trg_zz_ nach trg_position_artikel_aufloesen, die Sperre sieht
        -- also die aufgeloeste ID und das neue Abbild.
        CREATE TRIGGER trg_zz_artikel_abbild_sperre BEFORE UPDATE OF article_number, article_id, artikel_abbild
            ON domain_docflow.document_items FOR EACH ROW EXECUTE FUNCTION domain_docflow.artikel_abbild_sperre();
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER trg_zz_artikel_abbild_sperre ON domain_docflow.document_items;
        DROP FUNCTION domain_docflow.artikel_abbild_sperre();
        DROP TRIGGER trg_position_artikel_aufloesen ON domain_docflow.document_items;
        DROP FUNCTION domain_docflow.position_artikel_aufloesen();
        DROP INDEX domain_docflow.ix_document_items_article;
        ALTER TABLE domain_docflow.document_items DROP CONSTRAINT fk_document_items_article,
            DROP COLUMN artikel_abbild, DROP COLUMN article_id;
    """)
