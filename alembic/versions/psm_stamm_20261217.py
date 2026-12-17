"""Regulatorischer PSM-Stamm mit Datenstaenden (ADR artikelvarianten-katalogquellen-20261215, Punkt 33; Schritt A4a).

Die BVL-Tabellen (MITTEL, AWG_*, WIRKSTOFF*, AUFLAGEN, GHS_*, KODE ...) bilden einen eigenen Referenzbestand, getrennt
vom Handelsartikel (fachliche Domaene Pflanzenschutz, physisch ``domain_agrar.psm_*``). Das BVL liefert fuer
abgelaufene Mittel keine Anwendungsdaten mehr - VALEO historisiert deshalb selbst:

* ``psm_datenstaende``: jeder Import ist ein Datenstand (Stand des BVL, Zeitpunkt, Zaehler).
* ``psm_saetze``: ein Satz je BVL-Tabelle und amtlichem Schluessel (``kennr``, ``awg_id``, ``wirknr`` ...), gueltig
  ab einem Datenstand bis (ausschliesslich) einem spaeteren. Eine Aenderung schliesst die alte Fassung und legt eine
  neue an; der Inhalt wird nie ueberschrieben (Trigger), so bleiben fruehere Beratungen und Belege nachvollziehbar.

Je Mandant wie der Katalog (K1): die Freischaltung der Quelle gilt je Mandant; RLS je Befehl.

Revision ID: psm_stamm_20261217
Revises: artikel_pflichtdokumente_20261217
"""
from __future__ import annotations

from alembic import op

revision = "psm_stamm_20261217"
down_revision = "artikel_pflichtdokumente_20261217"
branch_labels = None
depends_on = None

_TABELLEN = ("psm_datenstaende", "psm_saetze")


def _rls(tabelle: str) -> str:
    return f"""
        ALTER TABLE domain_agrar.{tabelle} ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_agrar.{tabelle} FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_agrar.{tabelle} FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_agrar.{tabelle} FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_agrar.{tabelle} FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_agrar.psm_datenstaende (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            quelle varchar(40) NOT NULL DEFAULT 'bvl_psm',
            stand date NOT NULL,
            synthetisch boolean NOT NULL DEFAULT false,
            anzahl_neu integer NOT NULL DEFAULT 0 CHECK (anzahl_neu >= 0),
            anzahl_geaendert integer NOT NULL DEFAULT 0 CHECK (anzahl_geaendert >= 0),
            anzahl_entfallen integer NOT NULL DEFAULT 0 CHECK (anzahl_entfallen >= 0),
            tabellen text[] NOT NULL,
            angelegt_von varchar(120) NOT NULL,
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_psm_datenstaende UNIQUE (tenant_id, quelle, synthetisch, stand),
            CONSTRAINT uq_psm_datenstaende_id_tenant UNIQUE (id, tenant_id)
        );
        COMMENT ON TABLE domain_agrar.psm_datenstaende IS
            'Datenstaende des regulatorischen PSM-Stamms, je Import einer (ADR artikelvarianten-katalogquellen-20261215, '
            'Punkt 33). 17.12.2026.';

        CREATE TABLE domain_agrar.psm_saetze (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            tenant_id varchar(64) NOT NULL,
            tabelle varchar(40) NOT NULL CONSTRAINT ck_psm_saetze_tabelle CHECK (tabelle ~ '^[a-z_]+$'),
            schluessel text NOT NULL,
            kennr varchar(20),
            awg_id varchar(40),
            wirknr varchar(20),
            synthetisch boolean NOT NULL,
            daten jsonb NOT NULL,
            pruefsumme char(64) NOT NULL,
            ab_stand_id varchar(36) NOT NULL,
            bis_stand_id varchar(36),
            CONSTRAINT ck_psm_saetze_stand CHECK (bis_stand_id IS NULL OR bis_stand_id <> ab_stand_id),
            CONSTRAINT fk_psm_saetze_ab FOREIGN KEY (ab_stand_id, tenant_id)
                REFERENCES domain_agrar.psm_datenstaende (id, tenant_id) ON DELETE CASCADE,
            CONSTRAINT fk_psm_saetze_bis FOREIGN KEY (bis_stand_id, tenant_id)
                REFERENCES domain_agrar.psm_datenstaende (id, tenant_id)
        );
        CREATE UNIQUE INDEX uq_psm_saetze_laufend ON domain_agrar.psm_saetze
            (tenant_id, synthetisch, tabelle, schluessel) WHERE bis_stand_id IS NULL;
        CREATE INDEX ix_psm_saetze_kennr ON domain_agrar.psm_saetze (tenant_id, kennr, tabelle) WHERE kennr IS NOT NULL;
        CREATE INDEX ix_psm_saetze_awg ON domain_agrar.psm_saetze (tenant_id, awg_id, tabelle) WHERE awg_id IS NOT NULL;
        CREATE INDEX ix_psm_saetze_wirknr ON domain_agrar.psm_saetze (tenant_id, wirknr) WHERE wirknr IS NOT NULL;
        CREATE INDEX ix_psm_saetze_ab ON domain_agrar.psm_saetze (ab_stand_id);
        COMMENT ON TABLE domain_agrar.psm_saetze IS
            'BVL-Saetze je Tabelle und amtlichem Schluessel, versioniert ueber Datenstaende, nie ueberschrieben '
            '(ADR artikelvarianten-katalogquellen-20261215, Punkt 33). 17.12.2026.';

        CREATE FUNCTION domain_agrar.psm_satz_unveraendert() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.tabelle IS DISTINCT FROM OLD.tabelle
               OR NEW.schluessel IS DISTINCT FROM OLD.schluessel OR NEW.daten IS DISTINCT FROM OLD.daten
               OR NEW.pruefsumme IS DISTINCT FROM OLD.pruefsumme OR NEW.ab_stand_id IS DISTINCT FROM OLD.ab_stand_id
               OR NEW.kennr IS DISTINCT FROM OLD.kennr OR NEW.awg_id IS DISTINCT FROM OLD.awg_id
               OR NEW.wirknr IS DISTINCT FROM OLD.wirknr OR NEW.synthetisch IS DISTINCT FROM OLD.synthetisch
               OR (OLD.bis_stand_id IS NOT NULL AND NEW.bis_stand_id IS DISTINCT FROM OLD.bis_stand_id) THEN
                RAISE EXCEPTION 'PSM-Satz % ist historisiert; nur ein laufender Satz wird geschlossen.', OLD.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER trg_psm_satz_unveraendert BEFORE UPDATE ON domain_agrar.psm_saetze
            FOR EACH ROW EXECUTE FUNCTION domain_agrar.psm_satz_unveraendert();
    """ + "".join(_rls(t) for t in _TABELLEN))


def downgrade() -> None:
    # Die Historie laesst sich beim BVL nicht neu abrufen: zurueck nur ohne Datenstaende.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM domain_agrar.psm_datenstaende) THEN
                RAISE EXCEPTION 'PSM-Datenstaende vorhanden - Downgrade wuerde die Historie loeschen.';
            END IF;
        END $$;
        DROP TABLE domain_agrar.psm_saetze;
        DROP FUNCTION domain_agrar.psm_satz_unveraendert();
        DROP TABLE domain_agrar.psm_datenstaende;
    """)
