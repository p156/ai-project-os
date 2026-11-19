from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import event, inspect, text

from app.application.project_overview import ProjectOverviewService
from app.application.resume import ResumePackageService
from app.domain.common import InternalError, NotFoundError, ValidationError
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import (
    ActivityRow,
    ApprovalRequestRow,
    ArtifactRow,
    Base,
    ContextRow,
    DecisionRow,
    GoalRow,
    NoteRow,
    ProjectRow,
    TaskRow,
    WorkSessionContextItemRow,
    WorkSessionEntityChangeRow,
    WorkSessionRow,
)

NOW = datetime(2026, 10, 8, 12, tzinfo=UTC)
STAMP = NOW.isoformat()
OLD = (NOW - timedelta(days=7)).isoformat()


class Case:
    def __init__(self, engine):
        self.engine = engine
        self.factory = make_session_factory(engine)
        self.calls = 0
        self.overview = ProjectOverviewService(self.factory, clock=self.clock)
        self.resume = ResumePackageService(self.factory, clock=self.clock)
        self.add(ProjectRow, id="a")
        self.add(ProjectRow, id="b")

    def clock(self):
        self.calls += 1
        return NOW

    def add(self, model, **changes):
        common = {"id": "one", "project_id": "a", "created_at": STAMP, "updated_at": STAMP}
        defaults = {
            ProjectRow: {"name": "Project", "status": "ACTIVE"},
            GoalRow: {"title": "Goal", "status": "ACTIVE", "priority": 0, "sort_order": 0},
            TaskRow: {"title": "Task", "status": "TODO", "priority": 0, "sort_order": 0},
            DecisionRow: {
                "title": "Decision",
                "decision": "Not authority",
                "status": "DRAFT",
                "created_by": "OWNER",
            },
            ApprovalRequestRow: {
                "decision_id": "one",
                "operation": "DECISION_ACTIVATE",
                "target_fingerprint": "hash",
                "status": "PENDING",
                "requested_by": "AI_AGENT",
            },
            ArtifactRow: {
                "name": "Artifact",
                "artifact_type": "DOCUMENT",
                "current_version": 1,
                "search_enabled": 0,
                "created_by": "OWNER",
            },
            ContextRow: {
                "title": "Context",
                "content": "SECRET_CONTEXT_BODY",
                "type": "REFERENCE",
                "created_by": "OWNER",
            },
            NoteRow: {"content": "Note", "status": "INBOX", "created_by": "OWNER"},
            ActivityRow: {
                "actor_type": "AI_AGENT",
                "operation": "UPDATE",
                "before_json": "SECRET_BEFORE",
                "after_json": "SECRET_AFTER",
            },
            WorkSessionRow: {
                "actor_type": "AI_AGENT",
                "purpose": "Continue",
                "status": "ACTIVE",
                "started_at": STAMP,
                "last_seen_at": STAMP,
            },
            WorkSessionContextItemRow: {
                "work_session_id": "one",
                "context_id": "one",
                "selection_reason": "Relevant",
                "freshness": STAMP,
                "selected_at": STAMP,
            },
            WorkSessionEntityChangeRow: {
                "work_session_id": "one",
                "entity_type": "TASK",
                "entity_id": "one",
                "operation": "UPDATE",
                "activity_id": "one",
            },
        }
        values = {**common, **defaults[model], **changes}
        values = {key: value for key, value in values.items() if key in model.__table__.columns}
        with self.factory.begin() as db:
            db.add(model(**values))
        return values["id"] if "id" in values else values.get("context_id")

    def session(self, *, handoff=None, **changes):
        if handoff is not None:
            changes["handoff_json"] = json.dumps({"schema_version": 1, **handoff})
        if changes.get("status", "ACTIVE") != "ACTIVE":
            changes.setdefault("completed_at", STAMP)
        return self.add(WorkSessionRow, **changes)


