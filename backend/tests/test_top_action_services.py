from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from test_phase10_services import DAY, NOW, snapshot
from test_phase10_services import case as case

from app.application.top_action import TopActionService
from app.domain.common import ConflictError, InternalError, NotFoundError, ValidationError
from app.infrastructure.models import TaskRow, TodayTaskSelectionRow
from app.infrastructure.today import TodayRepository


@pytest.fixture
def top(case):
    case.top = TopActionService(case.factory, clock=case.today.clock)
    track_connections(case)
    return case


def track_connections(c):
    c.open_connections = set()
    event.listen(
        c.engine,
        "checkout",
        lambda connection, record, proxy: c.open_connections.add(id(connection)),
    )
    event.listen(
        c.engine, "checkin", lambda connection, record: c.open_connections.discard(id(connection))
    )


def save(c, *, task_id=None, state="SELECTED", stamp=None, selection_id=None, **task):
    task_id = task_id or str(uuid4())
    if task_id != c.tid:
        c.add(TaskRow, id=task_id, project_id=c.a, updated_at=NOW.isoformat(), **task)
    with c.factory.begin() as db:
        db.add(
            TodayTaskSelectionRow(
                id=selection_id or str(uuid4()),
                project_id=c.a,
                task_id=task_id,
                plan_date=str(DAY),
                timezone="Asia/Tokyo",
                state=state,
                revision=1,
                created_at=(stamp or NOW).isoformat(),
                updated_at=NOW.isoformat(),
            )
        )
    return task_id


def corrupt(c, sql, parameters=()):
    # Only this test's isolated synthetic DB bypasses constraints. Never repair it.
    raw = c.engine.raw_connection()
    try:
        raw.execute("PRAGMA foreign_keys=OFF")
        raw.execute("PRAGMA ignore_check_constraints=ON")
        raw.execute(sql, parameters)
        raw.commit()
        raw.execute("PRAGMA ignore_check_constraints=OFF")
        raw.execute("PRAGMA foreign_keys=ON")
    finally:
        raw.close()


def test_priority_beats_saved_order_candidate_limit_reselection_no_writes(top, monkeypatch):
    c = top
    # Beyond the 20 candidate display slots; priority/sort_order deliberately inverted.
    for _ in range(25):
        c.add(TaskRow, id=str(uuid4()), project_id=c.a, priority=0, sort_order=-100)
    first = save(c, priority=3, sort_order=999, selection_id=str(uuid4()))
    higher_priority = save(c, priority=0, sort_order=-999, stamp=NOW + timedelta(seconds=1))
    with c.factory.begin() as db:
        row = db.query(TodayTaskSelectionRow).filter_by(task_id=first).one()
        row.state, row.revision = "REMOVED", 2
    with c.factory.begin() as db:
        row = db.query(TodayTaskSelectionRow).filter_by(task_id=first).one()
        row.state, row.revision = "SELECTED", 3
    monkeypatch.setattr(TodayRepository, "candidates", lambda *a: pytest.fail("ranking called"))
    before = snapshot(c)
    statements = []

    def capture(conn, cursor, statement, parameters, context, many):
        statements.append(statement)

    event.listen(c.engine, "before_cursor_execute", capture)
    try:
        result = c.top.read(c.a, DAY)
    finally:
        event.remove(c.engine, "before_cursor_execute", capture)
    assert result["target"]["task"]["id"] == higher_priority
    assert result["target"]["selection"]["revision"] == 1
    assert result["selection_method"] == "TODAY_PRIORITY_ORDER"
    assert result["snapshot_at"] == NOW.isoformat() and c.calls == 1
    assert snapshot(c) == before
    assert not any(
        s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE")) for s in statements
    )
    assert not c.open_connections
    monkeypatch.undo()
    saved = c.today.read(c.a, DAY)["saved"]
    assert [row["task_id"] for row in saved] == [higher_priority, first]
    assert saved[1]["revision"] == 3


