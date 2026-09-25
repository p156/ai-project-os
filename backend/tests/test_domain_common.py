from datetime import UTC

from app.domain.common import ConflictError, new_id, utc_now


def test_ids_are_unique_and_time_is_utc() -> None:
    assert new_id() != new_id()
    assert utc_now().tzinfo == UTC


def test_error_code_is_stable() -> None:
    assert ConflictError.code == "CONFLICT"
