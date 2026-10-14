"""Existing validators only; these tests do not certify Step 3 services or writes."""

import json
from copy import deepcopy

import pytest

from app.domain.common import ValidationError
from app.domain.work_session import (
    OwnerDecision,
    validate_handoff,
    validate_proposed_actions,
    validate_resume_point,
)

STAMP = "2026-10-15T00:00:00+00:00"


def action(**changes):
    return {"action_id": "判断/日本語?#% 雪", "proposal": "元の提案", **changes}


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


@pytest.mark.parametrize("decision", list(OwnerDecision))
def test_all_existing_decision_values_preserve_original_and_input(decision):
    value = [action(owner_decision=decision.value)]
    if decision == OwnerDecision.MODIFIED:
        value[0]["owner_modified_value"] = "修正案"
    before = deepcopy(value)
    checked = validate_proposed_actions(value)[0]
    assert checked["action_id"] == value[0]["action_id"]
    assert checked["proposal"] == "元の提案"
    assert checked["owner_decision"] == decision.value
    assert value == before


def test_legacy_proposal_defaults_and_unique_special_character_ids():
    checked = validate_proposed_actions([action()])[0]
    assert checked["owner_decision"] == "PENDING"
    assert checked["owner_modified_value"] is None
    assert checked["decision_history"] == []
    with pytest.raises(ValidationError, match="unique"):
        validate_proposed_actions([action(), action()])


@pytest.mark.parametrize("count,accepted", [(20, True), (21, False)])
def test_proposal_count_boundary(count, accepted):
    value = [action(action_id=f"提案/{index}") for index in range(count)]
    if accepted:
        assert len(validate_proposed_actions(value)) == count
    else:
        with pytest.raises(ValidationError, match="item limit"):
            validate_proposed_actions(value)


@pytest.mark.parametrize("count,accepted", [(20, True), (21, False)])
def test_history_boundary_without_truncation_or_input_mutation(count, accepted):
    history = [{"status": "DEFERRED", "decided_at": STAMP} for _ in range(count)]
    value = [action(decision_history=history)]
    before = deepcopy(value)
    if accepted:
        assert validate_proposed_actions(value)[0]["decision_history"] == history
    else:
        with pytest.raises(ValidationError, match="history exceeds"):
            validate_proposed_actions(value)
    assert value == before


@pytest.mark.parametrize("text", [None, "", " \t\n", "あ" * 1001])
def test_modified_requires_nonblank_bounded_value(text):
    with pytest.raises(ValidationError):
        validate_proposed_actions([action(owner_decision="MODIFIED", owner_modified_value=text)])


def test_modified_1000_japanese_characters_are_not_a_byte_limit():
    text = "あ" * 1000
    assert len(text.encode("utf-8")) == 3000
    checked = validate_proposed_actions(
        [action(owner_decision="MODIFIED", owner_modified_value=text)]
    )
    assert checked[0]["owner_modified_value"] == text


@pytest.mark.parametrize(
    "changes",
    [
        {"actor": "OWNER"},
        {"decided_at": STAMP},
        {"owner_decision": "UNKNOWN"},
        {"decision_history": [{"status": "UNKNOWN"}]},
        {"decision_history": [{"status": "ACCEPTED", "actor": "OWNER"}]},
        {"decision_history": [{"status": "ACCEPTED", "decided_at": "2026-10-15T00:00:00"}]},
    ],
)
def test_existing_shape_and_timestamp_rejections(changes):
    with pytest.raises(ValidationError):
        validate_proposed_actions([action(**changes)])


def test_history_offset_normalization_and_legacy_missing_timestamp():
    history = [
        {"status": "PENDING"},
        {"status": "ACCEPTED", "decided_at": "2026-10-15T09:00:00+09:00"},
    ]
    value = [action(decision_history=history)]
    before = deepcopy(value)
    checked = validate_proposed_actions(value)[0]["decision_history"]
    assert checked == [{"status": "PENDING"}, {"status": "ACCEPTED", "decided_at": STAMP}]
    assert value == before


def test_legacy_resume_normalization_is_separate_from_input_preservation(monkeypatch):
    from datetime import UTC, datetime

    monkeypatch.setattr(
        "app.domain.work_session.utc_now", lambda: datetime(2026, 10, 15, tzinfo=UTC)
    )
    value = {"position": "旧位置", "state": "旧状態"}
    before = deepcopy(value)
    checked = validate_resume_point(value)
    assert checked["position"] == {"summary": "旧位置"}
    assert checked["state"] == {"summary": "旧状態"}
    assert checked["captured_at"] == STAMP
    assert value == before


@pytest.mark.parametrize("extra_byte", [0, 1])
def test_normalized_handoff_utf8_exact_boundary(extra_byte):
    # All individual strings/lists stay below their own limits. Measure the
    # normalized JSON that the existing validator actually checks, not a mock write.
    value = {
        "schema_version": 1,
        "completed": ["あ" * 1000 for _ in range(20)],
        "changed": ["あ" * 1000],
        "blocked": ["x"],
        "decision_needed": ["x"],
        "next_action": "x",
    }
    base = encoded_size(validate_handoff(value))
    remaining = 65536 - base
    assert 0 < remaining < 3000
    for field in ("blocked", "decision_needed", "next_action"):
        addition = min(999, remaining)
        if field == "next_action":
            value[field] += "x" * addition
        else:
            value[field][0] += "x" * addition
        remaining -= addition
    assert remaining == 0
    at_limit = validate_handoff(value)
    assert encoded_size(at_limit) == 65536
    if extra_byte:
        value["next_action"] += "x"
        at_limit["next_action"] += "x"
        assert encoded_size(at_limit) == 65537
        assert len(value["next_action"]) <= 1000
        with pytest.raises(ValidationError, match="handoff exceeds its maximum size"):
            validate_handoff(value)
    else:
        checked = validate_handoff(value)
        assert encoded_size(checked) == 65536
        # Existing application uses default separators. Its storage size is a
        # distinct future Service assertion; validator success does not prove it.
        assert len(json.dumps(checked, ensure_ascii=False).encode("utf-8")) > 65536
