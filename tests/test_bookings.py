import sqlite3

import pytest

from toolrent.bookings import (
    BookingConflictError,
    create_booking,
    get_booking,
    update_booking_status,
)
from toolrent.db import init_db
from toolrent.tools import create_tool


def seed_users_and_tool(db_path):
    with sqlite3.connect(db_path) as conn:
        owner_id = conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            ("Owner One", "owner@example.com"),
        ).lastrowid
        renter_id = conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            ("Renter Two", "renter@example.com"),
        ).lastrowid

    tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Miter Saw",
        category="Saws",
        latitude=33.7592,
        longitude=-117.9973,
    )
    return owner_id, renter_id, tool["id"]


def test_create_and_get_booking(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    _, renter_id, tool_id = seed_users_and_tool(db_path)

    booking = create_booking(
        db_path,
        tool_id=tool_id,
        renter_id=renter_id,
        start_date="2026-12-15",
        end_date="2026-12-18",
    )

    assert booking["id"] is not None
    assert booking["tool_id"] == tool_id
    assert booking["renter_id"] == renter_id
    assert booking["start_date"] == "2026-12-15"
    assert booking["end_date"] == "2026-12-18"
    assert booking["status"] == "pending"

    fetched = get_booking(db_path, booking["id"])
    assert fetched is not None
    assert fetched["id"] == booking["id"]


def test_overlapping_active_booking_raises_conflict(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    _, renter_id, tool_id = seed_users_and_tool(db_path)

    create_booking(
        db_path,
        tool_id=tool_id,
        renter_id=renter_id,
        start_date="2026-12-15",
        end_date="2026-12-18",
    )

    with pytest.raises(BookingConflictError):
        create_booking(
            db_path,
            tool_id=tool_id,
            renter_id=renter_id,
            start_date="2026-12-17",
            end_date="2026-12-20",
        )


def test_cancelled_booking_does_not_block_overlapping_dates(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    _, renter_id, tool_id = seed_users_and_tool(db_path)

    first = create_booking(
        db_path,
        tool_id=tool_id,
        renter_id=renter_id,
        start_date="2026-12-15",
        end_date="2026-12-18",
    )
    updated = update_booking_status(db_path, first["id"], "cancelled")
    assert updated is not None
    assert updated["status"] == "cancelled"

    second = create_booking(
        db_path,
        tool_id=tool_id,
        renter_id=renter_id,
        start_date="2026-12-15",
        end_date="2026-12-18",
    )
    assert second["id"] != first["id"]


def test_invalid_date_range_or_unknown_ids_fail(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    _, renter_id, tool_id = seed_users_and_tool(db_path)

    with pytest.raises(sqlite3.IntegrityError):
        create_booking(
            db_path,
            tool_id=tool_id,
            renter_id=renter_id,
            start_date="2026-12-20",
            end_date="2026-12-18",
        )

    with pytest.raises(sqlite3.IntegrityError):
        create_booking(
            db_path,
            tool_id=9999,
            renter_id=renter_id,
            start_date="2026-12-15",
            end_date="2026-12-18",
        )
