"""Kartenzahlungen der Kasse auf eigenem Verrechnungskonto (ADR-FIN-CASH-001, FIBU-03).

Bis hierher buchte der Tagesabschluss Kartenzahlungen auf Geldtransit (SKR03 1360 / SKR04 1460), wo auch das Bargeld
zwischen Kasse und Bank steht. Der Acquirer schreibt Kartenumsaetze spaeter, gesammelt und oft abzueglich Gebuehren
gut; auf einem gemeinsamen Konto ist weder der offene Kartenbetrag noch der offene Bargeldtransit zu erkennen.
Kartenzahlungen stehen kuenftig auf SKR03 1361 / SKR04 1461 "Verrechnungskonto Kartenzahlungen".

Die Migration legt das Konto fuer jeden Mandanten an, der einen Kontenrahmen gewaehlt hat und es noch nicht fuehrt
(der Buchungsdienst bebucht nur eigene Konten). **Gebuchtes bleibt, wo es ist** (GoBD Rz. 107 ff.): eine Umbuchung
waere ein Buchungsvorgang mit Beleg, kein Datenbankupdate. Die Nummer ist mit der Buchhaltung abzustimmen und je Kasse
ueberschreibbar.

Revision ID: pos_kartenverrechnung_20261223
Revises: pos_gutscheine_20261222
"""
from __future__ import annotations

from alembic import op

revision = "pos_kartenverrechnung_20261223"
down_revision = "pos_gutscheine_20261222"
branch_labels = None
depends_on = None

_KONTO = {"SKR03": "1361", "SKR04": "1461"}
_NAME = "Verrechnungskonto Kartenzahlungen"


def upgrade() -> None:
    for rahmen, nummer in _KONTO.items():
        op.execute(f"""
            INSERT INTO domain_erp.chart_of_accounts
                (id, tenant_id, account_number, account_name, account_type, category, is_active, description,
                 created_at, updated_at)
            SELECT gen_random_uuid()::text, p.tenant_id, '{nummer}', '{_NAME}', 'asset', 'current_assets', TRUE,
                   'Kartenzahlungen der Kasse bis zur Gutschrift des Acquirers (ADR-FIN-CASH-001 FIBU-03)', NOW(), NOW()
            FROM domain_shared.system_properties p
            WHERE p.property_key = 'finance.kontenrahmen' AND trim(p.property_value) = '{rahmen}'
              AND NOT EXISTS (SELECT 1 FROM domain_erp.chart_of_accounts a
                              WHERE a.tenant_id = p.tenant_id AND a.account_number = '{nummer}')
        """)  # nosec B608 - feste Konstanten dieser Migration


def downgrade() -> None:
    # Nur unbebuchte Konten entfernen: ein bebuchtes Konto ist Teil der Buchfuehrung.
    for nummer in _KONTO.values():
        op.execute(f"""
            DELETE FROM domain_erp.chart_of_accounts a
            WHERE a.account_number = '{nummer}' AND a.account_name = '{_NAME}'
              AND NOT EXISTS (SELECT 1 FROM domain_erp.journal_entry_lines l WHERE l.account_id = a.id)
        """)  # nosec B608 - feste Konstanten dieser Migration
