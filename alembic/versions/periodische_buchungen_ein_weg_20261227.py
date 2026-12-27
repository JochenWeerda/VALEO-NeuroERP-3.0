"""Periodische Buchungen: ein Speicher, der wirklich bucht (27.12.2026).

Revision ID: periodische_buchungen_ein_weg_20261227
Revises: erklaerung_original_20261227

Es gab zwei Speicher: ``domain_shared.periodische_buchungen`` (Maske FIBU Periodische Buchungen, [WZA]) und
``domain_shared.fibu_periodische_buchungen`` (Weg ``/fibu/geschaeftsjahre/periodisch`` ohne Maske). Der zweite
"fuehrte aus", indem er einen Zaehler erhoehte - ohne Buchung. Fuehrend bleibt der Speicher der Maske; er merkt sich,
bis zu welchem Termin gebucht ist. Der zweite entfaellt (haelt an, wenn ein bestehender Mandant dort Zeilen hat).
"""
from __future__ import annotations

from alembic import op

revision = "periodische_buchungen_ein_weg_20261227"
down_revision = "erklaerung_original_20261227"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # destruktiv: fibu_periodische_buchungen ist leer und ohne Leser (Zweitweg entfaellt); der DO-Block haelt an,
    # wenn ein bestehender Mandant dort Zeilen hat, und downgrade legt die Tabelle mit RLS wieder an.
    op.execute(r"""
DO $$
DECLARE anzahl integer;
BEGIN
    IF to_regclass('domain_shared.fibu_periodische_buchungen') IS NOT NULL THEN
        SELECT count(*) INTO anzahl FROM domain_shared.fibu_periodische_buchungen f
          JOIN domain_shared.tenants t ON t.id = f.tenant_id;
        IF anzahl > 0 THEN
            RAISE EXCEPTION 'domain_shared.fibu_periodische_buchungen enthaelt % Zeilen bestehender Mandanten - erst pruefen', anzahl;
        END IF;
        DROP TABLE domain_shared.fibu_periodische_buchungen;
    END IF;
END $$;

ALTER TABLE domain_shared.periodische_buchungen
    ADD COLUMN IF NOT EXISTS gebucht_bis date,
    ADD COLUMN IF NOT EXISTS anzahl_erzeugte_belege integer NOT NULL DEFAULT 0;
COMMENT ON COLUMN domain_shared.periodische_buchungen.gebucht_bis IS
    'Letzter Termin, fuer den ein Buchungsentwurf angelegt ist; leer = noch keiner';
ALTER TABLE domain_shared.periodische_buchungen
    ADD CONSTRAINT ck_periodische_buchungen_betrag CHECK (betrag > 0) NOT VALID,
    ADD CONSTRAINT ck_periodische_buchungen_turnus
        CHECK (turnus IN ('monatlich', 'quartalsweise', 'halbjaehrlich', 'jaehrlich', 'einmalig')) NOT VALID,
    ADD CONSTRAINT ck_periodische_buchungen_laufzeit CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_ab) NOT VALID;
""")


def downgrade() -> None:
    op.execute(r"""
ALTER TABLE domain_shared.periodische_buchungen
    DROP CONSTRAINT IF EXISTS ck_periodische_buchungen_laufzeit,
    DROP CONSTRAINT IF EXISTS ck_periodische_buchungen_turnus,
    DROP CONSTRAINT IF EXISTS ck_periodische_buchungen_betrag,
    DROP COLUMN IF EXISTS anzahl_erzeugte_belege,
    DROP COLUMN IF EXISTS gebucht_bis;

CREATE TABLE IF NOT EXISTS domain_shared.fibu_periodische_buchungen (
    id varchar PRIMARY KEY,
    tenant_id varchar NOT NULL,
    bezeichnung varchar(255) NOT NULL,
    soll_konto varchar(20) NOT NULL,
    haben_konto varchar(20) NOT NULL,
    betrag_eur numeric(18, 2) NOT NULL,
    buchungstext varchar(255),
    intervall varchar(20) NOT NULL,
    naechste_buchung date,
    buchung_bis date,
    alle_belege_erzeugen boolean,
    anzahl_erzeugte_belege integer,
    letzter_beleg_datum date,
    aktiv boolean,
    created_at timestamptz DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_fibu_periodb_tenant ON domain_shared.fibu_periodische_buchungen (tenant_id);
ALTER TABLE domain_shared.fibu_periodische_buchungen ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_select ON domain_shared.fibu_periodische_buchungen FOR SELECT
    USING (tenant_id = public.rls_current_tenant() OR (tenant_id = 'system' AND public.rls_current_tenant() IS NOT NULL));
CREATE POLICY tenant_isolation_insert ON domain_shared.fibu_periodische_buchungen FOR INSERT
    WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_update ON domain_shared.fibu_periodische_buchungen FOR UPDATE
    USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
CREATE POLICY tenant_isolation_delete ON domain_shared.fibu_periodische_buchungen FOR DELETE
    USING (tenant_id = public.rls_current_tenant());
""")