@pytest.fixture
def case(tmp_path):
    engine = create_sqlite_engine(tmp_path / "read.sqlite3")
    Base.metadata.create_all(engine)
    yield Case(engine)
    engine.dispose()


def ids(collection):
    return [item["id"] for item in collection["items"]]


def test_empty_clock_freshness_and_missing_project(case):
    result = case.overview.get_project_overview("a")
    assert result["project"]["id"] == "a" and result["last_ai_work_session"] is None
    for value in result.values():
        if isinstance(value, dict) and "items" in value:
            assert value["items"] == [] and value["truncated"] is False
    assert case.calls == 1
    assert result["generated_at"] == STAMP
    assert result["freshness"] == {
        "as_of": STAMP,
        "source_updated_at": STAMP,
        "untrusted_data": True,
    }
    resume = case.resume.get_resume_package("a")
    assert resume["previous_work_session"] is None and not resume["has_resume_information"]
    assert resume["next_action"] is None and resume["resume_point"] is None
    assert case.calls == 2
    with pytest.raises(NotFoundError):
        case.overview.get_project_overview("missing")


def test_active_goal_plurality_and_order(case):
    case.add(GoalRow, id="g3", sort_order=1)
    assert ids(case.overview.get_project_overview("a")["active_goals"]) == ["g3"]
    case.add(GoalRow, id="g2", created_at=OLD)
    case.add(GoalRow, id="g1", created_at=OLD)
    case.add(GoalRow, id="blocked", status="BLOCKED")
    case.add(GoalRow, id="archived", archived_at=STAMP)
    assert ids(case.overview.get_project_overview("a")["active_goals"]) == ["g1", "g2", "g3"]


def test_task_attention_views_time_boundaries_and_overlap(case):
    case.add(TaskRow, id="equal", status="BLOCKED", due_at=STAMP, updated_at=OLD)
    case.add(
        TaskRow,
        id="before",
        due_at=(NOW - timedelta(microseconds=1)).isoformat(),
        updated_at=(NOW - timedelta(days=7, microseconds=1)).isoformat(),
    )
    case.add(
        TaskRow,
        id="future",
        status="IN_PROGRESS",
        due_at=(NOW + timedelta(microseconds=1)).isoformat(),
        updated_at=(NOW - timedelta(days=7) + timedelta(microseconds=1)).isoformat(),
    )
    for status in ("COMPLETED", "CANCELLED"):
        case.add(TaskRow, id=status, status=status, due_at=OLD, updated_at=OLD)
    case.add(TaskRow, id="archived", archived_at=STAMP, due_at=OLD, updated_at=OLD)
    result = case.overview.get_project_overview("a")
    assert set(ids(result["open_tasks"])) == {"equal", "before", "future"}
    assert ids(result["blocked_tasks"]) == ["equal"]
    assert ids(result["due_tasks"]) == ["before", "equal"]
    assert ids(result["stale_tasks"]) == ["before", "equal"]


def test_timezone_instant_order_and_clock_normalization(case):
    case.add(TaskRow, id="z", due_at="2026-10-08T12:00:00Z")
    case.add(TaskRow, id="a", due_at="2026-10-08T21:00:00+09:00")
    case.add(TaskRow, id="future", due_at="2026-10-08T07:00:01-05:00")
    service = ProjectOverviewService(
        case.factory, clock=lambda: datetime.fromisoformat("2026-10-08T21:00:00+09:00")
    )
    result = service.get_project_overview("a")
    assert ids(result["due_tasks"]) == ["a", "z"]
    assert result["generated_at"] == STAMP


@pytest.mark.parametrize(
    "invalid", ["2026-10-08", "2026-10-08T00:00:00", "bad", "2026-99-08T00:00:00Z"]
)
def test_invalid_due_is_not_silently_filtered(case, invalid):
    case.add(TaskRow, due_at=invalid)
    with pytest.raises(ValidationError):
        case.overview.get_project_overview("a")


