"""Indizes fuer Artikelauswahl und letzte Preise in der Belegposition (03.12.2026).

Revision ID: beleg_artikel_indizes_20261203
Revises: suchbegriff_suchschluessel_20261202

Nutzervorgabe 02.12.2026: Artikel waehlen fuellt die Position vor, mit dem letzten Preis dieses Partners;
Geschwindigkeit zuerst (``app/services/beleg_artikel.py``):

- ``LIKE 'nr%'`` auf der Artikelnummer braucht ``text_pattern_ops`` (der vorhandene Index haengt an der Sortierfolge).
- Letzte Preise je Lieferant: Gegenstueck zum vorhandenen ``ix_docflow_headers_tenant_type_customer``.
"""
from __future__ import annotations

from alembic import op

revision = "beleg_artikel_indizes_20261203"
down_revision = "suchbegriff_suchschluessel_20261202"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_articles_tenant_nr_praefix "
               "ON domain_inventory.articles (tenant_id, article_number text_pattern_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_docflow_headers_tenant_type_supplier "
               "ON domain_docflow.document_headers (tenant_id, doc_type, supplier_id)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS domain_docflow.ix_docflow_headers_tenant_type_supplier")
    op.execute("DROP INDEX IF EXISTS domain_inventory.ix_articles_tenant_nr_praefix")
