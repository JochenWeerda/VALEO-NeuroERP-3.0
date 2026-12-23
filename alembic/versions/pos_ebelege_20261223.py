"""Elektronischer Beleg der Kasse mit Zustimmung des Empfaengers (ADR-FIN-CASH-001, BON-02).

Nach Paragraf 6 Satz 2 KassenSichV darf der Beleg elektronisch bereitgestellt werden, wenn der Empfaenger zustimmt.
``domain_pos.pos_ebelege`` haelt je versandtem E-Beleg fest: welcher Bon, an wen, wann die Zustimmung erfasst wurde und
von wem, und die Message-ID des Versands. Eine Zeile entsteht erst, wenn der Mailserver die Nachricht angenommen hat;
ein gescheiterter Versand behauptet nichts. Die Tabelle wird nur fortgeschrieben (Trigger ``pos_ebeleg_fest``).

Revision ID: pos_ebelege_20261223
Revises: pos_kartenverrechnung_20261223
"""
from __future__ import annotations

from alembic import op

revision = "pos_ebelege_20261223"
down_revision = "pos_kartenverrechnung_20261223"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_pos.pos_ebelege (
            id                      uuid PRIMARY KEY,
            tenant_id               text NOT NULL,
            bon_id                  text NOT NULL,
            belegnummer             text NOT NULL,
            empfaenger              text NOT NULL,
            zustimmung_am           timestamptz NOT NULL,
            zustimmung_erfasst_von  text NOT NULL,
            message_id              text NOT NULL,
            versendet_am            timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_pos_ebeleg_empfaenger CHECK (position('@' in empfaenger) > 1)
        );
        CREATE INDEX ix_pos_ebeleg_bon ON domain_pos.pos_ebelege (tenant_id, bon_id);
        COMMENT ON TABLE domain_pos.pos_ebelege IS
            'Versandte E-Belege mit Zustimmung des Empfaengers (Paragraf 6 KassenSichV; ADR-FIN-CASH-001 BON-02)';

        CREATE FUNCTION domain_pos.pos_ebeleg_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Versandte E-Belege werden fortgeschrieben, nicht geaendert oder geloescht.'
                USING ERRCODE = 'check_violation';
        END $$;
        CREATE TRIGGER trg_pos_ebeleg_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_ebelege
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_ebeleg_fest();

        ALTER TABLE domain_pos.pos_ebelege ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_pos.pos_ebelege FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_pos.pos_ebelege FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_pos.pos_ebelege FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_pos.pos_ebelege FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_pos.pos_ebelege;
        DROP FUNCTION domain_pos.pos_ebeleg_fest();
    """)