@pytest.mark.parametrize("service", [ProjectOverviewService, ResumePackageService])
def test_naive_clock_rejected(case, service):
    instance = service(case.factory, clock=lambda: datetime(2026, 10, 8))
    method = (
        instance.get_project_overview
        if service is ProjectOverviewService
        else instance.get_resume_package
    )
    with pytest.raises(ValidationError):
        method("a")


def test_decision_all_statuses_approval_activity_artifact(case):
    for i, status in enumerate(("DRAFT", "ACTIVE", "SUPERSEDED", "REJECTED")):
        case.add(DecisionRow, id=str(i), status=status)
    case.add(ApprovalRequestRow, decision_id="0")
    case.add(ApprovalRequestRow, id="executed", decision_id="0", status="EXECUTED")
    case.add(ActivityRow, id="a")
    case.add(ActivityRow, id="z")
    case.add(ArtifactRow, id="a")
    case.add(ArtifactRow, id="z")
    case.add(ArtifactRow, id="archived", archived_at=STAMP)
    result = case.overview.get_project_overview("a")
    assert ids(result["decision_drafts"]) == ["0"]
    assert ids(result["recent_decisions"]) == ["0", "1", "2", "3"]
    assert ids(result["pending_approvals"]) == ["one"]
    assert ids(result["recent_activities"]) == ["z", "a"]
    assert ids(result["recent_artifacts"]) == ["a", "z"]
    assert "SECRET_BEFORE" not in json.dumps(result)


@pytest.mark.parametrize(
    "collection,model,changes,limit",
    [
        ("active_goals", GoalRow, {}, 20),
        ("open_tasks", TaskRow, {}, 20),
        ("blocked_tasks", TaskRow, {"status": "BLOCKED"}, 20),
        ("due_tasks", TaskRow, {"due_at": STAMP}, 20),
        ("stale_tasks", TaskRow, {"updated_at": OLD}, 20),
        ("decision_drafts", DecisionRow, {}, 20),
        ("pending_approvals", ApprovalRequestRow, {}, 20),
        ("recent_decisions", DecisionRow, {}, 10),
        ("recent_activities", ActivityRow, {}, 10),
        ("recent_artifacts", ArtifactRow, {}, 10),
    ],
)
def test_sql_collection_limits_and_truncation(case, collection, model, changes, limit):
    if model is ApprovalRequestRow:
        case.add(DecisionRow)
    for i in range(limit):
        case.add(model, id=f"{i:02}", **changes)
    first = case.overview.get_project_overview("a")[collection]
    assert first["limit"] == limit and not first["truncated"]
    case.add(model, id="extra", **changes)
    second = case.overview.get_project_overview("a")[collection]
    assert len(second["items"]) == limit and second["truncated"]


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "FAILED", "ABANDONED"])
def test_previous_all_statuses_and_explicit_selection(case, status):
    case.session(id="old", status="ACTIVE", updated_at=OLD)
    case.session(id="new", status=status)
    case.session(id="owner", actor_type="OWNER", updated_at=(NOW + timedelta(days=1)).isoformat())
    case.session(id="system", actor_type="SYSTEM")
    result = case.resume.get_resume_package("a")
    assert result["previous_work_session"]["id"] == "new"
    assert not result["has_resume_information"]
    assert case.overview.get_project_overview("a")["last_ai_work_session"]["id"] == "new"
    assert case.resume.get_resume_package("a", "old")["previous_work_session"]["id"] == "old"


def test_session_instant_order_and_id_tie(case):
    case.session(id="a", updated_at="2026-10-08T21:00:00+09:00")
    case.session(id="z", status="COMPLETED", updated_at="2026-10-08T12:00:00Z")
    assert case.resume.get_resume_package("a")["previous_work_session"]["id"] == "z"


