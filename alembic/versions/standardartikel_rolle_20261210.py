"""Standardrolle am Artikel: fester Bezug der Fachlogik auf Standardartikel (10.12.2026).

Bei der Ersteinrichtung uebernommene Standardartikel (``app/services/standardartikel.py``) bleiben normale,
frei bearbeitbare Artikel. Die Fachlogik (z. B. Ernteabrechnung: ``ernte.trocknung``) findet sie ueber die Rolle,
nicht ueber Nummer oder Bezeichnung. Je Mandant hoechstens ein lebender Artikel je Rolle. Rein additiv.
"""
from alembic import op

revision = "standardartikel_rolle_20261210"
down_revision = "abrechnungskategorie_20261208"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_inventory.articles ADD COLUMN standardrolle varchar(60);
        COMMENT ON COLUMN domain_inventory.articles.standardrolle IS
            'Fester Bezug der Fachlogik auf einen Standardartikel (z. B. ernte.trocknung) - Nummer und Name bleiben aenderbar';
        CREATE UNIQUE INDEX uq_articles_tenant_standardrolle ON domain_inventory.articles (tenant_id, standardrolle)
            WHERE standardrolle IS NOT NULL AND deleted_at IS NULL;
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS domain_inventory.uq_articles_tenant_standardrolle;
        ALTER TABLE domain_inventory.articles DROP COLUMN standardrolle;
    """)
