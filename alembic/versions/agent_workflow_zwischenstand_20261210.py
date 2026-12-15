"""Zwischenstaende der LangGraph-Workflows in PostgreSQL statt SQLite-Dateien.

Bestellvorschlag haelt vor der Freigabe an; der Stand muss Neustart und Workerwechsel ueberstehen
und gehoert einem Mandanten (RLS). Bisher lag er in ``data/*.db`` (SQLite) ausserhalb von Sicherung
und Mandantenisolation. Ein Satz je Mandant und Vorgang (workflow, thread_id); Inhalt ist das Abbild des
LangGraph-Speichers (``app/agents/workflows/zwischenstand.py``).

Revision ID: agent_workflow_zwischenstand_20261210
Revises: warengruppe_fk_20261210
"""

from alembic import op

revision = "agent_workflow_zwischenstand_20261210"
down_revision = "warengruppe_fk_20261210"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE domain_shared.agent_workflow_zwischenstaende (
            tenant_id varchar(36) NOT NULL,
            workflow varchar(80) NOT NULL,
            thread_id varchar(200) NOT NULL,
            zustand jsonb NOT NULL,
            aktualisiert_am timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, workflow, thread_id)
        )
    """)
    op.execute("ALTER TABLE domain_shared.agent_workflow_zwischenstaende ENABLE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY tenant_isolation_select ON domain_shared.agent_workflow_zwischenstaende FOR SELECT "
               "USING ((tenant_id)::text = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_insert ON domain_shared.agent_workflow_zwischenstaende FOR INSERT "
               "WITH CHECK ((tenant_id)::text = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_update ON domain_shared.agent_workflow_zwischenstaende FOR UPDATE "
               "USING ((tenant_id)::text = public.rls_current_tenant()) WITH CHECK ((tenant_id)::text = public.rls_current_tenant())")
    op.execute("CREATE POLICY tenant_isolation_delete ON domain_shared.agent_workflow_zwischenstaende FOR DELETE "
               "USING ((tenant_id)::text = public.rls_current_tenant())")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS domain_shared.agent_workflow_zwischenstaende")
