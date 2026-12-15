"""Einwaende gegen eine Gutschrift am DocFlow-Kopf (ERS ueber Docflow, Schnitt 3 - 15.12.2026).

Die Gutschrift der Erntefreigabe ist seit 15.12.2026 ein gebuchter DocFlow-Beleg (``purchase_invoice``, Quelle
``self_billing``). Was der Lieferant gegen sie vorbringt, haengt hier am Kopf - nicht mehr an der Erweiterung
``domain_finance.self_billing_invoices``:

* ``widerspruch``   - § 14 Abs. 2 Satz 3 UStG: Die Gutschrift verliert ihre Wirkung als Rechnung; der Vorsteuerabzug
  ist im Zeitraum des Widerspruchs zu korrigieren (``korrektur_journal_id``). Hoechstens einer je Gutschrift.
* ``beanstandung``  - kaufmaennisch (Menge, Qualitaet, Betrag): keine Steuerwirkung, Klaerung mit Ergebnis.

Solange ein Einwand ``offen`` ist, zahlt der Zahlungslauf die Gutschrift nicht. Der Beleg selbst bleibt unveraendert.
"""
from alembic import op

revision = "gutschrift_einwaende_20261215"
down_revision = "artikel_redundanzen_20261214"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_docflow.gutschrift_einwaende (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL,
            header_id varchar(36) NOT NULL,
            art varchar(20) NOT NULL CONSTRAINT ck_gutschrift_einwaende_art CHECK (art IN ('widerspruch', 'beanstandung')),
            anlass varchar(20) CONSTRAINT ck_gutschrift_einwaende_anlass
                CHECK (anlass IN ('menge', 'qualitaet', 'betrag', 'sonstiges')),
            grund text NOT NULL CONSTRAINT ck_gutschrift_einwaende_grund CHECK (length(btrim(grund)) >= 3),
            betrag numeric(15, 2) CONSTRAINT ck_gutschrift_einwaende_betrag CHECK (betrag IS NULL OR betrag > 0),
            erfasst_von varchar(255) NOT NULL,
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            stand varchar(20) NOT NULL DEFAULT 'offen'
                CONSTRAINT ck_gutschrift_einwaende_stand CHECK (stand IN ('offen', 'erledigt', 'abgelehnt')),
            ergebnis text,
            erledigt_von varchar(255),
            erledigt_am timestamptz,
            korrektur_journal_id varchar(36),
            -- Nur die Beanstandung nennt einen Anlass; ein Widerspruch wird nicht abgelehnt, sondern korrigiert.
            CONSTRAINT ck_gutschrift_einwaende_anlass_je_art CHECK ((art = 'beanstandung') = (anlass IS NOT NULL)),
            CONSTRAINT ck_gutschrift_einwaende_widerspruch_stand CHECK (art = 'beanstandung' OR stand <> 'abgelehnt'),
            CONSTRAINT ck_gutschrift_einwaende_erledigt CHECK ((stand = 'offen') = (erledigt_am IS NULL)),
            CONSTRAINT fk_gutschrift_einwaende_beleg FOREIGN KEY (header_id, tenant_id)
                REFERENCES domain_docflow.document_headers (id, tenant_id) ON DELETE RESTRICT
        );
        COMMENT ON TABLE domain_docflow.gutschrift_einwaende IS
            'Einwaende gegen eine Gutschrift (Selbstfakturierung): Widerspruch nach § 14 Abs. 2 Satz 3 UStG mit '
            'Vorsteuerkorrektur oder kaufmaennische Beanstandung. Offen = keine Zahlung. 15.12.2026.';
        CREATE UNIQUE INDEX uq_gutschrift_einwaende_widerspruch ON domain_docflow.gutschrift_einwaende
            (tenant_id, header_id) WHERE art = 'widerspruch';
        CREATE INDEX ix_gutschrift_einwaende_beleg ON domain_docflow.gutschrift_einwaende (tenant_id, header_id, stand);
        ALTER TABLE domain_docflow.gutschrift_einwaende ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_docflow.gutschrift_einwaende FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_docflow.gutschrift_einwaende FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_docflow.gutschrift_einwaende FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_docflow.gutschrift_einwaende FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_docflow.gutschrift_einwaende")
