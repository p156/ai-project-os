"""Record the most recent Markdown refresh separately from its last success."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("markdown_sources", sa.Column("last_attempt_at", sa.Text()))
    op.add_column("markdown_sources", sa.Column("last_error", sa.Text()))
    op.add_column("markdown_sources", sa.Column("changed", sa.Integer()))


def downgrade() -> None:
    for name in ("changed", "last_error", "last_attempt_at"):
        op.drop_column("markdown_sources", name)
