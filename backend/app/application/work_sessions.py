from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select

from app.application.activity import record_activity
from app.application.handoff_storage import encode_handoff, saved_handoff
from app.domain.common import (
    ActorType,
    ConflictError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
    new_id,
)
from app.domain.work_session import (
    WorkSession,
    WorkSessionStatus,
    _timestamp,
    validate_handoff,
    validate_resume_point,
)
from app.infrastructure.models import (
    ActivityRow,
    WorkSessionContextItemRow,
    WorkSessionEntityChangeRow,
    WorkSessionRow,
)
from app.infrastructure.work_sessions import WorkSessionRepository
from app.infrastructure.write_conflicts import sqlite_conflicts

ACTION_INPUTS = {
    "START": ({"purpose"}, {"input_query"}),
    "TOUCH": (set(), set()),
    "COMPLETE": (set(), {"result_summary"}),
    "FAIL": (set(), {"result_summary"}),
    "ABANDON": (set(), {"result_summary"}),
    "HANDOFF": ({"handoff"}, set()),
    "ADD_CONTEXT": ({"context_id", "selection_reason", "freshness"}, set()),
    "ADD_ENTITY_CHANGE": ({"entity_type", "entity_id", "operation", "activity_id"}, set()),
}


def _uuid(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationError("Invalid Work Session identifier.") from exc


def _checked_handoff(db, row, value, *, ai=False):
    value = validate_handoff(value)
    refs = []
    for field in (
        "completed",
        "changed",
        "blocked",
        "decision_needed",
        "owner_judgement_needed",
        "open_questions",
    ):
        refs.extend(
            (item["entity_type"], item["entity_id"])
            for item in value[field]
            if isinstance(item, dict)
        )
    point = value["resume_point"]
    if point and point["entity_type"] is not None:
        refs.append((point["entity_type"], point["entity_id"]))
    WorkSessionRepository(db).validate_references(row.project_id, refs)
    old = (
        validate_handoff(saved_handoff(row.handoff_json))
        if row.handoff_json is not None
        else {"proposed_actions": []}
    )
    previous = {item["action_id"]: item for item in old["proposed_actions"]}
    proposed = {item["action_id"]: item for item in value["proposed_actions"]}
    if not previous.keys() <= proposed.keys():
        raise ValidationError("Existing proposals and Owner history must be retained.")
    for action_id, item in proposed.items():
        original = previous.get(action_id)
        if original and original["proposal"] != item["proposal"]:
            raise ValidationError("Original proposal must not be overwritten.")
        owner_fields = ("owner_decision", "owner_modified_value", "decision_history")
        if original:
            if any(original[field] != item[field] for field in owner_fields):
                raise ValidationError("AI cannot change Owner proposal decisions.")
        elif (
            item["owner_decision"] != "PENDING"
            or item["owner_modified_value"] is not None
            or item["decision_history"]
        ):
            raise ValidationError("AI can only record a new PENDING proposal.")
    raw_previous = {
        item["action_id"]: item
        for item in (saved_handoff(row.handoff_json).get("proposed_actions") or [])
    }
    for item in value["proposed_actions"]:
        original = raw_previous.get(item["action_id"])
        if original:
            for field in ("owner_decision", "owner_modified_value", "decision_history"):
                if field in original:
                    item[field] = original[field]
                else:
                    item.pop(field, None)
    return value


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
            self._apply_transition(row, status, result_summary)
            return row

    def _apply_transition(self, row, status, result_summary):
        if result_summary is not None and (
            not isinstance(result_summary, str) or len(result_summary) > 4000
        ):
            raise ValidationError("Invalid result_summary.")
        session = self._domain(row)
        session.transition(status)
        row.status = session.status.value
        row.completed_at = _iso(session.completed_at)
        row.last_seen_at = _iso(session.last_seen_at)
        row.updated_at = _iso(session.updated_at)
        if result_summary is not None:
            row.result_summary = result_summary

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
        with sqlite_conflicts(), self.factory.begin() as db:
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            row = db.get(WorkSessionRow, str(session_id))
            if row is None:
                raise NotFoundError("Work Session was not found.")
            if row.status != WorkSessionStatus.ACTIVE.value:
                raise ValidationError("Only an ACTIVE session can receive a handoff.")
            value = _checked_handoff(db, row, handoff)
            row.handoff_json = encode_handoff(value)
            row.resume_point_json = (
                json.dumps(value["resume_point"], ensure_ascii=False)
                if value["resume_point"]
                else None
            )
            row.updated_at = _iso(datetime.now(UTC))
            row.last_seen_at = row.updated_at
            return row

    def record_ai_action(
        self, project_id, action, *, session_id=None, request_id=None, actor_name=None, **inputs
    ):
        """Trusted Application entry for a future MCP adapter; exactly one AI action."""
        if not isinstance(action, str) or action not in ACTION_INPUTS:
            raise ValidationError("Unsupported Work Session action.")
        required, optional = ACTION_INPUTS[action]
        if not required <= inputs.keys() or inputs.keys() - required - optional:
            raise ValidationError("Invalid Work Session action fields.")
        if (action == "START") != (session_id is None):
            raise ValidationError("START forbids session_id; all other actions require it.")
        project_id = _uuid(project_id)
        session_id = _uuid(session_id) if session_id is not None else None
        if actor_name is not None and (
            not isinstance(actor_name, str) or not actor_name.strip() or len(actor_name) > 100
        ):
            raise ValidationError("Invalid actor name.")
        if request_id is not None and (
            not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 100
        ):
            raise ValidationError("Invalid request ID.")
        request_id = request_id or str(new_id())
        operation_id = str(new_id())
        with sqlite_conflicts(), self.factory.begin() as db:
            # Serialize SQLite write validation + mutation, including terminal transitions.
            db.connection().exec_driver_sql("BEGIN IMMEDIATE")
            repository = WorkSessionRepository(db)
            before, relation = None, None
            if action == "START":
                if not repository.project_exists(project_id):
                    raise NotFoundError("Project was not found.")
                row = _row(
                    WorkSession.start(
                        project_id,
                        actor_type=ActorType.AI_AGENT.value,
                        actor_name=actor_name or "UNKNOWN",
                        operation_id=operation_id,
                        **inputs,
                    )
                )
                db.add(row)
            else:
                row = repository.get(session_id)
                if row is None:
                    raise NotFoundError("Work Session was not found.")
                if row.project_id != str(project_id):
                    raise ValidationError("Work Session must belong to the same project.")
                if row.actor_type != ActorType.AI_AGENT.value:
                    raise ValidationError("Only AI_AGENT Work Sessions may use the AI write path.")
                if row.status != WorkSessionStatus.ACTIVE.value:
                    raise InvalidStateError("Only ACTIVE Work Sessions may be changed.")
                before = {"status": row.status}
                if action == "TOUCH":
                    domain = self._domain(row)
                    domain.touch()
                    row.last_seen_at = row.updated_at = _iso(domain.updated_at)
                elif action in {"COMPLETE", "FAIL", "ABANDON"}:
                    status = {
                        "COMPLETE": WorkSessionStatus.COMPLETED,
                        "FAIL": WorkSessionStatus.FAILED,
                        "ABANDON": WorkSessionStatus.ABANDONED,
                    }[action]
                    self._apply_transition(row, status, inputs.get("result_summary"))
                elif action == "HANDOFF":
                    value = _checked_handoff(db, row, inputs["handoff"], ai=True)
                    row.handoff_json = encode_handoff(value)
                    row.resume_point_json = (
                        json.dumps(value["resume_point"], ensure_ascii=False)
                        if value["resume_point"]
                        else None
                    )
                    row.last_seen_at = row.updated_at = _iso(datetime.now(UTC))
                elif action == "ADD_CONTEXT":
                    reason = inputs["selection_reason"]
                    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
                        raise ValidationError("Invalid context selection reason.")
                    context_id = _uuid(inputs["context_id"])
                    if db.get(WorkSessionContextItemRow, (row.id, str(context_id))) is not None:
                        raise ConflictError("Context Selection already recorded.")
                    relation = repository.add_context_selection(
                        session_id, context_id, reason, _timestamp(inputs["freshness"], "freshness")
                    )
                elif action == "ADD_ENTITY_CHANGE":
                    entity_id, activity_id = (
                        _uuid(inputs["entity_id"]),
                        _uuid(inputs["activity_id"]),
                    )
                    kind, operation = inputs["entity_type"], inputs["operation"]
                    if (
                        not isinstance(kind, str)
                        or not kind.strip()
                        or len(kind) > 50
                        or not isinstance(operation, str)
                        or not operation.strip()
                        or len(operation) > 100
                    ):
                        raise ValidationError("Invalid Entity Change metadata.")
                    activity = db.get(ActivityRow, str(activity_id))
                    if (
                        activity is None
                        or activity.project_id != row.project_id
                        or (activity.target_type or "").upper() != kind.upper()
                        or activity.target_id != str(entity_id)
                        or activity.operation != operation
                    ):
                        raise ValidationError(
                            "Entity Change must match its Activity target, operation and project."
                        )
                    duplicate = db.scalar(
                        select(WorkSessionEntityChangeRow.id)
                        .where(
                            WorkSessionEntityChangeRow.work_session_id == row.id,
                            WorkSessionEntityChangeRow.activity_id == str(activity_id),
                            WorkSessionEntityChangeRow.entity_type == kind.upper(),
                            WorkSessionEntityChangeRow.entity_id == str(entity_id),
                            WorkSessionEntityChangeRow.operation == operation,
                        )
                        .limit(1)
                    )
                    if duplicate is not None:
                        raise ConflictError("Entity Change already recorded.")
                    relation = repository.add_entity_change(
                        session_id, project_id, kind.upper(), entity_id, operation, activity_id
                    )
            if action in {"ADD_CONTEXT", "ADD_ENTITY_CHANGE"}:
                domain = self._domain(row)
                domain.touch()
                row.last_seen_at = row.updated_at = _iso(domain.updated_at)
                if action == "ADD_CONTEXT":
                    relation.selected_at = row.updated_at
                else:
                    relation.created_at = row.updated_at
            db.flush()
            audit = record_activity(
                db,
                actor_type=ActorType.AI_AGENT,
                actor_name=actor_name or "UNKNOWN",
                project_id=row.project_id,
                operation=f"WORK_SESSION_{action}",
                target_type="WORK_SESSION",
                target_id=row.id,
                before=before,
                after={
                    "work_session_id": row.id,
                    "action": action,
                    "operation_id": operation_id,
                    "status": row.status,
                },
                request_id=request_id,
            )
            if relation is not None:
                details = json.loads(audit.after_json)
                details["relation_id"] = getattr(relation, "id", None)
                details["context_id"] = getattr(relation, "context_id", None)
                details["source_activity_id"] = getattr(relation, "activity_id", None)
                audit.after_json = json.dumps(details)
            db.flush()
            result = {
                "action": action,
                "work_session_id": row.id,
                "operation_id": operation_id,
                "request_id": request_id,
                "activity_id": audit.id,
                "status": row.status,
            }
            if relation is not None:
                result["relation"] = {
                    key: value for key, value in vars(relation).items() if not key.startswith("_")
                }
            return result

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
