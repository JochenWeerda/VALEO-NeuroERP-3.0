"""public.kunden bekommt einen eigenen Mandanten (M4 CR-01, 26.12.2026).

Die L3-Kompatibilitaetstabelle ``public.kunden`` trug keinen Mandanten; die Grenze lief nur ueber den Partner
(``business_partner_id`` -> ``domain_crm.business_partners.tenant_id``) oder die Kundennummer in
``domain_crm.customers`` (``app/core/public_kunden_mandant.py``). Ein Kunde ohne beides gehoerte niemandem, und jede
Pflege musste die Grenze selbst nachbauen.

Neu ``public.kunden.tenant_id``:

1. Zuordnung des Bestands: Mandant des Partners; ohne Partner der eindeutige Mandant der Kundennummer; der Rest ist
   mandantenloser L3-Altbestand und geht nach der Nutzerentscheidung vom 28.10.2026 einmalig an den Mandanten
   ``00000000-0000-0000-0000-000000000001`` (Default Tenant). Fehlt dieser Mandant und gibt es solchen Rest, bricht
   die Migration ab. Kein Code-Rueckfall: neue Zeilen tragen den Mandanten aus dem Kontext.
2. ``NOT NULL``, Vorgabe ``public.rls_current_tenant()``, Fremdschluessel auf ``domain_shared.tenants``, Index.
3. ``kunden_lookup`` fuehrt ``tenant_id`` mit.
4. Zeilensicherheit wie die uebrigen Mandantentabellen.

Revision ID: kunden_mandant_20261226
Revises: frachtabrechnung_20261226
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import text

revision = "kunden_mandant_20261226"
down_revision = "frachtabrechnung_20261226"
branch_labels = None
depends_on = None

#: Nutzerentscheidung 28.10.2026 (Altbestand -> Default Tenant), nur fuer diese einmalige Zuordnung.
ALTBESTAND_MANDANT = "00000000-0000-0000-0000-000000000001"

_LOOKUP = """
CREATE OR REPLACE VIEW public.kunden_lookup AS
 SELECT k.business_partner_id,
    k.kunden_nr,
    k.name1 AS name,
    lower(regexp_replace(COALESCE(k.name1, ''::character varying)::text, '[^a-zA-Z0-9]'::text, ''::text, 'g'::text)) AS matchcode,
    NOT COALESCE(k.geloescht, false) AS aktiv,
    COALESCE(a.plz, k.plz) AS plz,
    COALESCE(a.ort, k.ort) AS ort,
    COALESCE(a.strasse, k.strasse) AS strasse,
    ae.ust_id_nr,
    ae.kundengruppe,
    ae.vertriebsbeauftragter AS betreuer,
    ae.sperrgrund{tenant}
   FROM kunden k
     LEFT JOIN kunden_adressen a ON a.kunden_nr::text = k.kunden_nr::text AND a.adress_typ::text = 'haupt'::text
     LEFT JOIN kunden_allgemein_erweitert ae ON ae.kunden_nr::text = k.kunden_nr::text
  WHERE COALESCE(k.geloescht, false) = false
"""


def upgrade() -> None:
    bind = op.get_bind()
    op.execute("ALTER TABLE public.kunden ADD COLUMN IF NOT EXISTS tenant_id varchar(64)")
    op.execute("""
        UPDATE public.kunden k SET tenant_id = bp.tenant_id
          FROM domain_crm.business_partners bp
         WHERE k.tenant_id IS NULL AND k.business_partner_id IS NOT NULL
           AND bp.partner_id::text = k.business_partner_id::text
    """)
    op.execute("""
        UPDATE public.kunden k SET tenant_id = z.tenant_id
          FROM (SELECT customer_number, min(tenant_id::text) AS tenant_id
                  FROM domain_crm.customers WHERE deleted_at IS NULL
                 GROUP BY customer_number HAVING count(DISTINCT tenant_id) = 1) z
         WHERE k.tenant_id IS NULL AND k.business_partner_id IS NULL AND z.customer_number = k.kunden_nr
    """)
    rest = bind.execute(text("SELECT count(*) FROM public.kunden WHERE tenant_id IS NULL")).scalar()
    if rest:
        if not bind.execute(text("SELECT 1 FROM domain_shared.tenants WHERE id = :t"),
                            {"t": ALTBESTAND_MANDANT}).first():
            raise RuntimeError(f"{rest} Kunden ohne ableitbaren Mandanten und Mandant {ALTBESTAND_MANDANT} fehlt")
        bind.execute(text("UPDATE public.kunden SET tenant_id = :t WHERE tenant_id IS NULL"),
                     {"t": ALTBESTAND_MANDANT})
    # destruktiv: SET NOT NULL - die Spalte ist eben angelegt und oben fuer jede Zeile gefuellt (Partner, Kundennummer,
    # sonst Altbestand -> Default Tenant nach Entscheidung 28.10.2026); ein Kunde ohne Mandanten soll es nicht mehr geben.
    op.execute("""
        ALTER TABLE public.kunden
            ALTER COLUMN tenant_id SET NOT NULL,
            ALTER COLUMN tenant_id SET DEFAULT public.rls_current_tenant(),
            ADD CONSTRAINT fk_kunden_tenant_id FOREIGN KEY (tenant_id) REFERENCES domain_shared.tenants (id);
        CREATE INDEX IF NOT EXISTS ix_kunden_tenant ON public.kunden (tenant_id, kunden_nr);
        COMMENT ON COLUMN public.kunden.tenant_id IS
            'Mandant des Kunden (CR-01, 26.12.2026); Altbestand nach Entscheidung 28.10.2026 dem Default Tenant.';
    """)
    op.execute(_LOOKUP.format(tenant=",\n    k.tenant_id"))
    op.execute("""
        ALTER TABLE public.kunden ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.kunden FOR SELECT
            USING (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_insert ON public.kunden FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.kunden FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.kunden FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)


def downgrade() -> None:
    op.execute("""
        DROP POLICY IF EXISTS tenant_isolation_delete ON public.kunden;
        DROP POLICY IF EXISTS tenant_isolation_update ON public.kunden;
        DROP POLICY IF EXISTS tenant_isolation_insert ON public.kunden;
        DROP POLICY IF EXISTS tenant_isolation_select ON public.kunden;
        ALTER TABLE public.kunden DISABLE ROW LEVEL SECURITY;
        DROP VIEW IF EXISTS public.kunden_lookup;
    """)
    op.execute(_LOOKUP.format(tenant=""))
    op.execute("""
        DROP INDEX IF EXISTS public.ix_kunden_tenant;
        ALTER TABLE public.kunden DROP CONSTRAINT IF EXISTS fk_kunden_tenant_id;
        ALTER TABLE public.kunden DROP COLUMN IF EXISTS tenant_id;
    """)
