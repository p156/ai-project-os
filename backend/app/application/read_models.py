"""Shared Phase 9 DTO construction, bounded JSON decoding and reference checks."""

import json
from datetime import timedelta

from app.domain.common import InternalError, ValidationError
from app.domain.work_session import MAX_HANDOFF_BYTES, validate_handoff, validate_resume_point
from app.infrastructure.project_reads import ENTITY_MODELS
from app.infrastructure.read_time import utc_instant

OPERATIONAL_LIMIT = 20
RECENT_LIMIT = 10
QUESTION_LIMIT = 20
QUESTION_SESSION_LIMIT = 10
STALE_THRESHOLD = timedelta(days=7)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _decode(value, field):
    try:
        # Escaped legacy JSON can be larger than its canonical UTF-8 representation.
        if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_HANDOFF_BYTES * 6:
            raise ValueError
        return json.loads(value, object_pairs_hook=_unique_object)
    except (ValueError, TypeError, RecursionError, UnicodeError) as exc:
        raise ValidationError(f"Invalid saved JSON in {field}.") from exc


class ReadModelBuilder:
    def __init__(self, repository, now):
        self.repository = repository
        self.now = utc_instant(now, "clock")
        self.source_times = []
        self.refs = set()
        self.payloads = {}

    def reference(self, kind, entity_id):
        if not isinstance(kind, str) or kind.upper() not in ENTITY_MODELS:
            raise ValidationError("Unknown Entity Reference type.")
        if not isinstance(entity_id, str) or not entity_id:
            raise ValidationError("Invalid Entity Reference ID.")
        self.refs.add((kind.upper(), entity_id))

    def row(self, row):
        result = dict(row)
        if "project_id" in result and result["project_id"] != self.repository.project_id:
            raise ValidationError("Read source must belong to the same Project.")
        for field in (
            "created_at",
            "updated_at",
            "due_at",
            "started_at",
            "last_seen_at",
            "completed_at",
            "selected_at",
        ):
            if result.get(field) is not None:
                value = utc_instant(result[field], field)
                result[field] = value.isoformat()
                if (
                    field == "updated_at"
                    or (field == "created_at" and "updated_at" not in result)
                    or field == "selected_at"
                ):
                    self.source_times.append(value)
        for field, kind in (
            ("goal_id", "GOAL"),
            ("parent_goal_id", "GOAL"),
            ("task_id", "TASK"),
            ("decision_id", "DECISION"),
            ("supersedes_decision_id", "DECISION"),
        ):
            if result.get(field):
                self.reference(kind, result[field])
        if (result.get("target_type") or "").upper() in ENTITY_MODELS and result.get("target_id"):
            self.reference(result["target_type"], result["target_id"])
        return result

    def collection(self, rows, limit=OPERATIONAL_LIMIT):
        return {
            "items": [self.row(row) for row in rows[:limit]],
            "limit": limit,
            "truncated": len(rows) > limit,
        }

    def entries(self, items):
        for item in items:
            if isinstance(item, dict) and "entity_type" in item:
                self.reference(item["entity_type"], item["entity_id"])
        return {"items": items, "limit": OPERATIONAL_LIMIT, "truncated": False}

    def payload(self, session):
        if session["id"] in self.payloads:
            return self.payloads[session["id"]]
        result = {}
        try:
            updated = utc_instant(session["updated_at"], "Work Session.updated_at").isoformat()
            for field in ("handoff_json", "open_questions_json"):
                if session[field] is None:
                    result[field] = validate_handoff({"schema_version": 1})
                    continue
                raw = _decode(session[field], field)
                if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int:
                    raise ValidationError("Invalid saved Handoff version.")
                if isinstance(raw, dict) and isinstance(raw.get("resume_point"), dict):
                    if raw["resume_point"].get("captured_at") is None:
                        raw["resume_point"]["captured_at"] = updated
                result[field] = validate_handoff(raw)
                for name in (
                    "completed",
                    "changed",
                    "blocked",
                    "decision_needed",
                    "owner_judgement_needed",
                    "open_questions",
                ):
                    self.entries(result[field][name])
                point = result[field]["resume_point"]
                if point and point["entity_type"] is not None:
                    self.reference(point["entity_type"], point["entity_id"])
            if session["resume_point_json"] is not None:
                raw = _decode(session["resume_point_json"], "resume_point_json")
                if not isinstance(raw, dict):
                    raise ValidationError("Invalid saved Resume Point.")
                if raw.get("captured_at") is None:
                    raw["captured_at"] = updated
                point = validate_resume_point(raw)
            else:
                point = result["handoff_json"]["resume_point"]
            if point and point["entity_type"] is not None:
                self.reference(point["entity_type"], point["entity_id"])
            result["resume_point"] = point
        except (
            ValidationError,
            TypeError,
            ValueError,
            RecursionError,
            KeyError,
            UnicodeError,
        ) as exc:
            raise ValidationError("Invalid Work Session continuity data.") from exc
        self.payloads[session["id"]] = result
        return result

    def session_summary(self, session):
        result = self.row(
            {key: value for key, value in session.items() if not key.endswith("_json")}
        )
        return result

    def questions(self, sessions, *, scope_truncated=False, source_limit=1):
        seen, items = set(), []
        for session in sessions:
            self.session_summary(session)
            payload = self.payload(session)
            for field in ("handoff_json", "open_questions_json"):
                for entry in payload[field]["open_questions"]:
                    if isinstance(entry, str):
                        key = ("text", entry.strip())
                        item = {"kind": "text", "text": entry.strip()}
                    else:
                        key = ("reference", entry["entity_type"], entry["entity_id"])
                        item = {"kind": "reference", **entry}
                    if key not in seen:
                        seen.add(key)
                        items.append(
                            {**item, "source_session_id": session["id"], "source_field": field}
                        )
        return {
            "items": items[:QUESTION_LIMIT],
            "limit": QUESTION_LIMIT,
            "truncated": len(items) > QUESTION_LIMIT,
            "source_scope_truncated": scope_truncated,
            "source_session_limit": source_limit,
        }

    def finish(self, result, *, resume_point=None):
        references = self.repository.references(self.refs)
        if resume_point is not None:
            point = dict(resume_point)
            point["reference_status"] = (
                "NONE"
                if point["entity_type"] is None
                else references.get((point["entity_type"].upper(), point["entity_id"]), "MISSING")
            )
            result["resume_point"] = point
        updated = max(self.source_times).isoformat() if self.source_times else None
        generated = self.now.isoformat()
        result.update(
            generated_at=generated,
            source_updated_at=updated,
            freshness={"as_of": generated, "source_updated_at": updated, "untrusted_data": True},
        )
        return result


def database_error(exc):
    return InternalError("Read Model database operation failed.")
