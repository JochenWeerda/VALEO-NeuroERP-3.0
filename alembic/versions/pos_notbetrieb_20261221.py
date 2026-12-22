"""TSE-Ausfall und Notbetrieb der Kasse (ADR kasse-neuaufbau-20261221, Schritt K5).

``domain_pos.pos_tse_ausfaelle`` haelt je Kasse den Zeitraum, in dem die TSE nicht antwortete (Beginn mit dem ersten
gescheiterten Aufruf, Ende mit dem naechsten gelungenen) und die Zahl der Vorgaenge ohne Signatur. Hoechstens ein
offener Ausfall je Kasse.

``domain_pos.pos_klaerfaelle`` ist die Klaerliste: Notbons, die der Server nicht glatt buchen konnte (Preis weicht ab,
Sachkunde fehlt, Kassentag schon abgeschlossen, Artikel unbekannt, Freigabe verweigert). Ein Klaerfall wird erledigt,
nicht geloescht; der Anlass bleibt unveraendert.

Beide Tabellen sind neu und leer.

Revision ID: pos_notbetrieb_20261221
Revises: pos_kassentag_20261221
"""
from __future__ import annotations

from alembic import op

revision = "pos_notbetrieb_20261221"
down_revision = "pos_kassentag_20261221"
branch_labels = None
depends_on = None

_RLS = """
        ALTER TABLE domain_pos.{t} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_pos.{t} FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_pos.{t} FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_pos.{t} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_pos.{t} FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
"""


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_pos.pos_tse_ausfaelle (
            id         uuid PRIMARY KEY,
            tenant_id  text NOT NULL,
            kasse      text NOT NULL,
            beginn     timestamptz NOT NULL DEFAULT now(),
            ende       timestamptz,
            grund      text NOT NULL,
            vorgaenge  integer NOT NULL DEFAULT 0,
            CONSTRAINT ck_pos_tse_ausfall_zeit CHECK (ende IS NULL OR ende >= beginn),
            CONSTRAINT ck_pos_tse_ausfall_vorgaenge CHECK (vorgaenge >= 0)
        );
        CREATE UNIQUE INDEX uq_pos_tse_ausfall_offen ON domain_pos.pos_tse_ausfaelle (tenant_id, kasse)
            WHERE ende IS NULL;
        CREATE INDEX ix_pos_tse_ausfall_beginn ON domain_pos.pos_tse_ausfaelle (tenant_id, beginn DESC);
        COMMENT ON TABLE domain_pos.pos_tse_ausfaelle IS
            'Zeitraeume ohne erreichbare TSE je Kasse (ADR kasse-neuaufbau-20261221; K5)';

        CREATE TABLE domain_pos.pos_klaerfaelle (
            id            uuid PRIMARY KEY,
            tenant_id     text NOT NULL,
            beleg_id      uuid,
            offline_id    text,
            anlass        text NOT NULL,
            text          text NOT NULL,
            erstellt_am   timestamptz NOT NULL DEFAULT now(),
            erledigt_am   timestamptz,
            erledigt_von  text,
            erledigung    text,
            CONSTRAINT ck_pos_klaerfall_anlass CHECK (anlass IN ('preis', 'sachkunde', 'kassentag', 'artikel', 'freigabe')),
            CONSTRAINT ck_pos_klaerfall_erledigt CHECK (
                (erledigt_am IS NULL AND erledigt_von IS NULL AND erledigung IS NULL)
                OR (erledigt_am IS NOT NULL AND erledigt_von IS NOT NULL AND length(btrim(erledigung)) > 0))
        );
        CREATE INDEX ix_pos_klaerfall_offen ON domain_pos.pos_klaerfaelle (tenant_id, erstellt_am DESC)
            WHERE erledigt_am IS NULL;
        COMMENT ON TABLE domain_pos.pos_klaerfaelle IS
            'Klaerliste der Kasse fuer nachgereichte Notbons (ADR kasse-neuaufbau-20261221; K5)';
        CREATE FUNCTION domain_pos.pos_klaerfall_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' OR OLD.erledigt_am IS NOT NULL OR NEW.anlass <> OLD.anlass OR NEW.text <> OLD.text
               OR NEW.beleg_id IS DISTINCT FROM OLD.beleg_id OR NEW.offline_id IS DISTINCT FROM OLD.offline_id
               OR NEW.erstellt_am <> OLD.erstellt_am OR NEW.tenant_id <> OLD.tenant_id THEN
                RAISE EXCEPTION 'Ein Klaerfall wird erledigt, nicht geaendert oder geloescht.'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER trg_pos_klaerfall_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_klaerfaelle
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_klaerfall_fest();
    """ + _RLS.format(t="pos_tse_ausfaelle") + _RLS.format(t="pos_klaerfaelle"))


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_pos.pos_klaerfaelle;
        DROP FUNCTION domain_pos.pos_klaerfall_fest();
        DROP TABLE domain_pos.pos_tse_ausfaelle;
    """)
