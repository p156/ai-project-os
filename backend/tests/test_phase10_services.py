import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import UTC, date, datetime, timedelta
from threading import Barrier, Event
from uuid import uuid4

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from test_project_read_models import Case

from app.application.handoff_storage import revision
from app.application.owner_review import OwnerReviewService
from app.application.today import TodayService
from app.application.work_sessions import WorkSessionService
from app.domain.common import (
    ConflictError,
    InternalError,
    InvalidStateError,
    NotFoundError,
    ValidationError,
)
from app.infrastructure.db import create_sqlite_engine
from app.infrastructure.models import (
    ActivityRow,
    ApprovalRequestRow,
    Base,
    DecisionRow,
    TaskRow,
    WorkSessionRow,
)
from app.infrastructure.write_conflicts import sqlite_conflicts

NOW = datetime(2026, 10, 15, tzinfo=UTC)
DAY = NOW.date()
STATES = ["SELECTED", "DEFERRED", "HELD", "REMOVED"]
DECISIONS = ["PENDING", "DEFERRED", "ACCEPTED", "MODIFIED", "REJECTED"]


@pytest.fixture
def case(tmp_path):
    engine = create_sqlite_engine(tmp_path / "services.sqlite3")
    Base.metadata.create_all(engine)
    c = Case(engine)
    # Reuse the existing read-model fixture, with production-shaped UUID identifiers.
    c.a, c.b, c.tid, c.sid = (str(uuid4()) for _ in range(4))
    from app.infrastructure.models import ProjectRow

    c.add(ProjectRow, id=c.a)
    c.add(ProjectRow, id=c.b)
    c.add(TaskRow, id=c.tid, project_id=c.a, updated_at=NOW.isoformat())
    c.raw = {
        "schema_version": 1,
        "completed": ["保存"],
        "next_action": "reference only",
        "resume_point": {"position": "legacy position", "state": "legacy state"},
        "proposed_actions": [
            {"action_id": "a/日本? #", "proposal": "original"},
            {"action_id": "other", "proposal": "untouched"},
        ],
    }
    c.add(
        WorkSessionRow,
        id=c.sid,
        project_id=c.a,
        handoff_json=json.dumps(c.raw),
        resume_point_json='{"legacy":"unchanged"}',
        operation_id="operation",
    )
    c.calls = 0

    def clock():
        c.calls += 1
        return NOW

    c.today = TodayService(c.factory, clock=clock)
    c.review = OwnerReviewService(c.factory, clock=clock)
    c.work = WorkSessionService(c.factory)
    yield c
    engine.dispose()


def snapshot(c):
    with c.engine.connect() as db:
        return {
            table.name: db.execute(text(f'SELECT * FROM "{table.name}" ORDER BY 1')).all()
            for table in Base.metadata.sorted_tables
        }


def task_update(c, **values):
    with c.factory.begin() as db:
        row = db.get(TaskRow, c.tid)
        for key, value in values.items():
            setattr(row, key, value)


def handoff_update(c, raw):
    with c.factory.begin() as db:
        db.get(WorkSessionRow, c.sid).handoff_json = (
            raw if isinstance(raw, str) else json.dumps(raw)
        )


def write(c, state="SELECTED", rev=0, **fields):
    return c.today.write(
        c.a,
        DAY,
        c.tid,
        {
            "state": state,
            "expected_revision": rev,
            "expected_task_updated_at": NOW.isoformat(),
            **fields,
        },
    )


def decide(c, decision="ACCEPTED", **fields):
    payload = {
        "action_id": "a/日本? #",
        "decision": decision,
        "expected_handoff_revision": c.review.read(c.a, c.sid)["handoff_revision"],
        **fields,
    }
    return c.review.decide(c.a, c.sid, payload)


@pytest.mark.parametrize("current", [None, *STATES])
@pytest.mark.parametrize("target", STATES)
def test_today_transition_matrix(case, current, target):
    c = case
    rev = 0
    if current:
        rev = write(c)["revision"]
        if current != "SELECTED":
            rev = write(c, current, rev)["revision"]
    before = snapshot(c)
    if current is None and target != "SELECTED":
        with pytest.raises(InvalidStateError):
            write(c, target, rev)
        assert snapshot(c) == before
        return
    result = write(c, target, rev)
    after = snapshot(c)
    assert result["changed"] == (current != target)
    assert result["revision"] == rev + (current != target)
    for table in before.keys() - {"activities", "today_task_selections"}:
        assert before[table] == after[table]
    if current == target:
        assert before == after and result["activity_id"] is None
    else:
        assert len(after["activities"]) == len(before["activities"]) + 1
        with c.factory() as db:
            audit = db.get(ActivityRow, result["activity_id"])
            assert audit.actor_type == "OWNER" and audit.user_approved is None


