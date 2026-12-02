"""VVVO-Nr. am Betriebsprofil (02.12.2026).

Revision ID: crm_betriebsprofil_vvvo_20261202
Revises: governance_beschluesse_20261201

Die Registriernummer nach Viehverkehrsverordnung kennzeichnet den Tierhaltungsbetrieb. Sie gehoert zu jeder
Futtermittellieferung und wird bei Rueckrufaktionen und in der QS gebraucht. Das Betriebsprofil fuehrte sie nicht;
die Maske zeigte ein leeres Feld. Format: 12 Ziffern, wahlweise mit 276 davor (die API normalisiert Leerzeichen
und Punkte weg). Index je Mandant fuer die Rueckruf-Suche ueber die VVVO-Nr.
"""
from __future__ import annotations

from alembic import op

revision = "crm_betriebsprofil_vvvo_20261202"
down_revision = "governance_beschluesse_20261201"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE public.crm_betriebsprofile ADD COLUMN IF NOT EXISTS vvvo_nr varchar(15)")
    op.execute("ALTER TABLE public.crm_betriebsprofile ADD CONSTRAINT ck_crm_betriebsprofile_vvvo_nr "
               "CHECK (vvvo_nr IS NULL OR vvvo_nr ~ '^(276)?[0-9]{12}$')")
    op.execute("CREATE INDEX IF NOT EXISTS ix_crm_betriebsprofile_tenant_vvvo "
               "ON public.crm_betriebsprofile (tenant_id, vvvo_nr) WHERE vvvo_nr IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS public.ix_crm_betriebsprofile_tenant_vvvo")
    op.execute("ALTER TABLE public.crm_betriebsprofile DROP CONSTRAINT IF EXISTS ck_crm_betriebsprofile_vvvo_nr")
    op.execute("ALTER TABLE public.crm_betriebsprofile DROP COLUMN IF EXISTS vvvo_nr")
