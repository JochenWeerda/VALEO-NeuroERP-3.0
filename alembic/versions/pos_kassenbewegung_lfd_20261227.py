"""Kassenbewegungen: laufende Erfassungsnummer ``lfd`` statt Uhrzeit als Reihenfolge.

Revision ID: pos_kassenbewegung_lfd_20261227
Revises: ers_alttabellen_entfernen_20261226
Create Date: 2026-12-27

Das Kassenbuch sortierte die Bewegungen eines Kassentags nach ``erstellt_am`` (``now()`` des Servers). Eine Uhr darf
zurueckspringen - die Docker-VM unter Windows stellt sie unter Last ruckartig nach -, dann stand der Anfangsbestand
hinter der ersten Einzahlung (test_pos_geldtransit kippte deshalb selten, 24.12. und 27.12.2026). Die
Erfassungsfolge ist eine Eigenschaft der Buchung, nicht der Uhr: Identitaetsspalte, vergeben in Einfuegereihenfolge.
Bestehende Zeilen werden beim Anlegen in physischer Reihenfolge nummeriert (DDL, kein UPDATE - die
Unveraenderbarkeit der Kassenbewegungen bleibt unberuehrt).
"""
from __future__ import annotations

from alembic import op

revision = "pos_kassenbewegung_lfd_20261227"
down_revision = "ers_alttabellen_entfernen_20261226"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_pos.pos_kassenbewegungen ADD COLUMN lfd bigint GENERATED ALWAYS AS IDENTITY")
    op.execute("COMMENT ON COLUMN domain_pos.pos_kassenbewegungen.lfd IS "
               "'Erfassungsfolge im Kassenbuch (unabhaengig von der Serveruhr).'")
    op.execute("CREATE INDEX ix_pos_kassenbewegungen_tag_lfd ON domain_pos.pos_kassenbewegungen (kassentag_id, lfd)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS domain_pos.ix_pos_kassenbewegungen_tag_lfd")
    op.execute("ALTER TABLE domain_pos.pos_kassenbewegungen DROP COLUMN lfd")
