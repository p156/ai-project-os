"""Persist bounded Today Task references."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE today_task_selections (
            id TEXT NOT NULL PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
            task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE RESTRICT,
            plan_date TEXT NOT NULL,
            timezone TEXT NOT NULL,
            state TEXT NOT NULL CONSTRAINT ck_today_state
                CHECK (state IN ('SELECTED','DEFERRED','HELD','REMOVED')),
            revision INTEGER NOT NULL DEFAULT 1 CONSTRAINT ck_today_revision
                CHECK (typeof(revision) = 'integer' AND revision > 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CONSTRAINT uq_today_task UNIQUE (project_id, plan_date, timezone, task_id)
        )
    """)
    op.create_index(
        "idx_today_plan", "today_task_selections", ["project_id", "plan_date", "timezone"]
    )


def downgrade() -> None:
    op.drop_index("idx_today_plan", table_name="today_task_selections")
    op.drop_table("today_task_selections")
