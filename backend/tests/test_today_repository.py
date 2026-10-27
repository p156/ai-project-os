from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import OperationalError
from test_migration_0008 import DAY, NOW, seed, upgrade

from app.domain.common import ConflictError, ValidationError
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import TaskRow, TodayTaskSelectionRow
from app.infrastructure.today import TodayUnitOfWork, local_day_bounds


@pytest.fixture
def factory(tmp_path):
    engine = create_sqlite_engine(tmp_path / "today.sqlite3")
    upgrade(engine, "head")
    factory = make_session_factory(engine)
    seed(factory)
    return factory


def test_removed_slots_and_independent_saved(factory):
    with TodayUnitOfWork(factory, "p", write=True) as uow:
        for n in range(20):
            uow.today.insert(f"t{n:02}", DAY, "Asia/Tokyo", NOW)
        uow.today.update("t00", DAY, "Asia/Tokyo", "REMOVED", 1, NOW)
    with pytest.raises(ConflictError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.insert("t20", DAY, "Asia/Tokyo", NOW)
    with factory.begin() as session:
        task = session.get(TaskRow, "t00")
        task.status = "COMPLETED"
        task.completed_at = NOW.isoformat()
    with TodayUnitOfWork(factory, "p") as uow:
        saved = uow.today.saved(DAY, "Asia/Tokyo")
        assert len(saved) == 20
        removed = next(pair for pair in saved if pair[0].task_id == "t00")
        assert removed[0].state == "REMOVED" and removed[0].revision == 2
        assert removed[1].status == "COMPLETED"
        assert "t00" not in [task.id for task, rank in uow.today.candidates(DAY, "Asia/Tokyo", NOW)]
        assert uow.today.saved(DAY + timedelta(days=1), "Asia/Tokyo") == []
        assert uow.today.saved(DAY, "UTC") == []


def test_independent_connections_serialize_twentieth_and_reject_twenty_first(factory):
    with TodayUnitOfWork(factory, "p", write=True) as uow:
        for n in range(19):
            uow.today.insert(f"t{n:02}", DAY, "Asia/Tokyo", NOW)
    barrier = Barrier(2)

    def writer(task_id):
        barrier.wait(timeout=10)
        try:
            with TodayUnitOfWork(factory, "p", write=True) as uow:
                uow.today.insert(task_id, DAY, "Asia/Tokyo", NOW)
            return "saved"
        except ConflictError:
            return "limit"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(writer, ["t19", "t20"]))
    assert sorted(results) == ["limit", "saved"]
    with TodayUnitOfWork(factory, "p") as uow:
        assert len(uow.today.saved(DAY, "Asia/Tokyo")) == 20