def test_same_priority_and_task_timestamp_use_task_id_not_selection_order(top):
    high = save(top, task_id="ffffffff-ffff-4fff-bfff-ffffffffffff",
                selection_id="00000000-0000-4000-8000-000000000001")
    low = save(top, task_id="00000000-0000-4000-8000-000000000002",
               selection_id="ffffffff-ffff-4fff-bfff-ffffffffffff")
    assert top.top.read(top.a, DAY)["target"]["task"]["id"] == low != high


def test_priority_change_reorders_candidates_saved_and_top_without_rewriting_selection(top):
    c = top
    overdue = save(c, priority=8, due_at=(NOW-timedelta(days=1)).isoformat(),
                   status="IN_PROGRESS")
    higher = save(c, priority=1, stamp=NOW+timedelta(seconds=1), status="BLOCKED")
    before = snapshot(c)
    today = c.today.read(c.a, DAY)
    assert [row["task_id"] for row in today["saved"]] == [higher, overdue]
    assert c.top.read(c.a, DAY)["target"]["task"]["id"] == higher
    assert snapshot(c) == before
    with c.factory.begin() as db:
        db.get(TaskRow, overdue).priority = -1
    changed = snapshot(c)
    assert c.today.read(c.a, DAY)["candidates"][0]["task"]["id"] == overdue
    assert c.today.read(c.a, DAY)["saved"][0]["task_id"] == overdue
    assert c.top.read(c.a, DAY)["target"]["task"]["id"] == overdue
    assert snapshot(c) == changed
    assert before["today_task_selections"] == changed["today_task_selections"]


@pytest.mark.parametrize("state", [None, "DEFERRED", "HELD", "REMOVED"])
def test_no_selected(top, state):
    if state:
        save(top, state=state)
    before = snapshot(top)
    result = top.top.read(top.a, DAY)
    assert result["target"] is None and result["empty_reason"] == "NO_SELECTED"
    assert snapshot(top) == before


@pytest.mark.parametrize(
    "status,archived",
    [
        ("COMPLETED", None),
        ("CANCELLED", None),
        ("TODO", NOW.isoformat()),
    ],
)
def test_invalid_selected_skip_and_empty(top, status, archived):
    save(top, status=status, archived_at=archived)
    before = snapshot(top)
    result = top.top.read(top.a, DAY)
    assert result["target"] is None and result["empty_reason"] == "ALL_SELECTED_INVALID"
    assert snapshot(top) == before
    valid = save(top, status="BLOCKED", stamp=NOW + timedelta(seconds=1))
    assert top.top.read(top.a, DAY)["target"]["task"]["id"] == valid


@pytest.mark.parametrize("status", ["TODO", "IN_PROGRESS", "BLOCKED"])
@pytest.mark.parametrize("reason", [None, "保持した理由\n日本語<script>"])
def test_maturity_fields_preserved_without_authority(top, status, reason):
    save(top, status=status, block_reason=reason, ownership="AI", next_action="次の行動")
    before = snapshot(top)
    task = top.top.read(top.a, DAY)["target"]["task"]
    assert (task["status"], task["block_reason"], task["ownership"], task["next_action"]) == (
        status,
        reason,
        "AI",
        "次の行動",
    )
    assert task["revision"] == 1
    assert snapshot(top) == before


@pytest.mark.parametrize(
    "zone,now,day",
    [
        ("Asia/Tokyo", "2026-10-15T14:59:59+00:00", date(2026, 10, 15)),
        ("Asia/Tokyo", "2026-10-15T15:00:00+00:00", date(2026, 10, 16)),
        ("UTC", "2026-10-15T15:00:00+00:00", date(2026, 10, 15)),
        ("America/New_York", "2026-03-08T07:00:00+00:00", date(2026, 3, 8)),
        ("America/New_York", "2026-11-01T06:00:00+00:00", date(2026, 11, 1)),
    ],
)
def test_single_clock_timezone_dst_and_previous_day(top, zone, now, day):
    calls = []

    def clock():
        calls.append(1)
        return datetime.fromisoformat(now)

    top.top.clock = clock
    result = top.top.read(top.a, day, timezone=zone)
    assert result["plan_date"] == str(day) and result["snapshot_at"] == now
    assert calls == [1]
    with pytest.raises(ConflictError):
        top.top.read(top.a, day - timedelta(days=1), timezone=zone)
    # Existing Today historical GET remains accepted.
    assert top.today.read(top.a, DAY - timedelta(days=1))["plan_date"] == str(
        DAY - timedelta(days=1)
    )


