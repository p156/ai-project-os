from __future__ import annotations

import hashlib
import json
import sqlite3
import stat
import warnings
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app.application.backup import BackupService, create_backup
from app.application.restore_validation import RestoreValidationService
from app.infrastructure.backup_archive import ValidationLimits


@pytest.fixture
def recovery(tmp_path, monkeypatch):
    root = tmp_path / "current"
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    backend = Path(__file__).resolve().parents[1]
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "migrations"))
    command.upgrade(config, "head")
    database = root / "data" / "project-os.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO projects VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("p1", "Example", None, "ACTIVE", "now", "now", None),
        )
        connection.execute(
            "INSERT INTO artifacts "
            "(id,project_id,goal_id,task_id,name,description,artifact_type,current_version,"
            "search_enabled,created_by,created_at,updated_at,archived_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "a1",
                "p1",
                None,
                None,
                "hello.txt",
                None,
                "DOCUMENT",
                2,
                0,
                "OWNER",
                "now",
                "now",
                None,
            ),
        )
    connection.close()
    for version in (1, 2):
        data = f"hello {version}".encode()
        artifact = root / "artifacts" / "a1" / str(version) / "hello.txt"
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(data)
        with sqlite3.connect(database) as connection:
            connection.execute(
                "INSERT INTO artifact_versions "
                "(id,artifact_id,version,file_name,mime_type,storage_path,size_bytes,sha256,"
                "created_by,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    f"av{version}",
                    "a1",
                    version,
                    "hello.txt",
                    None,
                    f"a1/{version}/hello.txt",
                    len(data),
                    hashlib.sha256(data).hexdigest(),
                    "OWNER",
                    "now",
                ),
            )
        connection.close()
    result = create_backup(database, root / "artifacts", root / "backups")
    with zipfile.ZipFile(result.package_path) as archive:
        contents = {info.filename: archive.read(info) for info in archive.infolist()}
    service = RestoreValidationService(tmp_path / "validation")
    return root, result, contents, service


def package(tmp_path, contents, extras=(), method=zipfile.ZIP_STORED):
    target = tmp_path / "input.zip"
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(target, "w", compression=method, allowZip64=True) as archive:
            for name, data in contents.items():
                archive.writestr(name, data)
            for name, data in extras:
                archive.writestr(name, data)
    return target


def manifest_change(contents, change):
    contents = dict(contents)
    manifest = json.loads(contents["manifest.json"])
    change(manifest)
    contents["manifest.json"] = json.dumps(manifest).encode()
    return contents


def test_real_backup_and_nonmutation(recovery):
    root, result, _, service = recovery
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    validated = service.validate(result.package_path)
    assert validated.status == "VALID", validated
    assert validated.artifact_count == 2
    assert validated.database_valid and validated.artifacts_valid
    assert (
        BackupService(root / "data/project-os.sqlite3", root / "artifacts", root / "backups").get(
            result.backup_id
        )["artifact_count"]
        == 2
    )
    after = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert before == after
    assert not list(service.validation_root.iterdir())


@pytest.mark.parametrize(
    "name",
    [
        "../evil",
        "..\\evil",
        "/absolute",
        "\\rooted",
        "C:",
        "C:\\evil",
        "C:/evil",
        "\\\\server\\share",
        "artifacts/x:stream",
        "artifacts/NUL.txt",
        "artifacts/x.",
        "artifacts/%2e%2e/evil",
    ],
)
def test_paths(recovery, tmp_path, name):
    _, _, contents, service = recovery
    assert service.validate(package(tmp_path, contents, [(name, b"x")])).errors == ("UNSAFE_PATH",)


@pytest.mark.parametrize("kind", ["duplicate", "case", "special", "symlink", "hardlink"])
def test_entry_security(recovery, tmp_path, kind):
    _, _, contents, service = recovery
    name = "manifest.json" if kind == "duplicate" else "MANIFEST.JSON"
    expected = "DUPLICATE_ENTRY" if kind == "duplicate" else "CASE_COLLISION"
    if kind in {"special", "symlink", "hardlink"}:
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK if kind == "symlink" else stat.S_IFCHR) << 16
        if kind == "hardlink":
            info.external_attr = stat.S_IFREG << 16
            info.extra = b"\x0d\x00\x00\x00"
        name = info
        expected = "SPECIAL_ENTRY"
    assert service.validate(package(tmp_path, contents, [(name, b"x")])).errors == (expected,)


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("file_count", 1, "FILE_COUNT_LIMIT"),
        ("total_size", 1, "TOTAL_SIZE_LIMIT"),
        ("entry_size", 1, "ENTRY_SIZE_LIMIT"),
        ("manifest_size", 1, "MANIFEST_SIZE_LIMIT"),
        ("artifact_size", 1, "ENTRY_SIZE_LIMIT"),
        ("compression_ratio", 0, "COMPRESSION_RATIO_LIMIT"),
        ("central_directory_size", 1, "DIRECTORY_SIZE_LIMIT"),
    ],
)
def test_limits(recovery, field, value, code):
    _, result, _, service = recovery
    service.limits = replace(ValidationLimits(), **{field: value})
    assert service.validate(result.package_path).errors == (code,)


