import sqlite3

import pytest

from app.database import connect_database, initialize_spike_database, transaction


def test_sqlite_foreign_keys_wal_and_persistence(tmp_path) -> None:
    db = tmp_path / "project-os.sqlite3"
    initialize_spike_database(db)

    with connect_database(db) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        connection.execute("INSERT INTO spike_items(value) VALUES (?)", ("first",))

    with connect_database(db) as connection:
        row = connection.execute("SELECT value FROM spike_items").fetchone()
        assert row["value"] == "first"
        connection.execute("UPDATE spike_items SET value = ? WHERE id = 1", ("updated",))

    with connect_database(db) as connection:
        assert connection.execute("SELECT value FROM spike_items").fetchone()[0] == "updated"


def test_transaction_commit_and_rollback(tmp_path) -> None:
    db = tmp_path / "project-os.sqlite3"
    initialize_spike_database(db)

    with transaction(db) as connection:
        connection.execute("INSERT INTO spike_items(value) VALUES (?)", ("committed",))

    with pytest.raises(RuntimeError):
        with transaction(db) as connection:
            connection.execute("INSERT INTO spike_items(value) VALUES (?)", ("rolled-back",))
            raise RuntimeError("force rollback")

    with connect_database(db) as connection:
        values = [row[0] for row in connection.execute("SELECT value FROM spike_items")]
    assert values == ["committed"]