def test_rollback_cas_and_project_isolation(factory):
    with pytest.raises(RuntimeError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.insert("t00", DAY, "Asia/Tokyo", NOW)
        raise RuntimeError("simulated Activity failure")
    with TodayUnitOfWork(factory, "p") as uow:
        assert uow.today.saved(DAY, "Asia/Tokyo") == []
    with pytest.raises(ValidationError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.insert("other", DAY, "Asia/Tokyo", NOW)
    with TodayUnitOfWork(factory, "p", write=True) as uow:
        row = uow.today.insert("t00", DAY, "Asia/Tokyo", NOW)
        selection_id = row.id
        uow.today.update("t00", DAY, "Asia/Tokyo", "HELD", 1, NOW + timedelta(seconds=1))
    with pytest.raises(ConflictError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.update("t00", DAY, "Asia/Tokyo", "REMOVED", 1, NOW)
    with TodayUnitOfWork(factory, "p") as uow:
        row, task = uow.today.saved(DAY, "Asia/Tokyo")[0]
        assert (row.id, row.revision, row.state) == (selection_id, 2, "HELD")
        assert task.status == "TODO" and task.priority == 3 and task.due_at is None
    with TodayUnitOfWork(factory, "q") as uow:
        assert uow.today.saved(DAY, "Asia/Tokyo") == []
        assert [t.id for t, rank in uow.today.candidates(DAY, "Asia/Tokyo", NOW)] == ["other"]


def test_begin_order_read_only_and_no_repository_commit(factory):
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(factory.kw["bind"], "before_cursor_execute", capture)
    with TodayUnitOfWork(factory, "p", write=True) as uow:
        raw = uow.session.connection().connection.driver_connection
        assert raw.in_transaction
        uow.today.insert("t00", DAY, "Asia/Tokyo", NOW)
        assert raw.in_transaction
        assert statements[0] == "BEGIN IMMEDIATE"
        with factory() as independent:
            assert independent.scalars(select(TodayTaskSelectionRow)).all() == []
    with TodayUnitOfWork(factory, "p") as uow:
        with pytest.raises(ValidationError):
            uow.today.insert("t01", DAY, "Asia/Tokyo", NOW)
        with pytest.raises(OperationalError):
            uow.session.execute(text("DELETE FROM today_task_selections"))
    with TodayUnitOfWork(factory, "p") as uow:
        assert len(uow.today.saved(DAY, "Asia/Tokyo")) == 1


def test_candidates_utc_rank_sort_limit_and_snapshot(factory):
    with factory.begin() as session:
        # Offset strings denote the same instant; lexical comparison would misclassify t01.
        for task_id, due, status, priority in [
            ("t00", NOW.isoformat(), "TODO", 2),
            ("t01", "2026-10-15T09:00:00+09:00", "BLOCKED", 1),
            ("t02", "2026-10-15T14:59:59+00:00", "TODO", 1),
            ("t03", "2026-10-15T15:00:00+00:00", "IN_PROGRESS", 1),
        ]:
            task = session.get(TaskRow, task_id)
            task.due_at, task.status, task.priority = due, status, priority
    with TodayUnitOfWork(factory, "p") as uow:
        candidates = uow.today.candidates(DAY, "Asia/Tokyo", NOW)
        assert len(candidates) == 21
        assert [(t.id, rank) for t, rank in candidates[:4]] == [
            ("t01", 0),
            ("t02", 1),
            ("t03", 2),
            ("t00", 0),
        ]
        with factory.begin() as session:
            session.get(TaskRow, "t00").priority = 0
        assert [(t.id, rank) for t, rank in uow.today.candidates(DAY, "Asia/Tokyo", NOW)] == [
            (t.id, rank) for t, rank in candidates
        ]


@pytest.mark.parametrize("day,hours", [(date(2026, 3, 8), 23), (date(2026, 11, 1), 25)])
def test_dst_not_fixed_twenty_four_hours(day, hours):
    start, end = local_day_bounds(day, "America/New_York")
    assert (end - start).total_seconds() == hours * 3600


@pytest.mark.parametrize("first,second", [("t19", "t20"), ("t20", "t19")])
@pytest.mark.parametrize("rollback_first", [False, True])
def test_ordered_writers_and_predecessor_rollback(factory, first, second, rollback_first):
    from threading import Event

    with TodayUnitOfWork(factory, "p", write=True) as uow:
        for n in range(19):
            uow.today.insert(f"t{n:02}", DAY, "Asia/Tokyo", NOW)
    attempted = Event()

    def follower():
        attempted.set()
        try:
            with TodayUnitOfWork(factory, "p", write=True) as uow:
                uow.today.insert(second, DAY, "Asia/Tokyo", NOW)
            return "saved"
        except ConflictError:
            return "limit"

    with ThreadPoolExecutor(max_workers=1) as executor:
        try:
            with TodayUnitOfWork(factory, "p", write=True) as uow:
                uow.today.insert(first, DAY, "Asia/Tokyo", NOW)
                future = executor.submit(follower)
                assert attempted.wait(10)
                if rollback_first:
                    raise RuntimeError("rollback predecessor")
        except RuntimeError:
            assert rollback_first
        assert future.result(timeout=10) == ("saved" if rollback_first else "limit")
    with TodayUnitOfWork(factory, "p") as uow:
        ids = {row.task_id for row, task in uow.today.saved(DAY, "Asia/Tokyo")}
        assert len(ids) == 20
        assert (second in ids) == rollback_first
        assert (first in ids) != rollback_first


def test_busy_and_update_flush_rollback(factory):
    with TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.insert("t00", DAY, "Asia/Tokyo", NOW)
        with factory.kw["bind"].connect() as connection:
            connection.exec_driver_sql("PRAGMA busy_timeout=1")
            with pytest.raises(OperationalError):
                connection.exec_driver_sql("BEGIN IMMEDIATE")
            connection.rollback()
    with pytest.raises(RuntimeError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.update("t00", DAY, "Asia/Tokyo", "HELD", 1, NOW + timedelta(seconds=1))
        raise RuntimeError("rollback update")
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError), TodayUnitOfWork(factory, "p", write=True) as uow:
        uow.today.update("t00", DAY, "Asia/Tokyo", "HELD", 1, NOW + timedelta(seconds=1))
        uow.today.insert("t01", DAY, "Asia/Tokyo", NOW)
        uow.session.add(TaskRow(id="broken", project_id="p"))
        uow.session.flush()
    with TodayUnitOfWork(factory, "p") as uow:
        saved = uow.today.saved(DAY, "Asia/Tokyo")
        assert len(saved) == 1
        row, task = saved[0]
        assert (row.state, row.revision, row.updated_at) == ("SELECTED", 1, NOW.isoformat())


def test_candidate_full_tiebreak_and_open_filter(factory):
    with factory.begin() as session:
        for n in range(25):
            task = session.get(TaskRow, f"t{n:02}")
            task.status = "CANCELLED"
        # Due dates, status and legacy sort_order no longer change priority order.
        for task_id, priority, due, sort_order, created in [
            ("t00", 1, None, 9, NOW),
            ("t01", 2, NOW + timedelta(days=2), 9, NOW),
            ("t02", 2, NOW + timedelta(days=3), 9, NOW),
            ("t03", 2, None, 0, NOW),
            ("t04", 2, None, 1, NOW - timedelta(seconds=1)),
            ("t05", 2, None, 1, NOW),
            ("t06", 2, None, 1, NOW),
        ]:
            task = session.get(TaskRow, task_id)
            task.status = "BLOCKED" if task_id == "t00" else "TODO"
            task.priority, task.sort_order = priority, sort_order
            task.due_at = due.isoformat() if due else None
            task.created_at = created.isoformat()
        session.get(TaskRow, "t07").status = "COMPLETED"
        session.get(TaskRow, "t07").completed_at = NOW.isoformat()
        session.get(TaskRow, "t08").status = "TODO"
        session.get(TaskRow, "t08").archived_at = NOW.isoformat()
    with TodayUnitOfWork(factory, "p") as uow:
        assert [(task.id, rank) for task, rank in uow.today.candidates(DAY, "UTC", NOW)] == [
            (f"t{n:02}", 3) for n in (0, 4, 1, 2, 3, 5, 6)
        ]


def test_candidate_microsecond_boundaries_and_sql_limit(factory):
    from datetime import UTC, datetime

    end = datetime(2026, 10, 15, 15, tzinfo=UTC)
    with factory.begin() as session:
        for task_id, due in [
            ("t00", NOW - timedelta(microseconds=1)),
            ("t01", NOW),
            ("t02", NOW + timedelta(microseconds=1)),
            ("t03", end - timedelta(microseconds=1)),
            ("t04", end),
        ]:
            session.get(TaskRow, task_id).due_at = due.isoformat()
        session.get(TaskRow, "t24").priority = 0
    statements = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        statements.append((statement, parameters))

    engine = factory.kw["bind"]
    event.listen(engine, "before_cursor_execute", capture)
    try:
        with TodayUnitOfWork(factory, "p") as uow:
            rows = uow.today.candidates(DAY, "Asia/Tokyo", NOW)
            assert len(rows) == 21
            assert [(task.id, rank) for task, rank in rows[:5]] == [
                ("t24", 3),
                ("t00", 0),
                ("t01", 0),
                ("t02", 1),
                ("t03", 1),
            ]
            assert dict((task.id, rank) for task, rank in rows)["t04"] == 3
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    queries = [(sql, params) for sql, params in statements if "LIMIT" in sql.upper()]
    assert len(queries) == 1
    assert queries[0][1][-2:] == (21, 0)


def test_independent_same_natural_key_is_unique(factory):
    barrier = Barrier(2)

    def writer(_):
        barrier.wait(timeout=10)
        try:
            with TodayUnitOfWork(factory, "p", write=True) as uow:
                uow.today.insert("t00", DAY, "UTC", NOW)
            return "saved"
        except ConflictError:
            return "duplicate"

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(writer, range(2))) == ["duplicate", "saved"]
    with TodayUnitOfWork(factory, "p") as uow:
        saved = uow.today.saved(DAY, "UTC")
        assert len(saved) == 1 and saved[0][0].revision == 1


@pytest.mark.parametrize("missing", [False, True])
def test_saved_invalid_reference_stops_without_mutation(factory, missing):
    from app.domain.common import NotFoundError

    with TodayUnitOfWork(factory, "p", write=True) as uow:
        row = uow.today.insert("t00", DAY, "UTC", NOW)
        selection_id = row.id
    engine = factory.kw["bind"]
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql(
            "UPDATE today_task_selections SET task_id=? WHERE id=?",
            ("missing" if missing else "other", selection_id),
        )
        connection.commit()
    with pytest.raises(NotFoundError if missing else ValidationError):
        with TodayUnitOfWork(factory, "p") as uow:
            uow.today.saved(DAY, "UTC")
    with factory() as session:
        row = session.get(TodayTaskSelectionRow, selection_id)
        assert (row.task_id, row.state, row.revision) == (
            "missing" if missing else "other",
            "SELECTED",
            1,
        )


@pytest.mark.parametrize("field", ["due_at", "created_at"])
@pytest.mark.parametrize("task_id", ["t00", "t24"])
@pytest.mark.parametrize(
    "invalid", ["invalid-source-timestamp", "2026-10-15T00:00:00", "2026-02-30T00:00:00+00:00"]
)
def test_candidates_reject_invalid_timestamps_before_limit(factory, field, task_id, invalid):
    with factory.begin() as session:
        task = session.get(TaskRow, task_id)
        task.priority = 9  # Beyond the first 21 candidates if invalid values were accepted.
        setattr(task, field, invalid)
    with pytest.raises(ValidationError, match="^Invalid timestamp in Today candidate source\\.$"):
        with TodayUnitOfWork(factory, "p") as uow:
            uow.today.candidates(DAY, "UTC", NOW)
    with factory() as session:
        assert getattr(session.get(TaskRow, task_id), field) == invalid
        assert session.scalars(select(TodayTaskSelectionRow)).all() == []


@pytest.mark.parametrize("field", ["due_at", "created_at"])
@pytest.mark.parametrize("excluded", ["foreign", "archived", "terminal"])
def test_invalid_timestamp_on_excluded_task_does_not_block_candidates(factory, field, excluded):
    task_id = "other" if excluded == "foreign" else "t00"
    with factory.begin() as session:
        task = session.get(TaskRow, task_id)
        setattr(task, field, "invalid-source-timestamp")
        if excluded == "archived":
            task.archived_at = NOW.isoformat()
        elif excluded == "terminal":
            task.status = "CANCELLED"
    with TodayUnitOfWork(factory, "p") as uow:
        rows = uow.today.candidates(DAY, "UTC", NOW)
        assert len(rows) == 21
        assert task_id not in {task.id for task, rank in rows}
