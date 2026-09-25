from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


def new_id() -> UUID:
    return uuid4()


def utc_now() -> datetime:
    return datetime.now(UTC)


class ActorType(StrEnum):
    OWNER = "OWNER"
    AI_AGENT = "AI_AGENT"
    SYSTEM = "SYSTEM"


class AppError(Exception):
    code = "INTERNAL_ERROR"


class NotFoundError(AppError):
    code = "NOT_FOUND"


class ValidationError(AppError):
    code = "VALIDATION_ERROR"


class ConflictError(AppError):
    code = "CONFLICT"


class InvalidStateError(AppError):
    code = "INVALID_STATE"


class StorageError(AppError):
    code = "STORAGE_ERROR"


class InternalError(AppError):
    code = "INTERNAL_ERROR"
