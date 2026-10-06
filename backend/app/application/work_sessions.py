from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

from app.domain.common import NotFoundError, ValidationError
from app.domain.work_session import (
    WorkSession,
    WorkSessionStatus,
    _timestamp,
    validate_handoff,
    validate_resume_point,
)
from app.infrastructure.models import WorkSessionRow
from app.infrastructure.work_sessions import WorkSessionRepository


def _iso(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValidationError("Timestamp must be timezone-aware.")
    return value.astimezone(UTC).isoformat()


def _row(session: WorkSession) -> WorkSessionRow:
    return WorkSessionRow(
        id=str(session.id),
        project_id=str(session.project_id),
        actor_type=session.actor_type,
        actor_name=session.actor_name,
        purpose=session.purpose,
        input_query=session.input_query,
        status=session.status.value,
        started_at=_iso(session.started_at),
        last_seen_at=_iso(session.last_seen_at),
        completed_at=_iso(session.completed_at) if session.completed_at else None,
        result_summary=session.result_summary,
        open_questions_json=json.dumps(session.open_questions, ensure_ascii=False)
        if session.open_questions is not None
        else None,
        handoff_json=json.dumps(session.handoff, ensure_ascii=False) if session.handoff else None,
        resume_point_json=json.dumps(session.resume_point, ensure_ascii=False)
        if session.resume_point
        else None,
        operation_id=session.operation_id,
        created_at=_iso(session.created_at),
        updated_at=_iso(session.updated_at),
    )


class WorkSessionService:
    def __init__(self, factory):
        self.factory = factory

    def start_session(
        self,
        project_id: UUID,
        *,
        actor_type: str,
        actor_name: str | None,
        purpose: str,
        input_query: str | None = None,
        operation_id: str | None = None,
    ):
        session = WorkSession.start(
            project_id,
            actor_type=actor_type,
            actor_name=actor_name,
            purpose=purpose,
            input_query=input_query,
            operation_id=operation_id,
        )
        with self.factory.begin() as db:
            repository = WorkSessionRepository(db)
            if not repository.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            db.add(_row(session))
        return session

    def get_session(self, session_id: UUID) -> WorkSessionRow:
        with self.factory() as db:
            row = db.get(WorkSessionRow, str(session_id))
            if row is None:
                raise NotFoundError("Work Session was not found.")
            return row

    def list_sessions(self, project_id: UUID, limit: int = 50):
        if not 1 <= limit <= 100:
            raise ValidationError("limit must be between 1 and 100.")
        with self.factory() as db:
            repository = WorkSessionRepository(db)
            if not repository.project_exists(project_id):
                raise NotFoundError("Project was not found.")
            return repository.list(project_id, limit)

    def _transition(self, session_id: UUID, status: WorkSessionStatus, result_summary: str | None):
        with self.factory.begin() as db:
            row = db.get(WorkSessionRow, str(session_id))
            if row is None:
                raise NotFoundError("Work Session was not found.")
            session = self._domain(row)
            session.transition(status)
            if result_summary is not None and len(result_summary) > 4000:
                raise ValidationError("result_summary exceeds its maximum length.")
            row.status = session.status.value
            row.completed_at = _iso(session.completed_at)
            row.last_seen_at = _iso(session.last_seen_at)
            row.updated_at = _iso(session.updated_at)
            if result_summary is not None:
                row.result_summary = result_summary
            return row

    def complete_session(self, session_id: UUID, result_summary: str | None = None):
        return self._transition(session_id, WorkSessionStatus.COMPLETED, result_summary)

    def fail_session(self, session_id: UUID, result_summary: str | None = None):
        return self._transition(session_id, WorkSessionStatus.FAILED, result_summary)

    def abandon_session(self, session_id: UUID, result_summary: str | None = None):
        return self._transition(session_id, WorkSessionStatus.ABANDONED, result_summary)

    def touch_session(self, session_id: UUID):
        with self.factory.begin() as db:
            row = db.get(WorkSessionRow, str(session_id))
            if row is None:
                raise NotFoundError("Work Session was not found.")
            session = self._domain(row)
            session.touch()
            row.last_seen_at = _iso(session.last_seen_at)
            row.updated_at = _iso(session.updated_at)
            return row

    def record_handoff(self, session_id: UUID, handoff: dict):
        value = validate_handoff(handoff)
        with self.factory.begin() as db:
            row = db.get(WorkSessionRow, str(session_id))
            if row is None:
                raise NotFoundError("Work Session was not found.")
            if row.status != WorkSessionStatus.ACTIVE.value:
                raise ValidationError("Only an ACTIVE session can receive a handoff.")
            row.handoff_json = json.dumps(value, ensure_ascii=False)
            row.resume_point_json = (
                json.dumps(value["resume_point"], ensure_ascii=False)
                if value["resume_point"]
                else None
            )
            row.updated_at = _iso(datetime.now(UTC))
            row.last_seen_at = row.updated_at
            return row

    def record_context_selection(
        self, session_id: UUID, context_id: UUID, reason: str, freshness: str
    ):
        if not reason or len(reason) > 500 or not freshness or len(freshness) > 100:
            raise ValidationError("Invalid context selection metadata.")
        with self.factory.begin() as db:
            return WorkSessionRepository(db).add_context_selection(
                session_id, context_id, reason, _timestamp(freshness, "freshness")
            )

    def record_entity_change(
        self,
        session_id: UUID,
        project_id: UUID,
        entity_type: str,
        entity_id: UUID,
        operation: str,
        activity_id: UUID,
    ):
        if not entity_type or len(entity_type) > 50 or not operation or len(operation) > 100:
            raise ValidationError("Invalid entity change metadata.")
        with self.factory.begin() as db:
            return WorkSessionRepository(db).add_entity_change(
                session_id, project_id, entity_type, entity_id, operation, activity_id
            )

    @staticmethod
    def _domain(row: WorkSessionRow) -> WorkSession:
        return WorkSession(
            id=UUID(row.id),
            project_id=UUID(row.project_id),
            actor_type=row.actor_type,
            actor_name=row.actor_name,
            purpose=row.purpose,
            input_query=row.input_query,
            status=WorkSessionStatus(row.status),
            started_at=datetime.fromisoformat(row.started_at),
            last_seen_at=datetime.fromisoformat(row.last_seen_at),
            completed_at=datetime.fromisoformat(row.completed_at) if row.completed_at else None,
            result_summary=row.result_summary,
            open_questions=json.loads(row.open_questions_json) if row.open_questions_json else None,
            handoff=json.loads(row.handoff_json) if row.handoff_json else None,
            resume_point=validate_resume_point(json.loads(row.resume_point_json))
            if row.resume_point_json
            else None,
            operation_id=row.operation_id,
            created_at=datetime.fromisoformat(row.created_at),
            updated_at=datetime.fromisoformat(row.updated_at),
        )
