"""Vertreter am Geschaeftspartner (Vorgabe 14.12.2026: Belegeinstieg wie L3).

Der Beleg uebernimmt den Vertreter aus dem Stamm des Kunden. Gespeichert wird die Vertreternummer aus
``domain_shared.crm_vertreter`` (wie in L3 ein Kuerzel, z. B. "JW"); der Fremdschluessel haelt sie am Vertreterstamm des
Mandanten. Wird ein Vertreter geloescht, verliert der Partner nur die Zuordnung.
"""
from alembic import op

revision = "vertreter_am_partner_20261214"
down_revision = "nebenkostenvorgaben_20261214"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_crm.business_partners ADD COLUMN vertreter_nr varchar(20);
        ALTER TABLE domain_crm.business_partners ADD CONSTRAINT fk_business_partners_vertreter
            FOREIGN KEY (tenant_id, vertreter_nr) REFERENCES domain_shared.crm_vertreter (tenant_id, vertreter_nr)
            ON UPDATE CASCADE ON DELETE SET NULL (vertreter_nr);
        CREATE INDEX ix_business_partners_vertreter ON domain_crm.business_partners (tenant_id, vertreter_nr)
            WHERE vertreter_nr IS NOT NULL;
        COMMENT ON COLUMN domain_crm.business_partners.vertreter_nr IS
            'Zustaendiger Vertreter (crm_vertreter.vertreter_nr); Vorbelegung im Belegkopf (organisation.vertreter).';
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS domain_crm.ix_business_partners_vertreter;
        ALTER TABLE domain_crm.business_partners DROP CONSTRAINT IF EXISTS fk_business_partners_vertreter;
        ALTER TABLE domain_crm.business_partners DROP COLUMN IF EXISTS vertreter_nr;
    """)