@pytest.mark.parametrize("kind", ["missing", "foreign", "owner"])
def test_invalid_explicit_session(case, kind):
    if kind != "missing":
        case.session(
            id=kind,
            project_id="b" if kind == "foreign" else "a",
            actor_type="OWNER" if kind == "owner" else "AI_AGENT",
        )
    with pytest.raises(NotFoundError if kind == "missing" else ValidationError):
        case.resume.get_resume_package("a", kind)


def test_question_order_dedup_scope_and_resume_only(case):
    case.add(TaskRow, id="task")
    case.session(
        id="new",
        handoff={
            "open_questions": [
                " Q ",
                "q",
                {"entity_type": "TASK", "entity_id": "task"},
                "TASK:task",
            ]
        },
        open_questions_json=json.dumps(
            {
                "schema_version": 1,
                "open_questions": ["Q", "second", {"entity_type": "TASK", "entity_id": "task"}],
            }
        ),
    )
    case.session(id="old", updated_at=OLD, handoff={"open_questions": ["Q", "old"]})
    for i in range(9):
        case.session(
            id=f"older{i}",
            updated_at=(NOW - timedelta(days=8 + i)).isoformat(),
            handoff={"open_questions": [f"older{i}"]},
        )
    questions = case.overview.get_project_overview("a")["open_questions"]
    assert questions["source_scope_truncated"] and questions["source_session_limit"] == 10
    assert [item.get("text") for item in questions["items"][:6]] == [
        "Q",
        "q",
        None,
        "TASK:task",
        "second",
        "old",
    ]
    assert questions["items"][0]["source_session_id"] == "new"
    assert questions["items"][4]["source_field"] == "open_questions_json"
    assert "older8" not in json.dumps(questions)
    resumed = case.resume.get_resume_package("a")["open_questions"]
    assert len(resumed["items"]) == 5 and not resumed["source_scope_truncated"]


def test_question_twenty_first_and_saved_order(case):
    case.session(
        id="new",
        handoff={"open_questions": [str(i) for i in range(20)]},
        open_questions_json=json.dumps({"schema_version": 1, "open_questions": ["extra"]}),
    )
    for result in (case.overview.get_project_overview("a"), case.resume.get_resume_package("a")):
        questions = result["open_questions"]
        assert len(questions["items"]) == 20 and questions["truncated"]
        assert [item["text"] for item in questions["items"]] == [str(i) for i in range(20)]


@pytest.mark.parametrize(
    "field,raw",
    [
        ("handoff_json", "not-json-private"),
        ("handoff_json", '{"schema_version": 2}'),
        ("open_questions_json", '["private"]'),
        ("open_questions_json", '{"schema_version": 1, "open_questions": [""]}'),
        ("handoff_json", '{"schema_version":1,"schema_version":1}'),
        ("resume_point_json", "null"),
    ],
)
def test_corrupted_json_errors_without_content(case, field, raw):
    case.session(**{field: raw})
    with pytest.raises(ValidationError) as error:
        case.resume.get_resume_package("a")
    assert "private" not in str(error.value)
    if field != "resume_point_json":
        with pytest.raises(ValidationError):
            case.overview.get_project_overview("a")


