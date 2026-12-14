"""DocFlow reservations inherit tenant isolation from the existing series."""
from alembic import op

revision = "docflow_reserve_20261214"
down_revision = "agent_workflow_zwischenstand_20261210"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE domain_docflow.number_series ADD COLUMN reservations jsonb NOT NULL DEFAULT '{}'::jsonb")
    op.execute("ALTER TABLE domain_docflow.document_headers ADD COLUMN number_locked boolean NOT NULL DEFAULT false")


def downgrade():
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT FROM domain_docflow.document_headers WHERE number_locked)
             OR EXISTS (SELECT FROM domain_docflow.number_series WHERE reservations <> '{}'::jsonb)
          THEN RAISE EXCEPTION 'DocFlow numbers in use'; END IF;
        END $$;
    """)
    op.execute("ALTER TABLE domain_docflow.document_headers DROP COLUMN number_locked")
    op.execute("ALTER TABLE domain_docflow.number_series DROP COLUMN reservations")
