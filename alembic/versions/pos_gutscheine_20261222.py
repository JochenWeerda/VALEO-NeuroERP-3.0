"""Gutscheine der Kasse (ADR kasse-neuaufbau-20261221, Schritt K6a).

``domain_pos.pos_gutscheine`` haelt jeden an der Kasse verkauften Mehrzweckgutschein mit Code, Wert und Frist.
``domain_pos.pos_gutschein_bewegungen`` ist sein Konto: Ausgabe (+Wert), Einloesung (-Betrag), Rueckbuchung bei
Storno (+Betrag). Der Restwert ist die Summe der Bewegungen. Beide Tabellen werden nur fortgeschrieben, nie geaendert
oder geloescht (Trigger ``pos_gutschein_fest``).

``pos_tagesabschluesse`` haelt ausgegebene und eingeloeste Gutscheine des Tages fest (Z-Bon, Buchung auf 1700).

``domain_erp.gift_cards`` war ein Stumpf ohne Fachspalten (frisch nur id, tenant_id, created_at), den keine Maske
fuellen konnte; er faellt weg. Entwicklungsphase, keine Produktivdaten.

Revision ID: pos_gutscheine_20261222
Revises: pos_notbetrieb_20261221
"""
from __future__ import annotations

from alembic import op

revision = "pos_gutscheine_20261222"
down_revision = "pos_notbetrieb_20261221"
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
    # destruktiv: domain_erp.gift_cards ist ein Stumpf ohne Fachspalten, frisch leer; keine Maske konnte ihn fuellen
    # (Entwicklungsphase ohne Produktivdaten). Die Gutscheine der Kasse stehen in domain_pos.pos_gutscheine.
    op.execute("""
        CREATE TABLE domain_pos.pos_gutscheine (
            id             uuid PRIMARY KEY,
            tenant_id      text NOT NULL,
            code           text NOT NULL,
            wert           numeric(12, 2) NOT NULL,
            gueltig_bis    date NOT NULL,
            kasse          text NOT NULL,
            vorgang        text NOT NULL,
            ausgegeben_am  timestamptz NOT NULL DEFAULT now(),
            ausgegeben_von text NOT NULL,
            CONSTRAINT ck_pos_gutschein_wert CHECK (wert > 0 AND wert <= 10000),
            CONSTRAINT ck_pos_gutschein_code CHECK (code ~ '^[A-Z0-9]{4}(-[A-Z0-9]{4}){2}$'),
            CONSTRAINT uq_pos_gutschein_code UNIQUE (tenant_id, code),
            CONSTRAINT uq_pos_gutschein_vorgang UNIQUE (tenant_id, vorgang)
        );
        COMMENT ON TABLE domain_pos.pos_gutscheine IS
            'An der Kasse verkaufte Mehrzweckgutscheine (ADR kasse-neuaufbau-20261221; K6a)';

        CREATE TABLE domain_pos.pos_gutschein_bewegungen (
            id            uuid PRIMARY KEY,
            tenant_id     text NOT NULL,
            gutschein_id  uuid NOT NULL REFERENCES domain_pos.pos_gutscheine (id),
            art           text NOT NULL,
            betrag        numeric(12, 2) NOT NULL,
            vorgang       text NOT NULL,
            erstellt_am   timestamptz NOT NULL DEFAULT now(),
            erstellt_von  text NOT NULL,
            CONSTRAINT ck_pos_gutschein_bewegung_art CHECK (
                (art IN ('ausgabe', 'rueckbuchung') AND betrag > 0) OR (art = 'einloesung' AND betrag < 0)),
            CONSTRAINT uq_pos_gutschein_bewegung UNIQUE (tenant_id, gutschein_id, vorgang, art)
        );
        CREATE INDEX ix_pos_gutschein_bewegung ON domain_pos.pos_gutschein_bewegungen (tenant_id, gutschein_id);
        COMMENT ON TABLE domain_pos.pos_gutschein_bewegungen IS
            'Konto je Gutschein: Ausgabe, Einloesung, Rueckbuchung (ADR kasse-neuaufbau-20261221; K6a)';

        CREATE FUNCTION domain_pos.pos_gutschein_fest() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Gutscheine und ihre Bewegungen werden fortgeschrieben, nicht geaendert oder geloescht.'
                USING ERRCODE = 'check_violation';
        END $$;
        CREATE TRIGGER trg_pos_gutschein_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_gutscheine
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_gutschein_fest();
        CREATE TRIGGER trg_pos_gutschein_bewegung_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_gutschein_bewegungen
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_gutschein_fest();

        ALTER TABLE domain_pos.pos_tagesabschluesse
            ADD COLUMN gutscheine_ausgegeben numeric(12, 2) NOT NULL DEFAULT 0,
            ADD COLUMN gutscheine_eingeloest numeric(12, 2) NOT NULL DEFAULT 0;

        DROP TABLE IF EXISTS domain_erp.gift_cards;
    """ + _RLS.format(t="pos_gutscheine") + _RLS.format(t="pos_gutschein_bewegungen"))


def downgrade() -> None:
    op.execute("""
        CREATE TABLE IF NOT EXISTS domain_erp.gift_cards (
            id         varchar PRIMARY KEY,
            tenant_id  varchar NOT NULL DEFAULT public.rls_current_tenant(),
            created_at timestamptz DEFAULT now()
        );
        ALTER TABLE domain_erp.gift_cards ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_erp.gift_cards FOR SELECT
            USING (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_erp.gift_cards FOR INSERT
            WITH CHECK (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_erp.gift_cards FOR UPDATE
            USING (tenant_id::text = public.rls_current_tenant()) WITH CHECK (tenant_id::text = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_erp.gift_cards FOR DELETE
            USING (tenant_id::text = public.rls_current_tenant());
        ALTER TABLE domain_pos.pos_tagesabschluesse
            DROP COLUMN gutscheine_eingeloest,
            DROP COLUMN gutscheine_ausgegeben;
        DROP TABLE domain_pos.pos_gutschein_bewegungen;
        DROP TABLE domain_pos.pos_gutscheine;
        DROP FUNCTION domain_pos.pos_gutschein_fest();
    """)
