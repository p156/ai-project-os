"""Add Task maturity without recreating the referenced tasks table."""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Inline constraints avoid a table rebuild and preserve incoming RESTRICT FKs.
    op.execute("ALTER TABLE tasks ADD COLUMN block_reason TEXT")
    op.execute("""
        ALTER TABLE tasks ADD COLUMN ownership TEXT NOT NULL DEFAULT 'UNASSIGNED'
        CONSTRAINT ck_tasks_ownership CHECK (ownership IN ('HUMAN','AI','UNASSIGNED'))
    """)
    op.execute("ALTER TABLE tasks ADD COLUMN next_action TEXT")
    op.execute("""
        ALTER TABLE tasks ADD COLUMN revision INTEGER NOT NULL DEFAULT 1
        CONSTRAINT ck_tasks_revision CHECK (typeof(revision) = 'integer' AND revision > 0)
    """)


def downgrade() -> None:
    # Explicit downgrade discards maturity values; it is not a recovery procedure.
    for column in ("revision", "next_action", "ownership", "block_reason"):
        op.drop_column("tasks", column)