@pytest.mark.parametrize(
    "status,archived", [("COMPLETED", None), ("CANCELLED", None), ("TODO", NOW.isoformat())]
)
@pytest.mark.parametrize("target", STATES)
@pytest.mark.parametrize("existing", [False, True])
def test_terminal_and_archive_removal(case, status, archived, target, existing):
    c = case
    if existing:
        write(c)
    task_update(
        c, status=status, archived_at=archived, updated_at=(NOW + timedelta(hours=1)).isoformat()
    )
    before = snapshot(c)
    payload = {"state": target, "expected_revision": int(existing)}
    if existing and target == "REMOVED":
        result = c.today.write(c.a, DAY, c.tid, payload)
        assert result["revision"] == 2
        again = c.today.write(c.a, DAY, c.tid, {**payload, "expected_revision": 2})
        assert not again["changed"]
    else:
        with pytest.raises(InvalidStateError):
            c.today.write(c.a, DAY, c.tid, payload)
        assert snapshot(c) == before


@pytest.mark.parametrize("current", DECISIONS)
@pytest.mark.parametrize("target", DECISIONS)
def test_owner_transition_matrix(case, current, target):
    c = case
    raw = deepcopy(c.raw)
    item = raw["proposed_actions"][0]
    item["owner_decision"] = current
    if current == "MODIFIED":
        item["owner_modified_value"] = "修正"
    handoff_update(c, raw)
    before = snapshot(c)
    if target == "PENDING":
        error = ValidationError
    elif current in {"ACCEPTED", "MODIFIED", "REJECTED"} and current != target:
        error = InvalidStateError
    else:
        error = None
    fields = {"modified_value": "修正"} if target == "MODIFIED" else {}
    if error:
        with pytest.raises(error):
            decide(c, target, **fields)
        assert snapshot(c) == before
        return
    result = decide(c, target, **fields)
    after = snapshot(c)
    assert result["changed"] == (current != target)
    for table in before.keys() - {"activities", "work_sessions"}:
        assert before[table] == after[table]
    with c.factory() as db:
        row = db.get(WorkSessionRow, c.sid)
        saved = json.loads(row.handoff_json)
    expected = deepcopy(raw)
    if current != target:
        expected["proposed_actions"][0].update(
            owner_decision=target,
            owner_modified_value=fields.get("modified_value"),
            decision_history=[{"status": target, "decided_at": NOW.isoformat()}],
        )
    else:
        assert snapshot(c) == before and result["activity_id"] is None
    assert saved == expected
    # All Session columns, including ordering/freshness columns, stay bit-for-bit unchanged.
    columns = list(WorkSessionRow.__table__.columns.keys())
    old = dict(zip(columns, before["work_sessions"][0], strict=True))
    new = dict(zip(columns, after["work_sessions"][0], strict=True))
    assert {k: v for k, v in old.items() if k != "handoff_json"} == {
        k: v for k, v in new.items() if k != "handoff_json"
    }


@pytest.mark.parametrize("status", ["ACTIVE", "COMPLETED", "FAILED", "ABANDONED"])
def test_all_ai_session_states_and_no_formal_side_effect(case, status):
    c = case
    did, aid = str(uuid4()), str(uuid4())
    c.add(DecisionRow, id=did, project_id=c.a)
    c.add(ApprovalRequestRow, id=aid, project_id=c.a, decision_id=did)
    with c.factory.begin() as db:
        row = db.get(WorkSessionRow, c.sid)
        row.status = status
        row.completed_at = NOW.isoformat() if status != "ACTIVE" else None
    before = snapshot(c)
    result = decide(c)
    after = snapshot(c)
    assert result["action"]["proposal"] == "original"
    for table in before.keys() - {"work_sessions", "activities"}:
        assert before[table] == after[table]
    assert c.review.read(c.a, c.sid)["session"]["status"] == status


@pytest.mark.parametrize("value", [True, False, "0", "1", 1.0, -1, None, [], {}])
def test_strict_today_revision(case, value):
    before = snapshot(case)
    with pytest.raises(ValidationError):
        write(case, rev=value)
    assert snapshot(case) == before


