"""Kassentag mit Anfangsbestand, Kassensturz und Kassenbewegungen (ADR kasse-neuaufbau-20261221, Schritt K4).

``domain_pos.pos_tagesabschluesse`` hielt nur Datum, Umsatz und Stand; Bestand und Zaehlung kamen als Zahlen aus dem
Browser und standen nirgends. Jetzt ist die Zeile der Kassentag: geoeffnet, gezaehlt, abgeschlossen.
``domain_pos.pos_kassenbewegungen`` haelt Anfangsbestand, Einlage und Entnahme; sie sind unveraenderlich.

* Hoechstens ein nicht abgeschlossener Kassentag je Kasse; fortlaufende Z-Nummer je Kasse.
* Ein abgeschlossener Kassentag und jede Kassenbewegung bleiben, wie sie sind (Trigger).

Die Tabelle ist in Entwicklungs- und Pruefstandsdatenbank leer.

Revision ID: pos_kassentag_20261221
Revises: saatgut_lizenzabrechnung_20261217
"""
from __future__ import annotations

from alembic import op

revision = "pos_kassentag_20261221"
down_revision = "saatgut_lizenzabrechnung_20261217"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE domain_pos.pos_tagesabschluesse
            ADD COLUMN z_nr integer,
            ADD COLUMN simuliert boolean NOT NULL DEFAULT false,
            ADD COLUMN anfangsbestand numeric(14, 2) NOT NULL DEFAULT 0,
            ADD COLUMN umsatz_bar numeric(14, 2),
            ADD COLUMN umsatz_karte numeric(14, 2),
            ADD COLUMN einlagen numeric(14, 2),
            ADD COLUMN entnahmen numeric(14, 2),
            ADD COLUMN soll_bestand numeric(14, 2),
            ADD COLUMN gezaehlt numeric(14, 2),
            ADD COLUMN differenz numeric(14, 2),
            ADD COLUMN karte_abgerechnet numeric(14, 2),
            ADD COLUMN begruendung text,
            ADD COLUMN zaehlung jsonb,
            ADD COLUMN vorgaenge integer,
            ADD COLUMN steuern jsonb,
            ADD COLUMN abgeschlossen_von text,
            ADD COLUMN abgeschlossen_am timestamptz,
            ADD COLUMN journal_id text,
            ADD CONSTRAINT ck_pos_kassentag_status CHECK (status IN ('OFFEN', 'IN_ABSCHLUSS', 'ABGESCHLOSSEN')),
            ADD CONSTRAINT ck_pos_kassentag_bestand CHECK (anfangsbestand >= 0 AND gezaehlt >= 0),
            ADD CONSTRAINT uq_pos_kassentag_mandant UNIQUE (id, tenant_id);
        CREATE UNIQUE INDEX uq_pos_kassentag_offen ON domain_pos.pos_tagesabschluesse (tenant_id, kasse_id)
            WHERE status <> 'ABGESCHLOSSEN';
        CREATE UNIQUE INDEX uq_pos_kassentag_z_nr ON domain_pos.pos_tagesabschluesse (tenant_id, kasse_id, z_nr)
            WHERE z_nr IS NOT NULL;

        CREATE TABLE domain_pos.pos_kassenbewegungen (
            id            uuid PRIMARY KEY,
            tenant_id     text NOT NULL,
            kassentag_id  uuid NOT NULL,
            vorgang       text NOT NULL,
            art           text NOT NULL,
            zweck         text NOT NULL,
            betrag        numeric(14, 2) NOT NULL,
            grund         text NOT NULL,
            erstellt_von  text NOT NULL,
            erstellt_am   timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_pos_kassenbewegung_tag FOREIGN KEY (kassentag_id, tenant_id)
                REFERENCES domain_pos.pos_tagesabschluesse (id, tenant_id),
            CONSTRAINT uq_pos_kassenbewegung_vorgang UNIQUE (tenant_id, vorgang),
            CONSTRAINT ck_pos_kassenbewegung_art CHECK (
                (art = 'anfangsbestand' AND zweck = 'bestand') OR (art = 'einlage' AND zweck = 'bank')
                OR (art = 'entnahme' AND zweck IN ('bank', 'privat'))),
            CONSTRAINT ck_pos_kassenbewegung_werte CHECK (betrag > 0 AND length(btrim(grund)) > 0)
        );
        CREATE INDEX ix_pos_kassenbewegung_tag ON domain_pos.pos_kassenbewegungen (tenant_id, kassentag_id);
        COMMENT ON TABLE domain_pos.pos_kassenbewegungen IS
            'Anfangsbestand, Einlage und Entnahme der Kasse, je mit TSE-Transaktion (ADR kasse-neuaufbau-20261221; K4)';
        ALTER TABLE domain_pos.pos_kassenbewegungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_pos.pos_kassenbewegungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_pos.pos_kassenbewegungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_pos.pos_kassenbewegungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_pos.pos_kassenbewegungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());

        CREATE FUNCTION domain_pos.pos_kasse_unveraenderlich() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Abgeschlossene Kassentage und Kassenbewegungen bleiben unveraendert (GoBD).'
                USING ERRCODE = 'check_violation';
        END $$;
        CREATE TRIGGER trg_pos_kassentag_abgeschlossen BEFORE UPDATE OR DELETE ON domain_pos.pos_tagesabschluesse
            FOR EACH ROW WHEN (OLD.status = 'ABGESCHLOSSEN') EXECUTE FUNCTION domain_pos.pos_kasse_unveraenderlich();
        CREATE TRIGGER trg_pos_kassenbewegung_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_kassenbewegungen
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_kasse_unveraenderlich();
    """)


def downgrade() -> None:
    # destruktiv: Kassenbewegungen und Zaehlungen entfallen.
    op.execute("""
        DROP TABLE domain_pos.pos_kassenbewegungen;
        DROP TRIGGER trg_pos_kassentag_abgeschlossen ON domain_pos.pos_tagesabschluesse;
        DROP FUNCTION domain_pos.pos_kasse_unveraenderlich();
        DROP INDEX domain_pos.uq_pos_kassentag_z_nr;
        DROP INDEX domain_pos.uq_pos_kassentag_offen;
        ALTER TABLE domain_pos.pos_tagesabschluesse
            DROP CONSTRAINT uq_pos_kassentag_mandant,
            DROP CONSTRAINT ck_pos_kassentag_bestand,
            DROP CONSTRAINT ck_pos_kassentag_status,
            DROP COLUMN journal_id,
            DROP COLUMN abgeschlossen_am,
            DROP COLUMN abgeschlossen_von,
            DROP COLUMN steuern,
            DROP COLUMN vorgaenge,
            DROP COLUMN zaehlung,
            DROP COLUMN begruendung,
            DROP COLUMN karte_abgerechnet,
            DROP COLUMN differenz,
            DROP COLUMN gezaehlt,
            DROP COLUMN soll_bestand,
            DROP COLUMN entnahmen,
            DROP COLUMN einlagen,
            DROP COLUMN umsatz_karte,
            DROP COLUMN umsatz_bar,
            DROP COLUMN anfangsbestand,
            DROP COLUMN simuliert,
            DROP COLUMN z_nr;
    """)
