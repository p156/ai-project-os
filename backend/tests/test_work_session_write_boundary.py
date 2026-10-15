import json
import os
import subprocess
import sys
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, func, select
from test_project_read_models import Case

from app.application import work_sessions as application
from app.application.owner_review import OwnerReviewService
from app.application.work_sessions import WorkSessionService
from app.domain.common import ConflictError, InvalidStateError, NotFoundError, ValidationError
from app.infrastructure.db import create_sqlite_engine
from app.infrastructure.migrations import migrate_working_database
from app.infrastructure.models import (
    ActivityRow,
    Base,
    ContextRow,
    ProjectRow,
    TaskRow,
    WorkSessionContextItemRow,
    WorkSessionEntityChangeRow,
    WorkSessionRow,
)
from app.paths import ensure_app_paths


@pytest.fixture
def writes(tmp_path):
    engine = create_sqlite_engine(tmp_path / "writes.sqlite3")
    Base.metadata.create_all(engine)
    case = Case(engine)
    case.a, case.b = uuid4(), uuid4()
    case.add(ProjectRow, id=str(case.a))
    case.add(ProjectRow, id=str(case.b))
    case.service = WorkSessionService(case.factory)
    case.started = case.service.record_ai_action(case.a, "START", purpose="Work")
    case.sid = UUID(case.started["work_session_id"])
    yield case
    engine.dispose()


def records(case, model):
    with case.factory() as db:
        return db.scalar(select(func.count()).select_from(model))


def context(case, *, foreign=False):
    identifier = uuid4()
    case.add(ContextRow, id=str(identifier), project_id=str(case.b if foreign else case.a))
    return identifier


def change(case, *, foreign=False):
    entity, activity = uuid4(), uuid4()
    project = str(case.b if foreign else case.a)
    case.add(TaskRow, id=str(entity), project_id=project)
    case.add(
        ActivityRow,
        id=str(activity),
        project_id=project,
        target_type="TASK",
        target_id=str(entity),
        operation="UPDATE",
    )
    return dict(entity_type="TASK", entity_id=entity, activity_id=activity, operation="UPDATE")


def inputs(case, action):
    if action == "HANDOFF":
        return {"handoff": {"schema_version": 1}}
    if action == "ADD_CONTEXT":
        return {
            "context_id": context(case),
            "selection_reason": "Used",
            "freshness": "2026-10-06T00:00:00Z",
        }
    if action == "ADD_ENTITY_CHANGE":
        return change(case)
    return {}


def test_start_ai_actor_identifiers_and_audit(writes):
    result = writes.started
    assert (
        len(
            {
                result["work_session_id"],
                result["operation_id"],
                result["request_id"],
                result["activity_id"],
            }
        )
        == 4
    )
    row = writes.service.get_session(writes.sid)
    assert row.actor_type == "AI_AGENT" and row.actor_name == "UNKNOWN"
    assert row.operation_id == result["operation_id"]
    with writes.factory() as db:
        activity = db.get(ActivityRow, result["activity_id"])
        assert activity.request_id == result["request_id"]
        assert json.loads(activity.after_json)["operation_id"] == result["operation_id"]
        assert activity.target_id == row.id and activity.actor_type == "AI_AGENT"


@pytest.mark.parametrize(
    "action",
    ["TOUCH", "COMPLETE", "FAIL", "ABANDON", "HANDOFF", "ADD_CONTEXT", "ADD_ENTITY_CHANGE"],
)
@pytest.mark.parametrize("boundary", ["project", "OWNER", "SYSTEM"])
def test_all_ai_actions_reject_foreign_project_and_non_ai(writes, action, boundary):
    values = inputs(writes, action)
    if boundary != "project":
        with writes.factory.begin() as db:
            db.get(WorkSessionRow, str(writes.sid)).actor_type = boundary
    count = records(writes, ActivityRow)
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(
            writes.b if boundary == "project" else writes.a, action, session_id=writes.sid, **values
        )
    assert records(writes, ActivityRow) == count
    assert writes.service.get_session(writes.sid).status == "ACTIVE"