@pytest.mark.parametrize(
    "table,field,value",
    [
        ("today_task_selections", "state", "BROKEN"),
        ("today_task_selections", "revision", 0),
        ("today_task_selections", "created_at", "bad"),
        ("today_task_selections", "updated_at", "2026-10-15"),
        ("tasks", "status", "BROKEN"),
        ("tasks", "revision", 0),
        ("tasks", "ownership", "OTHER"),
        ("tasks", "block_reason", "x" * 1001),
        ("tasks", "next_action", "bad\x01"),
        ("tasks", "updated_at", "bad"),
        ("tasks", "due_at", "bad"),
        ("tasks", "archived_at", "bad"),
        ("tasks", "completed_at", "bad"),
        ("tasks", "title", ""),
        ("tasks", "project_id", "other-project"),
    ],
)
def test_corruption_after_valid_head_is_not_hidden(top, table, field, value):
    save(top)
    tail = save(top, state="REMOVED", stamp=NOW + timedelta(seconds=1))
    key = "task_id" if table == "today_task_selections" else "id"
    corrupt(top, f"UPDATE {table} SET {field}=? WHERE {key}=?", (value, tail))
    before = snapshot(top)
    with pytest.raises(ValidationError):
        top.top.read(top.a, DAY)
    assert snapshot(top) == before and not top.open_connections


def test_missing_project_and_missing_saved_task_are_diagnosable(top):
    with pytest.raises(NotFoundError, match="Project was not found"):
        top.top.read(uuid4(), DAY)
    save(top)
    tail = save(top, stamp=NOW + timedelta(seconds=1))
    corrupt(top, "DELETE FROM tasks WHERE id=?", (tail,))
    with pytest.raises(NotFoundError, match="Task not found"):
        top.top.read(top.a, DAY)
    assert not top.open_connections


def test_twenty_one_all_states_not_truncated(top):
    for n in range(21):
        save(top, state="SELECTED" if n == 0 else "REMOVED")
    with pytest.raises(ValidationError, match="count"):
        top.top.read(top.a, DAY)


def test_snapshot_independent_connection_updates_row_and_task(top):
    tid = save(top, title="old", status="TODO")

    def clock():
        # Project SELECT has established the read snapshot. WAL writer commits independently.
        with top.factory.begin() as db:
            db.get(TaskRow, tid).title = "new"
            row = db.query(TodayTaskSelectionRow).filter_by(task_id=tid).one()
            row.state, row.revision = "REMOVED", 2
        return NOW

    top.top.clock = clock
    result = top.top.read(top.a, DAY)
    assert result["target"]["task"]["title"] == "old"
    assert result["target"]["selection"]["state"] == "SELECTED"
    top.top.clock = lambda: NOW
    assert top.top.read(top.a, DAY)["empty_reason"] == "NO_SELECTED"


@pytest.mark.parametrize("busy", [True, False])
def test_database_failure_classification_and_cleanup(top, monkeypatch, busy):
    import sqlite3

    original = sqlite3.OperationalError("private SQL/path")
    original.sqlite_errorcode = sqlite3.SQLITE_BUSY if busy else sqlite3.SQLITE_ERROR

    def fail(*args):
        raise OperationalError("private statement", {}, original)

    monkeypatch.setattr(TodayRepository, "saved", fail)
    with pytest.raises(ConflictError if busy else InternalError):
        top.top.read(top.a, DAY)
    assert not top.open_connections
