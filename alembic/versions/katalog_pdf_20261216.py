"""Katalogdateien im Format PDF (ADR artikelvarianten-katalogquellen-20261215, Schritt K5, Teil b).

PDF-Preislisten und Datenblaetter: Tabellen ohne KI, freier Text als KI-Vorschlag ueber das LLM-Gateway.

Revision ID: katalog_pdf_20261216
Revises: sorteneigenschaften_20261216
Create Date: 2026-12-16
"""
from alembic import op

revision = "katalog_pdf_20261216"
down_revision = "sorteneigenschaften_20261216"
branch_labels = None
depends_on = None


def _formate(werte: str) -> str:
    return f"""
        ALTER TABLE domain_shared.katalog_dateiquellen DROP CONSTRAINT ck_dateiquellen_format;
        ALTER TABLE domain_shared.katalog_dateiquellen ADD CONSTRAINT ck_dateiquellen_format
            CHECK (format IN ({werte}));
    """


def upgrade() -> None:
    op.execute(_formate("'csv', 'xlsx', 'json', 'xml', 'pdf'"))


def downgrade() -> None:
    # Importlaeufe sind Protokoll und verweisen auf ihre Dateiquelle - nichts still loeschen, sondern abbrechen.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_shared.katalog_dateiquellen WHERE format = 'pdf') THEN
                RAISE EXCEPTION 'PDF-Dateiquellen vorhanden; vor dem Zurueckrollen auf ein anderes Format umstellen';
            END IF;
        END $$;
    """)
    op.execute(_formate("'csv', 'xlsx', 'json', 'xml'"))
