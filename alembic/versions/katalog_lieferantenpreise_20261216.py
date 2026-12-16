"""Herstellerkatalog-Framework, Teil c: Lieferantenpreislisten in die Einkaufskonditionen (ADR Punkte 22, 28, 30; K3c).

* ``katalog_dateiquellen.partner_id``: der Lieferant einer Preisliste (Geschaeftspartner des Mandanten). Nur
  Preisdateien tragen einen Lieferanten.
* ``article_suppliers``: Herkunft des Einkaufspreises - Quelle, Datenstand, Katalogeintrag, uebernommen von/am
  (Punkt 28). Der Preis selbst wird nie still ueberschrieben: Vorschau und Uebernahme durch einen Menschen, der alte
  Wert steht im Aenderungsprotokoll des Artikels.

Revision ID: katalog_lieferantenpreise_20261216
Revises: katalog_abgleich_20261216
"""
from __future__ import annotations

from alembic import op

revision = "katalog_lieferantenpreise_20261216"
down_revision = "katalog_abgleich_20261216"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_shared.katalog_dateiquellen
            ADD COLUMN partner_id varchar,
            ADD CONSTRAINT fk_dateiquellen_partner FOREIGN KEY (partner_id, tenant_id)
                REFERENCES domain_crm.business_partners (partner_id, tenant_id) ON DELETE RESTRICT,
            ADD CONSTRAINT ck_dateiquellen_partner_nur_preis CHECK (partner_id IS NULL OR eintragstyp = 'preis');

        ALTER TABLE domain_inventory.article_suppliers
            ADD COLUMN preis_quelle varchar(40) REFERENCES domain_shared.katalog_quellen (schluessel) ON DELETE RESTRICT,
            ADD COLUMN preis_quelle_stand varchar(80),
            ADD COLUMN preis_katalog_eintrag_id varchar(36),
            ADD COLUMN preis_uebernommen_von varchar(120),
            ADD COLUMN preis_uebernommen_am timestamptz,
            ADD CONSTRAINT ck_article_suppliers_preisherkunft
                CHECK ((preis_quelle IS NULL) = (preis_uebernommen_am IS NULL));
        CREATE INDEX ix_article_suppliers_partner_nr ON domain_inventory.article_suppliers
            (tenant_id, partner_id, supplier_article_number);
    """)


def downgrade() -> None:
    # destruktiv: Lieferant der Preisdatei und Preisherkunft entfallen.
    op.execute("""
        DROP INDEX domain_inventory.ix_article_suppliers_partner_nr;
        ALTER TABLE domain_inventory.article_suppliers
            DROP CONSTRAINT ck_article_suppliers_preisherkunft,
            DROP COLUMN preis_uebernommen_am,
            DROP COLUMN preis_uebernommen_von,
            DROP COLUMN preis_katalog_eintrag_id,
            DROP COLUMN preis_quelle_stand,
            DROP COLUMN preis_quelle;
        ALTER TABLE domain_shared.katalog_dateiquellen
            DROP CONSTRAINT ck_dateiquellen_partner_nur_preis,
            DROP CONSTRAINT fk_dateiquellen_partner,
            DROP COLUMN partner_id;
    """)
