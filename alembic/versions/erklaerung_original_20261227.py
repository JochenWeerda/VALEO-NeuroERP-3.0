"""Erklaerungsarten: Originalschreiben des Mandanten je Fassung (Entscheidung des Nutzers 27.12.2026).

Der Mandant laedt zu einer Erklaerungsart sein eigenes Schreiben hoch (z. B. die REDcert-Selbsterklaerung oder die
Erklaerung zum angelieferten Erntegut). Der Kunde erhaelt den vorbefuellten Vordruck mit diesem Originalschreiben
dahinter. Formularfelder werden nicht befuellt: von elf gesichteten Schreiben eines Landhandels hatte nur eines
Formularfelder, und deren Namen ("1", "2", "undefined") liessen sich keinen Angaben zuordnen.

Das Original gehoert zur Fassung wie der Wortlaut: ein neues Schreiben ist eine neue Fassung, die Spalten fallen
unter die Unveraenderlichkeit der Zeile. PDF bis 10 MB mit Pruefsumme, wie der Scan einer Kundenerklaerung.

Revision ID: erklaerung_original_20261227
Revises: kundenerklaerungen_20261227
"""
from __future__ import annotations

from alembic import op

revision = "erklaerung_original_20261227"
down_revision = "kundenerklaerungen_20261227"
branch_labels = None
depends_on = None

# Als Literal (kein f-String): vor_push liest die Tabellennamen statisch aus dem DDL.


def upgrade() -> None:
    op.execute(r"""
        ALTER TABLE domain_portal.erklaerungsarten
            ADD COLUMN original bytea,
            ADD COLUMN original_dateiname varchar(255),
            ADD COLUMN original_sha256 char(64),
            ADD CONSTRAINT ck_erklaerungsarten_original CHECK (
                (original IS NULL) = (original_dateiname IS NULL) AND (original IS NULL) = (original_sha256 IS NULL)),
            ADD CONSTRAINT ck_erklaerungsarten_original_pdf CHECK (
                original IS NULL OR (substring(original FROM 1 FOR 5) = '\x255044462d'::bytea
                                     AND octet_length(original) <= 10485760
                                     AND original_sha256 = encode(sha256(original), 'hex')));
        COMMENT ON COLUMN domain_portal.erklaerungsarten.original IS
            'Originalschreiben des Mandanten (PDF); wird dem vorbefuellten Vordruck angehaengt. Teil der Fassung.';

        CREATE OR REPLACE FUNCTION domain_portal.erklaerungsart_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (NEW.tenant_id, NEW.schluessel, NEW.fassung, NEW.bezeichnung, NEW.vordruck, NEW.wortlaut,
                NEW.wortlaut_sha256, NEW.gueltigkeit, NEW.wirkung, NEW.erneut_einholen, NEW.angelegt_von,
                NEW.angelegt_am, NEW.original, NEW.original_dateiname, NEW.original_sha256)
               IS DISTINCT FROM
               (OLD.tenant_id, OLD.schluessel, OLD.fassung, OLD.bezeichnung, OLD.vordruck, OLD.wortlaut,
                OLD.wortlaut_sha256, OLD.gueltigkeit, OLD.wirkung, OLD.erneut_einholen, OLD.angelegt_von,
                OLD.angelegt_am, OLD.original, OLD.original_dateiname, OLD.original_sha256) THEN
                RAISE EXCEPTION 'Erklaerungsart % ist unveraenderlich - neue Fassung anlegen.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            IF OLD.abgeloest_am IS NOT NULL THEN
                RAISE EXCEPTION 'Erklaerungsart % ist bereits abgeloest.', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
    """)


def downgrade() -> None:
    op.execute(r"""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_portal.erklaerungsarten WHERE original IS NOT NULL) THEN
                RAISE EXCEPTION 'Originalschreiben vorhanden - Downgrade wuerde sie loeschen.';
            END IF;
        END $$;
        CREATE OR REPLACE FUNCTION domain_portal.erklaerungsart_unveraendert() RETURNS trigger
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
        ALTER TABLE domain_portal.erklaerungsarten
            DROP CONSTRAINT ck_erklaerungsarten_original_pdf,
            DROP CONSTRAINT ck_erklaerungsarten_original,
            DROP COLUMN original_sha256,
            DROP COLUMN original_dateiname,
            DROP COLUMN original;
    """)
