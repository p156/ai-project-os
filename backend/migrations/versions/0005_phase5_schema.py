"""Formalize the Phase 5 schema and migrate existing artifact paths."""

from __future__ import annotations

import os
from pathlib import Path

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _storage_root() -> Path:
    override = os.environ.get("AI_PROJECT_OS_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve() / "artifacts"
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return (Path(local_app_data) / "AIProjectOS" / "artifacts").resolve()
    return (Path.home() / ".local" / "share" / "AIProjectOS" / "artifacts").resolve()


def _relative_storage_path(raw_path: str, root: Path, file_name: str) -> str:
    raw = Path(raw_path)
    candidate = raw if raw.is_absolute() else root / raw
    candidate = candidate.resolve(strict=False)
    root = root.resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError as exc:
        raise RuntimeError(f"artifact path is outside Storage Root: {raw_path}") from exc

    if candidate.is_dir():
        candidate = (candidate / file_name).resolve(strict=False)
        try:
            relative = candidate.relative_to(root)
        except ValueError as exc:
            raise RuntimeError(f"artifact file is outside Storage Root: {candidate}") from exc

    if not candidate.is_file():
        raise RuntimeError(f"artifact file does not exist: {candidate}")
    if ".." in relative.parts:
        raise RuntimeError(f"artifact path contains parent traversal: {raw_path}")
    return relative.as_posix()


def _rebuild(sql: str, table: str, insert_sql: str) -> None:
    op.execute(sql)
    op.execute(insert_sql)
    op.execute(f"DROP TABLE {table}")
    op.execute(f"ALTER TABLE {table}_new RENAME TO {table}")


def upgrade() -> None:
    bind = op.get_bind()
    rows = (
        bind.exec_driver_sql(
            "SELECT av.id, av.storage_path, a.name "
            "FROM artifact_versions av JOIN artifacts a ON a.id = av.artifact_id"
        )
        .mappings()
        .all()
    )
    root = _storage_root()
    converted_paths = {
        row["id"]: _relative_storage_path(row["storage_path"], root, row["name"]) for row in rows
    }

    # SQLite cannot alter all of the required constraints in place.  Rebuild the
    # affected tables in dependency order while preserving every primary key.
    bind.exec_driver_sql("PRAGMA foreign_keys=OFF")
    try:
        _rebuild(
            """
            CREATE TABLE decisions_new (
                id TEXT NOT NULL PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
                goal_id TEXT REFERENCES goals(id) ON DELETE RESTRICT,
                title TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason TEXT,
                status TEXT NOT NULL CHECK (status IN ('DRAFT','ACTIVE','SUPERSEDED','REJECTED')),
                supersedes_decision_id TEXT REFERENCES decisions(id) ON DELETE RESTRICT,
                created_by TEXT NOT NULL,
                decided_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            "decisions",
            """INSERT INTO decisions_new
               SELECT id, project_id, NULL, title, content, NULL, status,
                      supersedes_decision_id, 'OWNER',
                      CASE WHEN status = 'ACTIVE' THEN updated_at ELSE NULL END,
                      created_at, updated_at
               FROM decisions""",
        )

        _rebuild(
            """
            CREATE TABLE contexts_new (
                id TEXT NOT NULL PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
                goal_id TEXT REFERENCES goals(id) ON DELETE RESTRICT,
                task_id TEXT REFERENCES tasks(id) ON DELETE RESTRICT,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                source TEXT,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                archived_at TEXT
            )
            """,
            "contexts",
            """INSERT INTO contexts_new
               SELECT id, project_id, goal_id, task_id, context_type, title, content,
                      source, created_by, created_at, created_at, NULL
               FROM contexts""",
        )

        _rebuild(
            """
            CREATE TABLE notes_new (
                id TEXT NOT NULL PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
                title TEXT,
                content TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('INBOX','ORGANIZED','ARCHIVED')),
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                archived_at TEXT
            )
            """,
            "notes",
            """INSERT INTO notes_new
               SELECT id, project_id, title, content, status, 'OWNER', created_at,
                      updated_at, NULL
               FROM notes""",
        )

        _rebuild(
            """
            CREATE TABLE artifacts_new (
                id TEXT NOT NULL PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
                goal_id TEXT REFERENCES goals(id) ON DELETE RESTRICT,
                task_id TEXT REFERENCES tasks(id) ON DELETE RESTRICT,
                name TEXT NOT NULL,
                description TEXT,
                artifact_type TEXT NOT NULL,
                current_version INTEGER NOT NULL,
                search_enabled INTEGER NOT NULL CHECK (search_enabled IN (0,1)),
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                archived_at TEXT
            )
            """,
            "artifacts",
            """INSERT INTO artifacts_new
               SELECT id, project_id, NULL, NULL, name, description, artifact_type,
                      current_version, 1, 'OWNER', created_at, created_at, NULL
               FROM artifacts""",
        )

        _rebuild(
            """
            CREATE TABLE artifact_versions_new (
                id TEXT NOT NULL PRIMARY KEY,
                artifact_id TEXT NOT NULL REFERENCES artifacts(id) ON DELETE RESTRICT,
                version INTEGER NOT NULL CHECK (version > 0),
                file_name TEXT NOT NULL,
                mime_type TEXT,
                storage_path TEXT NOT NULL,
                size_bytes INTEGER NOT NULL CHECK (size_bytes >= 0),
                sha256 TEXT NOT NULL,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                CONSTRAINT uq_artifact_version UNIQUE (artifact_id, version)
            )
            """,
            "artifact_versions",
            """INSERT INTO artifact_versions_new
               SELECT av.id, av.artifact_id, av.version, a.name, av.mime_type,
                      '', av.file_size, av.sha256, 'OWNER', av.created_at
               FROM artifact_versions av JOIN artifacts a ON a.id = av.artifact_id""",
        )
        for version_id, relative_path in converted_paths.items():
            bind.exec_driver_sql(
                "UPDATE artifact_versions SET storage_path = ? WHERE id = ?",
                (relative_path, version_id),
            )
    finally:
        bind.exec_driver_sql("PRAGMA foreign_keys=ON")

    for name, table, columns in (
        ("idx_decisions_project_id", "decisions", "project_id"),
        ("idx_decisions_goal_id", "decisions", "goal_id"),
        ("idx_decisions_status", "decisions", "status"),
        ("idx_decisions_supersedes", "decisions", "supersedes_decision_id"),
        ("idx_contexts_project_id", "contexts", "project_id"),
        ("idx_contexts_goal_id", "contexts", "goal_id"),
        ("idx_contexts_task_id", "contexts", "task_id"),
        ("idx_contexts_type", "contexts", "type"),
        ("idx_contexts_updated_at", "contexts", "updated_at"),
        ("idx_notes_project_id", "notes", "project_id"),
        ("idx_notes_status", "notes", "status"),
        ("idx_notes_updated_at", "notes", "updated_at"),
        ("idx_artifacts_project_id", "artifacts", "project_id"),
        ("idx_artifacts_goal_id", "artifacts", "goal_id"),
        ("idx_artifacts_task_id", "artifacts", "task_id"),
        ("idx_artifacts_type", "artifacts", "artifact_type"),
        ("idx_artifact_versions_artifact_id", "artifact_versions", "artifact_id"),
        ("idx_artifact_versions_sha256", "artifact_versions", "sha256"),
    ):
        op.create_index(name, table, [columns] if isinstance(columns, str) else columns)

    op.execute("DELETE FROM search_index")
    op.execute(
        """
        INSERT INTO search_index
            (entity_type, entity_id, project_id, goal_id, status, updated_at, title, content)
        SELECT 'project', id, id, NULL, status, updated_at, name, COALESCE(description, '')
        FROM projects
        UNION ALL
        SELECT 'goal', id, project_id, NULL, status, updated_at, title,
               COALESCE(description, '')
        FROM goals
        UNION ALL
        SELECT 'task', id, project_id, goal_id, status, updated_at, title,
               COALESCE(description, '')
        FROM tasks
        UNION ALL
        SELECT 'context', id, project_id, goal_id, NULL, updated_at, title, content
        FROM contexts
        UNION ALL
        SELECT 'decision', id, project_id, goal_id, status, updated_at, title,
               decision || ' ' || COALESCE(reason, '')
        FROM decisions
        UNION ALL
        SELECT 'note', id, project_id, NULL, status, updated_at, COALESCE(title, ''), content
        FROM notes
        UNION ALL
        SELECT 'artifact', id, project_id, goal_id, NULL, updated_at, name,
               COALESCE(description, '')
        FROM artifacts
        """
    )


def downgrade() -> None:
    raise RuntimeError(
        "0005 downgrade is intentionally unsupported; restore the pre-migration backup"
    )