def test_compression(recovery, tmp_path):
    _, _, contents, service = recovery
    contents["database.sqlite3"] = b"a" * 100000
    ordered = {"database.sqlite3": contents.pop("database.sqlite3"), **contents}
    compressed = package(tmp_path, ordered, method=zipfile.ZIP_DEFLATED)
    assert service.validate(compressed).errors == ("COMPRESSION_RATIO_LIMIT",)
    service.limits = replace(service.limits, compression_ratio=100000)
    assert service.validate(compressed).errors == ("UNSUPPORTED_COMPRESSION",)


@pytest.mark.parametrize(
    "field,value,code",
    [
        ("format_version", 2, "UNSUPPORTED_FORMAT"),
        ("format_version", True, "INVALID_MANIFEST"),
        ("backup_id", "bad", "INVALID_MANIFEST"),
        ("created_at", "bad", "INVALID_PACKAGE"),
        ("application_version", "9.0.0", "UNSUPPORTED_APPLICATION"),
        ("database_size", 1, "DATABASE_SIZE_MISMATCH"),
        ("database_sha256", "0" * 64, "DATABASE_HASH_MISMATCH"),
        ("artifact_count", 99, "ARTIFACT_COUNT_MISMATCH"),
        ("artifact_total_size", 99, "ARTIFACT_TOTAL_MISMATCH"),
        ("schema_version", "0007", "UNKNOWN_SCHEMA"),
        ("schema_version", "head", "UNKNOWN_SCHEMA"),
        ("schema_version", "0004", "UNSUPPORTED_OLDER_SCHEMA"),
    ],
)
def test_manifest(recovery, tmp_path, field, value, code):
    _, _, contents, service = recovery
    changed = manifest_change(contents, lambda m: m.update({field: value}))
    assert service.validate(package(tmp_path, changed)).errors == (code,)


