"""Uebermittelte Umsatzsteuer-Voranmeldungen unveraenderlich, Berichtigungen versioniert (PR #490, Punkt 7).

* ``version`` und ``berichtigung_von``: Eine Berichtigung verweist auf die zuletzt uebermittelte Fassung desselben
  Zeitraums; die Erstmeldung hat Version 1 und keinen Verweis.
* Je Zeitraum hoechstens eine uebermittelte Erstmeldung und je Fassung hoechstens eine uebermittelte Berichtigung -
  eine Doppelmeldung ist damit ausgeschlossen.
* Eine uebermittelte Anmeldung wird weder geaendert noch geloescht (Trigger ``vat_return_uebermittelt_fest``), GoBD
  Rz. 58 ff.; Korrekturen laufen nur ueber eine neue, verknuepfte Fassung.
* ``domain_erp.zm_meldemonat_festlegungen``: begruendete Festlegung des steuerlich massgeblichen Meldemonats, wenn er
  von den Ausfuehrungsmonaten der Belegkette abweicht (Abnahme 23.12.2026, Grenze 2). Gebunden an die Fassung des
  Nachweises; Antrag und Freigabe durch verschiedene Personen (Vier-Augen); nur fortgeschrieben, die Freigabe wird
  genau einmal nachgetragen.
* Bestehen je Zeitraum schon mehrere uebermittelte Anmeldungen, bricht die Migration mit einem Diagnosebericht ab
  (Mandant, Zeitraum, IDs, Transfertickets) und bereinigt nichts.

Revision ID: ustva_berichtigungskette_20261223
Revises: pos_geldtransit_storno_20261223
"""
from __future__ import annotations

from alembic import op

revision = "ustva_berichtigungskette_20261223"
down_revision = "pos_geldtransit_storno_20261223"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        DECLARE
            bericht text;
        BEGIN
            SELECT string_agg(format('%s %s: %s', tenant_id, period, ids), E'\n' ORDER BY tenant_id, period)
              INTO bericht
              FROM (SELECT tenant_id, period,
                           string_agg(format('%s (Ticket %s, %s)', id, elster_transferticket, submitted_at), ', '
                                      ORDER BY submitted_at) AS ids
                      FROM domain_erp.vat_returns WHERE status = 'submitted'
                     GROUP BY tenant_id, period HAVING count(*) > 1) d;
            IF bericht IS NOT NULL THEN
                RAISE EXCEPTION 'Mehrere uebermittelte Voranmeldungen je Zeitraum - vor der Migration fachlich klaeren, '
                                'welche die Erstmeldung ist (nichts wird automatisch umgedeutet). Betroffen:%', E'\n' || bericht;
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
    op.execute("""
        CREATE TABLE domain_erp.zm_meldemonat_festlegungen (
            id               uuid PRIMARY KEY,
            tenant_id        text NOT NULL,
            position_id      text NOT NULL,
            nachweis_fassung integer NOT NULL CHECK (nachweis_fassung >= 0),
            meldemonat       text NOT NULL CHECK (meldemonat ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'),
            ausfuehrungsmonate text NOT NULL,
            begruendung      text NOT NULL CHECK (length(trim(begruendung)) >= 10),
            nachweisreferenz text NOT NULL CHECK (trim(nachweisreferenz) <> ''),
            beantragt_von    text NOT NULL CHECK (trim(beantragt_von) <> ''),
            beantragt_am     timestamptz NOT NULL DEFAULT now(),
            freigegeben_von  text,
            freigegeben_am   timestamptz,
            FOREIGN KEY (tenant_id, position_id) REFERENCES domain_erp.zm_belegnachweise (tenant_id, position_id),
            CONSTRAINT uq_zm_meldemonat_festlegung UNIQUE (tenant_id, position_id, nachweis_fassung),
            CONSTRAINT ck_zm_festlegung_vier_augen CHECK (freigegeben_von IS NULL OR freigegeben_von <> beantragt_von),
            CONSTRAINT ck_zm_festlegung_freigabe CHECK ((freigegeben_von IS NULL) = (freigegeben_am IS NULL))
        )
    """)
    op.execute("""
        CREATE FUNCTION domain_erp.zm_meldemonat_festlegung_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' OR OLD.freigegeben_von IS NOT NULL
               OR (NEW.id, NEW.tenant_id, NEW.position_id, NEW.nachweis_fassung, NEW.meldemonat, NEW.ausfuehrungsmonate,
                   NEW.begruendung, NEW.nachweisreferenz, NEW.beantragt_von, NEW.beantragt_am)
                  IS DISTINCT FROM
                  (OLD.id, OLD.tenant_id, OLD.position_id, OLD.nachweis_fassung, OLD.meldemonat, OLD.ausfuehrungsmonate,
                   OLD.begruendung, OLD.nachweisreferenz, OLD.beantragt_von, OLD.beantragt_am) THEN
                RAISE EXCEPTION 'Meldemonat-Festlegung % wird nur fortgeschrieben', OLD.id USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER trg_zm_meldemonat_festlegung_fest BEFORE UPDATE OR DELETE ON domain_erp.zm_meldemonat_festlegungen
            FOR EACH ROW EXECUTE FUNCTION domain_erp.zm_meldemonat_festlegung_fest()
    """)
    op.execute("""
        ALTER TABLE domain_erp.zm_meldemonat_festlegungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.zm_meldemonat_festlegungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.zm_meldemonat_festlegungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.zm_meldemonat_festlegungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.zm_meldemonat_festlegungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_erp.zm_meldemonat_festlegungen")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.zm_meldemonat_festlegung_fest()")
    op.execute("DROP TRIGGER IF EXISTS trg_vat_return_uebermittelt_fest ON domain_erp.vat_returns")
    op.execute("DROP FUNCTION IF EXISTS domain_erp.vat_return_uebermittelt_fest()")
    op.execute("DROP INDEX IF EXISTS domain_erp.uq_vat_returns_berichtigung")
    op.execute("DROP INDEX IF EXISTS domain_erp.uq_vat_returns_erstmeldung")
    op.execute("""
        ALTER TABLE domain_erp.vat_returns DROP CONSTRAINT IF EXISTS ck_vat_returns_fassung,
            DROP COLUMN IF EXISTS berichtigung_von, DROP COLUMN IF EXISTS version
    """)
