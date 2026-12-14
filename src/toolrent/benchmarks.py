from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient


def measure_rental_flow_baseline(
    *,
    db_path: Path,
    client: TestClient,
    renter_id: int,
    other_renter_id: int,
) -> dict[str, Any]:
    with sqlite3.connect(db_path) as conn:
        row = conn.execute("SELECT id FROM tools ORDER BY id ASC LIMIT 1").fetchone()
    if row is None:
        raise ValueError("Expected at least one seeded tool in database")
    tool_id = int(row[0])

    t_search_start = time.perf_counter()
    avail_resp = client.get(
        "/tools/available",
        params={
            "latitude": 33.7592,
            "longitude": -117.9973,
            "radius_km": 15.0,
            "start_date": "2027-01-10",
            "end_date": "2027-01-12",
        },
    )
    search_latency_ms = (time.perf_counter() - t_search_start) * 1000
    assert avail_resp.status_code == 200
    available_ids = {item["id"] for item in avail_resp.json()}
    assert tool_id in available_ids

    t_book_start = time.perf_counter()
    book_resp = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2027-01-10",
            "end_date": "2027-01-12",
        },
    )
    booking_create_latency_ms = (time.perf_counter() - t_book_start) * 1000
    assert book_resp.status_code == 201
    booking_id = book_resp.json()["id"]

    overlap_resp = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-01-11",
            "end_date": "2027-01-14",
        },
    )
    assert overlap_resp.status_code == 409

    cancel_resp = client.patch(
        f"/bookings/{booking_id}/status",
        json={"status": "cancelled"},
    )
    assert cancel_resp.status_code == 200

    rebook_resp = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-01-11",
            "end_date": "2027-01-14",
        },
    )
    assert rebook_resp.status_code == 201

    return {
        "conflict_checks_passed": True,
        "search_latency_ms": round(search_latency_ms, 3),
        "booking_create_latency_ms": round(booking_create_latency_ms, 3),
    }