def test_resume_handoff_relations_owner_kinds_and_content_projection(case):
    case.add(TaskRow)
    case.add(ContextRow)
    case.add(ActivityRow)
    case.add(DecisionRow)
    case.add(ApprovalRequestRow)
    case.session(
        handoff={
            "completed": ["Done"],
            "changed": ["Changed"],
            "blocked": ["Blocked"],
            "decision_needed": ["Decide"],
            "owner_judgement_needed": ["Owner"],
            "open_questions": ["Question"],
            "next_action": "Fix tests",
            "resume_point": {
                "entity_type": "TASK",
                "entity_id": "one",
                "position": "Test run",
                "state": "Pending",
            },
            "proposed_actions": [
                {"action_id": "pending", "proposal": "Suggest"},
                {"action_id": "accepted", "proposal": "Accepted", "owner_decision": "ACCEPTED"},
            ],
        }
    )
    case.add(WorkSessionContextItemRow)
    case.add(WorkSessionEntityChangeRow)
    result = case.resume.get_resume_package("a")
    assert result["completed"]["items"] == ["Done"]
    assert result["blocked"]["items"] == ["Blocked"]
    assert result["decision_needed"]["items"] == ["Decide"]
    assert result["changed"]["handoff"]["items"] == ["Changed"]
    assert result["changed"]["entity_changes"]["items"][0]["activity_id"] == "one"
    assert result["context_selections"]["items"][0]["context_id"] == "one"
    owner = result["owner_judgement_needed"]
    assert set(owner) == {"handoff", "proposed_actions", "pending_approvals", "decision_drafts"}
    assert [item["action_id"] for item in owner["proposed_actions"]["items"]] == ["pending"]
    assert owner["handoff"]["items"] == ["Owner"] and ids(owner["pending_approvals"]) == ["one"]
    assert result["next_action"] == "Fix tests"
    assert result["resume_point"]["position"] == {"summary": "Test run"}
    assert result["resume_point"]["captured_at"] == STAMP
    assert result["resume_point"]["reference_status"] == "AVAILABLE"
    assert result["has_resume_information"]
    encoded = json.dumps(result)
    assert (
        "SECRET_CONTEXT_BODY" not in encoded
        and "SECRET_BEFORE" not in encoded
        and "SECRET_AFTER" not in encoded
    )
    with case.factory() as db:
        assert "reference_status" not in db.get(WorkSessionRow, "one").handoff_json


@pytest.mark.parametrize(
    "state", ["NONE", "MISSING", "ARCHIVED", "AVAILABLE", "SUPERSEDED", "REJECTED"]
)
def test_resume_point_reference_status(case, state):
    point = {"position": {"summary": "Here"}, "state": {"summary": "Waiting"}, "captured_at": STAMP}
    if state != "NONE":
        kind = "DECISION" if state in {"SUPERSEDED", "REJECTED"} else "TASK"
        point.update(entity_type=kind, entity_id="entity")
        if state != "MISSING":
            case.add(
                DecisionRow if kind == "DECISION" else TaskRow,
                id="entity",
                **(
                    {"status": state}
                    if kind == "DECISION"
                    else {"archived_at": STAMP if state == "ARCHIVED" else None}
                ),
            )
    case.session(resume_point_json=json.dumps(point))
    expected = "AVAILABLE" if state in {"SUPERSEDED", "REJECTED"} else state
    assert case.resume.get_resume_package("a")["resume_point"]["reference_status"] == expected


@pytest.mark.parametrize("source", ["resume_point_json", "handoff_json", "open_questions_json"])
def test_cross_project_and_unknown_json_references(case, source):
    case.add(TaskRow, id="foreign", project_id="b")
    reference = {"entity_type": "TASK", "entity_id": "foreign"}
    value = (
        {"position": "Here", "state": "Waiting", **reference}
        if source == "resume_point_json"
        else {"schema_version": 1, "open_questions": [reference]}
    )
    case.session(**{source: json.dumps(value)})
    with pytest.raises(ValidationError):
        case.resume.get_resume_package("a")
    if source != "resume_point_json":
        with pytest.raises(ValidationError):
            case.overview.get_project_overview("a")
    with case.factory.begin() as db:
        row = db.get(WorkSessionRow, "one")
        value["entity_type"] = (
            "unknown" if source == "resume_point_json" else value.get("entity_type")
        )
        if source != "resume_point_json":
            value["open_questions"][0]["entity_type"] = "unknown"
            value.pop("entity_type", None)
        setattr(row, source, json.dumps(value))
    with pytest.raises(ValidationError):
        case.resume.get_resume_package("a")


