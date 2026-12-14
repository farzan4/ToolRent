"""Tool listing CRUD operations and spatial radius search for ToolRent."""

from __future__ import annotations

import math
import sqlite3
from pathlib import Path
from typing import Any

from toolrent.db import DbPath

EARTH_RADIUS_KM = 6371.0
_UPDATABLE_FIELDS = frozenset(
    {"title", "category", "latitude", "longitude", "description"}
)


def _connect(db_path: DbPath) -> sqlite3.Connection:
    conn = sqlite3.connect(Path(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def haversine_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Return great-circle distance in kilometers between two coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def create_tool(
    db_path: DbPath,
    *,
    owner_id: int,
    title: str,
    category: str,
    latitude: float,
    longitude: float,
    description: str | None = None,
) -> dict[str, Any]:
    """Insert a new tool listing and return the created record."""
    with _connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO tools (
                owner_id,
                title,
                category,
                latitude,
                longitude,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (owner_id, title, category, float(latitude), float(longitude), description),
        )
        tool_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM tools WHERE id = ?",
            (tool_id,),
        ).fetchone()

    if row is None:
        raise RuntimeError(f"Failed to retrieve newly created tool {tool_id}")
    return _row_to_dict(row)


def get_tool(db_path: DbPath, tool_id: int) -> dict[str, Any] | None:
    """Fetch a single tool listing by ID, or None if not found."""
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM tools WHERE id = ?",
            (tool_id,),
        ).fetchone()
    return _row_to_dict(row) if row is not None else None


def update_tool(
    db_path: DbPath,
    tool_id: int,
    **updates: Any,
) -> dict[str, Any] | None:
    """Update one or more fields on an existing tool listing."""
    if not updates:
        return get_tool(db_path, tool_id)

    invalid_fields = set(updates) - _UPDATABLE_FIELDS
    if invalid_fields:
        raise ValueError(f"Unsupported tool fields: {sorted(invalid_fields)}")

    assignments: list[str] = []
    params: list[Any] = []
    for key, value in updates.items():
        assignments.append(f"{key} = ?")
        if key in {"latitude", "longitude"} and value is not None:
            params.append(float(value))
        else:
            params.append(value)

    params.append(tool_id)
    sql = f"UPDATE tools SET {', '.join(assignments)} WHERE id = ?"

    with _connect(db_path) as conn:
        cursor = conn.execute(sql, params)
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM tools WHERE id = ?",
            (tool_id,),
        ).fetchone()

    return _row_to_dict(row) if row is not None else None


def delete_tool(db_path: DbPath, tool_id: int) -> bool:
    """Delete a tool listing by ID; return True if a row was deleted."""
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM tools WHERE id = ?",
            (tool_id,),
        )
        return cursor.rowcount > 0


def search_tools_within_radius(
    db_path: DbPath,
    *,
    latitude: float,
    longitude: float,
    radius_km: float,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Return tools within *radius_km* of *(latitude, longitude)* sorted by distance."""
    if radius_km < 0:
        raise ValueError("radius_km must be non-negative")

    query = "SELECT * FROM tools"
    params: list[Any] = []
    if category is not None:
        query += " WHERE category = ?"
        params.append(category)

    with _connect(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    matches: list[dict[str, Any]] = []
    for row in rows:
        item = _row_to_dict(row)
        dist = haversine_km(
            float(latitude),
            float(longitude),
            float(item["latitude"]),
            float(item["longitude"]),
        )
        if dist <= radius_km:
            item["distance_km"] = round(dist, 4)
            matches.append(item)

    matches.sort(key=lambda entry: entry["distance_km"])
    return matches
def search_available_tools_within_radius(
    db_path: DbPath,
    *,
    latitude: float,
    longitude: float,
    radius_km: float,
    start_date: str,
    end_date: str,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Return tools within *radius_km* (and optional *category*) available for [start_date, end_date]."""
    from toolrent.bookings import is_tool_available

    candidates = search_tools_within_radius(
        db_path,
        latitude=latitude,
        longitude=longitude,
        radius_km=radius_km,
        category=category,
    )
    return [
        tool
        for tool in candidates
        if is_tool_available(
            db_path,
            tool_id=tool["id"],
            start_date=start_date,
            end_date=end_date,
        )
    ]
