import json
import sqlite3
from contextlib import closing
from uuid import uuid4

import pytest
from test_migration_0008 import DAY, NOW, seed, upgrade

from app.application.backup import create_backup
from app.application.restore import RestoreService
from app.application.restore_validation import RestoreValidationService
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import WorkSessionRow
from app.paths import ensure_app_paths


@pytest.mark.parametrize("source_revision", ["0007", "0008"])
def test_real_old_and_new_backup_restore(tmp_path, monkeypatch, source_revision):
    root = tmp_path / "isolated-application"
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    paths = ensure_app_paths(root)
    engine = create_sqlite_engine(paths.database)
    upgrade(engine, source_revision)
    factory = make_session_factory(engine)
    seed(factory)
    handoff = json.dumps(
        {
            "version": 1,
            "proposed_actions": [
                {
                    "action_id": "a",
                    "owner_decision": "DEFERRED",
                    "decision_history": [{"decision": "DEFERRED", "decided_at": NOW.isoformat()}],
                }
            ],
        }
    )
    with factory.begin() as session:
        session.add(
            WorkSessionRow(
                id="session",
                project_id="p",
                actor_type="AI_AGENT",
                purpose="restore fixture",
                status="ACTIVE",
                started_at=NOW.isoformat(),
                last_seen_at=NOW.isoformat(),
                created_at=NOW.isoformat(),
                updated_at=NOW.isoformat(),
                handoff_json=handoff,
            )
        )
    expected = []
    if source_revision == "0008":
        # Construct the pinned historical schema without the newer TaskRow mapping.
        with closing(sqlite3.connect(paths.database)) as connection:
            for n, state in enumerate(("SELECTED", "DEFERRED", "HELD", "REMOVED")):
                connection.execute(
                    "INSERT INTO today_task_selections "
                    "(id,project_id,task_id,plan_date,timezone,state,revision,"
                    "created_at,updated_at) "
                    "VALUES (?,'p',?,?,'Asia/Tokyo',?,?,?,?)",
                    (
                        str(uuid4()),
                        f"t{n:02}",
                        DAY.isoformat(),
                        state,
                        1 if state == "SELECTED" else 2,
                        NOW.isoformat(),
                        NOW.isoformat(),
                    ),
                )
            connection.commit()
        with closing(sqlite3.connect(paths.database)) as connection:
            expected = connection.execute(
                "SELECT * FROM today_task_selections ORDER BY id"
            ).fetchall()
    package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    expected_status = "VALID_REQUIRES_MIGRATION"  # Both historical sources precede 0011.
    assert (
        RestoreValidationService(paths.temp / "validation").validate(package).status
        == expected_status
    )
    upgrade(engine, "head")
    with factory.begin() as session:
        session.get(WorkSessionRow, "session").handoff_json = "changed after backup"
    result = RestoreService(paths).restore(package)
    assert result.status == "COMPLETED", result
    assert result.restart_required and not result.manual_recovery_required
    with closing(sqlite3.connect(paths.database)) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == ("0011",)
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert (
            connection.execute("SELECT * FROM today_task_selections ORDER BY id").fetchall()
            == expected
        )
        assert connection.execute(
            "SELECT handoff_json FROM work_sessions WHERE id='session'"
        ).fetchone() == (handoff,)
        assert connection.execute("SELECT count(*) FROM tasks").fetchone() == (26,)
