from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from app.domain.common import InvalidStateError, ValidationError, new_id, utc_now

MAX_PURPOSE = 200
MAX_INPUT_QUERY = 4000
MAX_RESULT_SUMMARY = 4000
MAX_HANDOFF_BYTES = 64 * 1024
MAX_HANDOFF_ITEMS = 20
MAX_ITEM_TEXT = 1000
MAX_RESUME_POINT_BYTES = 4096


def _resume_section(value: Any, name: str, optional: set[str]) -> dict[str, str]:
    # Step 2 stored strings before the structured contract was finalized.
    if isinstance(value, str):
        value = {"summary": value}
    if not isinstance(value, dict) or "summary" not in value:
        raise ValidationError(f"{name} must be an object containing summary.")
    if set(value) - {"summary", *optional}:
        raise ValidationError(f"{name} has unsupported keys.")
    result = {"summary": _text(value["summary"], f"{name}.summary", 1000, required=True)}
    for key in sorted(optional & value.keys()):
        result[key] = _text(value[key], f"{name}.{key}", 100, required=True)
    return result


class WorkSessionStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ABANDONED = "ABANDONED"


class OwnerDecision(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    MODIFIED = "MODIFIED"
    REJECTED = "REJECTED"
    DEFERRED = "DEFERRED"


TERMINAL_STATUSES = {
    WorkSessionStatus.COMPLETED,
    WorkSessionStatus.FAILED,
    WorkSessionStatus.ABANDONED,
}
HANDOFF_FIELDS = (
    "completed",
    "changed",
    "blocked",
    "decision_needed",
    "owner_judgement_needed",
    "open_questions",
    "next_action",
    "resume_point",
    "proposed_actions",
)


def _text(value: Any, name: str, maximum: int, *, required: bool = False) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty string.")
    if len(value) > maximum:
        raise ValidationError(f"{name} exceeds its maximum length.")
    return value


def _entity_reference(value: Any, name: str) -> dict[str, str]:
    if (
        not isinstance(value, dict)
        or not {"entity_type", "entity_id"} <= set(value)
        or set(value) - {"entity_type", "entity_id", "text"}
    ):
        raise ValidationError(f"{name} must contain entity_type and entity_id.")
    entity_type = _text(value["entity_type"], f"{name}.entity_type", 50, required=True)
    entity_id = _text(value["entity_id"], f"{name}.entity_id", 64, required=True)
    return {"entity_type": entity_type, "entity_id": entity_id}


def validate_resume_point(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValidationError("resume_point must be an object.")
    allowed = {"entity_type", "entity_id", "position", "state", "captured_at"}
    if set(value) - allowed or "position" not in value or "state" not in value:
        raise ValidationError("resume_point has an invalid shape.")
    entity_type = value.get("entity_type")
    entity_id = value.get("entity_id")
    if (entity_type is None) != (entity_id is None):
        raise ValidationError("resume_point entity_type and entity_id must be provided together.")
    result: dict[str, Any] = {
        "entity_type": _text(entity_type, "resume_point.entity_type", 50)
        if entity_type is not None
        else None,
        "entity_id": _text(entity_id, "resume_point.entity_id", 64)
        if entity_id is not None
        else None,
        "position": _resume_section(value["position"], "resume_point.position", {"kind", "target"}),
        "state": _resume_section(value["state"], "resume_point.state", {"stage", "detail"}),
    }
    captured_at = value.get("captured_at")
    if captured_at is not None:
        result["captured_at"] = _timestamp(captured_at, "resume_point.captured_at")
    else:
        result["captured_at"] = utc_now().isoformat()
    encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(encoded) > MAX_RESUME_POINT_BYTES:
        raise ValidationError("resume_point exceeds its maximum size.")
    return result


def _timestamp(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be an ISO-8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(f"{name} must be an ISO-8601 timestamp.") from exc
    if parsed.tzinfo is None:
        raise ValidationError(f"{name} must include a timezone.")
    return parsed.astimezone(UTC).isoformat()


def validate_proposed_actions(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > MAX_HANDOFF_ITEMS:
        raise ValidationError("proposed_actions exceeds its item limit.")
    result = []
    ids = set()
    for item in value:
        if not isinstance(item, dict) or "action_id" not in item or "proposal" not in item:
            raise ValidationError("Each proposed action requires action_id and proposal.")
        if set(item) - {
            "action_id",
            "proposal",
            "owner_decision",
            "owner_modified_value",
            "decision_history",
        }:
            raise ValidationError("Proposed action has unsupported fields.")
        action_id = _text(item["action_id"], "proposed_action.action_id", 64, required=True)
        if action_id in ids:
            raise ValidationError("Proposed action IDs must be unique.")
        ids.add(action_id)
        proposal = _text(item["proposal"], "proposed_action.proposal", MAX_ITEM_TEXT, required=True)
        decision = item.get("owner_decision", OwnerDecision.PENDING.value)
        if not isinstance(decision, str) or decision not in {
            status.value for status in OwnerDecision
        }:
            raise ValidationError("Invalid proposed action owner decision.")
        modified = item.get("owner_modified_value")
        if modified is not None:
            modified = _text(
                modified, "proposed_action.owner_modified_value", MAX_ITEM_TEXT, required=True
            )
        history = item.get("decision_history", [])
        if not isinstance(history, list) or len(history) > MAX_HANDOFF_ITEMS:
            raise ValidationError("Proposed action decision history exceeds its item limit.")
        checked_history = []
        for entry in history:
            if (
                not isinstance(entry, dict)
                or set(entry) - {"status", "decided_at"}
                or not isinstance(entry.get("status"), str)
                or entry.get("status") not in {status.value for status in OwnerDecision}
            ):
                raise ValidationError("Invalid proposed action decision history.")
            checked = {"status": entry["status"]}
            if "decided_at" in entry:
                checked["decided_at"] = _timestamp(
                    entry["decided_at"], "decision_history.decided_at"
                )
            checked_history.append(checked)
        if decision == OwnerDecision.MODIFIED and modified is None:
            raise ValidationError("MODIFIED requires an Owner modified value.")
        result.append(
            {
                "action_id": _text(
                    item["action_id"], "proposed_action.action_id", 64, required=True
                ),
                "proposal": proposal,
                "owner_decision": decision,
                "owner_modified_value": modified,
                "decision_history": checked_history,
            }
        )
    return result


def validate_handoff(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValidationError("handoff must be an object.")
    if type(value.get("schema_version")) is not int or value.get("schema_version") != 1:
        raise ValidationError("Unsupported handoff schema version.")
    if set(value) - {"schema_version", *HANDOFF_FIELDS}:
        raise ValidationError("handoff has an invalid shape.")
    result: dict[str, Any] = {"schema_version": 1}
    for field in HANDOFF_FIELDS[:6]:
        entries = value.get(field, [])
        if not isinstance(entries, list) or len(entries) > MAX_HANDOFF_ITEMS:
            raise ValidationError(f"handoff.{field} exceeds its item limit.")
        result[field] = []
        for entry in entries:
            if isinstance(entry, dict) and "entity_type" in entry and "entity_id" in entry:
                item = _entity_reference(entry, f"handoff.{field}")
                if "text" in entry:
                    item["text"] = _text(entry["text"], f"handoff.{field}.text", MAX_ITEM_TEXT)
                result[field].append(item)
            else:
                result[field].append(_text(entry, f"handoff.{field}", MAX_ITEM_TEXT, required=True))
    result["next_action"] = value.get("next_action")
    if result["next_action"] is not None:
        result["next_action"] = _text(result["next_action"], "handoff.next_action", MAX_ITEM_TEXT)
    result["resume_point"] = validate_resume_point(value.get("resume_point"))
    result["proposed_actions"] = validate_proposed_actions(value.get("proposed_actions"))
    encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
    if len(encoded) > MAX_HANDOFF_BYTES:
        raise ValidationError("handoff exceeds its maximum size.")
    return result


@dataclass
class WorkSession:
    id: UUID
    project_id: UUID
    actor_type: str
    actor_name: str | None
    purpose: str
    input_query: str | None
    status: WorkSessionStatus
    started_at: datetime
    last_seen_at: datetime
    completed_at: datetime | None
    result_summary: str | None
    open_questions: dict[str, Any] | None
    handoff: dict[str, Any] | None
    resume_point: dict[str, Any] | None
    operation_id: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def start(
        cls,
        project_id: UUID,
        *,
        actor_type: str,
        actor_name: str | None,
        purpose: str,
        input_query: str | None = None,
        operation_id: str | None = None,
        now: datetime | None = None,
    ) -> WorkSession:
        now = now or utc_now()
        _text(purpose, "purpose", MAX_PURPOSE, required=True)
        _text(input_query, "input_query", MAX_INPUT_QUERY)
        return cls(
            new_id(),
            project_id,
            actor_type,
            actor_name,
            purpose,
            input_query,
            WorkSessionStatus.ACTIVE,
            now,
            now,
            None,
            None,
            None,
            None,
            None,
            operation_id,
            now,
            now,
        )

    def transition(self, status: WorkSessionStatus, *, now: datetime | None = None) -> None:
        if self.status is not WorkSessionStatus.ACTIVE or status not in TERMINAL_STATUSES:
            raise InvalidStateError("Only an ACTIVE session can transition to a terminal status.")
        now = now or utc_now()
        self.status = status
        self.completed_at = now
        self.last_seen_at = now
        self.updated_at = now

    def touch(self, *, now: datetime | None = None) -> None:
        if self.status is not WorkSessionStatus.ACTIVE:
            raise InvalidStateError("Only an ACTIVE session can be touched.")
        self.last_seen_at = now or utc_now()
        self.updated_at = self.last_seen_at
