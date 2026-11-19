import sqlite3
from contextlib import closing
from dataclasses import replace
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from test_migration_0008 import DAY, NOW, seed, upgrade

from app.domain.task import Task
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.migrations import migration_config
from app.infrastructure.models import Base
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork


def table_snapshot(database):
    with closing(sqlite3.connect(database)) as connection:
        names = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        return {
            name: sorted(connection.execute(f'SELECT * FROM "{name}"').fetchall(), key=repr)
            for name in names
        }


@pytest.mark.parametrize("previous", [None, "0008"])
def test_empty_and_0008_upgrade_preserves_every_old_value_and_relationship(tmp_path, previous):
    database = tmp_path / "migration.sqlite3"
    engine = create_sqlite_engine(database)
    if previous:
        upgrade(engine, previous)
        seed(make_session_factory(engine))
        with engine.begin() as connection:
            states = ["TODO", "IN_PROGRESS", "BLOCKED", "COMPLETED", "CANCELLED"]
            for n, state in enumerate(states):
                connection.execute(
                    text(
                        "UPDATE tasks SET status=:state, description=:description, due_at=:due, "
                        "completed_at=:completed, archived_at=:archived WHERE id=:id"
                    ),
                    dict(
                        state=state,
                        description="日本語\noriginal " + str(n),
                        due="2026-12-31T23:59:59.123456Z",
                        completed=NOW.isoformat() if n == 3 else None,
                        archived=NOW.isoformat() if n == 4 else None,
                        id=f"t{n:02}",
                    ),
                )
            connection.execute(
                text(
                    "INSERT INTO today_task_selections "
                    "(id,project_id,task_id,plan_date,timezone,state,revision,"
                    "created_at,updated_at) "
                    "VALUES ('selected','p','t00',:day,'Asia/Tokyo','SELECTED',4,:now,:now)"
                ),
                dict(day=DAY.isoformat(), now=NOW.isoformat()),
            )
        before = table_snapshot(database)
        with engine.connect() as connection:
            old_task_columns = [c["name"] for c in inspect(connection).get_columns("tasks")]
            old_indexes = inspect(connection).get_indexes("tasks")
            old_fks = connection.execute(text("PRAGMA foreign_key_list(tasks)")).fetchall()
            old_root = connection.scalar(
                text("SELECT rootpage FROM sqlite_master WHERE name='tasks'")
            )
    upgrade(engine, "0009")
    after = table_snapshot(database)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0009"
        assert connection.scalar(text("PRAGMA integrity_check")) == "ok"
        assert connection.execute(text("PRAGMA foreign_key_check")).fetchall() == []
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        schema = inspect(connection)
        assert not schema.has_table("markdown_sources")
        for table in Base.metadata.sorted_tables:
            if table.name == "markdown_sources":
                continue
            assert {c["name"] for c in schema.get_columns(table.name)} == set(table.columns.keys())
        if previous:
            projected = sorted(
                connection.execute(
                    text("SELECT " + ",".join(old_task_columns) + " FROM tasks")
                ).fetchall(),
                key=repr,
            )
            assert projected == before["tasks"]
            assert schema.get_indexes("tasks") == old_indexes
            assert connection.execute(text("PRAGMA foreign_key_list(tasks)")).fetchall() == old_fks
            assert (
                connection.scalar(text("SELECT rootpage FROM sqlite_master WHERE name='tasks'"))
                == old_root
            )  # Incoming RESTRICT relationships never required a table rebuild.
            assert set(before) == set(after)
            for name in before.keys() - {"tasks", "alembic_version"}:
                assert after[name] == before[name]
            assert connection.execute(
                text("SELECT DISTINCT block_reason,ownership,next_action,revision FROM tasks")
            ).fetchall() == [(None, "UNASSIGNED", None, 1)]
    engine.dispose()


@pytest.mark.parametrize("source", ["migration", "metadata"])
def test_defaults_constraints_and_valid_values_match_metadata(tmp_path, source):
    engine = create_sqlite_engine(tmp_path / "constraints.sqlite3")
    if source == "migration":
        upgrade(engine, "0009")
    else:
        Base.metadata.create_all(engine)
    seed(make_session_factory(engine))
    schema = inspect(engine)
    columns = {c["name"]: c for c in schema.get_columns("tasks")}
    assert columns["block_reason"]["nullable"] and columns["next_action"]["nullable"]
    assert not columns["ownership"]["nullable"] and not columns["revision"]["nullable"]
    assert columns["ownership"]["default"] == "'UNASSIGNED'"
    assert columns["revision"]["default"] == "1"
    assert {c["name"] for c in schema.get_check_constraints("tasks")} == {
        "ck_tasks_status",
        "ck_tasks_ownership",
        "ck_tasks_revision",
    }
    with engine.begin() as connection:
        assert connection.execute(
            text("SELECT block_reason,ownership,next_action,revision FROM tasks WHERE id='t00'")
        ).one() == (None, "UNASSIGNED", None, 1)
        for ownership in ("HUMAN", "AI", "UNASSIGNED"):
            connection.execute(
                text(
                    "UPDATE tasks SET ownership=:ownership, revision=7, "
                    "block_reason='理由', next_action='行動' WHERE id='t00'"
                ),
                dict(ownership=ownership),
            )
    for field, value in (
        ("ownership", None),
        ("ownership", "OWNER"),
        ("ownership", "human"),
        ("revision", None),
        ("revision", 0),
        ("revision", -1),
        ("revision", 1.5),
        ("revision", "invalid"),
    ):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(text(f"UPDATE tasks SET {field}=:v WHERE id='t00'"), dict(v=value))
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE tasks SET block_reason=NULL,next_action=NULL WHERE id='t00'")
        )
        assert connection.execute(
            text("SELECT ownership,revision FROM tasks WHERE id='t00'")
        ).one() == ("UNASSIGNED", 7)
    engine.dispose()


def test_migrated_repository_roundtrip_and_explicit_isolated_downgrade(tmp_path):
    database = tmp_path / "roundtrip.sqlite3"
    engine = create_sqlite_engine(database)
    upgrade(engine, "0009")
    factory = make_session_factory(engine)
    seed(factory)
    # Use a valid UUID Project for the Domain repository path; legacy rows remain untouched.
    project = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects(id,name,status,created_at,updated_at) "
                "VALUES (:id,'p','ACTIVE',:t,:t)"
            ),
            dict(id=str(project), t=NOW.isoformat()),
        )
    current = replace(
        Task.create(
            project_id=project,
            goal_id=None,
            title="new",
            description=None,
            priority=4,
            due_at=None,
            block_reason="保持理由",
            ownership="AI",
            next_action="次の行動",
        ),
        revision=6,
    )
    with SqlAlchemyWorkUnitOfWork(factory) as uow:
        uow.tasks.add(current)
    with SqlAlchemyWorkUnitOfWork(factory) as uow:
        assert uow.tasks.get(current.id) == current
    # This is an explicit disposable-DB test, not a production rollback procedure.
    config = migration_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0008")
    assert not {"block_reason", "ownership", "next_action", "revision"} & {
        c["name"] for c in inspect(engine).get_columns("tasks")
    }
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM tasks")) == 27
        assert connection.execute(text("PRAGMA foreign_key_check")).fetchall() == []
    engine.dispose()
