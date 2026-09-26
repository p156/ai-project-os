"""foundation projects and activities"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "projects",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.Text(), nullable=False),
        sa.Column("archived_at", sa.Text()),
        sa.CheckConstraint(
            "status IN ('ACTIVE','PAUSED','COMPLETED','ARCHIVED')", name="ck_projects_status"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_projects_status", "projects", ["status"])
    op.create_index("idx_projects_updated_at", "projects", ["updated_at"])
    op.create_table(
        "activities",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("project_id", sa.Text()),
        sa.Column("actor_type", sa.Text(), nullable=False),
        sa.Column("actor_name", sa.Text()),
        sa.Column("operation", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text()),
        sa.Column("target_id", sa.Text()),
        sa.Column("before_json", sa.Text()),
        sa.Column("after_json", sa.Text()),
        sa.Column("request_id", sa.Text()),
        sa.Column("user_approved", sa.Integer()),
        sa.Column("created_at", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_activities_project_id", "activities", ["project_id"])
    op.create_index("idx_activities_created_at", "activities", ["created_at"])
    op.create_index("idx_activities_target", "activities", ["target_type", "target_id"])
    op.create_index("idx_activities_request_id", "activities", ["request_id"])


def downgrade():
    op.drop_table("activities")
    op.drop_table("projects")
