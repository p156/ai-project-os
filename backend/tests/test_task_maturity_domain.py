from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.domain.common import InvalidStateError, ValidationError
from app.domain.status import TaskStatus
from app.domain.task import Task, TaskOwnership
from app.infrastructure.db import create_sqlite_engine, make_session_factory
from app.infrastructure.models import Base, ProjectRow
from app.infrastructure.work import SqlAlchemyWorkUnitOfWork


def task(**kwargs):
    values = dict(
        project_id=uuid4(),
        goal_id=None,
        title="Task",
        description="original",
        priority=7,
        due_at=None,
    )
    return Task.create(**(values | kwargs))


def update(current, **kwargs):
    values = dict(
        title=None,
        description=None,
        status=None,
        priority=None,
        due_at=None,
        goal_id=None,
    )
    return current.update(**(values | kwargs), fields=set(kwargs))


def test_old_constructor_and_create_defaults():
    current = task()
    assert (current.block_reason, current.ownership, current.next_action, current.revision) == (
        None,
        TaskOwnership.UNASSIGNED,
        None,
        1,
    )
    old = Task(
        current.id,
        current.project_id,
        None,
        "Old",
        None,
        TaskStatus.TODO,
        1,
        None,
        0,
        current.created_at,
        current.updated_at,
    )
    assert old.ownership is TaskOwnership.UNASSIGNED and old.revision == 1


@pytest.mark.parametrize("field", ["block_reason", "next_action"])
@pytest.mark.parametrize("value", [None, "", " \t\n ", "日本語", "a" * 1000, "😀" * 1000])
def test_text_null_and_exact_character_boundary(field, value):
    current = task(**{field: value})
    assert getattr(current, field) == (value.strip() or None if value is not None else None)
    if value == "😀" * 1000:
        assert len(getattr(current, field).encode("utf-8")) == 4000
    assert getattr(update(task(), **{field: value}), field) == getattr(current, field)


@pytest.mark.parametrize("field", ["block_reason", "next_action"])
@pytest.mark.parametrize(
    "value",
    [
        "a" * 1001,
        "😀" * 1001,
        "😀" * 1024,
        "😀" * 1025,
        1,
        True,
        b"text",
        [],
        {},
        "\ud800",
        "bad\udfff",
        "\x00",
        "\x01",
        "\x7f",
        "\x85",
    ],
)
def test_invalid_text_rejected_in_create_update_and_direct_constructor(field, value):
    current = task()
    for operation in (
        lambda: task(**{field: value}),
        lambda: update(current, **{field: value}),
        lambda: replace(current, **{field: value}),
    ):
        with pytest.raises(ValidationError):
            operation()
    assert current.block_reason is None and current.next_action is None


def test_text_normalization_preserves_internal_text_and_unicode():
    original = "  A\r\nB\rC\tD\n<script>原文</script> e\u0301  "
    expected = "A\nB\nC\tD\n<script>原文</script> e\u0301"
    current = task(block_reason=original, next_action=original)
    assert current.block_reason == current.next_action == expected
    assert "e\u0301" in current.next_action


@pytest.mark.parametrize("value", ["HUMAN", "AI", "UNASSIGNED", *TaskOwnership])
def test_ownership_known_values(value):
    current = task(ownership=value)
    assert current.ownership is TaskOwnership(value)
    assert update(task(), ownership=value).ownership is TaskOwnership(value)


@pytest.mark.parametrize("value", [None, "human", "OWNER", "", " AI ", 1, True, [], {}])
def test_invalid_ownership_is_not_coerced(value):
    with pytest.raises(ValidationError):
        task(ownership=value)
    with pytest.raises(ValidationError):
        update(task(), ownership=value)


@pytest.mark.parametrize("value", [None, True, False, "1", 1.0, 0, -1])
def test_revision_rejects_wrong_type_and_nonpositive(value):
    with pytest.raises(ValidationError):
        replace(task(), revision=value)


def test_revision_is_storage_metadata_not_cas_implementation():
    current = replace(task(), revision=12)
    assert update(current, next_action="next").revision == 12
    assert current.complete().revision == 12
    assert current.archive().revision == 12


def test_omitted_values_preserved_and_explicit_null_clears():
    current = task(block_reason="reason", ownership="AI", next_action="next")
    changed = update(current, title="Changed")
    assert (changed.block_reason, changed.ownership, changed.next_action) == (
        "reason",
        TaskOwnership.AI,
        "next",
    )
    cleared = update(changed, block_reason=None, next_action=None)
    assert cleared.block_reason is cleared.next_action is None
    assert cleared.ownership is TaskOwnership.AI
    assert changed.block_reason == "reason"


@pytest.mark.parametrize("reopen", [TaskStatus.TODO, TaskStatus.IN_PROGRESS])
def test_block_unblock_reblock_complete_reopen_archive_preserve_fields(reopen):
    current = task(block_reason="過去の回答待ち", ownership="HUMAN", next_action="回答を確認")
    blocked = update(current, status=TaskStatus.BLOCKED)
    unblocked = update(blocked, status=reopen)
    reblocked = update(unblocked, status=TaskStatus.BLOCKED)
    completed = reblocked.complete()
    reopened = update(completed, status=TaskStatus.TODO)
    cancelled = update(reopened, status=TaskStatus.CANCELLED)
    archived = cancelled.archive()
    for value in (blocked, unblocked, reblocked, completed, reopened, cancelled, archived):
        assert (value.block_reason, value.ownership, value.next_action) == (
            current.block_reason,
            current.ownership,
            current.next_action,
        )
        assert value.id == current.id and value.created_at == current.created_at
    assert current.status is TaskStatus.TODO  # A reason does not itself change status.
    assert completed.completed_at and reopened.completed_at is None
    assert archived.archived_at
    assert completed.complete() is completed and archived.archive() is archived
    with pytest.raises(InvalidStateError):
        update(archived, block_reason=None)


def test_reasonless_block_and_nonterminal_metadata_edit():
    blocked = update(task(), status=TaskStatus.BLOCKED)
    assert blocked.block_reason is None
    completed = task().complete()
    assert update(completed, next_action="記録のみ").status is TaskStatus.COMPLETED


def test_repository_round_trip_preserves_new_values_on_legacy_write(tmp_path):
    engine = create_sqlite_engine(tmp_path / "roundtrip.sqlite3")
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    current = replace(task(block_reason="reason", ownership="AI", next_action="next"), revision=8)
    with factory.begin() as session:
        session.add(
            ProjectRow(
                id=str(current.project_id),
                name="fixture",
                status="ACTIVE",
                created_at=datetime.now(UTC).isoformat(),
                updated_at=datetime.now(UTC).isoformat(),
            )
        )
    with SqlAlchemyWorkUnitOfWork(factory) as uow:
        uow.tasks.add(current)
    with SqlAlchemyWorkUnitOfWork(factory) as uow:
        saved = uow.tasks.get(current.id)
        assert saved == current
        uow.tasks.save(update(saved, title="legacy title"))
    with SqlAlchemyWorkUnitOfWork(factory) as uow:
        saved = uow.tasks.get(current.id)
        assert saved.title == "legacy title"
        assert (saved.block_reason, saved.ownership, saved.next_action, saved.revision) == (
            "reason",
            TaskOwnership.AI,
            "next",
            8,
        )
    engine.dispose()
