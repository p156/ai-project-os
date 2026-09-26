import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.domain.common import ActorType, new_id, utc_now
from app.infrastructure.models import ActivityRow

_SECRET_KEYS = {"authorization", "token", "password", "secret", "api_key"}
_MAX_TEXT = 16384


def _sanitize(value: Any) -> Any:
    if isinstance(value, bytes):
        return "[BINARY OMITTED]"
    if isinstance(value, str) and len(value) > _MAX_TEXT:
        return value[:_MAX_TEXT] + "[TRUNCATED]"
    if isinstance(value, Mapping):
        return {
            str(k): ("[REDACTED]" if str(k).lower() in _SECRET_KEYS else _sanitize(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize(v) for v in value]
    return value


def _json(value):
    return (
        None
        if value is None
        else json.dumps(_sanitize(value), ensure_ascii=False, separators=(",", ":"))
    )


def record_activity(
    session: Session,
    *,
    actor_type: ActorType,
    operation: str,
    project_id=None,
    actor_name=None,
    target_type=None,
    target_id=None,
    before=None,
    after=None,
    request_id=None,
    user_approved=None,
) -> ActivityRow:
    row = ActivityRow(
        id=str(new_id()),
        project_id=project_id,
        actor_type=actor_type.value,
        actor_name=actor_name,
        operation=operation,
        target_type=target_type,
        target_id=target_id,
        before_json=_json(before),
        after_json=_json(after),
        request_id=request_id,
        user_approved=None if user_approved is None else int(user_approved),
        created_at=utc_now().isoformat().replace("+00:00", "Z"),
    )
    session.add(row)
    return row
