from __future__ import annotations

import json
from uuid import uuid4

import pytest

from app.domain.common import ValidationError
from app.domain.work_session import validate_handoff, validate_resume_point


def point():
    return {
        "position": {
            "summary": "Migration review",
            "kind": "implementation",
            "target": "migration",
        },
        "state": {"summary": "Pending regression", "stage": "testing", "detail": "Not complete"},
        "captured_at": "2026-10-06T09:00:00+09:00",
    }


def test_structured_resume_point_and_utc():
    result = validate_resume_point(point())
    assert result["position"]["target"] == "migration"
    assert result["state"]["stage"] == "testing"
    assert result["captured_at"] == "2026-10-06T00:00:00+00:00"
    assert result["entity_type"] is None and result["entity_id"] is None


def test_minimal_and_entity_resume_point():
    value = {"position": {"summary": "Here"}, "state": {"summary": "Waiting"}}
    assert validate_resume_point(value)["captured_at"]
    value.update(entity_type="TASK", entity_id=str(uuid4()))
    assert validate_resume_point(value)["entity_id"] == value["entity_id"]


def test_legacy_and_mixed_resume_point_normalization():
    value = point()
    value["position"] = "Old location"
    assert validate_resume_point(value)["position"] == {"summary": "Old location"}
    value["state"] = "Old state"
    assert validate_resume_point(value)["state"] == {"summary": "Old state"}


@pytest.mark.parametrize("invalid", [None, 1, True, [], {"nested": "value"}])
def test_resume_point_rejects_non_string_section_values(invalid):
    value = point()
    value["state"]["stage"] = invalid
    with pytest.raises(ValidationError):
        validate_resume_point(value)


def test_resume_point_depth_limit():
    value = point()
    value["position"]["summary"] = {"summary": {"summary": "Too deep"}}
    with pytest.raises(ValidationError):
        validate_resume_point(value)


@pytest.mark.parametrize("section", [None, "position", "state"])
def test_resume_point_key_limit(section):
    value = point()
    target = value if section is None else value[section]
    target["extra"] = "Rejected"
    with pytest.raises(ValidationError):
        validate_resume_point(value)


@pytest.mark.parametrize("key,maximum", [("summary", 1000), ("kind", 100)])
def test_resume_point_string_limit(key, maximum):
    value = point()
    value["position"][key] = "x" * maximum
    assert validate_resume_point(value)["position"][key] == "x" * maximum
    value["position"][key] += "x"
    with pytest.raises(ValidationError):
        validate_resume_point(value)


def test_resume_point_utf8_serialized_size_boundary():
    value = {
        "entity_type": None,
        "entity_id": None,
        "position": {"summary": "あ" * 1000},
        "state": {"summary": "x"},
        "captured_at": "2026-10-06T00:00:00+00:00",
    }
    size = len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    value["state"]["summary"] += "x" * (4096 - size)
    assert validate_resume_point(value)
    value["state"]["summary"] += "x"
    with pytest.raises(ValidationError, match="maximum size"):
        validate_resume_point(value)


def test_handoff_keeps_resume_and_next_action_independent():
    value = validate_handoff(
        {"schema_version": 1, "resume_point": point(), "next_action": "Fix migration"}
    )
    assert value["resume_point"]["state"]["stage"] == "testing"
    assert value["next_action"] == "Fix migration"
