"""Add Phase 9 Work Session persistence."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE work_sessions (
            id TEXT NOT NULL PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
            actor_type TEXT NOT NULL,
            actor_name TEXT,
            purpose TEXT NOT NULL,
            input_query TEXT,
            status TEXT NOT NULL CHECK (status IN ('ACTIVE','COMPLETED','FAILED','ABANDONED')),
            started_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL,
            completed_at TEXT,
            result_summary TEXT,
            open_questions_json TEXT,
            handoff_json TEXT,
            resume_point_json TEXT,
            operation_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            CHECK (
                (status = 'ACTIVE' AND completed_at IS NULL) OR
                (status IN ('COMPLETED','FAILED','ABANDONED') AND completed_at IS NOT NULL)
            )
        )
        """
    )
    op.create_index("idx_work_sessions_project_status", "work_sessions", ["project_id", "status"])
    op.create_index(
        "idx_work_sessions_project_updated_at", "work_sessions", ["project_id", "updated_at"]
    )
    op.create_index(
        "idx_work_sessions_project_last_seen_at", "work_sessions", ["project_id", "last_seen_at"]
    )
    op.create_index("idx_work_sessions_operation_id", "work_sessions", ["operation_id"])

    op.execute(
        """
        CREATE TABLE work_session_context_items (
            work_session_id TEXT NOT NULL REFERENCES work_sessions(id) ON DELETE RESTRICT,
            context_id TEXT NOT NULL REFERENCES contexts(id) ON DELETE RESTRICT,
            selection_reason TEXT NOT NULL,
            freshness TEXT NOT NULL,
            selected_at TEXT NOT NULL,
            PRIMARY KEY (work_session_id, context_id)
        )
        """
    )
    op.create_index(
        "idx_work_session_context_items_context_id", "work_session_context_items", ["context_id"]
    )
    op.create_index(
        "idx_work_session_context_items_selected_at", "work_session_context_items", ["selected_at"]
    )

    op.execute(
        """
        CREATE TABLE work_session_entity_changes (
            id TEXT NOT NULL PRIMARY KEY,
            work_session_id TEXT NOT NULL REFERENCES work_sessions(id) ON DELETE RESTRICT,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            operation TEXT NOT NULL,
            activity_id TEXT NOT NULL REFERENCES activities(id) ON DELETE RESTRICT,
            created_at TEXT NOT NULL
        )
        """
    )
    op.create_index(
        "idx_work_session_entity_changes_session_id",
        "work_session_entity_changes",
        ["work_session_id"],
    )
    op.create_index(
        "idx_work_session_entity_changes_project_id", "work_session_entity_changes", ["project_id"]
    )
    op.create_index(
        "idx_work_session_entity_changes_entity",
        "work_session_entity_changes",
        ["entity_type", "entity_id"],
    )
    op.create_index(
        "idx_work_session_entity_changes_activity_id",
        "work_session_entity_changes",
        ["activity_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "idx_work_session_entity_changes_activity_id", table_name="work_session_entity_changes"
    )
    op.drop_index(
        "idx_work_session_entity_changes_entity", table_name="work_session_entity_changes"
    )
    op.drop_index(
        "idx_work_session_entity_changes_project_id", table_name="work_session_entity_changes"
    )
    op.drop_index(
        "idx_work_session_entity_changes_session_id", table_name="work_session_entity_changes"
    )
    op.drop_table("work_session_entity_changes")
    op.drop_index(
        "idx_work_session_context_items_selected_at", table_name="work_session_context_items"
    )
    op.drop_index(
        "idx_work_session_context_items_context_id", table_name="work_session_context_items"
    )
    op.drop_table("work_session_context_items")
    op.drop_index("idx_work_sessions_operation_id", table_name="work_sessions")
    op.drop_index("idx_work_sessions_project_last_seen_at", table_name="work_sessions")
    op.drop_index("idx_work_sessions_project_updated_at", table_name="work_sessions")
    op.drop_index("idx_work_sessions_project_status", table_name="work_sessions")
    op.drop_table("work_sessions")
