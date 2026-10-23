from concurrent.futures import ThreadPoolExecutor
from threading import Event, current_thread

import pytest
from sqlalchemy import event
from test_task_maturity_services import activities, patch, state
from test_task_maturity_services import maturity as maturity

from app.domain.common import ActorType, ConflictError, InvalidStateError
from app.infrastructure.work import SqlAlchemyTaskRepository, SqlAlchemyWorkUnitOfWork

PAIRS = [
    ("owner_update", "owner_update"),
    ("owner_update", "ai_update"),
    ("ai_update", "owner_update"),
    ("owner_update", "complete"),
    ("complete", "owner_update"),
    ("owner_update", "archive"),
    ("archive", "owner_update"),
]


def apply(service, task, operation, value, *, cas):
    kwargs = {"expected_revision": task.revision} if cas else {}
    if operation.endswith("update"):
        return patch(
            service,
            task.id,
            **({"description": value} if operation == "ai_update" else {"title": value}),
            actor_type=ActorType.AI_AGENT if operation == "ai_update" else ActorType.OWNER,
            **kwargs,
        )
    return getattr(service, operation)(task.id, **kwargs)


@pytest.mark.parametrize("first,second", PAIRS)
@pytest.mark.parametrize("cas", [True, False])
def test_separate_connections_ordered_contention(maturity, monkeypatch, first, second, cas):
    engine, factory, service, task = maturity
    first_read, second_attempt, release = Event(), Event(), Event()
    original_get = SqlAlchemyTaskRepository.get
    original_begin = SqlAlchemyWorkUnitOfWork.begin_task_write
    connection_ids = {}

    def begin(self):
        connection_ids[current_thread().name] = (
            self.session.connection().connection.driver_connection
        )
        if current_thread().name.endswith("_1"):
            second_attempt.set()
        return original_begin(self)

    def get(self, task_id):
        result = original_get(self, task_id)
        if current_thread().name.endswith("_0"):
            first_read.set()
            assert release.wait(10), "test failed to release first writer"
        return result

    monkeypatch.setattr(SqlAlchemyWorkUnitOfWork, "begin_task_write", begin)
    monkeypatch.setattr(SqlAlchemyTaskRepository, "get", get)
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="task-cas") as pool:
        first_future = pool.submit(apply, service, task, first, "first", cas=cas)
        try:
            assert first_read.wait(10)
            second_future = pool.submit(apply, service, task, second, "second", cas=cas)
            assert second_attempt.wait(10)
            assert not second_future.done()  # reserved write lock is still held
        finally:
            release.set()
        first_result = first_future.result(timeout=10)
        if cas:
            with pytest.raises(ConflictError):
                second_future.result(timeout=10)
        elif first == "archive":
            with pytest.raises(InvalidStateError):
                second_future.result(timeout=10)
        else:
            second_result = second_future.result(timeout=10)
            assert second_result.revision == 3
    assert len(connection_ids) == 2
    left, right = connection_ids.values()
    assert left is not right
    saved = state(factory, task)
    assert saved["revision"] == (2 if cas or first == "archive" else 3)
    assert (saved["block_reason"], saved["ownership"], saved["next_action"]) == (
        "past reason",
        "AI",
        "next",
    )
    if cas or first == "archive":
        assert saved["title"] == first_result.title
    else:
        if first.endswith("update") and second == "complete":
            assert saved["title"] == "first" and saved["status"] == "COMPLETED"
        elif first == "complete":
            assert saved["title"] == "second" and saved["status"] == "COMPLETED"
        elif second == "archive":
            assert saved["title"] == "first" and saved["archived_at"] is not None
        elif second == "ai_update":
            assert saved["title"] == "first" and saved["description"] == "second"
        elif first == "ai_update":
            assert saved["title"] == "second" and saved["description"] == "first"
        else:
            # Legacy same-field stale intent cannot be detected without expected_revision.
            assert saved["title"] == "second"
    rows = activities(factory, task)
    assert len(rows) == saved["revision"]
    if first == "ai_update":
        assert rows[1].actor_type == "AI_AGENT"
    if not cas and second == "ai_update":
        assert rows[2].actor_type == "AI_AGENT"


def test_legacy_disjoint_fields_keep_both_updates(maturity):
    _, factory, service, task = maturity
    # Both clients obtained revision=1, then omit it on their legacy requests.
    viewed_by_owner = service.get(task.id)
    viewed_by_ai = service.get(task.id)
    assert viewed_by_owner.revision == viewed_by_ai.revision == 1
    patch(service, task.id, title="Owner title")
    patch(service, task.id, description="AI description", actor_type=ActorType.AI_AGENT)
    saved = state(factory, task)
    assert saved["title"] == "Owner title" and saved["description"] == "AI description"
    assert saved["revision"] == 3 and saved["next_action"] == "next"


def test_busy_lock_is_conflict_without_read_or_retry(maturity, monkeypatch):
    engine, factory, service, task = maturity
    attempts, reads = [], []

    def no_wait(dbapi_connection, record):
        dbapi_connection.execute("PRAGMA busy_timeout=0")

    def trace(conn, cursor, statement, parameters, context, executemany):
        if statement == "BEGIN IMMEDIATE":
            attempts.append(statement)

    original = SqlAlchemyTaskRepository.get

    def get(self, task_id):
        reads.append(task_id)
        return original(self, task_id)

    with SqlAlchemyWorkUnitOfWork(factory) as owner:
        owner.begin_task_write()
        before = state(factory, task)
        event.listen(engine, "connect", no_wait)
        event.listen(engine, "before_cursor_execute", trace)
        monkeypatch.setattr(SqlAlchemyTaskRepository, "get", get)
        try:
            with pytest.raises(ConflictError):
                patch(service, task.id, title="must not save")
        finally:
            event.remove(engine, "connect", no_wait)
            event.remove(engine, "before_cursor_execute", trace)
        assert attempts == ["BEGIN IMMEDIATE"] and reads == []
        assert state(factory, task) == before
    assert len(activities(factory, task)) == 1