@pytest.mark.parametrize(
    "fields",
    [
        {"actor": "OWNER"},
        {"proposal": "forged"},
        {"history": []},
        {"decided_at": "now"},
        {"state": "COMPLETED"},
        {"timezone": "Bad/Zone"},
        {"expected_task_updated_at": None},
    ],
)
def test_today_strict_fields(case, fields):
    before = snapshot(case)
    with pytest.raises(ValidationError):
        write(case, **fields)
    assert snapshot(case) == before


@pytest.mark.parametrize(
    "fields",
    [
        {"actor_type": "OWNER"},
        {"proposal": "forged"},
        {"decision_history": []},
        {"status": "ACTIVE"},
        {"modified_value": "not MODIFIED"},
        {"expected_handoff_revision": 1},
        {"expected_handoff_revision": ""},
        {"expected_handoff_revision": None},
        {"expected_handoff_revision": True},
        {"expected_handoff_revision": "v1:bad"},
        {"action_id": " "},
        {"action_id": "x" * 65},
    ],
)
def test_owner_strict_fields(case, fields):
    before = snapshot(case)
    with pytest.raises(ValidationError):
        decide(case, **fields)
    assert snapshot(case) == before


@pytest.mark.parametrize("modified", ["", " ", "x" * 1001, 123, None])
def test_modified_rejects_invalid(case, modified):
    before = snapshot(case)
    with pytest.raises(ValidationError):
        decide(case, "MODIFIED", modified_value=modified)
    assert snapshot(case) == before


def test_cas_precedes_noop_and_task_timestamp_always_checked(case):
    c = case
    write(c)
    before = snapshot(c)
    with pytest.raises(ConflictError):
        write(c, rev=0)
    task_update(c, updated_at=(NOW + timedelta(microseconds=1)).isoformat())
    changed_task = snapshot(c)
    with pytest.raises(ConflictError):
        write(c, rev=1)
    with pytest.raises(ValidationError):
        c.today.write(c.a, DAY, c.tid, {"state": "SELECTED", "expected_revision": 1})
    assert snapshot(c) == changed_task
    old = c.review.read(c.a, c.sid)["handoff_revision"]
    decide(c)
    after = snapshot(c)
    with pytest.raises(ConflictError):
        decide(c, expected_handoff_revision=old)
    assert snapshot(c) == after
    assert before["today_task_selections"] == after["today_task_selections"]


def test_day_rollover_after_lock_and_single_clock(case):
    c = case
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(c.engine, "before_cursor_execute", capture)

    def clock():
        assert statements[0] == "BEGIN IMMEDIATE"
        c.calls += 1
        return datetime(2026, 10, 15, 15, tzinfo=UTC)

    c.today.clock = clock
    before = snapshot(c)
    statements.clear()
    with pytest.raises(ConflictError):
        write(c)
    assert c.calls == 1 and snapshot(c) == before


def test_read_bounded_saved_independent_stale_and_readonly(case):
    c = case
    for _n in range(21):
        c.add(
            TaskRow,
            id=str(uuid4()),
            project_id=c.a,
            priority=1,
            updated_at=(NOW - timedelta(hours=168)).isoformat(),
            status="BLOCKED",
        )
    write(c)
    task_update(c, status="COMPLETED", completed_at=NOW.isoformat())
    before = snapshot(c)
    calls = c.calls
    result = c.today.read(c.a, DAY)
    review = c.review.read(c.a, c.sid)
    assert c.calls == calls + 2
    assert result["truncated"] and len(result["candidates"]) == 20
    assert all(item["task"]["stale"] and item["task"]["blocked"] for item in result["candidates"])
    assert result["saved"][0]["task"]["completed_at"] == NOW.isoformat()
    assert len(review["proposed_actions"]) == 2
    assert c.today.read(c.a, DAY + timedelta(days=1))["saved"] == []
    assert c.today.read(c.a, DAY, timezone="UTC")["saved"] == []
    assert snapshot(c) == before


@pytest.mark.parametrize("service", ["today", "owner"])
def test_real_activity_flush_failure_rolls_back(case, service):
    c = case
    before = snapshot(c)

    def fail(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO activities"):
            raise RuntimeError("Activity flush failed")

    event.listen(c.engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError, match="Activity flush failed"):
            write(c) if service == "today" else decide(c)
    finally:
        event.remove(c.engine, "before_cursor_execute", fail)
    assert snapshot(c) == before


@pytest.mark.parametrize(
    "raw",
    [
        '{"schema_version":1,"schema_version":1}',
        '{"schema_version":NaN}',
        "{",
        '{"schema_version":1,"proposed_actions":[{"action_id":"a","proposal":"x","extra":1}]}',
    ],
)
def test_corrupt_saved_json_stops_all_handoff_paths(case, raw):
    c = case
    handoff_update(c, raw)
    before = snapshot(c)
    with pytest.raises(ValidationError):
        c.review.read(c.a, c.sid)
    with pytest.raises(ValidationError):
        c.work.record_handoff(c.sid, {"schema_version": 1})
    with pytest.raises(ValidationError):
        c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff={"schema_version": 1})
    assert snapshot(c) == before