@pytest.mark.parametrize(
    "action,status", [("COMPLETE", "COMPLETED"), ("FAIL", "FAILED"), ("ABANDON", "ABANDONED")]
)
def test_transitions_and_terminal_actions_rejected(writes, action, status):
    writes.service.record_ai_action(writes.a, action, session_id=writes.sid, result_summary="Ended")
    row = writes.service.get_session(writes.sid)
    assert row.status == status and row.completed_at
    for candidate in (
        "TOUCH",
        "COMPLETE",
        "FAIL",
        "ABANDON",
        "HANDOFF",
        "ADD_CONTEXT",
        "ADD_ENTITY_CHANGE",
    ):
        with pytest.raises(InvalidStateError):
            writes.service.record_ai_action(
                writes.a, candidate, session_id=writes.sid, **inputs(writes, candidate)
            )
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(writes.b, "TOUCH", session_id=writes.sid)


def test_regression_cross_project_handoff_not_saved(writes):
    foreign = context(writes, foreign=True)
    value = {
        "schema_version": 1,
        "open_questions": [{"entity_type": "CONTEXT", "entity_id": str(foreign)}],
    }
    with pytest.raises(ValidationError):
        writes.service.record_handoff(writes.sid, value)
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(writes.a, "HANDOFF", session_id=writes.sid, handoff=value)
    assert writes.service.get_session(writes.sid).handoff_json is None


def test_regression_owner_session_cannot_be_touched_by_ai_path(writes):
    owner = writes.service.start_session(
        writes.a, actor_type="OWNER", actor_name="owner", purpose="Owner"
    )
    before = writes.service.get_session(owner.id).last_seen_at
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(writes.a, "TOUCH", session_id=owner.id)
    assert writes.service.get_session(owner.id).last_seen_at == before


@pytest.mark.parametrize(
    "field",
    [
        "completed",
        "changed",
        "blocked",
        "decision_needed",
        "owner_judgement_needed",
        "open_questions",
        "resume_point",
    ],
)
@pytest.mark.parametrize("invalid", ["foreign", "missing", "unknown"])
def test_all_handoff_reference_locations_validated(writes, field, invalid):
    identifier = context(writes, foreign=True) if invalid == "foreign" else uuid4()
    ref = {
        "entity_type": "UNKNOWN" if invalid == "unknown" else "CONTEXT",
        "entity_id": str(identifier),
    }
    item = {**ref, "position": "Here", "state": "Waiting"} if field == "resume_point" else [ref]
    count = records(writes, ActivityRow)
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(
            writes.a, "HANDOFF", session_id=writes.sid, handoff={"schema_version": 1, field: item}
        )
    assert writes.service.get_session(writes.sid).handoff_json is None
    assert records(writes, ActivityRow) == count


def test_valid_multiple_refs_then_invalid_entire_handoff_rollback(writes):
    good = context(writes)
    bad = change(writes, foreign=True)["entity_id"]
    first = {"schema_version": 1, "next_action": "Original"}
    writes.service.record_ai_action(writes.a, "HANDOFF", session_id=writes.sid, handoff=first)
    before = writes.service.get_session(writes.sid).handoff_json
    references = [
        {"entity_type": "CONTEXT", "entity_id": str(good)},
        {"entity_type": "PROJECT", "entity_id": str(writes.a)},
        {"entity_type": "TASK", "entity_id": str(bad)},
    ]
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(
            writes.a,
            "HANDOFF",
            session_id=writes.sid,
            handoff={"schema_version": 1, "changed": references},
        )
    assert writes.service.get_session(writes.sid).handoff_json == before


def test_same_project_handoff_and_resume_point(writes):
    identifier = context(writes)
    value = {
        "schema_version": 1,
        "changed": [{"entity_type": "CONTEXT", "entity_id": str(identifier), "text": "Changed"}],
        "resume_point": {
            "entity_type": "CONTEXT",
            "entity_id": str(identifier),
            "position": "Here",
            "state": "Waiting",
        },
    }
    writes.service.record_ai_action(writes.a, "HANDOFF", session_id=writes.sid, handoff=value)
    assert (
        json.loads(writes.service.get_session(writes.sid).handoff_json)["changed"][0]["text"]
        == "Changed"
    )


