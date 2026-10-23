from datetime import UTC, date, datetime

import pytest
from alembic import command
from sqlalchemy import MetaData, Table, inspect, text
from sqlalchemy.exc import IntegrityError

from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.migrations import migration_config
from app.infrastructure.models import Base, ProjectRow

NOW = datetime(2026, 10, 15, tzinfo=UTC)
DAY = date(2026, 10, 15)


def upgrade(engine, target):
    config = migration_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, target)


def seed(factory, count=25):
    with factory.begin() as session:
        for project in ("p", "q"):
            session.add(
                ProjectRow(
                    id=project,
                    name=project,
                    status="ACTIVE",
                    created_at=NOW.isoformat(),
                    updated_at=NOW.isoformat(),
                )
            )
        session.flush()
        # Seed the actual historical schema, not the current TaskRow metadata.
        tasks = Table("tasks", MetaData(), autoload_with=session.connection())
        for n in range(count):
            session.execute(
                tasks.insert().values(
                    id=f"t{n:02}",
                    project_id="p",
                    title=f"Task {n}",
                    status="TODO",
                    priority=3,
                    sort_order=n,
                    created_at=NOW.isoformat(),
                    updated_at=NOW.isoformat(),
                )
            )
        session.execute(
            tasks.insert().values(
                id="other",
                project_id="q",
                title="Other",
                status="TODO",
                priority=1,
                sort_order=0,
                created_at=NOW.isoformat(),
                updated_at=NOW.isoformat(),
            )
        )


@pytest.mark.parametrize("previous", [None, "0007"])
def test_upgrade_preserves_existing_data_and_matches_metadata(tmp_path, previous):
    engine = create_sqlite_engine(tmp_path / "isolated.sqlite3")
    factory = make_session_factory(engine)
    if previous:
        upgrade(engine, previous)
        seed(factory)
    upgrade(engine, "0008")
    inspector = inspect(engine)
    table = Base.metadata.tables["today_task_selections"]
    columns = inspector.get_columns(table.name)
    assert {c["name"] for c in columns} == set(table.columns.keys())
    assert all(not c["nullable"] for c in columns)
    assert {str(c["type"]) for c in columns if c["name"] != "revision"} == {"TEXT"}
    assert next(c for c in columns if c["name"] == "revision")["default"] == "1"
    assert {c["name"] for c in inspector.get_check_constraints(table.name)} == {
        "ck_today_state",
        "ck_today_revision",
    }
    assert inspector.get_unique_constraints(table.name)[0]["column_names"] == [
        "project_id",
        "plan_date",
        "timezone",
        "task_id",
    ]
    assert inspector.get_indexes(table.name)[0]["column_names"] == [
        "project_id",
        "plan_date",
        "timezone",
    ]
    expected_fks = {("project_id", "projects", "id"), ("task_id", "tasks", "id")}
    reflected_fks = inspector.get_foreign_keys(table.name)
    assert {
        (fk["constrained_columns"][0], fk["referred_table"], fk["referred_columns"][0])
        for fk in reflected_fks
    } == expected_fks
    # SQLite inline REFERENCES options are not reflected by SQLAlchemy 2.0.
    # Verify the actual actions strictly, rather than defaulting missing options.
    with engine.connect() as connection:
        foreign_keys = (
            connection.execute(text("PRAGMA foreign_key_list(today_task_selections)"))
            .mappings()
            .all()
        )
        assert len(foreign_keys) == 2
        assert {(fk["from"], fk["table"], fk["to"]) for fk in foreign_keys} == expected_fks
        assert all(fk["on_delete"] == "RESTRICT" for fk in foreign_keys)
        ddl = connection.scalar(
            text("SELECT sql FROM sqlite_master WHERE name='today_task_selections'")
        )
        for column, target, referred in expected_fks:
            assert (
                f"{column} TEXT NOT NULL REFERENCES {target}({referred}) ON DELETE RESTRICT" in ddl
            )
        assert connection.scalar(text("PRAGMA foreign_keys")) == 1
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0008"
        assert connection.scalar(text("PRAGMA integrity_check")) == "ok"
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
        if previous:
            assert connection.scalar(text("SELECT count(*) FROM tasks")) == 26
            assert connection.scalar(text("SELECT title FROM tasks WHERE id='t00'")) == "Task 0"


@pytest.mark.parametrize(
    "bad",
    [
        {"state": "COMPLETED"},
        {"revision": 0},
        {"revision": -1},
        {"revision": 1.5},
        {"revision": "bad"},
        {"task_id": "missing"},
        {"project_id": "missing"},
        {"timezone": None},
    ],
)
def test_sqlite_actual_constraints(tmp_path, bad):
    engine = create_sqlite_engine(tmp_path / "isolated.sqlite3")
    upgrade(engine, "0008")
    seed(make_session_factory(engine))
    values = dict(
        id="s",
        project_id="p",
        task_id="t00",
        plan_date=DAY.isoformat(),
        timezone="Asia/Tokyo",
        state="SELECTED",
        revision=1,
        created_at=NOW.isoformat(),
        updated_at=NOW.isoformat(),
    )
    values.update(bad)
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(Base.metadata.tables["today_task_selections"].insert(), values)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM today_task_selections")) == 0


def test_unique_and_restrict(tmp_path):
    engine = create_sqlite_engine(tmp_path / "isolated.sqlite3")
    upgrade(engine, "0008")
    seed(make_session_factory(engine))
    table = Base.metadata.tables["today_task_selections"]
    values = dict(
        id="s",
        project_id="p",
        task_id="t00",
        plan_date=DAY.isoformat(),
        timezone="Asia/Tokyo",
        state="SELECTED",
        revision=1,
        created_at=NOW.isoformat(),
        updated_at=NOW.isoformat(),
    )
    with engine.begin() as connection:
        connection.execute(table.insert(), values)
    for statement, params in [
        (table.insert(), {**values, "id": "duplicate"}),
        (text("DELETE FROM tasks WHERE id='t00'"), {}),
        (text("DELETE FROM projects WHERE id='p'"), {}),
    ]:
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(statement, params)
