"""Mandant und Zeilenschutz fuer die Kundenkontakte ``domain_crm.contacts``.

Die Kontakte (DSGVO-Auskunft und -Loeschung lesen sie) hatten keine Mandantenspalte: Sie gehoerten nur ueber den
Kunden zum Mandanten und standen ohne RLS (open-gaps "Modelltabellen ohne Migration"). Die Ausnahme "position"
hielt sie zurueck, bis ``domain_crm.customers`` selbst eine Policy hat; der Dienst-Leser, auf den die Matrix
verwies (``services/crm-core``), liest seine eigene Tabelle ``crm_core_contacts``, alle Zugriffe auf diese laufen
ueber die Haupt-App mit ``app.tenant_id``. Der Schutz haengt deshalb nicht am Kunden: Wie die Artikel-Kinder
(``rls_artikel_kindtabellen_20261228``) bekommen die Kontakte den Mandanten vom Kunden (nachgezogen, NOT NULL,
Vorgabe aus dem Kontext), haengen ueber ``(customer_id, tenant_id)`` am Kunden - FK-Pruefungen umgehen RLS, nur der
Verbundschluessel verhindert einen Kontakt unter dem Kunden eines anderen Mandanten - und erhalten je Befehl eine
Policy. ``domain_crm.customers`` traegt den Schluessel ``(id, tenant_id)`` schon (``uq_activity_reference_customers``).

Ein Kontakt, dessen Kunde keinen eindeutigen Mandanten hat, haelt die Migration an.
"""
from __future__ import annotations

# destruktiv: SET NOT NULL auf der neuen tenant_id erst nach dem Nachziehen vom Kunden; ein Kontakt ohne eindeutigen
# Mandanten haelt die Migration vorher an, es geht kein Wert verloren.

import sqlalchemy as sa

from alembic import op

revision = "rls_crm_contacts_20261229"
down_revision = "crm_leads_domain_crm_20261228"
branch_labels = None
depends_on = None


def _vorhanden(bind, tabelle: str) -> bool:
    return bind.execute(sa.text("SELECT to_regclass(:t)"), {"t": tabelle}).scalar() is not None


def upgrade() -> None:
    bind = op.get_bind()
    if not (_vorhanden(bind, "domain_crm.contacts") and _vorhanden(bind, "domain_crm.customers")):
        return

    op.execute("LOCK TABLE domain_crm.customers, domain_crm.contacts IN SHARE ROW EXCLUSIVE MODE")
    op.execute("ALTER TABLE domain_crm.contacts ADD COLUMN IF NOT EXISTS tenant_id character varying")
    op.execute(
        "UPDATE domain_crm.contacts c SET tenant_id = p.tenant_id "
        "FROM domain_crm.customers p WHERE p.id = c.customer_id AND c.tenant_id IS NULL"
    )
    offen = bind.execute(sa.text(
        "SELECT count(*) FROM domain_crm.contacts WHERE tenant_id IS NULL OR tenant_id IN ('', 'default', 'system')"
    )).scalar()
    if offen:
        raise RuntimeError(
            f"domain_crm.contacts: {offen} Kontakte ohne eindeutigen Mandanten ueber den Kunden; Herkunft klaeren, "
            "nicht pauschal zuordnen (rls-domaenen-entscheidungsmatrix.md)"
        )
    op.execute("ALTER TABLE domain_crm.contacts ALTER COLUMN tenant_id SET NOT NULL")
    op.execute("ALTER TABLE domain_crm.contacts ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant()")
    op.execute("ALTER TABLE domain_crm.contacts DROP CONSTRAINT IF EXISTS contacts_customer_id_fkey")
    op.execute(
        "ALTER TABLE domain_crm.contacts ADD CONSTRAINT fk_contacts_customer_id_tenant "
        "FOREIGN KEY (customer_id, tenant_id) REFERENCES domain_crm.customers (id, tenant_id)"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_contacts_tenant_id ON domain_crm.contacts (tenant_id)")
    op.execute("ALTER TABLE domain_crm.contacts ENABLE ROW LEVEL SECURITY")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.contacts")
    op.execute(
        "CREATE POLICY tenant_isolation_select ON domain_crm.contacts FOR SELECT "
        "USING (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_insert ON domain_crm.contacts FOR INSERT "
        "WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_update ON domain_crm.contacts FOR UPDATE "
        "USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())"
    )
    op.execute(
        "CREATE POLICY tenant_isolation_delete ON domain_crm.contacts FOR DELETE "
        "USING (tenant_id = public.rls_current_tenant())"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not _vorhanden(bind, "domain_crm.contacts"):
        return
    op.execute("DROP POLICY IF EXISTS tenant_isolation_select ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_insert ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_update ON domain_crm.contacts")
    op.execute("DROP POLICY IF EXISTS tenant_isolation_delete ON domain_crm.contacts")
    op.execute("ALTER TABLE domain_crm.contacts DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE domain_crm.contacts DROP CONSTRAINT IF EXISTS fk_contacts_customer_id_tenant")
    op.execute(
        "ALTER TABLE domain_crm.contacts ADD CONSTRAINT contacts_customer_id_fkey "
        "FOREIGN KEY (customer_id) REFERENCES domain_crm.customers (id)"
    )
    op.execute("DROP INDEX IF EXISTS domain_crm.ix_contacts_tenant_id")
    op.execute("ALTER TABLE domain_crm.contacts DROP COLUMN IF EXISTS tenant_id")