def test_context_and_entity_relations_atomic_and_duplicates(writes):
    identifier = context(writes)
    data = dict(
        context_id=identifier, selection_reason="Selected", freshness="2026-10-06T00:00:00Z"
    )
    writes.service.record_ai_action(writes.a, "ADD_CONTEXT", session_id=writes.sid, **data)
    with pytest.raises(ConflictError):
        writes.service.record_ai_action(writes.a, "ADD_CONTEXT", session_id=writes.sid, **data)
    data["context_id"] = context(writes, foreign=True)
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(writes.a, "ADD_CONTEXT", session_id=writes.sid, **data)
    assert records(writes, WorkSessionContextItemRow) == 1
    entity = change(writes)
    writes.service.record_ai_action(writes.a, "ADD_ENTITY_CHANGE", session_id=writes.sid, **entity)
    with pytest.raises(ConflictError):
        writes.service.record_ai_action(
            writes.a, "ADD_ENTITY_CHANGE", session_id=writes.sid, **entity
        )
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(
            writes.a, "ADD_ENTITY_CHANGE", session_id=writes.sid, **change(writes, foreign=True)
        )
    assert records(writes, WorkSessionEntityChangeRow) == 1


@pytest.mark.parametrize(
    "action", ["START", "TOUCH", "COMPLETE", "HANDOFF", "ADD_CONTEXT", "ADD_ENTITY_CHANGE"]
)
def test_activity_failure_rolls_back_mutation(writes, monkeypatch, action):
    data = {"purpose": "New"} if action == "START" else inputs(writes, action)
    original = application.record_activity

    def failing(*args, **kwargs):
        original(*args, **kwargs)
        raise RuntimeError("Audit failure")

    monkeypatch.setattr(application, "record_activity", failing)
    before = writes.service.get_session(writes.sid)
    count = records(writes, ActivityRow)
    with pytest.raises(RuntimeError):
        writes.service.record_ai_action(
            writes.a, action, session_id=None if action == "START" else writes.sid, **data
        )
    after = writes.service.get_session(writes.sid)
    assert (after.status, after.last_seen_at, after.handoff_json) == (
        before.status,
        before.last_seen_at,
        before.handoff_json,
    )
    assert records(writes, ActivityRow) == count
    assert records(writes, WorkSessionRow) == 1
    assert records(writes, WorkSessionContextItemRow) == 0
    assert records(writes, WorkSessionEntityChangeRow) == 0


@pytest.mark.parametrize(
    "bad",
    [
        dict(actor_type="OWNER"),
        dict(operation_id="existing"),
        dict(sql="UPDATE"),
        dict(path="private"),
        dict(status="ACTIVE"),
        dict(handoff={}),
    ],
)
def test_unknown_action_fields_rejected(writes, bad):
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(writes.a, "TOUCH", session_id=writes.sid, **bad)


def test_operation_ids_are_fresh_and_start_id_is_preserved(writes):
    first = writes.service.record_ai_action(writes.a, "TOUCH", session_id=writes.sid)
    second = writes.service.record_ai_action(writes.a, "TOUCH", session_id=writes.sid)
    assert first["operation_id"] != second["operation_id"]
    assert first["request_id"] != second["request_id"]
    assert writes.service.get_session(writes.sid).operation_id == writes.started["operation_id"]


@pytest.mark.parametrize(
    "value",
    [
        {"owner_decision": "ACCEPTED"},
        {"owner_modified_value": "Override"},
        {"decision_history": [{"status": "ACCEPTED"}]},
        {
            "decision_history": [
                {"status": "PENDING", "entity_type": "TASK", "entity_id": "foreign"}
            ]
        },
        {"entity_type": "TASK", "entity_id": "foreign"},
    ],
)
def test_ai_cannot_forge_owner_decisions_or_hidden_proposal_refs(writes, value):
    with pytest.raises(ValidationError):
        writes.service.record_ai_action(
            writes.a,
            "HANDOFF",
            session_id=writes.sid,
            handoff={
                "schema_version": 1,
                "proposed_actions": [{"action_id": "p", "proposal": "Original", **value}],
            },
        )