@pytest.mark.parametrize(
    "relation",
    [
        "context",
        "change_project",
        "change_activity",
        "change_entity",
        "task_goal",
        "approval_decision",
    ],
)
def test_cross_project_relations_rejected(case, relation):
    case.add(TaskRow)
    case.add(GoalRow, id="foreign", project_id="b")
    case.add(ContextRow, id="foreign", project_id="b")
    case.add(ActivityRow, id="foreign", project_id="b")
    case.add(DecisionRow, id="foreign", project_id="b")
    case.session()
    if relation == "context":
        case.add(WorkSessionContextItemRow, context_id="foreign")
    elif relation.startswith("change"):
        case.add(ActivityRow)
        changes = (
            {"project_id": "b"}
            if relation == "change_project"
            else {"activity_id": "foreign"}
            if relation == "change_activity"
            else {"entity_type": "GOAL", "entity_id": "foreign"}
        )
        case.add(WorkSessionEntityChangeRow, **changes)
    elif relation == "task_goal":
        with case.factory.begin() as db:
            db.get(TaskRow, "one").goal_id = "foreign"
    else:
        case.add(ApprovalRequestRow, decision_id="foreign")
    method = (
        case.overview.get_project_overview
        if relation == "task_goal"
        else case.resume.get_resume_package
    )
    with pytest.raises(ValidationError):
        method("a")


def test_project_scopes_exclude_other_entities(case):
    for project in ("a", "b"):
        case.add(GoalRow, id=f"g{project}", project_id=project)
        case.add(
            TaskRow,
            id=f"t{project}",
            project_id=project,
            status="BLOCKED",
            due_at=OLD,
            updated_at=OLD,
        )
        case.add(DecisionRow, id=f"d{project}", project_id=project)
        case.add(
            ApprovalRequestRow, id=f"ap{project}", project_id=project, decision_id=f"d{project}"
        )
        case.add(ActivityRow, id=f"ac{project}", project_id=project)
        case.add(ArtifactRow, id=f"ar{project}", project_id=project)
        case.session(
            id=f"s{project}", project_id=project, handoff={"open_questions": [f"Q{project}"]}
        )
    result = case.overview.get_project_overview("a")
    for value in result.values():
        if isinstance(value, dict) and "items" in value:
            for item in value["items"]:
                if "project_id" in item:
                    assert item["project_id"] == "a"
    assert result["last_ai_work_session"]["id"] == "sa"
    assert [item["text"] for item in result["open_questions"]["items"]] == ["Qa"]


def test_context_and_change_limits_order_and_query_projection(case):
    case.session()
    case.add(TaskRow)
    case.add(ActivityRow)
    for i in range(21):
        name = f"{i:02}"
        case.add(ContextRow, id=name)
        case.add(WorkSessionContextItemRow, context_id=name)
        case.add(WorkSessionEntityChangeRow, id=name)
    statements = []

    def capture(connection, cursor, statement, parameters, context, many):
        statements.append(statement)

    event.listen(case.engine, "before_cursor_execute", capture)
    result = case.resume.get_resume_package("a")
    event.remove(case.engine, "before_cursor_execute", capture)
    selections = result["context_selections"]
    changes = result["changed"]["entity_changes"]
    assert selections["truncated"] and changes["truncated"]
    assert [item["context_id"] for item in selections["items"]] == [f"{i:02}" for i in range(20)]
    assert ids(changes) == [f"{i:02}" for i in range(20, 0, -1)]
    assert len(statements) <= 20
    assert all(
        "LIMIT" in statement for statement in statements if statement.lstrip().startswith("SELECT")
    )
    assert not any(
        "contexts.content" in statement or "activities.before_json" in statement
        for statement in statements
    )
    assert (
        sum("FROM contexts" in statement and " IN " in statement for statement in statements) == 1
    )


def test_overview_query_count_independent_of_rows(case):
    statements = []
    event.listen(
        case.engine, "before_cursor_execute", lambda c, cu, s, p, co, m: statements.append(s)
    )
    case.overview.get_project_overview("a")
    empty_count = len(statements)
    for i in range(30):
        case.add(TaskRow, id=str(i), due_at=STAMP)
    statements.clear()
    case.overview.get_project_overview("a")
    assert len(statements) == empty_count
    assert all("LIMIT" in statement for statement in statements if statement.startswith("SELECT"))


