"""Parallelstamm Saatgut/PSM ohne Preise und Bestaende (ADR artikelvarianten-katalogquellen-20261215, Punkt 33; A4b-2).

``agrar_saatgut`` und ``agrar_psm`` fuehrten eigene Preise, Waehrung, Mindestabnahme und Bestaende neben dem Artikel -
eine zweite Wahrheit, die weder Kalkulationspreisbezug noch Lagerbuchungen kannte. Preise kommen aus dem Artikel und
dem Preisstamm, Bestaende aus den Lagerbuchungen (Chargen); die Zulassung aus dem PSM-Stamm (A4a). Die Spalten
entfallen. Entwicklungsphase ohne Produktivdaten: keine Uebernahme der Werte.

Revision ID: agrar_parallelstamm_ohne_preise_20261217
Revises: psm_stamm_20261217
"""
from __future__ import annotations

from alembic import op

revision = "agrar_parallelstamm_ohne_preise_20261217"
down_revision = "psm_stamm_20261217"
branch_labels = None
depends_on = None

_SPALTEN = {
    "agrar_saatgut": (("ek_preis", "numeric(8,2)"), ("vk_preis", "numeric(8,2)"), ("waehrung", "varchar(3)"),
                      ("mindestabnahme", "numeric(8,2)"), ("lagerbestand", "numeric(10,2)"),
                      ("reserviert", "numeric(10,2)"), ("verfuegbar", "numeric(10,2)"), ("lagerort", "varchar(100)")),
    "agrar_psm": (("ek_preis", "numeric(8,2)"), ("vk_preis", "numeric(8,2)"), ("waehrung", "varchar(3)"),
                  ("lagerbestand", "numeric(10,2)")),
}


def upgrade() -> None:
    # destruktiv: Preise/Bestaende des Parallelstamms sind eine zweite Wahrheit neben Artikel, Preisstamm und
    # Lagerbuchung; Entwicklungsphase ohne Produktivdaten, keine Werteuebernahme (ADR Punkt 33, A4b-2).
    for tabelle, spalten in _SPALTEN.items():
        weg = ", ".join(f"DROP COLUMN IF EXISTS {name}" for name, _ in spalten)
        op.execute(f"ALTER TABLE domain_agrar.{tabelle} {weg}")  # nosec B608 - feste Bezeichner


def downgrade() -> None:
    for tabelle, spalten in _SPALTEN.items():
        dazu = ", ".join(f"ADD COLUMN IF NOT EXISTS {name} {typ}" for name, typ in spalten)
        op.execute(f"ALTER TABLE domain_agrar.{tabelle} {dazu}")  # nosec B608 - feste Bezeichner