def test_original_proposal_and_owner_modified_history_retained(writes):
    value = {
        "schema_version": 1,
        "proposed_actions": [
            {
                "action_id": "p",
                "proposal": "Original",
                "owner_decision": "MODIFIED",
                "owner_modified_value": "Owner edit",
                "decision_history": [{"status": "PENDING"}, {"status": "MODIFIED"}],
            }
        ],
    }
    # Full-Handoff writers cannot assert Owner authority; use the trusted Owner service.
    writes.service.record_handoff(
        writes.sid,
        {"schema_version": 1, "proposed_actions": [{"action_id": "p", "proposal": "Original"}]},
    )
    review = OwnerReviewService(writes.factory)
    review.decide(
        writes.a,
        writes.sid,
        {
            "action_id": "p",
            "decision": "MODIFIED",
            "modified_value": "Owner edit",
            "expected_handoff_revision": review.read(writes.a, writes.sid)["handoff_revision"],
        },
    )
    value = json.loads(writes.service.get_session(writes.sid).handoff_json)
    assert value["proposed_actions"][0]["owner_decision"] == "MODIFIED"
    assert value["proposed_actions"][0]["decision_history"][-1]["status"] == "MODIFIED"
    writes.service.record_ai_action(writes.a, "HANDOFF", session_id=writes.sid, handoff=value)
    for mutation in ("proposal", "owner", "remove"):
        changed = json.loads(json.dumps(value))
        if mutation == "proposal":
            changed["proposed_actions"][0]["proposal"] = "Replaced"
        elif mutation == "owner":
            changed["proposed_actions"][0]["owner_decision"] = "ACCEPTED"
        else:
            changed["proposed_actions"] = []
        with pytest.raises(ValidationError):
            writes.service.record_ai_action(
                writes.a, "HANDOFF", session_id=writes.sid, handoff=changed
            )
    assert (
        json.loads(writes.service.get_session(writes.sid).handoff_json)["proposed_actions"][0][
            "proposal"
        ]
        == "Original"
    )


def test_missing_session_and_project(writes):
    with pytest.raises(NotFoundError):
        writes.service.record_ai_action(writes.a, "TOUCH", session_id=uuid4())
    with pytest.raises(NotFoundError):
        writes.service.record_ai_action(uuid4(), "START", purpose="Missing")


def test_relation_flush_failure_leaves_no_activity_or_mutation(writes):
    identifier = context(writes)
    before = writes.service.get_session(writes.sid).last_seen_at
    count = records(writes, ActivityRow)

    def reject_flush(db, flush_context, instances):
        if any(isinstance(row, WorkSessionContextItemRow) for row in db.new):
            raise RuntimeError("Mutation flush failure")

    event.listen(writes.factory.class_, "before_flush", reject_flush)
    try:
        with pytest.raises(RuntimeError):
            writes.service.record_ai_action(
                writes.a,
                "ADD_CONTEXT",
                session_id=writes.sid,
                context_id=identifier,
                selection_reason="Used",
                freshness="2026-10-06T00:00:00Z",
            )
    finally:
        event.remove(writes.factory.class_, "before_flush", reject_flush)
    assert records(writes, ActivityRow) == count
    assert records(writes, WorkSessionContextItemRow) == 0
    assert writes.service.get_session(writes.sid).last_seen_at == before


def test_ai_write_backup_restore_and_resume_after_restart(tmp_path):
    from app.application.backup import create_backup
    from app.application.restore import RestoreService

    source = ensure_app_paths(tmp_path / "source")
    migrate_working_database(source.database)
    engine = create_sqlite_engine(source.database)
    case = Case(engine)
    project = uuid4()
    case.add(ProjectRow, id=str(project))
    service = WorkSessionService(case.factory)
    started = service.record_ai_action(project, "START", purpose="Recovery")
    session_id = UUID(started["work_session_id"])
    service.record_ai_action(
        project,
        "HANDOFF",
        session_id=session_id,
        handoff={
            "schema_version": 1,
            "next_action": "Continue",
            "resume_point": {"position": "Checkpoint", "state": "Waiting"},
        },
    )
    service.record_ai_action(project, "COMPLETE", session_id=session_id)
    backup = create_backup(source.database, source.artifacts, source.backups)
    target = ensure_app_paths(tmp_path / "target")
    migrate_working_database(target.database)
    restored = RestoreService(target).restore(backup.package_path)
    assert restored.status == "COMPLETED", restored
    script = (
        "import json; from app.paths import ensure_app_paths,get_data_root; "
        "from app.infrastructure.db import create_sqlite_engine,make_session_factory; "
        "from app.application.resume import ResumePackageService; "
        "from app.application.restore import check_restore_startup; "
        "check_restore_startup(get_data_root()); paths=ensure_app_paths(); "
        "factory=make_session_factory(create_sqlite_engine(paths.database)); "
        f"print(json.dumps(ResumePackageService(factory).get_resume_package('{project}')))"
    )
    env = {**os.environ, "AI_PROJECT_OS_DATA_DIR": str(target.root)}
    result = subprocess.run(
        [sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["previous_work_session"]["id"] == str(session_id)
    assert payload["previous_work_session"]["status"] == "COMPLETED"
    assert payload["next_action"] == "Continue"
    assert payload["resume_point"]["position"]["summary"] == "Checkpoint"
    engine.dispose()
