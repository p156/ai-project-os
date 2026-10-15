import json
import sqlite3
from contextlib import closing

import pytest
from test_migration_0008 import DAY, NOW, seed, upgrade

from app.application.backup import create_backup
from app.application.restore import RestoreService
from app.application.restore_validation import RestoreValidationService
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import WorkSessionRow
from app.infrastructure.today import TodayUnitOfWork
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
        with TodayUnitOfWork(factory, "p", write=True) as uow:
            for n, state in enumerate(("SELECTED", "DEFERRED", "HELD", "REMOVED")):
                row = uow.today.insert(f"t{n:02}", DAY, "Asia/Tokyo", NOW)
                if state != "SELECTED":
                    uow.today.update(row.task_id, DAY, "Asia/Tokyo", state, 1, NOW)
        with closing(sqlite3.connect(paths.database)) as connection:
            expected = connection.execute(
                "SELECT * FROM today_task_selections ORDER BY id"
            ).fetchall()
    package = create_backup(paths.database, paths.artifacts, paths.backups).package_path
    expected_status = "VALID_REQUIRES_MIGRATION" if source_revision == "0007" else "VALID"
    assert (
        RestoreValidationService(paths.temp / "validation").validate(package).status
        == expected_status
    )
    upgrade(engine, "0008")
    with factory.begin() as session:
        session.get(WorkSessionRow, "session").handoff_json = "changed after backup"
    result = RestoreService(paths).restore(package)
    assert result.status == "COMPLETED", result
    assert result.restart_required and not result.manual_recovery_required
    with closing(sqlite3.connect(paths.database)) as connection:
        assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == ("0008",)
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