@pytest.mark.parametrize("count", [19, 20])
def test_history_twenty_boundary(case, count):
    c = case
    raw = deepcopy(c.raw)
    raw["proposed_actions"][0]["decision_history"] = [{"status": "DEFERRED"}] * count
    handoff_update(c, raw)
    before = snapshot(c)
    if count == 19:
        assert len(decide(c)["action"]["decision_history"]) == 20
    else:
        with pytest.raises(ValidationError):
            decide(c)
        assert snapshot(c) == before


@pytest.mark.parametrize("length", [65536, 65537])
@pytest.mark.parametrize("raw_timestamp", [False, True])
def test_actual_saved_utf8_boundary(case, length, raw_timestamp):
    c = case
    from app.domain.work_session import validate_handoff

    raw = validate_handoff(deepcopy(c.raw))
    if raw_timestamp:
        raw["proposed_actions"][0]["decision_history"] = [
            {"status": "DEFERRED", "decided_at": "2026-10-15T00:00:00." + "0" * 200 + "+09:00"}
        ]
    # Fill valid bounded Handoff sections; use multibyte text to test bytes, not characters.
    for field in ("completed", "changed", "blocked", "decision_needed"):
        raw[field] = ["あ" * 500] * 10
    predicted = deepcopy(raw)
    predicted["proposed_actions"][0].update(
        owner_decision="MODIFIED",
        owner_modified_value="m" * 1000,
        decision_history=[
            *raw["proposed_actions"][0]["decision_history"],
            {"status": "MODIFIED", "decided_at": NOW.isoformat()},
        ],
    )
    base = len(json.dumps(predicted, ensure_ascii=False, separators=(",", ":")).encode())
    # Additional bounded strings supply exact ASCII padding up to the target.
    padding = length - base
    raw["open_questions"] = []
    while padding > 0:
        overhead = 19 if not raw["open_questions"] else 3
        # Account for absent field name on first insertion below using final size calculation.
        raw["open_questions"].append("x" * min(1000, max(1, padding - overhead)))
        predicted["open_questions"] = raw["open_questions"]
        padding = length - len(
            json.dumps(predicted, ensure_ascii=False, separators=(",", ":")).encode()
        )
        if padding < 0:
            raw["open_questions"][-1] = raw["open_questions"][-1][:padding]
            padding = 0
    predicted["open_questions"] = raw["open_questions"]
    assert len(json.dumps(predicted, ensure_ascii=False, separators=(",", ":")).encode()) == length
    handoff_update(c, raw)
    before = snapshot(c)
    if length == 65536:
        decide(c, "MODIFIED", modified_value="m" * 1000)
        with c.factory() as db:
            assert len(db.get(WorkSessionRow, c.sid).handoff_json.encode()) == length
    else:
        if raw_timestamp:
            # Canonical validation passes; the independent saved-byte guard must reject.
            validate_handoff(predicted)
        with pytest.raises(ValidationError, match="Saved Handoff" if raw_timestamp else "handoff"):
            decide(c, "MODIFIED", modified_value="m" * 1000)
        assert snapshot(c) == before


@pytest.mark.parametrize("legacy", [False, True])
def test_all_full_writers_protect_owner_and_allow_compatible_updates(case, legacy):
    c = case
    stale = deepcopy(c.raw)
    decide(c, "DEFERRED")
    before = snapshot(c)

    def send(value):
        if legacy:
            return c.work.record_handoff(c.sid, value)
        return c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff=value)

    with pytest.raises(ValidationError):
        send(stale)
    assert snapshot(c) == before
    with c.factory() as db:
        fresh = json.loads(db.get(WorkSessionRow, c.sid).handoff_json)
    owner = deepcopy(fresh["proposed_actions"][0])
    fresh["next_action"] = "AI continuation"
    fresh["proposed_actions"].append({"action_id": "new", "proposal": "new proposal"})
    send(fresh)
    with c.factory() as db:
        assert (
            json.loads(db.get(WorkSessionRow, c.sid).handoff_json)["proposed_actions"][0] == owner
        )


