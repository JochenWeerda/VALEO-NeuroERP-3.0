"""Belegnummern beim Einstieg reservieren (Nutzervorgabe 02.12.2026, lueckenlos nach GoBD).

Jede aus ``domain_docflow.number_series`` gezogene Nummer steht hier mit ihrem Zustand:

* reserviert  - ``reserved_by`` gesetzt, noch kein Beleg (die Anlagemaske zeigt sie; 24 h je Bearbeiter);
* gebunden    - ``header_id`` gesetzt (Entwurf traegt die Nummer, die Freigabe behaelt sie);
* vergeben    - ``vergeben_am`` gesetzt (freigegeben; kommt nie zurueck);
* frei (Pool) - weder Bearbeiter noch Beleg noch vergeben: wird vor dem Zaehler wieder vergeben.

Wird ein Entwurf geloescht, faellt seine Nummer in den Pool (hartes Loeschen ueber ``ON DELETE SET NULL``).
"""
from alembic import op

revision = "belegnummer_reservierung_20261214"
down_revision = "vertreter_am_partner_20261214"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_docflow.number_reservations (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            doc_type varchar(40) NOT NULL,
            year integer NOT NULL,
            number integer NOT NULL CHECK (number > 0),
            doc_number varchar(80) NOT NULL,
            reserved_by varchar(255),
            reserved_at timestamptz NOT NULL DEFAULT now(),
            header_id varchar(36),
            vergeben_am timestamptz,
            CONSTRAINT uq_number_reservations_nummer UNIQUE (tenant_id, doc_type, doc_number),
            CONSTRAINT uq_number_reservations_beleg UNIQUE (tenant_id, header_id),
            -- Eine reservierte (noch unbenutzte) Nummer ist nie vergeben; gebunden hat sie keinen Bearbeiter mehr.
            CONSTRAINT ck_number_reservations_zustand CHECK (reserved_by IS NULL OR (header_id IS NULL AND vergeben_am IS NULL)),
            CONSTRAINT fk_number_reservations_beleg FOREIGN KEY (header_id, tenant_id)
                REFERENCES domain_docflow.document_headers (id, tenant_id) ON DELETE SET NULL (header_id)
        );
        COMMENT ON TABLE domain_docflow.number_reservations IS
            'Gezogene Belegnummern: reserviert (reserved_by), gebunden (header_id), vergeben (vergeben_am) oder frei '
            '(Pool, wird vor dem Zaehler wieder vergeben). Nutzervorgabe 02.12.2026, lueckenlos.';
        CREATE INDEX ix_number_reservations_pool ON domain_docflow.number_reservations (tenant_id, doc_type, year, number)
            WHERE header_id IS NULL AND reserved_by IS NULL AND vergeben_am IS NULL;
        CREATE INDEX ix_number_reservations_bearbeiter ON domain_docflow.number_reservations
            (tenant_id, doc_type, reserved_by) WHERE header_id IS NULL AND reserved_by IS NOT NULL;
        ALTER TABLE domain_docflow.number_reservations ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_docflow.number_reservations FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_docflow.number_reservations FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_docflow.number_reservations FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_docflow.number_reservations FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_docflow.number_reservations")
