"""Abgleich des Geldtransits zwischen Kasse und Bank (ADR-FIN-CASH-001, GT-01 bis GT-04).

``domain_pos.pos_transit_abgleiche`` haelt fest, welche Kontoauszugszeile welchen Transitvorgang (Bareinzahlung zur
Bank oder Wechselgeld von der Bank) mit welchem Betrag bestaetigt hat, und die Buchung Bank gegen Geldtransit. Eine
Bankzeile bestaetigt genau einmal (GT-03, ``uq_pos_transit_abgleich_zeile``); Teilbetraege sind erlaubt (GT-04). Die
Tabelle wird nur fortgeschrieben (Trigger ``pos_transit_abgleich_fest``).

Revision ID: pos_geldtransit_20261223
Revises: pos_ebelege_20261223
"""
from __future__ import annotations

from alembic import op

revision = "pos_geldtransit_20261223"
down_revision = "pos_ebelege_20261223"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_pos.pos_transit_abgleiche (
            id                 uuid PRIMARY KEY,
            tenant_id          text NOT NULL,
            bewegung_id        uuid NOT NULL REFERENCES domain_pos.pos_kassenbewegungen (id),
            statement_line_id  text NOT NULL,
            betrag             numeric(14, 2) NOT NULL,
            journal_id         text NOT NULL,
            bestaetigt_von     text NOT NULL,
            bestaetigt_am      timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_pos_transit_abgleich_betrag CHECK (betrag > 0),
            CONSTRAINT uq_pos_transit_abgleich_zeile UNIQUE (tenant_id, statement_line_id)
        );
        CREATE INDEX ix_pos_transit_abgleich_bewegung ON domain_pos.pos_transit_abgleiche (tenant_id, bewegung_id);
        COMMENT ON TABLE domain_pos.pos_transit_abgleiche IS
            'Bestaetigung des Geldtransits Kasse/Bank durch den Kontoauszug (ADR-FIN-CASH-001 GT-01 bis GT-04)';

        CREATE FUNCTION domain_pos.pos_transit_abgleich_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Abgleiche des Geldtransits werden fortgeschrieben, nicht geaendert oder geloescht.'
                USING ERRCODE = 'check_violation';
        END $$;
        CREATE TRIGGER trg_pos_transit_abgleich_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_transit_abgleiche
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_transit_abgleich_fest();

        ALTER TABLE domain_pos.pos_transit_abgleiche ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_pos.pos_transit_abgleiche FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_pos.pos_transit_abgleiche FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_pos.pos_transit_abgleiche FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_pos.pos_transit_abgleiche FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_pos.pos_transit_abgleiche;
        DROP FUNCTION domain_pos.pos_transit_abgleich_fest();
    """)
