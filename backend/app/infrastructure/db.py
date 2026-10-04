from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from weakref import WeakSet

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.infrastructure.restore_gate import acquire_data_lease, process_generation

_engines: WeakSet = WeakSet()


class LeasedConnection(sqlite3.Connection):
    _data_lease = None

    def close(self):
        # A failed SQLite close must leave the lease live: the handle may still be open.
        super().close()
        if self._data_lease is not None:
            self._data_lease.close()
            self._data_lease = None


def dispose_current_engines(database: Path):
    for engine in list(_engines):
        if Path(engine.url.database).resolve() == database.resolve():
            engine.dispose()


def create_sqlite_engine(path: Path) -> Engine:
    root = path.resolve().parents[1] if path.parent.name == "data" else None
    lease = (
        acquire_data_lease(root) if root is not None and path.name == "project-os.sqlite3" else None
    )
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    finally:
        if lease is not None:
            lease.close()
    engine = create_engine(f"sqlite:///{path}", future=True, poolclass=NullPool)
    _engines.add(engine)
    if root is not None and path.name == "project-os.sqlite3":
        process_generation(root)

        @event.listens_for(engine, "do_connect")
        def _leased_connect(dialect, record, args, kwargs):
            lease = acquire_data_lease(root)
            try:
                connection = dialect.connect(*args, **{**kwargs, "factory": LeasedConnection})
                connection._data_lease = lease
                return connection
            except BaseException:
                lease.close()
                raise

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
