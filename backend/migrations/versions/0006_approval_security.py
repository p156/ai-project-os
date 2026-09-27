"""Add approval requests for protected Decision operations."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE approval_requests (
            id TEXT NOT NULL PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
            decision_id TEXT NOT NULL REFERENCES decisions(id) ON DELETE RESTRICT,
            operation TEXT NOT NULL,
            target_fingerprint TEXT NOT NULL,
            status TEXT NOT NULL CHECK (
                status IN ('PENDING','REJECTED','APPROVED','EXECUTED','CONFLICTED')
            ),
            reason TEXT,
            requested_by TEXT NOT NULL,
            decided_at TEXT,
            executed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    op.create_index("idx_approval_requests_project_id", "approval_requests", ["project_id"])
    op.create_index("idx_approval_requests_decision_id", "approval_requests", ["decision_id"])
    op.create_index("idx_approval_requests_status", "approval_requests", ["status"])


def downgrade() -> None:
    op.drop_index("idx_approval_requests_status", table_name="approval_requests")
    op.drop_index("idx_approval_requests_decision_id", table_name="approval_requests")
    op.drop_index("idx_approval_requests_project_id", table_name="approval_requests")
    op.drop_table("approval_requests")