def test_real_read_snapshot_is_consistent_during_concurrent_write(case):
    case.add(TaskRow, title="Before")
    seen = False

    def mutate(connection, cursor, statement, parameters, context, many):
        nonlocal seen
        if not seen and statement.startswith("SELECT") and "FROM projects" in statement:
            seen = True
            with case.engine.begin() as other:
                other.execute(text("UPDATE tasks SET title='After' WHERE id='one'"))

    event.listen(case.engine, "after_cursor_execute", mutate)
    result = case.overview.get_project_overview("a")
    event.remove(case.engine, "after_cursor_execute", mutate)
    assert result["open_tasks"]["items"][0]["title"] == "Before"
    assert case.overview.get_project_overview("a")["open_tasks"]["items"][0]["title"] == "After"


def test_database_failure_is_internal_error(case):
    with case.engine.begin() as db:
        db.execute(text("DROP TABLE work_session_entity_changes"))
    case.session()
    with pytest.raises(InternalError):
        case.resume.get_resume_package("a")


@pytest.mark.parametrize("source", ["handoff_json", "resume_point_json"])
@pytest.mark.parametrize("timestamp", [None, "absent"])
def test_legacy_capture_uses_session_time_without_reading_clock_again(
    case, monkeypatch, source, timestamp
):
    point = {"position": "Old position", "state": "Old state"}
    if timestamp is None:
        point["captured_at"] = None
    value = {"schema_version": 1, "resume_point": point} if source == "handoff_json" else point
    case.session(**{source: json.dumps(value)})

    def unexpected_clock():
        raise AssertionError("Validator must not generate a new capture time on read")

    monkeypatch.setattr("app.domain.work_session.utc_now", unexpected_clock)
    result = case.resume.get_resume_package("a")
    assert result["resume_point"]["captured_at"] == STAMP
    assert case.calls == 1


@pytest.mark.parametrize("only", ["context", "change", "resume"])
def test_has_resume_information_independent_sources(case, only):
    case.session()
    if only == "context":
        case.add(ContextRow)
        case.add(WorkSessionContextItemRow)
    elif only == "change":
        case.add(TaskRow)
        case.add(ActivityRow)
        case.add(WorkSessionEntityChangeRow)
    else:
        with case.factory.begin() as db:
            db.get(WorkSessionRow, "one").resume_point_json = json.dumps(
                {"position": "Here", "state": "Waiting"}
            )
    assert case.resume.get_resume_package("a")["has_resume_information"]


@pytest.mark.parametrize(
    "model,field",
    [
        (TaskRow, "updated_at"),
        (GoalRow, "created_at"),
        (DecisionRow, "updated_at"),
        (ApprovalRequestRow, "created_at"),
        (ArtifactRow, "updated_at"),
        (ActivityRow, "created_at"),
        (WorkSessionRow, "updated_at"),
    ],
)
def test_malformed_source_timestamps_are_validation_errors(case, model, field):
    if model is ApprovalRequestRow:
        case.add(DecisionRow)
    case.add(model, **{field: "private-invalid-time"})
    with pytest.raises(ValidationError) as error:
        case.overview.get_project_overview("a")
    assert "private-invalid-time" not in str(error.value)


@pytest.mark.parametrize("status", ["SUPERSEDED", "REJECTED"])
def test_decision_reference_never_archived_in_handoff(case, status):
    case.add(DecisionRow, status=status)
    case.session(
        handoff={
            "resume_point": {
                "entity_type": "DECISION",
                "entity_id": "one",
                "position": {"summary": "Here"},
                "state": {"summary": "Waiting"},
            }
        }
    )
    result = case.resume.get_resume_package("a")
    assert result["resume_point"]["reference_status"] == "AVAILABLE"


