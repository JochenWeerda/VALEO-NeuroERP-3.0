"""Uebermittelte Umsatzsteuer-Voranmeldungen unveraenderlich, Berichtigungen versioniert (PR #490, Punkt 7).

* ``version`` und ``berichtigung_von``: Eine Berichtigung verweist auf die zuletzt uebermittelte Fassung desselben
  Zeitraums; die Erstmeldung hat Version 1 und keinen Verweis.
* Je Zeitraum hoechstens eine uebermittelte Erstmeldung und je Fassung hoechstens eine uebermittelte Berichtigung -
  eine Doppelmeldung ist damit ausgeschlossen.
* Eine uebermittelte Anmeldung wird weder geaendert noch geloescht (Trigger ``vat_return_uebermittelt_fest``), GoBD
  Rz. 58 ff.; Korrekturen laufen nur ueber eine neue, verknuepfte Fassung.

Revision ID: ustva_berichtigungskette_20261223
Revises: pos_geldtransit_20261223
"""
from __future__ import annotations

from alembic import op

revision = "ustva_berichtigungskette_20261223"
down_revision = "pos_geldtransit_20261223"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM domain_erp.vat_returns WHERE status = 'submitted'
                       GROUP BY tenant_id, period HAVING count(*) > 1) THEN
                RAISE EXCEPTION 'Mehrere uebermittelte Voranmeldungen je Zeitraum: vor der Migration fachlich klaeren, '
                                'welche die Erstmeldung ist (nichts wird automatisch umgedeutet).';
            END IF;
        END $$
    """)
    op.execute("""
        ALTER TABLE domain_erp.vat_returns
            ADD COLUMN version integer NOT NULL DEFAULT 1,
            ADD COLUMN berichtigung_von character varying REFERENCES domain_erp.vat_returns (id),
            ADD CONSTRAINT ck_vat_returns_fassung CHECK (
                (berichtigung_von IS NULL AND version = 1) OR (berichtigung_von IS NOT NULL AND version > 1))
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_vat_returns_erstmeldung ON domain_erp.vat_returns (tenant_id, period)
            WHERE status = 'submitted' AND berichtigung_von IS NULL
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_vat_returns_berichtigung ON domain_erp.vat_returns (tenant_id, berichtigung_von)
            WHERE status = 'submitted' AND berichtigung_von IS NOT NULL
    """)
    op.execute("""
        CREATE FUNCTION domain_erp.vat_return_uebermittelt_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status = 'submitted' THEN
                RAISE EXCEPTION 'Uebermittelte Voranmeldung % wird nur fortgeschrieben - Korrektur nur als Berichtigung',
                    OLD.id USING ERRCODE = 'check_violation';
            END IF;
            IF TG_OP = 'UPDATE' AND (NEW.version, NEW.berichtigung_von, NEW.period, NEW.tenant_id)
                    IS DISTINCT FROM (OLD.version, OLD.berichtigung_von, OLD.period, OLD.tenant_id) THEN
                RAISE EXCEPTION 'Zeitraum und Fassung einer Voranmeldung sind fest' USING ERRCODE = 'check_violation';
            END IF;
            RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER trg_vat_return_uebermittelt_fest BEFORE UPDATE OR DELETE ON domain_erp.vat_returns
            FOR EACH ROW EXECUTE FUNCTION domain_erp.vat_return_uebermittelt_fest()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_vat_return_uebermittelt_fest ON domain_erp.vat_returns")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.vat_return_uebermittelt_fest()")
    op.execute("DROP INDEX IF EXISTS domain_erp.uq_vat_returns_berichtigung")
    op.execute("DROP INDEX IF EXISTS domain_erp.uq_vat_returns_erstmeldung")
    op.execute("""
        ALTER TABLE domain_erp.vat_returns DROP CONSTRAINT IF EXISTS ck_vat_returns_fassung,
            DROP COLUMN IF EXISTS berichtigung_von, DROP COLUMN IF EXISTS version
    """)
