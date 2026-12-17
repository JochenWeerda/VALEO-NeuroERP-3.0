"""Artikel ohne Analyse-Istwerte (ADR artikelvarianten-katalogquellen-20261215, Punkt 14; A4c).

``domain_inventory.articles`` fuehrte ``analyse_protein``, ``analyse_feuchtigkeit``, ``analyse_schadex``,
``analyse_fremdstoffe`` und ``analyse_sonstiges``. Das sind Istwerte einer Partie, keine Eigenschaft des Artikels:
Weizen hat nicht 12,5 % Protein, eine Partie Weizen hat sie. Die Istwerte stehen an der Charge
(``domain_ops.quality_lot_profiles``) und im Qualitaetsprotokoll der Annahme (``domain_inventory.quality_protocols``).
Die Spalten waren in Entwicklungs- und Pruefstandsdatenbank leer; Entwicklungsphase ohne Produktivdaten.

Revision ID: artikel_ohne_analyse_istwerte_20261217
Revises: psm_sachkunde_abgabe_20261217
"""
from __future__ import annotations

from alembic import op

revision = "artikel_ohne_analyse_istwerte_20261217"
down_revision = "psm_sachkunde_abgabe_20261217"
branch_labels = None
depends_on = None

_SPALTEN = (("analyse_protein", "numeric(5,2)"), ("analyse_feuchtigkeit", "numeric(5,2)"),
            ("analyse_schadex", "numeric(5,2)"), ("analyse_fremdstoffe", "numeric(5,2)"), ("analyse_sonstiges", "text"))


def upgrade() -> None:
    # destruktiv: Analyse-Istwerte gehoeren zur Charge, nicht zum Artikel; Spalten leer, Entwicklungsphase ohne
    # Produktivdaten, keine Werteuebernahme (ADR Punkt 14, A4c).
    weg = ", ".join(f"DROP COLUMN IF EXISTS {name}" for name, _ in _SPALTEN)
    op.execute(f"ALTER TABLE domain_inventory.articles {weg}")  # nosec B608 - feste Bezeichner


def downgrade() -> None:
    dazu = ", ".join(f"ADD COLUMN IF NOT EXISTS {name} {typ}" for name, typ in _SPALTEN)
    op.execute(f"ALTER TABLE domain_inventory.articles {dazu}")  # nosec B608 - feste Bezeichner
