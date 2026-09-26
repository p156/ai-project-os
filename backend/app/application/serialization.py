from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID


def snapshot(entity: Any) -> dict[str, Any]:
    """Convert a domain dataclass to the stable shape used by activity logs."""
    if not is_dataclass(entity):
        raise TypeError("Activity snapshots require a dataclass domain entity.")
    return _serialize(asdict(entity))


def _serialize(value: Any) -> Any:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {str(key): _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    return value