def test_invalid_eleventh_session_is_outside_question_scope(case):
    for i in range(10):
        case.session(id=f"{i:02}")
    case.session(id="outside", updated_at=OLD, handoff_json="corrupted")
    result = case.overview.get_project_overview("a")
    assert result["open_questions"]["source_scope_truncated"]
    assert not result["open_questions"]["truncated"]


@pytest.mark.parametrize(
    "raw", ['{"schema_version":true}', '{"schema_version":1,"completed":["\\ud800"]}']
)
def test_invalid_json_scalar_encoding_and_version(case, raw):
    case.session(handoff_json=raw)
    with pytest.raises(ValidationError):
        case.resume.get_resume_package("a")


@pytest.mark.parametrize(
    "kind,model",
    [
        ("PROJECT", ProjectRow),
        ("GOAL", GoalRow),
        ("TASK", TaskRow),
        ("DECISION", DecisionRow),
        ("CONTEXT", ContextRow),
        ("NOTE", NoteRow),
        ("ARTIFACT", ArtifactRow),
    ],
)
def test_supported_resume_reference_types_and_foreign_project_rejection(case, kind, model):
    if model is not ProjectRow:
        case.add(model, id="entity")
        case.add(model, id="foreign", project_id="b")
    point = {
        "entity_type": kind,
        "entity_id": "a" if model is ProjectRow else "entity",
        "position": "Here",
        "state": "Waiting",
    }
    case.session(resume_point_json=json.dumps(point))
    assert case.resume.get_resume_package("a")["resume_point"]["reference_status"] == "AVAILABLE"
    point["entity_id"] = "b" if model is ProjectRow else "foreign"
    with case.factory.begin() as db:
        db.get(WorkSessionRow, "one").resume_point_json = json.dumps(point)
    with pytest.raises(ValidationError):
        case.resume.get_resume_package("a")


def test_read_only_no_dml_and_saved_payload_unchanged(case):
    case.session(
        handoff={"completed": ["Done"], "resume_point": {"position": "Here", "state": "Waiting"}}
    )
    statements = []
    with case.factory() as db:
        before = db.get(WorkSessionRow, "one").handoff_json
    event.listen(
        case.engine, "before_cursor_execute", lambda c, cu, s, p, co, m: statements.append(s)
    )
    case.overview.get_project_overview("a")
    case.resume.get_resume_package("a")
    assert not any(
        statement.lstrip().split()[0] in {"INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "DROP"}
        for statement in statements
    )
    with case.factory() as db:
        assert db.get(WorkSessionRow, "one").handoff_json == before


def test_no_previous_keeps_all_resume_collections_empty(case):
    case.add(DecisionRow)
    case.add(ApprovalRequestRow)
    result = case.resume.get_resume_package("a")
    assert result["completed"]["items"] == []
    assert result["changed"]["entity_changes"]["items"] == []
    assert all(value["items"] == [] for value in result["owner_judgement_needed"].values())


def test_oversized_saved_handoff_is_rejected(case):
    case.session(handoff_json=" " * (64 * 1024 * 6 + 1))
    with pytest.raises(ValidationError):
        case.resume.get_resume_package("a")


def test_predicate_columns_match_actual_migration(tmp_path):
    engine = create_sqlite_engine(tmp_path / "migrated.sqlite3")
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    config.set_main_option("script_location", str(Path(__file__).parents[1] / "migrations"))
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        schema = inspect(connection)
        for table in Base.metadata.sorted_tables:
            assert set(table.columns.keys()) == {
                column["name"] for column in schema.get_columns(table.name)
            }
        assert "archived_at" not in {column["name"] for column in schema.get_columns("decisions")}
        assert (
            connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            == "0011"
        )
    instance = Case(engine)
    instance.add(DecisionRow, status="REJECTED")
    assert ids(instance.overview.get_project_overview("a")["recent_decisions"]) == ["one"]
    engine.dispose()
