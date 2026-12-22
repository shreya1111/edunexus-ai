"""Keep deleted courses and quizzes recoverable with their student records."""

import sqlalchemy as sa
from alembic import op

revision = "2e003"
down_revision = "2e002"


def upgrade():
    for table in ("courses", "quizzes"):
        op.add_column(table, sa.Column("deleted_at", sa.DateTime(timezone=True)))


def downgrade():
    for table in ("quizzes", "courses"):
        op.drop_column(table, "deleted_at")
