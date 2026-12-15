"""Artikelmerkmale je an einem Ort (Plan 15.12.2026, Paket 2.1; Coverage-Matrix Artikelmodell Abschnitt 6).

- Chargenpflicht: ``chargenpflicht`` fuehrt (Maske, Belegposition, FEFO); ``chargen_nr_erforderlich`` war die zweite
  Spalte derselben Sache.
- Bio: ``bio_kennzeichnung`` fuehrt (Maske, Portal-Shop); ``bioware`` war die zweite Spalte.
- Alternative EAN: ``alt_ean_code`` am Artikel (wie L3 "alternative EAN"); die Tabelle ``article_alternative_eans``
  legte nur ``create_all`` an, keine Migration, und niemand las sie.
- Lieferant: nur ``domain_inventory.article_suppliers`` (Partner, Lieferanten-Art.-Nr., bevorzugt, Preis). Am Artikel
  standen dazu ``supplier_number``, ``lieferantennummer`` und ``lieferanten_artikelnummer`` - ohne Bezug auf einen
  Partner; in der Entwicklungsdatenbank nur DEMO-Nummern, die keinem Partner gehoeren.

Gesetzte Werte der entfallenden Spalten gehen vorher in die fuehrende ueber (ODER), damit nichts verloren geht.

Revision ID: artikel_merkmale_einort_20261215
Revises: partnersuche_plz_ort_20261215
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "artikel_merkmale_einort_20261215"
down_revision = "partnersuche_plz_ort_20261215"
branch_labels = None
depends_on = None

_ARTIKEL = "domain_inventory.articles"
_LIEFERANT = ("supplier_number", "lieferantennummer", "lieferanten_artikelnummer")

# Volltextsuche des Artikels (add_article_fulltext_search_20260222) las die Lieferanten-Art.-Nr. am Artikel. Sie
# liest jetzt die alternative EAN; die Lieferanten-Art.-Nr. steht je Lieferant in article_suppliers.
_SUCHE = """
CREATE OR REPLACE FUNCTION domain_inventory.articles_search_vector_update()
RETURNS trigger AS $$
BEGIN
    NEW.search_vector :=
        setweight(to_tsvector('german', coalesce(NEW.article_number, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.name, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.suchbegriff, '')), 'A') ||
        setweight(to_tsvector('german', coalesce(NEW.short_description, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(NEW.matchcode2, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(NEW.barcode, '')), 'B') ||
        setweight(to_tsvector('german', coalesce(NEW.description, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.hersteller, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.warengruppe, '')), 'C') ||
        setweight(to_tsvector('german', coalesce(NEW.description2, '')), 'D') ||
        setweight(to_tsvector('german', coalesce(NEW.ean_code, '')), 'D') ||
        setweight(to_tsvector('german', coalesce(NEW.{zweite}, '')), 'D') ||
        setweight(to_tsvector('german', coalesce(NEW.kunden_artikelnummer, '')), 'D');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

# destruktiv: chargen_nr_erforderlich/bioware sind Zweitspalten von chargenpflicht/bio_kennzeichnung (Werte vorher per
# ODER uebernommen); article_alternative_eans legte nur create_all an, niemand las oder schrieb sie; die drei
# Lieferantenspalten trugen keinen Partnerbezug (nur DEMO-Nummern). Entwicklungsphase ohne Produktivdaten
# (Entscheidung 08.12.2026); das downgrade legt die Spalten leer wieder an.


def upgrade() -> None:
    op.execute(f"UPDATE {_ARTIKEL} SET chargenpflicht = TRUE WHERE chargen_nr_erforderlich AND NOT chargenpflicht")
    op.execute(f"UPDATE {_ARTIKEL} SET bio_kennzeichnung = TRUE WHERE bioware AND NOT bio_kennzeichnung")
    op.drop_column("articles", "chargen_nr_erforderlich", schema="domain_inventory")
    op.drop_column("articles", "bioware", schema="domain_inventory")
    op.execute("DROP TABLE IF EXISTS domain_inventory.article_alternative_eans")
    op.execute(_SUCHE.replace("{zweite}", "alt_ean_code"))
    for spalte in _LIEFERANT:
        op.drop_column("articles", spalte, schema="domain_inventory")


def downgrade() -> None:
    for spalte in reversed(_LIEFERANT):
        op.add_column("articles", sa.Column(spalte, sa.String(50), nullable=True), schema="domain_inventory")
    op.execute(_SUCHE.replace("{zweite}", "lieferanten_artikelnummer"))
    op.add_column("articles", sa.Column("bioware", sa.Boolean(), nullable=True, server_default=sa.text("false")),
                  schema="domain_inventory")
    op.add_column("articles", sa.Column("chargen_nr_erforderlich", sa.Boolean(), nullable=True,
                                        server_default=sa.text("false")), schema="domain_inventory")
    op.execute(f"UPDATE {_ARTIKEL} SET chargen_nr_erforderlich = chargenpflicht, bioware = bio_kennzeichnung")
