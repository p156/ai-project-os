"""Add the Phase 4 FTS5 search index."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE VIRTUAL TABLE search_index USING fts5(
            entity_type UNINDEXED,
            entity_id UNINDEXED,
            project_id UNINDEXED,
            goal_id UNINDEXED,
            status UNINDEXED,
            updated_at UNINDEXED,
            title,
            content,
            tokenize = 'unicode61'
        )
        """
    )


def downgrade():
    op.execute("DROP TABLE IF EXISTS search_index")
