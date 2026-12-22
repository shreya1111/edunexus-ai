"""Count Gemini requests from the public instructor across restarts."""

import sqlalchemy as sa
from alembic import op

revision = "2e002"
down_revision = "2e001"


def upgrade():
    op.create_table(
        "demo_gemini_usage",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("requests", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("demo_gemini_usage")
