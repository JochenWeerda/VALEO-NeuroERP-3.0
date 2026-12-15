"""Partnersuche im Beleg auch nach PLZ und Ort (Vorgabe 14.12.2026 "Belegeinstieg wie L3").

Zwei Praefix-Indizes am Geschaeftspartner, damit die Teilabfragen der Belegsuche
(``app/services/docflow_creation_context.search_partners``) im Index bleiben statt alle Partner des Mandanten zu
lesen: PLZ-Anfang und Ortsanfang (ohne Gross-/Kleinschreibung). Der Vertreter hat seinen Index schon
(``ix_business_partners_vertreter``).

Revision ID: partnersuche_plz_ort_20261215
Revises: artikel_redundanzen_20261214
"""
from __future__ import annotations

from alembic import op

revision = "partnersuche_plz_ort_20261215"
down_revision = "gutschrift_einwaende_20261215"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_business_partners_tenant_plz ON domain_crm.business_partners "
               "(tenant_id, postal_code text_pattern_ops) WHERE postal_code IS NOT NULL")
    op.execute("CREATE INDEX IF NOT EXISTS ix_business_partners_tenant_ort ON domain_crm.business_partners "
               "(tenant_id, lower(city) text_pattern_ops) WHERE city IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS domain_crm.ix_business_partners_tenant_ort")
    op.execute("DROP INDEX IF EXISTS domain_crm.ix_business_partners_tenant_plz")
