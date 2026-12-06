"""Mitglieder-Nebenbuch der Genossenschaft: Geschaeftsguthaben als Einzelbewegungen (M3, 30.11.2026, ADR-087).

Revision ID: geno_nebenbuch_20261130
Revises: geno_ergebnisverwendung_lauf_20261129

Bis hierher war das Geschaeftsguthaben "Anteile mal Nennwert" - eine Rechnung, die nur stimmt, solange jeder Anteil
sofort voll eingezahlt ist und nie ein Verlust abgeschrieben oder ein Gewinn zugeschrieben wurde. Die Satzung erlaubt
10 % Einzahlung auf weitere Anteile (RWG § 37 Abs. 3) und verlangt Zuschreibung bis zur Volleinzahlung (§ 42a, § 43).

- ``domain_shared.geno_guthabenbewegungen``: jede Veraenderung des Geschaeftsguthabens in Euro mit Vorzeichen, Beleg
  und Quelle. Ein Saldo wird nie gespeichert, immer summiert (GoBD: keine unprotokollierte Saldoaenderung).
  ``(tenant_id, art, quelle_id, mitglieds_id)`` eindeutig: ein Lauf schreibt einem Mitglied nicht zweimal zu.
- ``genossenschaft_mitglieder.business_partner_id``: das Mitglied am zentralen Geschaeftspartner (Kunde, Lieferant und
  Mitglied zugleich). Nullable - bestehende Mitglieder ohne Partner bleiben gueltig.
- Bestehende Anteilsbewegungen werden als Einzahlung, Rueckzahlung bzw. Uebertragung nachgetragen, damit Register und
  Nebenbuch ab der Migration gleich sind.

DDL als feste Texte, damit es statisch pruefbar bleibt.
"""
from __future__ import annotations

from alembic import op

revision = "geno_nebenbuch_20261130"
down_revision = "geno_ergebnisverwendung_lauf_20261129"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE domain_shared.genossenschaft_mitglieder ADD COLUMN business_partner_id varchar(36)")
    op.execute("""
        CREATE TABLE domain_shared.geno_guthabenbewegungen (
            id text PRIMARY KEY,
            tenant_id varchar(36) NOT NULL DEFAULT public.rls_current_tenant(),
            mitglieds_id varchar(36) NOT NULL REFERENCES domain_shared.genossenschaft_mitglieder (id),
            datum date NOT NULL,
            art text NOT NULL CHECK (art IN ('EINZAHLUNG', 'RUECKZAHLUNG', 'UEBERTRAG_AN', 'UEBERTRAG_AB',
                'DIVIDENDE_ZUSCHREIBUNG', 'RUECKVERGUETUNG_ZUSCHREIBUNG', 'VERLUSTABSCHREIBUNG')),
            betrag numeric(14, 2) NOT NULL CHECK (betrag <> 0),
            journal_entry_id text,
            quelle_id text NOT NULL,
            bemerkung text,
            erfasst_von text,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_geno_guthaben_vorzeichen CHECK (
                (art IN ('EINZAHLUNG', 'UEBERTRAG_AN', 'DIVIDENDE_ZUSCHREIBUNG', 'RUECKVERGUETUNG_ZUSCHREIBUNG')
                    AND betrag > 0)
                OR (art IN ('RUECKZAHLUNG', 'UEBERTRAG_AB', 'VERLUSTABSCHREIBUNG') AND betrag < 0)),
            CONSTRAINT uq_geno_guthaben_quelle UNIQUE (tenant_id, art, quelle_id, mitglieds_id)
        )
    """)
    op.execute("CREATE INDEX ix_geno_guthaben_mitglied ON domain_shared.geno_guthabenbewegungen "
               "(tenant_id, mitglieds_id, datum)")
    op.execute("""
        INSERT INTO domain_shared.geno_guthabenbewegungen
            (id, tenant_id, mitglieds_id, datum, art, betrag, journal_entry_id, quelle_id, bemerkung, erfasst_von)
        SELECT b.id, b.tenant_id, b.mitglieds_id, b.datum,
               CASE b.bewegungstyp
                   WHEN 'ZEICHNUNG' THEN 'EINZAHLUNG' WHEN 'ERHOEHUNG' THEN 'EINZAHLUNG'
                   WHEN 'TEILRUECKZAHLUNG' THEN 'RUECKZAHLUNG' WHEN 'VOLLRUECKZAHLUNG' THEN 'RUECKZAHLUNG'
                   WHEN 'UEBERTRAGUNG_AN' THEN 'UEBERTRAG_AN' ELSE 'UEBERTRAG_AB' END,
               CASE WHEN b.bewegungstyp IN ('ZEICHNUNG', 'ERHOEHUNG', 'UEBERTRAGUNG_AN') THEN b.wert_eur
                    ELSE -b.wert_eur END,
               b.journal_entry_id, b.id, 'aus Anteilsbewegung (Migration 30.11.2026)', b.erfasst_durch
        FROM domain_shared.genossenschaft_anteilsbewegungen b
        WHERE b.wert_eur <> 0
    """)
    op.execute("""
        ALTER TABLE domain_shared.geno_guthabenbewegungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_shared.geno_guthabenbewegungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_shared.geno_guthabenbewegungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_shared.geno_guthabenbewegungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_shared.geno_guthabenbewegungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.geno_guthabenbewegungen")
    op.execute("ALTER TABLE domain_shared.genossenschaft_mitglieder DROP COLUMN IF EXISTS business_partner_id")
