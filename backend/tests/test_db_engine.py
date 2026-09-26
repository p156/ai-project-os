from sqlalchemy import text

from app.infrastructure.db import create_sqlite_engine, make_session_factory, session_scope


def test_engine_pragmas_and_transaction(tmp_path):
    engine = create_sqlite_engine(tmp_path / "test.db")
    with engine.connect() as c:
        assert c.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert c.exec_driver_sql("PRAGMA journal_mode").scalar_one().lower() == "wal"
    factory = make_session_factory(engine)
    with session_scope(factory) as s:
        s.execute(text("CREATE TABLE sample(id INTEGER PRIMARY KEY, value TEXT)"))
        s.execute(text("INSERT INTO sample(value) VALUES ('ok')"))
    with engine.connect() as c:
        assert c.exec_driver_sql("SELECT value FROM sample").scalar_one() == "ok"
