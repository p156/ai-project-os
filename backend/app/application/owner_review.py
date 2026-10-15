"""Owner decisions are independent of AI session lifecycle and formal Approvals."""

import re
from copy import deepcopy
from datetime import UTC, datetime

from sqlalchemy import update

from app.application.activity import record_activity
from app.application.handoff_storage import encode_handoff, revision, saved_handoff
from app.application.today import checked_request_id
from app.application.work_sessions import _checked_handoff, _uuid
from app.domain.common import (
    ActorType,
    ConflictError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from app.domain.work_session import validate_handoff
from app.infrastructure.models import ProjectRow, WorkSessionRow
from app.infrastructure.read_time import utc_instant
from app.infrastructure.today import TodayUnitOfWork
from app.infrastructure.write_conflicts import sqlite_conflicts


def load(db, project_id, session_id):
    if db.get(ProjectRow, str(project_id)) is None:
        raise NotFoundError("Project was not found.")
    row = db.get(WorkSessionRow, str(session_id))
    if row is None:
        raise NotFoundError("Work Session was not found.")
    if row.project_id != str(project_id) or row.actor_type != "AI_AGENT":
        raise ValidationError("Review requires an AI_AGENT Session in the same Project.")
    if row.status not in {"ACTIVE", "COMPLETED", "FAILED", "ABANDONED"}:
        raise ValidationError("Invalid Work Session state.")
    raw = saved_handoff(row.handoff_json)
    _checked_handoff(db, row, raw, ai=True)
    return row, raw


def action_dto(item):
    history = deepcopy(item.get("decision_history", []))
    return {
        **deepcopy(item),
        "owner_decision": item.get("owner_decision", "PENDING"),
        "owner_modified_value": item.get("owner_modified_value"),
        "decision_history": history,
        "decided_at": history[-1].get("decided_at") if history else None,
    }


class OwnerReviewService:
    def __init__(self, factory, *, clock=None):
        self.factory = factory
        self.clock = clock or (lambda: datetime.now(UTC))

    def read(self, project_id, session_id):
        project_id, session_id = _uuid(project_id), _uuid(session_id)
        with sqlite_conflicts(), TodayUnitOfWork(self.factory, project_id) as uow:
            row, raw = load(uow.session, project_id, session_id)
            now = utc_instant(self.clock(), "clock")
            return {
                "project_id": row.project_id,
                "session": {
                    key: getattr(row, key)
                    for key in ("id", "actor_type", "actor_name", "status", "purpose", "updated_at")
                },
                "proposed_actions": [
                    action_dto(item) for item in (raw.get("proposed_actions") or [])
                ],
                "next_action": raw.get("next_action"),
                "handoff_revision": revision(row.handoff_json),
                "snapshot_at": now.isoformat(),
                "limit": 20,
            }

    def decide(self, project_id, session_id, payload, *, request_id=None):
        project_id, session_id = _uuid(project_id), _uuid(session_id)
        required = {"action_id", "decision", "expected_handoff_revision"}
        if (
            not isinstance(payload, dict)
            or not required <= payload.keys()
            or set(payload) - required - {"modified_value"}
        ):
            raise ValidationError("Invalid Owner decision fields.")
        action_id, decision, expected = (
            payload[key] for key in ("action_id", "decision", "expected_handoff_revision")
        )
        if not isinstance(action_id, str) or not action_id.strip() or len(action_id) > 64:
            raise ValidationError("Invalid action ID.")
        if not isinstance(decision, str) or decision not in {
            "ACCEPTED",
            "MODIFIED",
            "REJECTED",
            "DEFERRED",
        }:
            raise ValidationError("Invalid Owner decision.")
        if (
            not isinstance(expected, str)
            or re.fullmatch(r"v1:sha256:[0-9a-f]{64}", expected) is None
        ):
            raise ValidationError("Invalid Handoff revision.")
        modified = payload.get("modified_value")
        if decision == "MODIFIED":
            if not isinstance(modified, str) or not modified.strip() or len(modified) > 1000:
                raise ValidationError("MODIFIED requires a non-empty value up to 1000 characters.")
        elif "modified_value" in payload:
            raise ValidationError("Only MODIFIED accepts modified_value.")
        request_id = checked_request_id(request_id)
        with sqlite_conflicts(), TodayUnitOfWork(self.factory, project_id, write=True) as uow:
            row, raw = load(uow.session, project_id, session_id)
            original = row.handoff_json
            current_revision = revision(original)
            if expected != current_revision:
                raise ConflictError("Handoff changed; reload Owner Review.")
            item = next(
                (
                    item
                    for item in (raw.get("proposed_actions") or [])
                    if item["action_id"] == action_id
                ),
                None,
            )
            if item is None:
                raise NotFoundError("Proposed action was not found.")
            before = action_dto(item)
            same = (
                before["owner_decision"] == decision and before["owner_modified_value"] == modified
            )
            if not same and before["owner_decision"] not in {"PENDING", "DEFERRED"}:
                raise InvalidStateError("Final Owner decisions cannot be changed.")
            audit = None
            if not same:
                now = utc_instant(self.clock(), "clock").isoformat()
                item["owner_decision"] = decision
                item["owner_modified_value"] = modified
                item["decision_history"] = [
                    *item.get("decision_history", []),
                    {"status": decision, "decided_at": now},
                ]
                validate_handoff(raw)  # Validate only; preserve all non-target raw values.
                encoded = encode_handoff(raw)
                result = uow.session.execute(
                    update(WorkSessionRow)
                    .where(
                        WorkSessionRow.id == row.id,
                        WorkSessionRow.project_id == str(project_id),
                        WorkSessionRow.handoff_json == original,
                    )
                    .values(handoff_json=encoded)
                )
                if result.rowcount != 1:
                    raise ConflictError("Handoff changed; reload Owner Review.")
                audit = record_activity(
                    uow.session,
                    actor_type=ActorType.OWNER,
                    project_id=str(project_id),
                    operation="WORK_SESSION_OWNER_DECISION",
                    target_type="WORK_SESSION",
                    target_id=row.id,
                    before=before,
                    after=action_dto(item),
                    request_id=request_id,
                )
                uow.session.flush()
                current_revision = revision(encoded)
            return {
                "action": action_dto(item),
                "handoff_revision": current_revision,
                "changed": not same,
                "request_id": request_id,
                "activity_id": audit.id if audit else None,
            }
