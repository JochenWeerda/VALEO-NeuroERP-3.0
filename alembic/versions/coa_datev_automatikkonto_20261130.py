"""DATEV-Automatikkonto am Sachkonto (M3, 30.11.2026).

Revision ID: coa_datev_automatikkonto_20261130
Revises: geno_mitgliederabrechnung_20261130

Auf einem DATEV-Automatikkonto (z. B. SKR03 8400 "Erloese 19 % USt") rechnet DATEV die Steuer selbst; dorthin darf der
Buchungsstapel nur brutto **ohne** BU-Schluessel buchen, sonst entsteht die Steuer doppelt. Welche Konten das sind,
entscheidet die DATEV-Kanzlei des Mandanten - deshalb ein Kennzeichen je Konto, Vorgabe ``false`` (dann geht der
Steuerschluessel als BU-Schluessel mit).
"""
from __future__ import annotations

from alembic import op

revision = "coa_datev_automatikkonto_20261130"
down_revision = "geno_mitgliederabrechnung_20261130"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_erp.chart_of_accounts "
               "ADD COLUMN IF NOT EXISTS datev_automatikkonto boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.chart_of_accounts DROP COLUMN IF EXISTS datev_automatikkonto")