def test_owner_owner_independent_connections(case):
    c = case
    token = c.review.read(c.a, c.sid)["handoff_revision"]
    barrier = Barrier(2)

    def writer(decision):
        barrier.wait(timeout=10)
        try:
            return c.review.decide(
                c.a,
                c.sid,
                {
                    "action_id": "a/日本? #",
                    "decision": decision,
                    "expected_handoff_revision": token,
                },
            )["changed"]
        except ConflictError:
            return "conflict"

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(writer, ["ACCEPTED", "REJECTED"]))
    assert results.count(True) == 1 and results.count("conflict") == 1
    with c.factory() as db:
        assert len(db.scalars(select(ActivityRow)).all()) == 1


@pytest.mark.parametrize("ai_first", [True, False])
@pytest.mark.parametrize("legacy", [True, False])
def test_ai_owner_both_orders_independent_connections(case, ai_first, legacy):
    c = case
    token = c.review.read(c.a, c.sid)["handoff_revision"]
    stale = deepcopy(c.raw)
    stale["next_action"] = "AI first"
    ready, release = Event(), Event()
    first_thread = None

    def capture(conn, cursor, statement, parameters, context, executemany):
        if statement == "BEGIN IMMEDIATE":
            from threading import get_ident

            if first_thread == get_ident():
                ready.set()
                assert release.wait(10)

    event.listen(c.engine, "after_cursor_execute", capture)

    def ai():
        if legacy:
            c.work.record_handoff(c.sid, stale)
        else:
            c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff=stale)

    def owner():
        c.review.decide(
            c.a,
            c.sid,
            {"action_id": "a/日本? #", "decision": "ACCEPTED", "expected_handoff_revision": token},
        )

    def first():
        nonlocal first_thread
        from threading import get_ident

        first_thread = get_ident()
        (ai if ai_first else owner)()

    try:
        with ThreadPoolExecutor(2) as pool:
            lead = pool.submit(first)
            assert ready.wait(10)
            follow = pool.submit(owner if ai_first else ai)
            release.set()
            lead.result(10)
            with pytest.raises(ConflictError if ai_first else ValidationError):
                follow.result(10)
    finally:
        event.remove(c.engine, "after_cursor_execute", capture)
    if ai_first:
        decide(c)
    assert c.review.read(c.a, c.sid)["proposed_actions"][0]["owner_decision"] == "ACCEPTED"


@pytest.mark.parametrize(
    "code",
    [
        sqlite3.SQLITE_BUSY,
        sqlite3.SQLITE_BUSY_SNAPSHOT,
        sqlite3.SQLITE_BUSY_RECOVERY,
        sqlite3.SQLITE_BUSY_TIMEOUT,
        sqlite3.SQLITE_LOCKED,
        sqlite3.SQLITE_IOERR,
    ],
)
def test_only_known_busy_codes_translate(code):
    original = sqlite3.OperationalError("private database details")
    original.sqlite_errorcode = code
    error = OperationalError("private SQL", {}, original)
    with pytest.raises(ConflictError if code in {5, 261, 517, 773} else InternalError) as caught:
        with sqlite_conflicts():
            raise error
    assert "private" not in str(caught.value)


def test_raw_revision_differs_on_equivalent_json(case):
    c = case
    old = c.review.read(c.a, c.sid)["handoff_revision"]
    encoded = json.dumps(c.raw, ensure_ascii=False, separators=(",", ":"))
    handoff_update(c, encoded)
    assert revision(encoded) != old
    before = snapshot(c)
    with pytest.raises(ConflictError):
        decide(c, expected_handoff_revision=old)
    assert snapshot(c) == before


@pytest.mark.parametrize(
    "problem",
    [
        "foreign_task",
        "missing_task",
        "foreign_session",
        "missing_session",
        "OWNER",
        "SYSTEM",
        "missing_action",
        "foreign_reference",
        "missing_reference",
    ],
)
def test_project_actor_and_reference_boundaries(case, problem):
    c = case
    if problem == "foreign_task":
        task_update(c, project_id=c.b)
    if problem in {"OWNER", "SYSTEM", "foreign_session"}:
        with c.factory.begin() as db:
            row = db.get(WorkSessionRow, c.sid)
            if problem == "foreign_session":
                row.project_id = c.b
            else:
                row.actor_type = problem
    if problem.endswith("reference"):
        raw = deepcopy(c.raw)
        identifier = str(uuid4())
        if problem == "foreign_reference":
            c.add(TaskRow, id=identifier, project_id=c.b)
        raw["completed"] = [{"entity_type": "TASK", "entity_id": identifier}]
        handoff_update(c, raw)
    before = snapshot(c)
    error = (
        NotFoundError
        if problem.startswith("missing_") and problem != "missing_reference"
        else ValidationError
    )
    with pytest.raises(error):
        if problem.endswith("task"):
            c.today.write(
                c.a,
                DAY,
                str(uuid4()) if problem == "missing_task" else c.tid,
                {
                    "state": "SELECTED",
                    "expected_revision": 0,
                    "expected_task_updated_at": NOW.isoformat(),
                },
            )
        elif problem == "missing_session":
            c.review.read(c.a, uuid4())
        elif problem == "missing_action":
            decide(c, action_id="absent")
        else:
            c.review.read(c.a, c.sid)
    assert snapshot(c) == before


