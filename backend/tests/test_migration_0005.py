from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ROOT = Path(__file__).parents[1]
MIGRATION = ROOT / "migrations" / "versions" / "0005_phase5_schema.py"


def _upgrade(db: Path, root: Path, monkeypatch: pytest.MonkeyPatch, target: str = "head") -> None:
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(config, target)


def _load_migration():
    spec = importlib.util.spec_from_file_location("migration_0005", MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_migrates_schema_and_existing_data(tmp_path, monkeypatch) -> None:
    root = tmp_path / "AIProjectOS"
    artifact_file = root / "artifacts" / "project-1" / "artifact-1" / "1" / "report.md"
    artifact_file.parent.mkdir(parents=True)
    artifact_file.write_text("hello", encoding="utf-8")
    db = root / "data" / "project-os.sqlite3"
    db.parent.mkdir(parents=True)

    engine = create_engine(f"sqlite:///{db}")
    _upgrade(db, root, monkeypatch, "0004")
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO projects VALUES ('project-1','P',NULL,'ACTIVE','t','t',NULL)")
        )
        connection.execute(
            text(
                "INSERT INTO decisions VALUES "
                "('decision-1','project-1','D','body','ACTIVE',NULL,'t','t')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO contexts VALUES "
                "('context-1','project-1',NULL,NULL,'REFERENCE','C','context',"
                "NULL,'OWNER','t')"
            )
        )
        connection.execute(
            text("INSERT INTO notes VALUES ('note-1','project-1','N','note','INBOX','t','t')")
        )
        connection.execute(
            text(
                "INSERT INTO artifacts VALUES "
                "('artifact-1','project-1','report.md',NULL,'FILE',1,'t')"
            )
        )
        connection.exec_driver_sql(
            "INSERT INTO artifact_versions VALUES "
            "('version-1','artifact-1',1,'text/markdown',5,'hash',?, 't')",
            (str(artifact_file),),
        )

    _upgrade(db, root, monkeypatch)

    with engine.connect() as connection:
        columns = {row[1]: row for row in connection.exec_driver_sql("PRAGMA table_info(notes)")}
        assert columns["title"][3] == 0
        assert {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(contexts)")} >= {
            "type",
            "updated_at",
            "archived_at",
        }
        assert {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(artifact_versions)")
        } >= {"file_name", "size_bytes", "created_by"}
        assert connection.execute(
            text("SELECT decision, created_by, decided_at FROM decisions WHERE id='decision-1'")
        ).one() == ("body", "OWNER", "t")
        assert connection.execute(
            text("SELECT type, updated_at, archived_at FROM contexts WHERE id='context-1'")
        ).one() == ("REFERENCE", "t", None)
        assert connection.execute(
            text("SELECT created_by, archived_at FROM notes WHERE id='note-1'")
        ).one() == ("OWNER", None)
        assert connection.execute(
            text(
                "SELECT search_enabled, updated_at, created_by FROM artifacts WHERE id='artifact-1'"
            )
        ).one() == (1, "t", "OWNER")
        assert connection.execute(
            text(
                "SELECT file_name, mime_type, storage_path, size_bytes, created_by "
                "FROM artifact_versions WHERE id='version-1'"
            )
        ).one() == ("report.md", "text/markdown", "project-1/artifact-1/1/report.md", 5, "OWNER")
        assert (
            connection.execute(
                text(
                    "SELECT COUNT(*) FROM search_index "
                    "WHERE entity_type='decision' AND entity_id='decision-1'"
                )
            ).scalar_one()
            == 1
        )
        assert (
            connection.execute(
                        text("SELECT COUNT(*) FROM alembic_version WHERE version_num='0006'")
            ).scalar_one()
            == 1
        )


def test_path_conversion_rejects_missing_file(tmp_path) -> None:
    module = _load_migration()
    with pytest.raises(RuntimeError, match="does not exist"):
        module._relative_storage_path(str(tmp_path / "missing.bin"), tmp_path, "missing.bin")


def test_downgrade_is_explicitly_backup_restore_only() -> None:
    module = _load_migration()
    with pytest.raises(RuntimeError, match="backup"):
        module.downgrade()
