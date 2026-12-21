"""Bind verification to each immutable question revision."""

import sqlalchemy as sa
from alembic import op

revision = "2e001"
down_revision = "b269e894c752"


def upgrade():
    for col in ("verification", "evidence", "feedback"):
        op.add_column("revisions", sa.Column(col, sa.String(), nullable=True))


def downgrade():
    for col in ("feedback", "evidence", "verification"):
        op.drop_column("revisions", col)
