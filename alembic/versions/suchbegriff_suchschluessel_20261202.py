"""Suchbegriff am Geschaeftspartner, Suchschluessel mit Praefix-Index (02.12.2026).

Revision ID: suchbegriff_suchschluessel_20261202
Revises: crm_betriebsprofil_vvvo_20261202

Nutzervorgaben 02.12.2026: Gesucht wird systemweit nach Suchbegriff, gefuehrt am Geschaeftspartner
(business_partners.matchcode); Geschwindigkeit ist das Wichtigste. Deshalb:

- Fehlende Suchbegriffe werden mengenbasiert nachgetragen: Person "Nachname Vorname", sonst der Name.
- ``suchschluessel`` ist eine generierte Spalte (klein, Umlaute aufgeloest, nur Buchstaben und Ziffern; derselbe
  Ausdruck wie ``app.core.suchbegriff.suchschluessel``). Ein Index ``(tenant_id, suchschluessel text_pattern_ops)``
  traegt die Praefixsuche ``LIKE 'muel%'`` ohne Tabellenscan.
- Artikel: derselbe Schluessel aus Suchbegriff, sonst Bezeichnung.

Die generierte Spalte schreibt die Tabelle einmal neu (Sperre fuer die Dauer der Migration).
"""
from __future__ import annotations

from alembic import op

revision = "suchbegriff_suchschluessel_20261202"
down_revision = "crm_betriebsprofil_vvvo_20261202"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        UPDATE domain_crm.business_partners
        SET matchcode = left(CASE WHEN coalesce(trim(last_name), '') <> ''
                                  THEN trim(trim(last_name) || ' ' || coalesce(trim(first_name), ''))
                                  ELSE regexp_replace(trim(name_1), '\\s+', ' ', 'g') END, 120)
        WHERE coalesce(trim(matchcode), '') = ''
    """)
    op.execute("""
        ALTER TABLE domain_crm.business_partners ADD COLUMN IF NOT EXISTS suchschluessel text
        GENERATED ALWAYS AS (regexp_replace(replace(replace(replace(replace(lower(coalesce(matchcode, '')),
            'ä', 'ae'), 'ö', 'oe'), 'ü', 'ue'), 'ß', 'ss'), '[^a-z0-9]', '', 'g')) STORED
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_business_partners_tenant_suchschluessel "
               "ON domain_crm.business_partners (tenant_id, suchschluessel text_pattern_ops)")
    # Belegsuche (app/services/docflow_creation_context.search_partners): Verknuepfung Lieferant -> Partner, Nummern-
    # Praefix und - fuer Partner ohne Geschaeftspartner - Namenssuche per Trigramm (Kunden haben ihn schon).
    op.execute("CREATE INDEX IF NOT EXISTS ix_lieferanten_partner_id ON domain_einkauf.lieferanten (partner_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_lieferanten_tenant_nr_praefix "
               "ON domain_einkauf.lieferanten (tenant_id, lieferantennummer text_pattern_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_lieferanten_firmenname_trgm "
               "ON domain_einkauf.lieferanten USING gin (firmenname gin_trgm_ops)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_customers_tenant_nr_praefix "
               "ON domain_crm.customers (tenant_id, customer_number text_pattern_ops)")
    op.execute("""
        ALTER TABLE domain_inventory.articles ADD COLUMN IF NOT EXISTS suchschluessel text
        GENERATED ALWAYS AS (regexp_replace(replace(replace(replace(replace(
            lower(coalesce(nullif(trim(suchbegriff), ''), name, '')),
            'ä', 'ae'), 'ö', 'oe'), 'ü', 'ue'), 'ß', 'ss'), '[^a-z0-9]', '', 'g')) STORED
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_articles_tenant_suchschluessel "
               "ON domain_inventory.articles (tenant_id, suchschluessel text_pattern_ops)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS domain_inventory.ix_articles_tenant_suchschluessel")
    op.execute("DROP INDEX IF EXISTS domain_crm.ix_customers_tenant_nr_praefix")
    op.execute("DROP INDEX IF EXISTS domain_einkauf.ix_lieferanten_firmenname_trgm")
    op.execute("DROP INDEX IF EXISTS domain_einkauf.ix_lieferanten_tenant_nr_praefix")
    op.execute("DROP INDEX IF EXISTS domain_einkauf.ix_lieferanten_partner_id")
    op.execute("ALTER TABLE domain_inventory.articles DROP COLUMN IF EXISTS suchschluessel")
    op.execute("DROP INDEX IF EXISTS domain_crm.ix_business_partners_tenant_suchschluessel")
    op.execute("ALTER TABLE domain_crm.business_partners DROP COLUMN IF EXISTS suchschluessel")
    # Nachgetragene Suchbegriffe bleiben: sie sind fachliche Stammdaten und vom Bearbeiter aenderbar.
