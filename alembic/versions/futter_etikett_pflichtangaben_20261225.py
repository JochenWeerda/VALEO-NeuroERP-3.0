"""Pflichtangaben des Futtermitteletiketts am Produktionsrezept (M4 PM-13, 25.12.2026).

Das Etikett einer produzierten Charge (VO (EG) 767/2009) braucht Angaben, die das Rezeptmodell der Produktion
(``futtermittel_rezepte``) nicht hatte:

* Rezept: ``futtermittelart`` (Allein-, Ergaenzungs-, Mineralfuttermittel ...), ``haltbarkeit_tage`` (Mindesthaltbarkeit
  ab Herstellung) und ``gebrauchsanweisung`` (Pflicht bei Ergaenzungs- und Mineralfuttermitteln).
* Komponente: Zusatzstoff mit ``zusatzstoff_kennnummer`` (Kennnummer der Zulassung), ``zusatzstoff_funktion``
  (Funktionsgruppe), ``zusatzstoff_gehalt`` und ``zusatzstoff_einheit`` je kg Fertigfutter.

Revision ID: futter_etikett_pflichtangaben_20261225
Revises: lieferavis_beleg_tour_20261225
"""
from __future__ import annotations

from alembic import op

revision = "futter_etikett_pflichtangaben_20261225"
down_revision = "lieferavis_beleg_tour_20261225"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezepte
            ADD COLUMN IF NOT EXISTS futtermittelart varchar(40),
            ADD COLUMN IF NOT EXISTS haltbarkeit_tage integer,
            ADD COLUMN IF NOT EXISTS gebrauchsanweisung text
    """)
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezepte
            ADD CONSTRAINT ck_futtermittel_rezepte_haltbarkeit CHECK (haltbarkeit_tage IS NULL OR haltbarkeit_tage > 0)
    """)
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezept_komponenten
            ADD COLUMN IF NOT EXISTS zusatzstoff_kennnummer varchar(30),
            ADD COLUMN IF NOT EXISTS zusatzstoff_funktion varchar(80),
            ADD COLUMN IF NOT EXISTS zusatzstoff_gehalt numeric(14, 4),
            ADD COLUMN IF NOT EXISTS zusatzstoff_einheit varchar(10)
    """)
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezept_komponenten
            ADD CONSTRAINT ck_futtermittel_rezept_komp_zusatzstoff_gehalt
                CHECK (zusatzstoff_gehalt IS NULL OR zusatzstoff_gehalt >= 0)
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE domain_shared.futtermittel_rezept_komponenten "
               "DROP CONSTRAINT IF EXISTS ck_futtermittel_rezept_komp_zusatzstoff_gehalt")
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezept_komponenten
            DROP COLUMN IF EXISTS zusatzstoff_einheit,
            DROP COLUMN IF EXISTS zusatzstoff_gehalt,
            DROP COLUMN IF EXISTS zusatzstoff_funktion,
            DROP COLUMN IF EXISTS zusatzstoff_kennnummer
    """)
    op.execute("ALTER TABLE domain_shared.futtermittel_rezepte DROP CONSTRAINT IF EXISTS ck_futtermittel_rezepte_haltbarkeit")
    op.execute("""
        ALTER TABLE domain_shared.futtermittel_rezepte
            DROP COLUMN IF EXISTS gebrauchsanweisung,
            DROP COLUMN IF EXISTS haltbarkeit_tage,
            DROP COLUMN IF EXISTS futtermittelart
    """)
