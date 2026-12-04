"""Druckerzuordnung in der Fahrzeugakte."""

import sqlalchemy as sa
from alembic import op

revision = "fuhrpark_drucker_20261203"
down_revision = "selbstfakturierung_20261203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ops_fahrzeuge", sa.Column("drucker_name", sa.String(255), nullable=True), schema="domain_ops")


def downgrade() -> None:
    op.drop_column("ops_fahrzeuge", "drucker_name", schema="domain_ops")
