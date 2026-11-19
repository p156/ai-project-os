from uuid import uuid4

import pytest
from sqlalchemy import text

from app.application import project_deletion
from app.application.markdown_sources import register_source
from app.application.phase3 import Phase3Service
from app.domain.common import ConflictError, ValidationError
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.migrations import migrate_working_database
from app.infrastructure.models import MarkdownSourceRow, ProjectRow
from app.infrastructure.restore_gate import project_files_lock
from app.paths import ensure_app_paths


@pytest.fixture
def workspace(tmp_path):
    paths = ensure_app_paths(tmp_path / "deletion")
    migrate_working_database(paths.database)
    factory = make_session_factory(create_sqlite_engine(paths.database))
    first, second = uuid4(), uuid4()
    with factory.begin() as db:
        for project_id in (first, second):
            db.add(ProjectRow(
                id=str(project_id), name=str(project_id), status="ACTIVE",
                created_at="2026-11-19T00:00:00Z", updated_at="2026-11-19T00:00:00Z",
            ))
    return paths, factory, first, second


def test_removes_managed_copies_but_preserves_originals_and_backups(workspace, tmp_path):
    paths, factory, first, second = workspace
    service = Phase3Service(factory, paths)
    _, v1 = service.artifact(first, "delete.md", b"first", "text/markdown")
    _, v2 = service.artifact(second, "keep.md", b"second", "text/markdown")
    source = tmp_path / "external"
    source.mkdir()
    original = source / "original.md"
    original.write_text("external copy", encoding="utf-8")
    existing_backup = paths.backups / "previous.zip"
    existing_backup.write_bytes(b"backup data")
    with factory() as db:
        register_source(db, str(first), str(source))
        assert project_deletion.deletion_summary(db, first)["markdown_source"]
        db.execute(text("INSERT INTO search_index (project_id, title) VALUES (:id, 'test')"),
                   {"id": str(first)})
        db.commit()
    with project_files_lock(paths.root), pytest.raises(ConflictError):
        project_deletion.delete_project(factory, paths, first, str(first))
    with pytest.raises(ValidationError):
        project_deletion.delete_project(factory, paths, first, "Incorrect")
    assert (paths.artifacts / v1.storage_path).is_file()
    assert project_deletion.delete_project(factory, paths, first, str(first))
    assert not (paths.artifacts / str(first)).exists()
    assert (paths.artifacts / v2.storage_path).read_bytes() == b"second"
    assert original.read_text(encoding="utf-8") == "external copy"
    assert existing_backup.read_bytes() == b"backup data"
    with factory() as db:
        assert db.get(ProjectRow, str(first)) is None
        assert db.get(MarkdownSourceRow, str(first)) is None
        assert db.get(ProjectRow, str(second)) is not None
        assert db.scalar(text("SELECT count(*) FROM search_index")) == 0


def test_pending_cleanup_is_retried_and_rolled_back_projects_are_kept(workspace, monkeypatch):
    paths, factory, first, second = workspace
    service = Phase3Service(factory, paths)
    service.artifact(first, "delete.txt", b"first", "text/plain")
    service.artifact(second, "keep.txt", b"second", "text/plain")
    with monkeypatch.context() as failure:
        def file_in_use(_path):
            raise PermissionError("Test file is in use.")
        failure.setattr(project_deletion.shutil, "rmtree", file_in_use)
        assert not project_deletion.delete_project(factory, paths, first, str(first))

    marker = paths.runtime / "project-deletions" / f"{second}.json"
    marker.write_text("{}", encoding="utf-8")
    project_deletion.resume_project_deletions(paths)
    assert not (paths.artifacts / str(first)).exists()
    assert (paths.artifacts / str(second)).exists()
    assert not marker.exists()
