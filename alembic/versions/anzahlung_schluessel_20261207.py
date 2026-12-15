"""Steuerzuordnung: freigegebener Steuerschluessel fuer Anzahlungen (Kz 41/42 erst mit der Ausfuehrung).

Die Kanzlei legt ihn einmal fest; die Steuerpruefung schlaegt ihn fuer Anzahlungs- und Abzugszeilen vor - der Anwender
waehlt keinen Schluessel (Prinzip 07.12.2026: Komplexitaet im Backend). Rein additiv, nullable.
"""
from alembic import op

revision = "anzahlung_schluessel_20261207"
down_revision = "fristen_kalender_20261207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_erp.steuerzuordnungen ADD COLUMN anzahlung_steuerschluessel varchar(2)")


def downgrade() -> None:
    op.execute("ALTER TABLE domain_erp.steuerzuordnungen DROP COLUMN anzahlung_steuerschluessel")
