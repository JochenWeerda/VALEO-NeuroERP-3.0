"""Alte Streckenstruktur entfernen (Z2d-3b, Nutzerentscheidung 08.12.2026).

Das Streckengeschaeft ist die Docflow-Kette mit Bestellfall Direktlieferung; die bestaetigte Lieferung bucht Wareneinsatz
an WE/RE (``domain_erp.we_re_positionen``). Die Sondertabelle ``public.streckengeschaefte`` und die beim Abschluss ohne
Hauptbuchbuchung angelegten Kreditoren-OPs sind Testdaten (Nutzerentscheidung 08.12.2026, ADR Entwicklungsphase ohne
Produktivdaten).

Schutz: Traegt ein betroffener Mandant die Produktivmarke (``system_properties.produktivstart``), bricht die Migration
ab, statt zu loeschen. Geloescht werden nur Kreditoren-OPs, deren Rechnungsnummer aus einem Streckengeschaeft desselben
Mandanten stammt und zu der es **keine** Buchung gibt - gebuchte Rechnungen bleiben unberuehrt.
"""
from alembic import op

revision = "strecke_altstruktur_entfernen_20261208"
down_revision = "we_re_verrechnung_20261208"
branch_labels = None
depends_on = None

# destruktiv: Testdaten der alten Streckenerfassung (Tabelle public.streckengeschaefte und buchungslose Kreditoren-OPs
# aus deren Abschluss) entfallen; Ersatz ist der Docflow-/WE/RE-Weg; Abbruch bei Produktivmarke eines Mandanten.


def upgrade() -> None:
    op.execute("""
        DO $$
        DECLARE produktiv text;
        BEGIN
            IF to_regclass('public.streckengeschaefte') IS NULL THEN
                RETURN;
            END IF;
            SELECT string_agg(DISTINCT s.tenant_id, ', ') INTO produktiv
            FROM public.streckengeschaefte s
            JOIN domain_shared.system_properties p ON p.tenant_id = s.tenant_id
            WHERE p.property_key = 'produktivstart' AND coalesce(trim(p.property_value), '') <> '';
            IF produktiv IS NOT NULL THEN
                RAISE EXCEPTION 'Alte Streckenstruktur nicht entfernt: Mandant(en) im Produktivbetrieb: %', produktiv;
            END IF;
            DELETE FROM domain_erp.offene_posten o
            USING public.streckengeschaefte s
            WHERE o.tenant_id = s.tenant_id AND o.konto_typ = 'kreditoren'
              AND coalesce(s.rechnungsnr, '') <> '' AND o.rechnungsnr = s.rechnungsnr
              AND NOT EXISTS (SELECT 1 FROM domain_erp.journal_entries j
                              WHERE j.tenant_id = o.tenant_id AND j.reference = o.rechnungsnr);
        END $$;
        DROP TABLE IF EXISTS public.streckengeschaefte;
    """)


def downgrade() -> None:
    # Die Tabelle kehrt leer zurueck (Struktur wie streckengeschaefte_table_merge_20260424); die geloeschten
    # Testdaten nicht - sie waren fachlich falsch (OP ohne Buchung).
    op.execute("""
        CREATE TABLE IF NOT EXISTS public.streckengeschaefte (
            id varchar(36) PRIMARY KEY,
            tenant_id varchar(64) NOT NULL,
            strecke_nr varchar(64) NOT NULL,
            datum date NOT NULL,
            niederlassung varchar(255) NOT NULL DEFAULT '',
            partie_nr varchar(128) NOT NULL DEFAULT '',
            kostenstelle varchar(128) NOT NULL DEFAULT '',
            lagerhalle varchar(128) NOT NULL DEFAULT '',
            nls_nr varchar(64) NOT NULL DEFAULT '',
            erledigt boolean NOT NULL DEFAULT false,
            lieferant_name varchar(255) NOT NULL DEFAULT '',
            lieferant_nr varchar(64) NOT NULL DEFAULT '',
            kontrakt_nr varchar(64) NOT NULL DEFAULT '',
            artikel varchar(512) NOT NULL DEFAULT '',
            netto numeric(16, 2) NOT NULL DEFAULT 0,
            mwst numeric(16, 2) NOT NULL DEFAULT 0,
            brutto numeric(16, 2) NOT NULL DEFAULT 0,
            rechnungsnr varchar(128) NOT NULL DEFAULT '',
            bediener varchar(128) NOT NULL DEFAULT '',
            notiz text NOT NULL DEFAULT '',
            erstellt timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_streckengeschaefte_tenant_strecke_nr UNIQUE (tenant_id, strecke_nr)
        );
        CREATE INDEX IF NOT EXISTS ix_streckengeschaefte_tenant_id ON public.streckengeschaefte(tenant_id);
        CREATE INDEX IF NOT EXISTS ix_streckengeschaefte_strecke_nr ON public.streckengeschaefte(strecke_nr);
        -- Mandantentrennung wie rls_rollout_20261026 (sonst faellt die Tabelle beim Rueckweg aus dem RLS-Schutz).
        ALTER TABLE public.streckengeschaefte ENABLE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation_select ON public.streckengeschaefte FOR SELECT
            USING (tenant_id = public.rls_current_tenant()
                   OR (tenant_id = 'system' AND public.rls_current_tenant() IS NOT NULL));
        CREATE POLICY tenant_isolation_insert ON public.streckengeschaefte FOR INSERT
            WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_update ON public.streckengeschaefte FOR UPDATE
            USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant());
        CREATE POLICY tenant_isolation_delete ON public.streckengeschaefte FOR DELETE
            USING (tenant_id = public.rls_current_tenant());
    """)
