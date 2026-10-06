from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = Path(__file__).parents[1]


def _upgrade(db: Path, target: str, monkeypatch) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    engine = create_engine(f"sqlite:///{db}")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        if target == "0006":
            command.downgrade(config, target)
        else:
            command.upgrade(config, target)


def test_migration_0007_creates_tables_constraints_and_downgrades(tmp_path, monkeypatch) -> None:
    root = tmp_path / "AIProjectOS"
    db = root / "data" / "project-os.sqlite3"
    db.parent.mkdir(parents=True)
    _upgrade(db, "head", monkeypatch)
    engine = create_engine(f"sqlite:///{db}")
    with engine.connect() as connection:
        tables = {
            row[0]
            for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        assert {
            "work_sessions",
            "work_session_context_items",
            "work_session_entity_changes",
        } <= tables
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0007"
        )
        columns = {row[1] for row in connection.execute(text("PRAGMA table_info(work_sessions)"))}
        assert {
            "project_id",
            "status",
            "last_seen_at",
            "completed_at",
            "handoff_json",
            "resume_point_json",
        } <= columns
        with engine.begin() as connection:
            connection.execute(
                text("INSERT INTO projects VALUES ('p','Project',NULL,'ACTIVE','t','t',NULL)")
            )
            connection.execute(
                text(
                    "INSERT INTO work_sessions "
                    "(id,project_id,actor_type,purpose,status,started_at,last_seen_at,"
                    "created_at,updated_at) "
                    "VALUES ('s','p','AI_AGENT','work','ACTIVE','t','t','t','t')"
                )
            )
            try:
                connection.execute(
                    text(
                        "INSERT INTO work_sessions "
                        "(id,project_id,actor_type,purpose,status,started_at,last_seen_at,"
                        "created_at,updated_at) "
                        "VALUES ('bad','p','AI_AGENT','work','UNKNOWN','t','t','t','t')"
                    )
                )
            except Exception:
                pass
            else:
                raise AssertionError("Invalid Work Session status was accepted")

    _upgrade(db, "0006", monkeypatch)
    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0006"
        )
        tables = {
            row[0]
            for row in connection.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        assert "work_sessions" not in tables
