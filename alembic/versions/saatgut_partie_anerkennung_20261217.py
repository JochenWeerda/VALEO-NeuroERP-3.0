"""Saatgutpartie mit Anerkennung, die bleibt (ADR artikelvarianten-katalogquellen-20261215, Punkt 26; S1b).

``domain_agrar.saatgut_partien`` war eine Stub-Tabelle ohne Regeln: Status als freier Text, Partienummer nicht
eindeutig, die Anerkennungsnummer jederzeit ueberschreibbar und eine anerkannte Partie loeschbar - die Charge verlor
dann still ihre Anerkennungsnummer (FK ``ON DELETE SET NULL``) und mit ihr die Aufzeichnung nach SaatAufzV.

* Status aus einer festen Liste; Kategorie (Z-Stufe) und Prozentwerte geprueft; Partienummer je Mandant eindeutig.
* Anerkennung = Nummer und Datum zusammen; Status ANERKANNT nur mit Anerkennung.
* Trigger: eine erteilte Anerkennung bleibt (Nummer, Datum, Sorte, Art, Kategorie); eine anerkannte Partie wird nicht
  geloescht.

Tabelle in Entwicklungs- und Pruefstandsdatenbank leer; Entwicklungsphase ohne Produktivdaten.

Revision ID: saatgut_partie_anerkennung_20261217
Revises: artikel_ohne_analyse_istwerte_20261217
"""
from __future__ import annotations

from alembic import op

revision = "saatgut_partie_anerkennung_20261217"
down_revision = "artikel_ohne_analyse_istwerte_20261217"
branch_labels = None
depends_on = None

_TABELLE = "domain_agrar.saatgut_partien"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE {_TABELLE}
            ADD CONSTRAINT ck_saatgut_partie_status CHECK (status IN ('ANBAU', 'ERNTE', 'AUFBEREITUNG', 'ANERKANNT',
                'ABGELEHNT', 'VERKAUFT', 'GESPERRT')),
            ADD CONSTRAINT ck_saatgut_partie_kategorie CHECK (z_stufe IN ('BS', 'VS', 'Z1', 'Z2', 'Z3', 'ZA', 'Z',
                'ST', 'HS', 'BH')),
            ADD CONSTRAINT ck_saatgut_partie_text CHECK (length(btrim(partie_nr)) > 0
                AND length(btrim(sorte_bezeichnung)) > 0 AND length(btrim(art_code)) > 0
                AND length(btrim(vermehrungsbetrieb)) > 0),
            ADD CONSTRAINT ck_saatgut_partie_mengen CHECK (anbauflaeche_ha >= 0 AND saatgutmenge_kg >= 0
                AND (tkg_gramm IS NULL OR tkg_gramm > 0)),
            ADD CONSTRAINT ck_saatgut_partie_prozent CHECK (
                (keimfaehigkeit_prozent IS NULL OR keimfaehigkeit_prozent BETWEEN 0 AND 100)
                AND (sortenreinheit_prozent IS NULL OR sortenreinheit_prozent BETWEEN 0 AND 100)),
            ADD CONSTRAINT ck_saatgut_partie_anerkennung CHECK ((anerkennungsnr IS NULL) = (anerkennungsdatum IS NULL)
                AND (anerkennungsnr IS NULL OR length(btrim(anerkennungsnr)) > 0)),
            ADD CONSTRAINT ck_saatgut_partie_anerkannt CHECK (status <> 'ANERKANNT' OR anerkennungsnr IS NOT NULL);
        CREATE UNIQUE INDEX uq_saatgut_partie_nr ON {_TABELLE} (tenant_id, partie_nr);

        CREATE FUNCTION domain_agrar.saatgut_partie_anerkennung_bleibt() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.anerkennungsnr IS NOT NULL THEN
                    RAISE EXCEPTION 'Eine anerkannte Saatgutpartie wird nicht geloescht (Aufzeichnung nach SaatAufzV).'
                        USING ERRCODE = 'check_violation';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.anerkennungsnr IS NOT NULL AND (
                NEW.anerkennungsnr IS DISTINCT FROM OLD.anerkennungsnr
                OR NEW.anerkennungsdatum IS DISTINCT FROM OLD.anerkennungsdatum
                OR NEW.partie_nr IS DISTINCT FROM OLD.partie_nr
                OR NEW.sorte_bezeichnung IS DISTINCT FROM OLD.sorte_bezeichnung
                OR NEW.art_code IS DISTINCT FROM OLD.art_code
                OR NEW.z_stufe IS DISTINCT FROM OLD.z_stufe) THEN
                RAISE EXCEPTION 'Die Anerkennung der Saatgutpartie bleibt unveraendert.'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER trg_saatgut_partie_anerkennung_bleibt BEFORE UPDATE OR DELETE ON {_TABELLE}
            FOR EACH ROW EXECUTE FUNCTION domain_agrar.saatgut_partie_anerkennung_bleibt();
    """)  # nosec B608 - feste Bezeichner


def downgrade() -> None:
    op.execute(f"""
        DROP TRIGGER IF EXISTS trg_saatgut_partie_anerkennung_bleibt ON {_TABELLE};
        DROP FUNCTION IF EXISTS domain_agrar.saatgut_partie_anerkennung_bleibt();
        DROP INDEX IF EXISTS domain_agrar.uq_saatgut_partie_nr;
        ALTER TABLE {_TABELLE}
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_status,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_kategorie,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_text,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_mengen,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_prozent,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_anerkennung,
            DROP CONSTRAINT IF EXISTS ck_saatgut_partie_anerkannt;
    """)  # nosec B608 - feste Bezeichner
