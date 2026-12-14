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
def seed_rental_dataset(db_path: Path, *, tool_count: int = 25) -> dict[str, list[int]]:
    if tool_count < 1:
        raise ValueError("tool_count must be at least 1")

    with sqlite3.connect(db_path) as conn:
        owner_a = int(
            conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Seed Owner A", "seed.ownera@example.com"),
            ).lastrowid
        )
        owner_b = int(
            conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Seed Owner B", "seed.ownerb@example.com"),
            ).lastrowid
        )
        renter_1 = int(
            conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Seed Renter 1", "seed.renter1@example.com"),
            ).lastrowid
        )
        renter_2 = int(
            conn.execute(
                "INSERT INTO users (name, email) VALUES (?, ?)",
                ("Seed Renter 2", "seed.renter2@example.com"),
            ).lastrowid
        )
        conn.commit()

    from toolrent.tools import create_tool

    tool_ids: list[int] = []
    for idx in range(tool_count):
        created = create_tool(
            db_path,
            owner_id=owner_a if idx % 2 == 0 else owner_b,
            title=f"Seed Tool {idx}",
            category="Power Tools" if idx % 2 == 0 else "Hand Tools",
            latitude=33.7592 + (idx * 0.001),
            longitude=-117.9973 - (idx * 0.001),
        )
        tool_ids.append(int(created["id"]))

    return {
        "owner_ids": [owner_a, owner_b],
        "renter_ids": [renter_1, renter_2],
        "tool_ids": tool_ids,
    }


def format_benchmark_report(metrics: dict[str, Any]) -> str:
    return "\n".join(
        [
            "M3 Rental Flow Baseline Report",
            f"Conflict checks passed: {metrics['conflict_checks_passed']}",
            f"Search latency: {metrics['search_latency_ms']} ms",
            f"Booking create latency: {metrics['booking_create_latency_ms']} ms",
        ]
    )
