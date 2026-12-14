from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from toolrent.bookings import (
    create_booking,
    is_tool_available,
    list_bookings_for_renter,
    list_bookings_for_tool,
    update_booking_status,
)
from toolrent.tools import (
    create_tool,
    search_available_tools_within_radius,
    search_tools_within_radius,
)

app = FastAPI(title="ToolRent API")


def _db_path() -> Path:
    return Path(os.environ.get("TOOLRENT_DB_PATH", "toolrent.db"))


def _connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    return conn


class UserCreate(BaseModel):
    name: str
    email: str


class ToolCreate(BaseModel):
    owner_id: int
    title: str
    category: str
    latitude: float
    longitude: float


class BookingCreate(BaseModel):
    tool_id: int
    renter_id: int
    start_date: str
    end_date: str


class BookingStatusUpdate(BaseModel):
    status: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/users", status_code=201)
def create_user_endpoint(payload: UserCreate) -> dict[str, Any]:
    with _connect_db() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            (payload.name, payload.email),
        )
        row = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
    return dict(row)


@app.post("/tools", status_code=201)
def create_tool_endpoint(payload: ToolCreate) -> dict[str, Any]:
    try:
        return create_tool(
            _db_path(),
            owner_id=payload.owner_id,
            title=payload.title,
            category=payload.category,
            latitude=payload.latitude,
            longitude=payload.longitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/tools/search")
def search_tools_endpoint(
    latitude: float = Query(...),
    longitude: float = Query(...),
    radius_km: float = Query(...),
    category: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    try:
        return search_tools_within_radius(
            _db_path(),
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            category=category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/tools/available")
def search_available_tools_endpoint(
    latitude: float = Query(...),
    longitude: float = Query(...),
    radius_km: float = Query(...),
    start_date: str = Query(...),
    end_date: str = Query(...),
    category: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    try:
        return search_available_tools_within_radius(
            _db_path(),
            latitude=latitude,
            longitude=longitude,
            radius_km=radius_km,
            start_date=start_date,
            end_date=end_date,
            category=category,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/tools/{tool_id}/availability")
def tool_availability_endpoint(
    tool_id: int,
    start_date: str = Query(...),
    end_date: str = Query(...),
) -> dict[str, bool]:
    try:
        available = is_tool_available(
            _db_path(),
            tool_id=tool_id,
            start_date=start_date,
            end_date=end_date,
        )
        return {"available": available}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/bookings", status_code=201)
def create_booking_endpoint(payload: BookingCreate) -> dict[str, Any]:
    try:
        return create_booking(
            _db_path(),
            tool_id=payload.tool_id,
            renter_id=payload.renter_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
    except ValueError as exc:
        msg = str(exc)
        status_code = 409 if "overlap" in msg.lower() or "conflict" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=404, detail="Referenced tool or renter not found"
        ) from exc


@app.get("/bookings/tool/{tool_id}")
def list_bookings_by_tool_endpoint(tool_id: int) -> list[dict[str, Any]]:
    return list_bookings_for_tool(_db_path(), tool_id)


@app.get("/bookings/renter/{renter_id}")
def list_bookings_by_renter_endpoint(renter_id: int) -> list[dict[str, Any]]:
    return list_bookings_for_renter(_db_path(), renter_id)


@app.patch("/bookings/{booking_id}/status")
def update_booking_status_endpoint(
    booking_id: int,
    payload: BookingStatusUpdate,
) -> dict[str, Any]:
    try:
        return update_booking_status(_db_path(), booking_id, payload.status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
