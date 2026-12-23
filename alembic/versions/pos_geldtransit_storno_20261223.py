"""Geldtransit Kasse/Bank nach ABN-01: Kontenbezeichnung, Storno einer Bankbestaetigung (GoBD).

* **Konten:** 1361 (SKR03) / 1461 (SKR04) sind ab ABN-01 (23.12.2026) der Geldtransit Kasse/Bank (Kontenrolle
  GELDTRANSIT_KASSE_BANK); die Kartenzahlung steht auf dem allgemeinen Geldtransit 1360/1460. Unbebuchte Konten mit
  der alten Bezeichnung "Verrechnungskonto Kartenzahlungen" erhalten die neue; ein bebuchtes Konto bleibt unberuehrt
  (GoBD Rz. 107 ff.: Gebuchtes wird nicht umgedeutet) - dort entscheidet der Mandant.
* **Storno:** Eine Bankbestaetigung wird nie geloescht, sondern mit Begruendung storniert
  (``pos_transit_storni``, Gegenbuchung im Hauptbuch). Danach darf dieselbe Bankzeile neu zugeordnet werden; die
  Eindeutigkeit gilt je Zuordnungsfolge (``folge``), sodass auch zwei gleichzeitige Zuordnungen derselben Zeile an
  der Datenbank scheitern.

Revision ID: pos_geldtransit_storno_20261223
Revises: pos_geldtransit_20261223
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "pos_geldtransit_storno_20261223"
down_revision = "pos_geldtransit_20261223"
branch_labels = None
depends_on = None

_ALT = "Verrechnungskonto Kartenzahlungen"
_NEU = "Geldtransit Kasse/Bank"
_UMBENENNEN = """
    UPDATE domain_erp.chart_of_accounts a SET account_name = :neu, updated_at = NOW()
    WHERE a.account_number IN ('1361', '1461') AND a.account_name = :alt
      AND NOT EXISTS (SELECT 1 FROM domain_erp.journal_entry_lines l WHERE l.account_id = a.id)
"""


def upgrade() -> None:
    op.get_bind().execute(sa.text(_UMBENENNEN), {"alt": _ALT, "neu": _NEU})
    op.execute("""
        ALTER TABLE domain_pos.pos_transit_abgleiche ADD COLUMN folge integer NOT NULL DEFAULT 0;
        ALTER TABLE domain_pos.pos_transit_abgleiche
            ADD CONSTRAINT uq_pos_transit_abgleich_zeile_folge UNIQUE (tenant_id, statement_line_id, folge);
        ALTER TABLE domain_pos.pos_transit_abgleiche DROP CONSTRAINT uq_pos_transit_abgleich_zeile;

        CREATE TABLE domain_pos.pos_transit_storni (
            id             uuid PRIMARY KEY,
            tenant_id      text NOT NULL,
            abgleich_id    uuid NOT NULL REFERENCES domain_pos.pos_transit_abgleiche (id),
            grund          text NOT NULL,
            journal_id     text NOT NULL,
            storniert_von  text NOT NULL,
            storniert_am   timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_pos_transit_storno_abgleich UNIQUE (tenant_id, abgleich_id),
            CONSTRAINT ck_pos_transit_storno_grund CHECK (length(btrim(grund)) >= 3)
        );
        COMMENT ON TABLE domain_pos.pos_transit_storni IS
            'Storno einer Bankbestaetigung des Geldtransits Kasse/Bank mit Gegenbuchung (ABN-01, GoBD)';
        CREATE TRIGGER trg_pos_transit_storno_fest BEFORE UPDATE OR DELETE ON domain_pos.pos_transit_storni
            FOR EACH ROW EXECUTE FUNCTION domain_pos.pos_transit_abgleich_fest();
        ALTER TABLE domain_pos.pos_transit_storni ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_pos.pos_transit_storni FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_pos.pos_transit_storni FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_pos.pos_transit_storni FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_pos.pos_transit_storni FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP TABLE domain_pos.pos_transit_storni;
        ALTER TABLE domain_pos.pos_transit_abgleiche
            ADD CONSTRAINT uq_pos_transit_abgleich_zeile UNIQUE (tenant_id, statement_line_id);
        ALTER TABLE domain_pos.pos_transit_abgleiche DROP CONSTRAINT uq_pos_transit_abgleich_zeile_folge;
        ALTER TABLE domain_pos.pos_transit_abgleiche DROP COLUMN folge;
    """)
    op.get_bind().execute(sa.text(_UMBENENNEN), {"alt": _NEU, "neu": _ALT})
