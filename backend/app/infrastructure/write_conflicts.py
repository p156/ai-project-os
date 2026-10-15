"""Translate only SQLite's documented busy family; never retry a mutation."""

import sqlite3
from contextlib import contextmanager

from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.domain.common import ConflictError, InternalError


@contextmanager
def sqlite_conflicts():
    try:
        yield
    except SQLAlchemyError as exc:
        original = getattr(exc, "orig", None)
        code = getattr(original, "sqlite_errorcode", None)
        if (
            isinstance(exc, OperationalError)
            and isinstance(original, sqlite3.Error)
            and code
            in {
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_BUSY_RECOVERY,
                sqlite3.SQLITE_BUSY_SNAPSHOT,
                sqlite3.SQLITE_BUSY_TIMEOUT,
            }
        ):
            raise ConflictError("Concurrent write; reload before deciding again.") from exc
        raise InternalError("Database operation failed.") from exc
