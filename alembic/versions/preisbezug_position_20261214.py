"""Preisbezugsabbild an der Belegposition (Spec preisbezug-saatguteinheiten-20261210, PR 2).

``document_items.preisbezug`` haelt fest, wie der Positionspreis auf den Kalkulationspreisbezug des Artikels gebracht
wurde (Originalpreis, normierter Preis, Faktor, Rechenweg, Version; ``app/services/preisbezug_position.py``). Ab der
Buchung des Belegs ist das Abbild festgeschrieben - dieselbe Sperre wie ``gebinde_berechnung``
(``gebinde_position_gebucht``), damit spaetere Stammdatenaenderungen nur auf neue Belege wirken (Spec 1.7).
"""
from alembic import op

revision = "preisbezug_position_20261214"
down_revision = "mengeneinheitengruppe_artikel_20261211"
branch_labels = None
depends_on = None

POSITION = "domain_docflow.document_items"


def upgrade() -> None:
    op.execute(f"""
        ALTER TABLE {POSITION} ADD COLUMN preisbezug jsonb;
        COMMENT ON COLUMN {POSITION}.preisbezug IS
            'Abbild der Preisnormierung auf den Kalkulationspreisbezug des Artikels; ab Buchung festgeschrieben';

        CREATE FUNCTION domain_docflow.preisbezug_sperre() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.preisbezug IS DISTINCT FROM OLD.preisbezug
               AND domain_docflow.gebinde_position_gebucht(OLD.header_id, OLD.tenant_id) THEN
                RAISE EXCEPTION 'Preisbezug einer gebuchten Belegposition ist festgeschrieben (Position %)', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_preisbezug_sperre BEFORE UPDATE OF preisbezug ON {POSITION}
            FOR EACH ROW EXECUTE FUNCTION domain_docflow.preisbezug_sperre();
    """)


def downgrade() -> None:
    op.execute(f"""
        DROP TRIGGER IF EXISTS trg_preisbezug_sperre ON {POSITION};
        DROP FUNCTION IF EXISTS domain_docflow.preisbezug_sperre();
        ALTER TABLE {POSITION} DROP COLUMN IF EXISTS preisbezug;
    """)
