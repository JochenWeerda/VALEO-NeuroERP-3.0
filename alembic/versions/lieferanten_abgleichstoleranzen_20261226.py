"""EK-07: Abgleichstoleranzen je Lieferant (Satellit zu business_partners).

Der 3-Wege-Abgleich prueft Menge und Wert gegen eine Toleranz. Bisher galt sie je Abgleich (Standard Menge 2 %,
Wert 1 %); ein Lieferant mit z. B. ueblichem Feuchteschwund oder Frachtrundung brauchte jedes Mal eine Eingabe. Die
Vorgabe je Lieferant steht als Satellit (Standard Identitaet/Satellit: business_partner_id als Schluessel), nicht als
weitere Spalte im Partnerstamm. Ohne Zeile gelten die Standardwerte. Rein additiv.
"""
from alembic import op

revision = "lieferanten_abgleichstoleranzen_20261226"
down_revision = "streckengeschaefte_20261226"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_einkauf.lieferanten_abgleichstoleranzen (
            tenant_id varchar(64) NOT NULL,
            partner_id varchar NOT NULL,
            menge_pct numeric(5, 2) NOT NULL CHECK (menge_pct >= 0 AND menge_pct <= 50),
            wert_pct numeric(5, 2) NOT NULL CHECK (wert_pct >= 0 AND wert_pct <= 50),
            begruendung text NOT NULL CHECK (length(trim(begruendung)) >= 5),
            geaendert_von text NOT NULL CHECK (trim(geaendert_von) <> ''),
            geaendert_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, partner_id),
            FOREIGN KEY (partner_id, tenant_id) REFERENCES domain_crm.business_partners(partner_id, tenant_id)
                ON DELETE CASCADE
        );
        ALTER TABLE domain_einkauf.lieferanten_abgleichstoleranzen ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON domain_einkauf.lieferanten_abgleichstoleranzen FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON domain_einkauf.lieferanten_abgleichstoleranzen FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON domain_einkauf.lieferanten_abgleichstoleranzen FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON domain_einkauf.lieferanten_abgleichstoleranzen FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("DROP TABLE domain_einkauf.lieferanten_abgleichstoleranzen")
