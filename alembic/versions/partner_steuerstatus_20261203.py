"""Steuerstatus des Geschaeftspartners mit Gueltigkeit und Nachweis (03.12.2026, Steuer-Wave B).

Revision ID: partner_steuerstatus_20261203
Revises: steuersaetze_20261203

Vorgabe ``docs/specs/steuer/steuerfindung-vorgabe-20261203.md`` Abschnitt 3: Steuerstatus Regelbesteuerung,
Durchschnittssatz (§ 24 UStG), Kleinunternehmer, unbekannt - mit gueltig ab/bis, Bestaetigungsdatum und -quelle,
Nachweisdokument und Pruefstatus; der Status kann sich zum Jahreswechsel aendern. Die vorhandene Tabelle
``domain_crm.supplier_tax_profiles`` (Gutschrift) fuehrt das bereits je Geschaeftspartner mit Gueltigkeit; sie wird
erweitert und gilt fuer alle Partner (``supplier_id`` = ``business_partners.partner_id``).

Die Steuerart am Partner (``business_partners.tax_type``, seit 03.12.) beschreibt nur noch die Ansaessigkeit; die
dort erfassten Landwirt-Arten werden als unbestaetigter Status ab heute uebernommen.
"""
from __future__ import annotations

from alembic import op

revision = "partner_steuerstatus_20261203"
down_revision = "steuersaetze_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_crm.supplier_tax_profiles
            ADD COLUMN bestaetigt_am date,
            ADD COLUMN bestaetigungsquelle varchar(200),
            ADD COLUMN nachweis text,
            ADD COLUMN pruefstatus varchar(20) NOT NULL DEFAULT 'unbestaetigt',
            ADD COLUMN umsatzgrenze_24_bestaetigt boolean NOT NULL DEFAULT FALSE,
            ADD CONSTRAINT ck_steuerstatus_art
                CHECK (taxation_type IN ('regular', 'ustg24_flat_rate', 'small_business', 'unknown')),
            ADD CONSTRAINT ck_steuerstatus_pruefung
                CHECK (pruefstatus IN ('unbestaetigt', 'bestaetigt', 'zweifelhaft')),
            ADD CONSTRAINT ck_steuerstatus_zeitraum CHECK (valid_to IS NULL OR valid_to >= valid_from)
    """)
    # Datenuebernahme - woertlich wie UEBERNAHME (statisch auswertbar; der Test prueft die Gleichheit).
    op.execute("""
    INSERT INTO domain_crm.supplier_tax_profiles (id, supplier_id, tenant_id, taxation_type, valid_from,
        bestaetigungsquelle, notes, created_at)
    SELECT gen_random_uuid()::text, bp.partner_id, bp.tenant_id,
           CASE bp.tax_type WHEN 'landwirt_pauschal' THEN 'ustg24_flat_rate' ELSE 'regular' END,
           current_date, 'Uebernahme aus der Steuerart am Partner', 'Migration partner_steuerstatus_20261203', now()
    FROM domain_crm.business_partners bp
    WHERE bp.tax_type IN ('landwirt_pauschal', 'landwirt_optierend')
      AND NOT EXISTS (SELECT 1 FROM domain_crm.supplier_tax_profiles p
                      WHERE p.supplier_id = bp.partner_id AND p.tenant_id = bp.tenant_id)
    """)
    op.execute("UPDATE domain_crm.business_partners SET tax_type = 'inland' "
               "WHERE tax_type IN ('landwirt_pauschal', 'landwirt_optierend')")


#: Datenuebernahme (nur DML, im Test einzeln pruefbar): Landwirt-Steuerarten -> unbestaetigter Status ab heute.
UEBERNAHME = (
    """
    INSERT INTO domain_crm.supplier_tax_profiles (id, supplier_id, tenant_id, taxation_type, valid_from,
        bestaetigungsquelle, notes, created_at)
    SELECT gen_random_uuid()::text, bp.partner_id, bp.tenant_id,
           CASE bp.tax_type WHEN 'landwirt_pauschal' THEN 'ustg24_flat_rate' ELSE 'regular' END,
           current_date, 'Uebernahme aus der Steuerart am Partner', 'Migration partner_steuerstatus_20261203', now()
    FROM domain_crm.business_partners bp
    WHERE bp.tax_type IN ('landwirt_pauschal', 'landwirt_optierend')
      AND NOT EXISTS (SELECT 1 FROM domain_crm.supplier_tax_profiles p
                      WHERE p.supplier_id = bp.partner_id AND p.tenant_id = bp.tenant_id)
    """,
    "UPDATE domain_crm.business_partners SET tax_type = 'inland' "
    "WHERE tax_type IN ('landwirt_pauschal', 'landwirt_optierend')",
)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE domain_crm.supplier_tax_profiles
            DROP CONSTRAINT IF EXISTS ck_steuerstatus_zeitraum,
            DROP CONSTRAINT IF EXISTS ck_steuerstatus_pruefung,
            DROP CONSTRAINT IF EXISTS ck_steuerstatus_art,
            DROP COLUMN IF EXISTS umsatzgrenze_24_bestaetigt,
            DROP COLUMN IF EXISTS pruefstatus,
            DROP COLUMN IF EXISTS nachweis,
            DROP COLUMN IF EXISTS bestaetigungsquelle,
            DROP COLUMN IF EXISTS bestaetigt_am
    """)
