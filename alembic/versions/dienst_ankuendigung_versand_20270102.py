"""Dienstankuendigungen per Mail: Empfaenger je Mandant und Versandprotokoll.

Die Lohnzustaendigen und der Steuerberater eines Mandanten erhalten jede Dienstankuendigung als
Sammelmail (Zeitplaner-Aufgabe ``dienst-ankuendigungen-versand``). Empfaenger pflegt der Mandant selbst
(``dienst_ankuendigung_empfaenger``: Adresse, Funktion, aktiv; beendet wird, nie geloescht). Jeder
Zustellversuch ist ein Nachweis (``dienst_ankuendigung_versand``: versendet mit Message-ID oder
fehlgeschlagen mit Grund; kein UPDATE, kein DELETE). Beide Tabellen stehen unter RLS.
"""
from __future__ import annotations

from alembic import op

revision = "dienst_ankuendigung_versand_20270102"
down_revision = "dienst_ankuendigungen_20270101"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.dienst_ankuendigung_empfaenger (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id character varying NOT NULL DEFAULT public.rls_current_tenant(),
            email character varying(254) NOT NULL CHECK (email ~ '^[^@[:space:]]+@[^@[:space:]]+[.][^@[:space:]]+$'),
            name text,
            funktion text NOT NULL CHECK (funktion IN ('lohn', 'steuerberater')),
            aktiv boolean NOT NULL DEFAULT true,
            angelegt_von text NOT NULL CHECK (length(btrim(angelegt_von)) > 0),
            angelegt_am timestamptz NOT NULL DEFAULT now(),
            beendet_von text,
            beendet_am timestamptz,
            CONSTRAINT ck_dienst_ankuendigung_empfaenger_beendet CHECK (
                aktiv = (beendet_am IS NULL) AND (beendet_am IS NULL) = (beendet_von IS NULL))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_dienst_ankuendigung_empfaenger_aktiv
            ON domain_shared.dienst_ankuendigung_empfaenger (tenant_id, lower(email)) WHERE aktiv
    """)
    op.execute("""
        CREATE TABLE domain_shared.dienst_ankuendigung_versand (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id character varying NOT NULL DEFAULT public.rls_current_tenant(),
            empfaenger_id uuid NOT NULL REFERENCES domain_shared.dienst_ankuendigung_empfaenger (id),
            ankuendigung_id uuid NOT NULL REFERENCES domain_shared.dienst_ankuendigungen (id),
            status text NOT NULL CHECK (status IN ('versendet', 'fehlgeschlagen')),
            message_id text,
            fehler text,
            versucht_am timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_dienst_ankuendigung_versand_ergebnis CHECK (
                (status = 'versendet' AND message_id IS NOT NULL AND fehler IS NULL)
                OR (status = 'fehlgeschlagen' AND length(btrim(coalesce(fehler, ''))) > 0))
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_dienst_ankuendigung_versand_einmal
            ON domain_shared.dienst_ankuendigung_versand (empfaenger_id, ankuendigung_id) WHERE status = 'versendet'
    """)
    op.execute("""
        CREATE INDEX ix_dienst_ankuendigung_versand_empfaenger
            ON domain_shared.dienst_ankuendigung_versand (tenant_id, empfaenger_id, ankuendigung_id)
    """)
    op.execute("ALTER TABLE domain_shared.dienst_ankuendigung_empfaenger ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation_select ON domain_shared.dienst_ankuendigung_empfaenger FOR SELECT USING (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_insert ON domain_shared.dienst_ankuendigung_empfaenger FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_update ON domain_shared.dienst_ankuendigung_empfaenger FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_delete ON domain_shared.dienst_ankuendigung_empfaenger FOR DELETE USING (tenant_id = public.rls_current_tenant())")
    op.execute("ALTER TABLE domain_shared.dienst_ankuendigung_versand ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation_select ON domain_shared.dienst_ankuendigung_versand FOR SELECT USING (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_insert ON domain_shared.dienst_ankuendigung_versand FOR INSERT WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_update ON domain_shared.dienst_ankuendigung_versand FOR UPDATE USING (tenant_id = public.rls_current_tenant()) WITH CHECK (tenant_id = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_delete ON domain_shared.dienst_ankuendigung_versand FOR DELETE USING (tenant_id = public.rls_current_tenant())")
    op.execute("""
        CREATE TRIGGER tr_dienst_ankuendigung_versand_nachweis
        BEFORE UPDATE OR DELETE ON domain_shared.dienst_ankuendigung_versand
        FOR EACH ROW EXECUTE FUNCTION domain_shared.dienst_ankuendigung_nachweis()
    """)


def downgrade() -> None:
    # destruktiv: entfernt Empfaenger und Versandnachweise; nur fuer die Rueckkehr auf den Stand davor.
    op.execute("DROP TABLE domain_shared.dienst_ankuendigung_versand")
    op.execute("DROP TABLE domain_shared.dienst_ankuendigung_empfaenger")