@pytest.mark.parametrize(
    "kind,code",
    [
        ("missing_manifest", "MISSING_ENTRY"),
        ("missing_db", "MISSING_ENTRY"),
        ("missing_artifact", "MISSING_ENTRY"),
        ("orphan", "UNEXPECTED_ENTRY"),
        ("hash", "ARTIFACT_HASH_MISMATCH"),
        ("size", "ARTIFACT_SIZE_MISMATCH"),
        ("db_corrupt", "INVALID_PACKAGE"),
        ("db_mismatch", "DATABASE_ARTIFACT_MISMATCH"),
        ("duplicate_json", "INVALID_MANIFEST"),
        ("wrong_type", "INVALID_MANIFEST"),
    ],
)
def test_integrity_and_invalid_nonmutation(recovery, tmp_path, kind, code):
    root, _, contents, service = recovery
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    contents = dict(contents)
    artifact = "artifacts/a1/1/hello.txt"
    if kind.startswith("missing"):
        contents.pop(
            {
                "missing_manifest": "manifest.json",
                "missing_db": "database.sqlite3",
                "missing_artifact": artifact,
            }[kind]
        )
    elif kind == "orphan":
        contents["artifacts/orphan"] = b"x"
    elif kind in {"hash", "size"}:
        contents[artifact] = b"xxxxxxx" if kind == "hash" else b"x"
    elif kind == "db_corrupt":
        contents["database.sqlite3"] = b"corrupt"
        contents = manifest_change(
            contents,
            lambda m: m.update(
                database_size=7, database_sha256=hashlib.sha256(b"corrupt").hexdigest()
            ),
        )
    elif kind == "db_mismatch":
        contents = manifest_change(contents, lambda m: m["artifacts"][0].update(storage_path="x"))
    elif kind == "duplicate_json":
        contents["manifest.json"] = b'{"backup_id":"x","backup_id":"y"}'
    else:
        contents = manifest_change(contents, lambda m: m.update(artifacts="invalid"))
    assert service.validate(package(tmp_path, contents)).errors == (code,)
    assert before == {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    if service.validation_root.exists():
        assert not list(service.validation_root.iterdir())


def test_legacy_manifest_and_older_schema(recovery, tmp_path):
    _, _, contents, service = recovery

    def remove_optional(m):
        for field in ("database_size", "application_version", "artifact_total_size"):
            m.pop(field)

    legacy = manifest_change(contents, remove_optional)
    assert service.validate(package(tmp_path, legacy)).status == "VALID"
    database = tmp_path / "older.sqlite3"
    database.write_bytes(contents["database.sqlite3"])
    with sqlite3.connect(database) as connection:
        connection.execute("UPDATE alembic_version SET version_num='0005'")
    connection.close()
    contents["database.sqlite3"] = database.read_bytes()
    changed = manifest_change(
        contents,
        lambda m: m.update(
            schema_version="0005",
            database_size=database.stat().st_size,
            database_sha256=hashlib.sha256(database.read_bytes()).hexdigest(),
        ),
    )
    result = service.validate(package(tmp_path, changed))
    assert result.status == "VALID_REQUIRES_MIGRATION", result
    assert result.requires_migration


def test_newer_revision_graph(recovery, tmp_path):
    _, _, _, service = recovery
    scripts = tmp_path / "migrations"
    versions = scripts / "versions"
    versions.mkdir(parents=True)
    for revision, parent in (("0005", None), ("0006", "0005"), ("future", "0006")):
        (versions / f"{revision}.py").write_text(
            f"revision={revision!r}\ndown_revision={parent!r}\n", encoding="utf-8"
        )
    from alembic.script import ScriptDirectory

    class CurrentScripts(ScriptDirectory):
        def get_current_head(self):
            return "0006"

    service.scripts = CurrentScripts(str(scripts))
    from app.infrastructure.backup_archive import InvalidBackup

    with pytest.raises(InvalidBackup, match="NEWER_OR_DIVERGENT_SCHEMA"):
        service._compatibility("future")


def test_actual_older_migration_schema(tmp_path, monkeypatch):
    root = tmp_path / "old"
    monkeypatch.setenv("AI_PROJECT_OS_DATA_DIR", str(root))
    backend = Path(__file__).resolve().parents[1]
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "migrations"))
    command.upgrade(config, "0005")
    result = create_backup(root / "data/project-os.sqlite3", root / "artifacts", root / "backups")
    validated = RestoreValidationService(tmp_path / "validation").validate(result.package_path)
    assert validated.status == "VALID_REQUIRES_MIGRATION", validated


def test_legacy_current_only_backup_is_not_recoverable(recovery, tmp_path):
    _, _, contents, service = recovery
    contents.pop("artifacts/a1/1/hello.txt")
    changed = manifest_change(
        contents,
        lambda m: (
            m.update(artifacts=m["artifacts"][1:], artifact_count=1),
            m.pop("database_size"),
            m.pop("application_version"),
            m.pop("artifact_total_size"),
        ),
    )
    assert service.validate(package(tmp_path, changed)).errors == ("DATABASE_ARTIFACT_MISMATCH",)


@pytest.mark.parametrize("field", ["schema_version", "database_sha256", "recovery"])
def test_required_manifest_field(recovery, tmp_path, field):
    _, _, contents, service = recovery
    changed = manifest_change(contents, lambda m: m.pop(field))
    assert service.validate(package(tmp_path, changed)).errors == ("INVALID_MANIFEST",)


def test_unicode_collision(recovery, tmp_path):
    _, _, contents, service = recovery
    extras = [("artifacts/é", b"x"), ("artifacts/e\u0301", b"x")]
    assert service.validate(package(tmp_path, contents, extras)).errors == ("CASE_COLLISION",)


def test_schema_manifest_mismatch(recovery, tmp_path):
    _, _, contents, service = recovery
    changed = manifest_change(contents, lambda m: m.update(schema_version="0005"))
    assert service.validate(package(tmp_path, changed)).errors == ("SCHEMA_MISMATCH",)


def test_zip64_store(recovery, tmp_path, monkeypatch):
    _, _, contents, service = recovery
    monkeypatch.setattr(zipfile, "ZIP64_LIMIT", 256)
    assert service.validate(package(tmp_path, contents)).status == "VALID"


def test_error_does_not_expose_paths(recovery, tmp_path):
    _, _, _, service = recovery
    result = service.validate(tmp_path / "secret" / "absent.zip")
    assert result.errors == ("INVALID_PACKAGE",)
    assert str(tmp_path) not in str(result)


def test_validation_sqlite_timeout(recovery):
    _, result, _, service = recovery
    service.limits = replace(service.limits, sqlite_seconds=-1)
    assert service.validate(result.package_path).status == "INVALID"