def test_today_service_twentieth_concurrent_and_no_slot_recovery(case):
    c = case
    ids = [c.tid]
    for _ in range(20):
        identifier = str(uuid4())
        ids.append(identifier)
        c.add(TaskRow, id=identifier, project_id=c.a, updated_at=NOW.isoformat())

    def put(identifier, state="SELECTED", rev=0):
        return c.today.write(
            c.a,
            DAY,
            identifier,
            {"state": state, "expected_revision": rev, "expected_task_updated_at": NOW.isoformat()},
        )

    for identifier in ids[:19]:
        put(identifier)
    barrier = Barrier(2)

    def writer(identifier):
        barrier.wait(10)
        try:
            return put(identifier)["changed"]
        except ConflictError:
            return "limit"

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(writer, ids[19:]))
    assert results.count(True) == 1 and results.count("limit") == 1
    put(c.tid, "REMOVED", 1)
    saved = c.today.read(c.a, DAY)["saved"]
    assert len(saved) == 20
    missing = next(
        identifier for identifier in ids if identifier not in {row["task_id"] for row in saved}
    )
    before = snapshot(c)
    with pytest.raises(ConflictError):
        put(missing)
    assert snapshot(c) == before


@pytest.mark.parametrize("path", ["today", "owner", "legacy", "ai"])
def test_real_busy_is_conflict_no_retry_and_releases_connection(case, path):
    c = case
    token = c.review.read(c.a, c.sid)["handoff_revision"]
    before = snapshot(c)
    attempts = []

    def timeout(connection, _):
        connection.execute("PRAGMA busy_timeout=1")

    def count(conn, cursor, statement, parameters, context, executemany):
        if statement == "BEGIN IMMEDIATE":
            attempts.append(statement)

    with c.engine.connect() as holder:
        holder.exec_driver_sql("BEGIN IMMEDIATE")
        event.listen(c.engine, "connect", timeout)
        event.listen(c.engine, "before_cursor_execute", count)
        try:
            with pytest.raises(ConflictError):
                if path == "today":
                    write(c)
                elif path == "owner":
                    c.review.decide(
                        c.a,
                        c.sid,
                        {
                            "action_id": "a/日本? #",
                            "decision": "ACCEPTED",
                            "expected_handoff_revision": token,
                        },
                    )
                elif path == "legacy":
                    c.work.record_handoff(c.sid, c.raw)
                else:
                    c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff=c.raw)
        finally:
            event.remove(c.engine, "connect", timeout)
            event.remove(c.engine, "before_cursor_execute", count)
        holder.rollback()
    assert len(attempts) == 1 and snapshot(c) == before
    decide(c)


@pytest.mark.parametrize(
    "day,now",
    [
        (date(2026, 3, 8), datetime(2026, 3, 8, 7, tzinfo=UTC)),
        (date(2026, 11, 1), datetime(2026, 11, 1, 6, tzinfo=UTC)),
    ],
)
def test_service_uses_validated_plan_timezone_during_dst(case, day, now):
    c = case
    c.today.clock = lambda: now
    result = c.today.write(
        c.a,
        day,
        c.tid,
        {
            "timezone": "America/New_York",
            "state": "SELECTED",
            "expected_revision": 0,
            "expected_task_updated_at": NOW.isoformat(),
        },
    )
    assert result["selection"]["timezone"] == "America/New_York"
    assert c.today.read(c.a, day, timezone="Asia/Tokyo")["saved"] == []
    assert len(c.today.read(c.a, day, timezone="America/New_York")["saved"]) == 1


@pytest.mark.parametrize("bad_date", ["20261015", "2026-02-30", "9999-12-31", None, True])
def test_strict_plan_dates(case, bad_date):
    before = snapshot(case)
    with pytest.raises(ValidationError):
        case.today.read(case.a, bad_date)
    assert snapshot(case) == before


