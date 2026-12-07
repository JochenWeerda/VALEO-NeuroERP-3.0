"""Kanonische Partner-Bankverbindung (Z1, Zahlungsverkehr-Konsolidierung 07.12.2026).

Eine Tabelle fuer Bankverbindungen von Geschaeftspartnern (Debitor und Kreditor): mehrere je Partner, bevorzugt,
gueltig von/bis, Kontoinhaber, Waehrung, Status. **Zahlbar ist nur eine freigegebene, gueltige Verbindung**;
freigegeben wird mit Vier Augen (Freigebende != Erfassende). IBAN, Partner und Erfasser sind nach dem Anlegen
unveraenderlich - eine neue IBAN ist eine neue Zeile, die wieder freigegeben werden muss.

Altbestand (Nutzerentscheidung 07.12.2026): IBANs aus ``domain_crm.business_partners`` und
``domain_shared.kunden_bankverbindungen`` werden als **Entwurf** uebernommen (Quelle vermerkt) und sind erst nach
Freigabe zahlbar. Die Quelltabellen bleiben unveraendert. Rein additiv.
"""
from alembic import op

revision = "partner_bankverbindungen_20261207"
down_revision = "anzahlung_schluessel_20261207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_crm.partner_bankverbindungen (
            id varchar(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
            tenant_id varchar(64) NOT NULL REFERENCES domain_shared.tenants(id),
            partner_id varchar(36) NOT NULL,
            iban varchar(34) NOT NULL CHECK (iban ~ '^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$'),
            bic varchar(11),
            kontoinhaber text,
            waehrung char(3) NOT NULL DEFAULT 'EUR',
            bevorzugt boolean NOT NULL DEFAULT false,
            gueltig_von date NOT NULL DEFAULT CURRENT_DATE,
            gueltig_bis date,
            status text NOT NULL DEFAULT 'entwurf' CHECK (status IN ('entwurf', 'freigegeben', 'gesperrt')),
            quelle text NOT NULL DEFAULT 'erfassung',
            erfasst_von text NOT NULL CHECK (trim(erfasst_von) <> ''),
            erfasst_am timestamptz NOT NULL DEFAULT now(),
            freigegeben_von text,
            freigegeben_am timestamptz,
            gesperrt_grund text,
            FOREIGN KEY (partner_id, tenant_id) REFERENCES domain_crm.business_partners(partner_id, tenant_id),
            UNIQUE (tenant_id, partner_id, iban, gueltig_von),
            CHECK (gueltig_bis IS NULL OR gueltig_bis >= gueltig_von),
            CHECK (status <> 'freigegeben' OR (freigegeben_von IS NOT NULL AND freigegeben_von <> erfasst_von))
        );
        CREATE INDEX ix_partner_bank_partner ON domain_crm.partner_bankverbindungen(tenant_id, partner_id);
        CREATE INDEX ix_partner_bank_iban ON domain_crm.partner_bankverbindungen(tenant_id, iban);
        ALTER TABLE domain_crm.partner_bankverbindungen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_crm.partner_bankverbindungen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_crm.partner_bankverbindungen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_crm.partner_bankverbindungen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_crm.partner_bankverbindungen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
        CREATE FUNCTION domain_crm.partner_bankverbindung_schuetzen() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'Bankverbindung wird nicht geloescht - sperren oder gueltig_bis setzen';
            END IF;
            IF NEW.iban IS DISTINCT FROM OLD.iban OR NEW.partner_id IS DISTINCT FROM OLD.partner_id
               OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id OR NEW.erfasst_von IS DISTINCT FROM OLD.erfasst_von
               OR NEW.erfasst_am IS DISTINCT FROM OLD.erfasst_am THEN
                RAISE EXCEPTION 'IBAN, Partner und Erfassung einer Bankverbindung sind unveraenderlich - neue Verbindung anlegen';
            END IF;
            IF OLD.status = 'gesperrt' AND NEW.status <> 'gesperrt' THEN
                RAISE EXCEPTION 'Gesperrte Bankverbindung wird nicht wieder freigegeben - neue Verbindung anlegen';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER partner_bankverbindung_schuetzen BEFORE UPDATE OR DELETE ON domain_crm.partner_bankverbindungen
            FOR EACH ROW EXECUTE FUNCTION domain_crm.partner_bankverbindung_schuetzen();

        -- Altbestand als Entwurf (Freigabe noetig); ungueltig geformte IBANs bleiben in der Quelle (Klaerung).
        INSERT INTO domain_crm.partner_bankverbindungen
            (tenant_id, partner_id, iban, bic, status, quelle, erfasst_von, gueltig_von)
        SELECT bp.tenant_id, bp.partner_id, upper(replace(bp.iban, ' ', '')), nullif(upper(trim(bp.bic)), ''),
               'entwurf', 'altbestand:business_partners', 'migration', DATE '2000-01-01'
        FROM domain_crm.business_partners bp
        WHERE coalesce(trim(bp.iban), '') <> ''
          AND upper(replace(bp.iban, ' ', '')) ~ '^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$'
        ON CONFLICT DO NOTHING;
        INSERT INTO domain_crm.partner_bankverbindungen
            (tenant_id, partner_id, iban, bic, kontoinhaber, status, quelle, erfasst_von, gueltig_von, bevorzugt)
        SELECT kb.tenant_id, c.business_partner_id::text, upper(replace(kb.iban, ' ', '')),
               nullif(upper(trim(kb.bic)), ''), kb.kontoinhaber, 'entwurf', 'altbestand:kunden_bankverbindungen',
               'migration', DATE '2000-01-01', coalesce(kb.standard, false)
        FROM domain_shared.kunden_bankverbindungen kb
        JOIN domain_crm.customers c ON c.tenant_id = kb.tenant_id AND c.customer_number = kb.kunden_nr
        JOIN domain_crm.business_partners bp ON bp.tenant_id = c.tenant_id AND bp.partner_id = c.business_partner_id::text
        WHERE coalesce(kb.aktiv, true) AND coalesce(trim(kb.iban), '') <> ''
          AND upper(replace(kb.iban, ' ', '')) ~ '^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$'
        ON CONFLICT DO NOTHING;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_crm.partner_bankverbindungen")
    op.execute("DROP FUNCTION domain_crm.partner_bankverbindung_schuetzen()")
