"""Booking creation, status updates, and overlap validation for ToolRent."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from toolrent.db import DbPath

_VALID_STATUSES = frozenset({"pending", "confirmed", "cancelled", "completed"})
_ACTIVE_STATUSES = ("pending", "confirmed")


class BookingConflictError(ValueError):
    """Raised when a booking overlaps an existing active booking on the same tool."""


def _connect(db_path: DbPath) -> sqlite3.Connection:
    conn = sqlite3.connect(Path(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_booking(db_path: DbPath, booking_id: int) -> dict[str, Any] | None:
    """Fetch a single booking by ID, or None if not found."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def create_booking(
    db_path: DbPath,
    *,
    tool_id: int,
    renter_id: int,
    start_date: str,
    end_date: str,
    status: str = "pending",
) -> dict[str, Any]:
    """Create a booking if dates do not overlap an active booking for *tool_id*."""
    if status not in _VALID_STATUSES:
        raise ValueError(f"Invalid booking status: {status}")

    with _connect(db_path) as conn:
        if status in _ACTIVE_STATUSES:
            conflict = conn.execute(
                """
                SELECT id FROM bookings
                WHERE tool_id = ?
                  AND status IN ('pending', 'confirmed')
                  AND start_date <= ?
                  AND end_date >= ?
                """,
                (tool_id, end_date, start_date),
            ).fetchone()
            if conflict is not None:
                raise BookingConflictError(
                    f"Tool {tool_id} already has an active booking overlapping "
                    f"{start_date} to {end_date}"
                )

        cursor = conn.execute(
            """
            INSERT INTO bookings (
                tool_id,
                renter_id,
                start_date,
                end_date,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (tool_id, renter_id, start_date, end_date, status),
        )
        booking_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()

    if row is None:
        raise RuntimeError(f"Failed to retrieve newly created booking {booking_id}")
    return dict(row)


def update_booking_status(
    db_path: DbPath,
    booking_id: int,
    status: str,
) -> dict[str, Any] | None:
    """Update the status of an existing booking."""
    if status not in _VALID_STATUSES:
        raise ValueError(f"Invalid booking status: {status}")

    with _connect(db_path) as conn:
        cursor = conn.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (status, booking_id),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()

    return dict(row) if row is not None else None
def list_bookings_for_tool(db_path: DbPath, tool_id: int) -> list[dict[str, Any]]:
    """Return all bookings for *tool_id* ordered by start_date and id."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM bookings
            WHERE tool_id = ?
            ORDER BY start_date ASC, id ASC
            """,
            (tool_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_bookings_for_renter(db_path: DbPath, renter_id: int) -> list[dict[str, Any]]:
    """Return all bookings placed by *renter_id* ordered by start_date and id."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM bookings
            WHERE renter_id = ?
            ORDER BY start_date ASC, id ASC
            """,
            (renter_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def is_tool_available(
    db_path: DbPath,
    *,
    tool_id: int,
    start_date: str,
    end_date: str,
) -> bool:
    """Return True if *tool_id* has no active booking overlapping [start_date, end_date]."""
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    with _connect(db_path) as conn:
        conflict = conn.execute(
            """
            SELECT 1 FROM bookings
            WHERE tool_id = ?
              AND status IN ('pending', 'confirmed')
              AND start_date <= ?
              AND end_date >= ?
            LIMIT 1
            """,
            (tool_id, end_date, start_date),
        ).fetchone()
    return conflict is None