def test_new_services_obey_existing_db_lease(tmp_path):
    root = tmp_path / "app-root"
    engine = create_sqlite_engine(root / "data" / "project-os.sqlite3")
    Base.metadata.create_all(engine)
    c = Case(engine)
    from app.infrastructure.models import ProjectRow

    c.a, c.sid = str(uuid4()), str(uuid4())
    c.add(ProjectRow, id=c.a)
    c.add(WorkSessionRow, id=c.sid, project_id=c.a, handoff_json='{"schema_version":1}')
    today_service = TodayService(c.factory, clock=lambda: NOW)
    review_service = OwnerReviewService(c.factory, clock=lambda: NOW)
    lease_dir = root / "runtime" / "data-leases"

    def check_clock():
        assert list(lease_dir.glob("*")), "DB lease must cover read/write work"
        return NOW

    today_service.clock = review_service.clock = check_clock
    today_service.read(c.a, DAY)
    review_service.read(c.a, c.sid)
    assert not list(lease_dir.glob("*"))
    marker = root / "runtime" / "restore-state.json"
    marker.write_text('{"state":"RESTORING"}')
    try:
        with pytest.raises(ConflictError):
            today_service.read(c.a, DAY)
        with pytest.raises(ConflictError):
            review_service.read(c.a, c.sid)
        with pytest.raises(ConflictError):
            today_service.write(c.a, DAY, uuid4(), {"state": "SELECTED", "expected_revision": 0})
        with pytest.raises(ConflictError):
            review_service.decide(
                c.a,
                c.sid,
                {
                    "action_id": "a",
                    "decision": "ACCEPTED",
                    "expected_handoff_revision": revision('{"schema_version":1}'),
                },
            )
    finally:
        marker.unlink()
        engine.dispose()


@pytest.mark.parametrize("legacy", [True, False])
@pytest.mark.parametrize("change", ["forge", "remove", "proposal"])
def test_full_writers_reject_forged_authority_and_proposal_changes(case, legacy, change):
    c = case
    raw = deepcopy(c.raw)
    if change == "forge":
        raw["proposed_actions"][0]["owner_decision"] = "ACCEPTED"
    elif change == "remove":
        raw["proposed_actions"].pop(0)
    else:
        raw["proposed_actions"][0]["proposal"] = "replacement"
    before = snapshot(c)
    with pytest.raises(ValidationError):
        if legacy:
            c.work.record_handoff(c.sid, raw)
        else:
            c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff=raw)
    assert snapshot(c) == before


def test_final_modified_value_is_irreversible(case):
    c = case
    decide(c, "MODIFIED", modified_value="first")
    before = snapshot(c)
    with pytest.raises(InvalidStateError):
        decide(c, "MODIFIED", modified_value="different")
    assert snapshot(c) == before


