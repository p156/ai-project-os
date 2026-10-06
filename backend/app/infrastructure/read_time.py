"""Strict instant conversion shared by SQLite read queries and read metadata."""

from datetime import UTC, datetime

from app.domain.common import ValidationError

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def utc_instant(value: str | datetime, field: str) -> datetime:
    try:
        parsed = (
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            if isinstance(value, str)
            else value
        )
        if not isinstance(parsed, datetime) or parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(UTC)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValidationError(f"Invalid timestamp in {field}.") from exc


def instant_microseconds(value: str | datetime) -> int | None:
    try:
        delta = utc_instant(value, "read source") - EPOCH
        return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
    except ValidationError:
        return None
