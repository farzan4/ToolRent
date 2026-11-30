import sqlite3

import pytest

from toolrent.db import init_db


def table_names(db_path):
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    return {row[0] for row in rows}


def test_init_db_creates_required_tables(tmp_path):
    db_path = tmp_path / "toolrent.db"

    init_db(db_path)

    names = table_names(db_path)
    assert {"users", "tools", "bookings"} <= names


def test_init_db_is_idempotent(tmp_path):
    db_path = tmp_path / "toolrent.db"

    init_db(db_path)
    init_db(db_path)

    names = table_names(db_path)
    assert {"users", "tools", "bookings"} <= names


def test_init_db_rejects_invalid_foreign_keys(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)

    with sqlite3.connect(db_path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO tools (
                    owner_id,
                    title,
                    category,
                    latitude,
                    longitude
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (999, "Cordless Drill", "Power Tools", 37.7749, -122.4194),
            )
