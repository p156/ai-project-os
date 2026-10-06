from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from app.application.work_sessions import WorkSessionService
from app.domain.common import InvalidStateError, ValidationError
from app.domain.work_session import (
    OwnerDecision,
    WorkSession,
    WorkSessionStatus,
    validate_handoff,
    validate_resume_point,
)
from app.infrastructure.db import make_session_factory
from app.infrastructure.models import ContextRow, ProjectRow


def test_work_session_domain_transitions_and_timestamps() -> None:
    now = datetime(2026, 10, 6, tzinfo=UTC)
    session = WorkSession.start(
        uuid4(), actor_type="AI_AGENT", actor_name="test", purpose="Continue work", now=now
    )
    assert session.status is WorkSessionStatus.ACTIVE
    assert session.completed_at is None
    session.transition(WorkSessionStatus.COMPLETED, now=now)
    assert session.completed_at == now
    with pytest.raises(InvalidStateError):
        session.transition(WorkSessionStatus.FAILED)
    with pytest.raises(InvalidStateError):
        session.touch()


def test_resume_point_allows_entity_free_work() -> None:
    value = validate_resume_point(
        {"position": "Reviewing migration contract", "state": "DESIGN_REVIEW"}
    )
    assert value["entity_type"] is None
    assert value["entity_id"] is None
    with pytest.raises(ValidationError):
        validate_resume_point({"entity_type": "TASK", "position": "x", "state": "y"})


def test_handoff_and_modified_proposal_preserve_original() -> None:
    handoff = validate_handoff(
        {
            "schema_version": 1,
            "completed": ["Contract reviewed"],
            "proposed_actions": [
                {
                    "action_id": "action-1",
                    "proposal": "Create a migration",
                    "owner_decision": OwnerDecision.MODIFIED.value,
                    "owner_modified_value": "Create migration after review",
                    "decision_history": [
                        {"status": "PENDING"},
                        {"status": "MODIFIED"},
                    ],
                }
            ],
        }
    )
    action = handoff["proposed_actions"][0]
    assert action["proposal"] == "Create a migration"
    assert action["owner_modified_value"] == "Create migration after review"
    with pytest.raises(ValidationError):
        validate_handoff({"schema_version": 1, "completed": ["x" * 1001]})


def test_work_session_persistence_and_project_boundary(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'session.sqlite3'}")
    with engine.begin() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        connection.exec_driver_sql(
            "CREATE TABLE projects (id TEXT PRIMARY KEY, name TEXT, description TEXT, status TEXT, "
            "created_at TEXT, updated_at TEXT, archived_at TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE contexts (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, goal_id TEXT, "
            "task_id TEXT, type TEXT, title TEXT, content TEXT, source TEXT, created_by TEXT, "
            "created_at TEXT, updated_at TEXT, archived_at TEXT)"
        )
        connection.exec_driver_sql("CREATE TABLE activities (id TEXT PRIMARY KEY, project_id TEXT)")
        connection.exec_driver_sql(
            "CREATE TABLE work_sessions (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, "
            "actor_type TEXT, actor_name TEXT, purpose TEXT, input_query TEXT, status TEXT, "
            "started_at TEXT, last_seen_at TEXT, completed_at TEXT, result_summary TEXT, "
            "open_questions_json TEXT, handoff_json TEXT, resume_point_json TEXT, "
            "operation_id TEXT, "
            "created_at TEXT, updated_at TEXT)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE work_session_context_items (work_session_id TEXT, context_id TEXT, "
            "selection_reason TEXT, freshness TEXT, selected_at TEXT, "
            "PRIMARY KEY(work_session_id, context_id))"
        )
        connection.exec_driver_sql(
            "CREATE TABLE work_session_entity_changes (id TEXT PRIMARY KEY, work_session_id TEXT, "
            "project_id TEXT, entity_type TEXT, entity_id TEXT, operation TEXT, "
            "activity_id TEXT, created_at TEXT)"
        )
    factory = make_session_factory(engine)
    project_a, project_b = uuid4(), uuid4()
    with factory.begin() as db:
        for project_id in (project_a, project_b):
            db.add(
                ProjectRow(
                    id=str(project_id),
                    name="P",
                    description=None,
                    status="ACTIVE",
                    created_at="2026-10-06T00:00:00+00:00",
                    updated_at="2026-10-06T00:00:00+00:00",
                    archived_at=None,
                )
            )
        db.add(
            ContextRow(
                id=str(uuid4()),
                project_id=str(project_b),
                goal_id=None,
                task_id=None,
                type="REFERENCE",
                title="B",
                content="B",
                source=None,
                created_by="OWNER",
                created_at="2026-10-06T00:00:00+00:00",
                updated_at="2026-10-06T00:00:00+00:00",
                archived_at=None,
            )
        )
    service = WorkSessionService(factory)
    session = service.start_session(
        project_a, actor_type="AI_AGENT", actor_name="test", purpose="Work"
    )
    service.record_handoff(
        session.id,
        {
            "schema_version": 1,
            "resume_point": {
                "position": {"summary": "Review", "target": "migration"},
                "state": {"summary": "Waiting", "stage": "testing"},
            },
        },
    )
    restored = service._domain(service.get_session(session.id))
    assert restored.resume_point["position"]["target"] == "migration"
    assert restored.handoff["resume_point"]["state"]["stage"] == "testing"
    context_id = factory
    with factory() as db:
        context_id = db.scalar(
            text("SELECT id FROM contexts WHERE project_id=:p"), {"p": str(project_b)}
        )
    with pytest.raises(ValidationError):
        service.record_context_selection(
            session.id, context_id, "wrong project", "2026-10-06T00:00:00+00:00"
        )