def test_raw_cas_predicate_and_miss_rollback(case):
    c = case
    token = c.review.read(c.a, c.sid)["handoff_revision"]
    before = snapshot(c)
    seen = []

    def miss(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE work_sessions"):
            assert "work_sessions.handoff_json =" in statement.split("WHERE")[1]
            assert statement.split(" SET ")[1].split(" WHERE ")[0] == "handoff_json=?"
            seen.append(statement)
            return statement + " AND 0", parameters
        return statement, parameters

    event.listen(c.engine, "before_cursor_execute", miss, retval=True)
    try:
        with pytest.raises(ConflictError):
            c.review.decide(
                c.a,
                c.sid,
                {
                    "action_id": "a/日本? #",
                    "decision": "ACCEPTED",
                    "expected_handoff_revision": token,
                },
            )
    finally:
        event.remove(c.engine, "before_cursor_execute", miss)
    assert len(seen) == 1 and snapshot(c) == before


@pytest.mark.parametrize("first", ["ACCEPTED", "REJECTED"])
def test_owner_owner_both_orders_preserve_first_decision(case, first):
    c = case
    token = c.review.read(c.a, c.sid)["handoff_revision"]
    ready, release = Event(), Event()
    thread_id = None

    def pause(conn, cursor, statement, parameters, context, executemany):
        from threading import get_ident

        if statement == "BEGIN IMMEDIATE" and thread_id == get_ident():
            ready.set()
            assert release.wait(10)

    def put(decision):
        c.review.decide(
            c.a,
            c.sid,
            {"action_id": "a/日本? #", "decision": decision, "expected_handoff_revision": token},
        )

    def lead():
        nonlocal thread_id
        from threading import get_ident

        thread_id = get_ident()
        put(first)

    event.listen(c.engine, "after_cursor_execute", pause)
    try:
        with ThreadPoolExecutor(2) as pool:
            a = pool.submit(lead)
            assert ready.wait(10)
            b = pool.submit(put, "REJECTED" if first == "ACCEPTED" else "ACCEPTED")
            release.set()
            a.result(10)
            with pytest.raises(ConflictError):
                b.result(10)
    finally:
        event.remove(c.engine, "after_cursor_execute", pause)
    assert c.review.read(c.a, c.sid)["proposed_actions"][0]["owner_decision"] == first


def test_other_action_and_project_are_independent(case):
    c = case
    other_session = str(uuid4())
    c.add(WorkSessionRow, id=other_session, project_id=c.b, handoff_json=json.dumps(c.raw))
    foreign = c.review.read(c.b, other_session)
    first = decide(c, "DEFERRED")
    c.review.decide(
        c.a,
        c.sid,
        {
            "action_id": "other",
            "decision": "REJECTED",
            "expected_handoff_revision": first["handoff_revision"],
        },
    )
    actions = c.review.read(c.a, c.sid)["proposed_actions"]
    assert actions[0]["owner_decision"] == "DEFERRED" and actions[1]["owner_decision"] == "REJECTED"
    assert c.review.read(c.b, other_session)["proposed_actions"] == foreign["proposed_actions"]


@pytest.mark.parametrize("empty", [None, []])
def test_legacy_empty_proposals_keep_read_and_full_writer_compatibility(case, empty):
    c = case
    handoff_update(c, {"schema_version": 1, "proposed_actions": empty})
    before = snapshot(c)
    assert c.review.read(c.a, c.sid)["proposed_actions"] == []
    with pytest.raises(NotFoundError):
        decide(c)
    assert snapshot(c) == before
    c.work.record_handoff(c.sid, {"schema_version": 1, "next_action": "continued"})
    assert json.loads(c.work.get_session(c.sid).handoff_json)["next_action"] == "continued"
    handoff_update(c, {"schema_version": 1, "proposed_actions": empty})
    c.work.record_ai_action(c.a, "HANDOFF", session_id=c.sid, handoff={"schema_version": 1})
    assert c.review.read(c.a, c.sid)["proposed_actions"] == []


@pytest.mark.parametrize("stage", ["read", "audit", "commit"])
@pytest.mark.parametrize("service", ["today", "owner"])
def test_database_failures_are_safe_and_atomic(case, stage, service):
    c = case
    before = snapshot(c)
    token = c.review.read(c.a, c.sid)["handoff_revision"]

    def error():
        original = sqlite3.OperationalError("private storage path")
        original.sqlite_errorcode = sqlite3.SQLITE_IOERR
        return OperationalError("private SQL", {"private": "value"}, original)

    def statement(conn, cursor, sql, parameters, context, executemany):
        if (stage == "read" and sql.startswith("SELECT")) or (
            stage == "audit" and sql.startswith("INSERT INTO activities")
        ):
            raise error()

    def commit(conn):
        raise error()

    event.listen(c.engine, "before_cursor_execute", statement)
    if stage == "commit":
        event.listen(c.engine, "commit", commit)
    try:
        with pytest.raises(InternalError) as caught:
            if service == "today":
                write(c)
            else:
                c.review.decide(
                    c.a,
                    c.sid,
                    {
                        "action_id": "a/日本? #",
                        "decision": "ACCEPTED",
                        "expected_handoff_revision": token,
                    },
                )
        assert "private" not in str(caught.value)
    finally:
        event.remove(c.engine, "before_cursor_execute", statement)
        if stage == "commit":
            event.remove(c.engine, "commit", commit)
    assert snapshot(c) == before


@pytest.mark.parametrize("service", ["today", "owner"])
def test_read_database_failure_is_safe(case, service):
    c = case
    before = snapshot(c)

    def fail(conn, cursor, sql, parameters, context, executemany):
        if sql.startswith("SELECT"):
            raise SQLAlchemyError("private read details")

    event.listen(c.engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(InternalError) as caught:
            c.today.read(c.a, DAY) if service == "today" else c.review.read(c.a, c.sid)
        assert "private" not in str(caught.value)
    finally:
        event.remove(c.engine, "before_cursor_execute", fail)
    assert snapshot(c) == before


@pytest.mark.parametrize(
    "error",
    [
        SQLAlchemyError("private details"),
        IntegrityError("private SQL", {}, sqlite3.IntegrityError("private constraint")),
    ],
)
def test_nonoperational_database_errors_are_internal(error):
    with pytest.raises(InternalError) as caught:
        with sqlite_conflicts():
            raise error
    assert "private" not in str(caught.value)
