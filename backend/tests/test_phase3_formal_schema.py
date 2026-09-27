from __future__ import annotations

from io import BytesIO

import pytest
from sqlalchemy import inspect

from app.api.phase3 import ContextIn, DecisionIn, NoteIn
from app.application.phase3 import Phase3Service
from app.domain.common import ValidationError
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import ArtifactRow, ArtifactVersionRow, Base, ProjectRow
from app.paths import ensure_app_paths


def _service(tmp_path):
    paths = ensure_app_paths(tmp_path / "AIProjectOS")
    engine = create_sqlite_engine(paths.database)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory.begin() as session:
        session.add(
            ProjectRow(
                id="project-1",
                name="Project",
                description=None,
                status="ACTIVE",
                created_at="2026-09-27T00:00:00Z",
                updated_at="2026-09-27T00:00:00Z",
                archived_at=None,
            )
        )
    return Phase3Service(factory, paths), factory, engine


def test_model_metadata_matches_formal_phase5_columns(tmp_path) -> None:
    _, _, engine = _service(tmp_path)
    inspector = inspect(engine)

    assert {column["name"] for column in inspector.get_columns("decisions")} >= {
        "decision",
        "goal_id",
        "reason",
        "created_by",
        "decided_at",
    }
    assert "content" not in {column["name"] for column in inspector.get_columns("decisions")}
    assert {column["name"] for column in inspector.get_columns("contexts")} >= {
        "type",
        "updated_at",
        "archived_at",
    }
    assert {column["name"] for column in inspector.get_columns("notes")} >= {
        "created_by",
        "archived_at",
    }
    assert {column["name"] for column in inspector.get_columns("artifact_versions")} >= {
        "file_name",
        "size_bytes",
        "created_by",
    }


def test_phase3_service_writes_formal_fields_and_relative_storage_path(tmp_path) -> None:
    service, factory, _ = _service(tmp_path)

    decision = service.decision("project-1", "Decision", "Use formal schema", reason="Reason")
    context = service.context("project-1", "REFERENCE", "Context", "Body", None, None, None)
    note = service.note("project-1", None, "Inbox body")
    artifact, version = service.artifact("project-1", "report.md", b"hello", None, "Report")

    assert decision.decision == "Use formal schema"
    assert decision.reason == "Reason"
    assert decision.created_by == "OWNER"
    assert decision.decided_at is None
    assert context.type == "REFERENCE"
    assert context.updated_at == context.created_at
    assert context.archived_at is None
    assert note.title is None
    assert note.created_by == "OWNER"
    assert artifact.search_enabled == 1
    assert artifact.created_by == "OWNER"
    assert version.file_name == "report.md"
    assert version.mime_type is None
    assert version.size_bytes == 5
    assert version.created_by == "OWNER"
    assert version.storage_path == f"project-1/{artifact.id}/1/report.md"

    with factory() as session:
        stored = session.get(ArtifactVersionRow, version.id)
        assert stored is not None
        assert stored.storage_path == version.storage_path


def test_phase3_api_inputs_use_formal_names() -> None:
    decision = DecisionIn(title="Decision", decision="Body")
    context = ContextIn(type="REFERENCE", title="Context", content="Body")
    note = NoteIn(content="Body")

    assert decision.decision == "Body"
    assert context.type == "REFERENCE"
    assert note.title is None


def test_artifact_stream_hashes_and_cleans_up_when_limit_is_exceeded(tmp_path) -> None:
    service, factory, _ = _service(tmp_path)
    payload = b"streamed artifact"
    artifact, version = service.artifact_stream(
        "project-1", "stream.txt", BytesIO(payload), "text/plain", max_bytes=len(payload)
    )

    assert version.size_bytes == len(payload)
    stored_path = service.paths.artifacts / version.storage_path
    assert stored_path.read_bytes() == payload
    with factory() as session:
        assert session.get(ArtifactRow, artifact.id) is not None

    with pytest.raises(ValidationError, match="250 MiB limit"):
        service.artifact_stream(
            "project-1", "too-large.txt", BytesIO(b"12345"), "text/plain", max_bytes=4
        )
    assert not list(service.paths.temp.glob("*.upload"))
