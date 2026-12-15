"""Saatgut nach EH: Deklaration am Artikel, Partiewerte an der Charge, Abbild an der Belegposition.

Spec ``docs/specs/stammdaten/preisbezug-saatguteinheiten-20261210.md``, PR 4 (Regeln 5-7):

* ``articles.saatgut_koerner_je_eh`` und ``saatgut_kornbezug`` (physisch | keimfaehig): die Verkaufsdeklaration des
  Artikels. Eine EH hat keine globale Kornzahl; beide Angaben gibt es nur zusammen.
* ``inventory_lots``: Tausendkorngewicht, Keimfaehigkeit und gemessenes Nettogewicht je EH der Partie, optional der
  Bezug auf die Saatgutpartie (Anerkennung). EH -> kg haengt an der Partie, nie am Artikel.
* ``document_items.saatgut``: Abbild von EH, Gewicht und garantiert keimfaehigen Koernern; ab der Buchung
  festgeschrieben wie ``preisbezug`` (Regel 7).

Revision ID: saatgut_eh_20261214
Revises: belegnummer_reservierung_20261214
"""
from __future__ import annotations

from alembic import op

revision = "saatgut_eh_20261214"
down_revision = "belegnummer_reservierung_20261214"
branch_labels = None
depends_on = None

ARTIKEL = "domain_inventory.articles"
CHARGE = "domain_inventory.inventory_lots"
POSITION = "domain_docflow.document_items"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE {ARTIKEL}
            ADD COLUMN saatgut_koerner_je_eh integer,
            ADD COLUMN saatgut_kornbezug varchar(20),
            ADD CONSTRAINT ck_articles_saatgut_koerner_je_eh CHECK (saatgut_koerner_je_eh > 0),
            ADD CONSTRAINT ck_articles_saatgut_kornbezug
                CHECK (saatgut_kornbezug IN ('physisch', 'keimfaehig')),
            ADD CONSTRAINT ck_articles_saatgut_deklaration_vollstaendig
                CHECK ((saatgut_koerner_je_eh IS NULL) = (saatgut_kornbezug IS NULL));
        COMMENT ON COLUMN {ARTIKEL}.saatgut_koerner_je_eh IS
            'Koerner je EH laut Deklaration des Artikels (Zuechter/Verpackung); keine globale Kornzahl';
        COMMENT ON COLUMN {ARTIKEL}.saatgut_kornbezug IS
            'Bezug der Kornzahl: physisch oder garantiert keimfaehig';

        ALTER TABLE {CHARGE}
            ADD COLUMN tkg_gramm numeric(10, 3),
            ADD COLUMN keimfaehigkeit_prozent numeric(5, 2),
            ADD COLUMN netto_kg_je_eh numeric(12, 4),
            ADD COLUMN saatgut_partie_id text
                REFERENCES domain_agrar.saatgut_partien (id) ON DELETE SET NULL,
            ADD CONSTRAINT ck_inventory_lots_tkg_gramm CHECK (tkg_gramm > 0),
            ADD CONSTRAINT ck_inventory_lots_keimfaehigkeit
                CHECK (keimfaehigkeit_prozent > 0 AND keimfaehigkeit_prozent <= 100),
            ADD CONSTRAINT ck_inventory_lots_netto_kg_je_eh CHECK (netto_kg_je_eh > 0);
        COMMENT ON COLUMN {CHARGE}.netto_kg_je_eh IS
            'Gemessenes Nettogewicht je EH dieser Partie; hat Vorrang vor der Rechnung aus TKG und Keimfaehigkeit';
        CREATE INDEX ix_inventory_lots_saatgut_partie ON {CHARGE} (saatgut_partie_id)
            WHERE saatgut_partie_id IS NOT NULL;

        ALTER TABLE {POSITION} ADD COLUMN saatgut jsonb;
        COMMENT ON COLUMN {POSITION}.saatgut IS
            'Abbild Saatgut nach EH (EH, Gewicht, garantiert keimfaehige Koerner, Partie); ab Buchung festgeschrieben';

        CREATE FUNCTION domain_docflow.saatgut_sperre() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.saatgut IS DISTINCT FROM OLD.saatgut
               AND domain_docflow.gebinde_position_gebucht(OLD.header_id, OLD.tenant_id) THEN
                RAISE EXCEPTION 'Saatgutabbild einer gebuchten Belegposition ist festgeschrieben (Position %)', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_saatgut_sperre BEFORE UPDATE OF saatgut ON {POSITION}
            FOR EACH ROW EXECUTE FUNCTION domain_docflow.saatgut_sperre();
    """)


def downgrade() -> None:
    op.execute(f"""
        DROP TRIGGER IF EXISTS trg_saatgut_sperre ON {POSITION};
        DROP FUNCTION IF EXISTS domain_docflow.saatgut_sperre();
        ALTER TABLE {POSITION} DROP COLUMN IF EXISTS saatgut;
        DROP INDEX IF EXISTS domain_inventory.ix_inventory_lots_saatgut_partie;
        ALTER TABLE {CHARGE}
            DROP COLUMN IF EXISTS saatgut_partie_id,
            DROP COLUMN IF EXISTS netto_kg_je_eh,
            DROP COLUMN IF EXISTS keimfaehigkeit_prozent,
            DROP COLUMN IF EXISTS tkg_gramm;
        ALTER TABLE {ARTIKEL}
            DROP CONSTRAINT IF EXISTS ck_articles_saatgut_deklaration_vollstaendig,
            DROP CONSTRAINT IF EXISTS ck_articles_saatgut_kornbezug,
            DROP CONSTRAINT IF EXISTS ck_articles_saatgut_koerner_je_eh,
            DROP COLUMN IF EXISTS saatgut_kornbezug,
            DROP COLUMN IF EXISTS saatgut_koerner_je_eh;
    """)
