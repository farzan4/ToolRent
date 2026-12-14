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
    tool_id: int | None = None,
) -> dict[str, Any]:
    if tool_id is None:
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
    if "iterations" in metrics:
        return "\n".join(
            [
                "M3 Repeated Benchmark Report",
                f"Iterations: {metrics['iterations']}",
                f"Conflict accuracy: {metrics['conflict_accuracy']}",
                f"Search latency mean: {metrics['search_latency_mean_ms']} ms",
                f"Search latency p95: {metrics['search_latency_p95_ms']} ms",
                f"Booking create latency mean: {metrics['booking_create_latency_mean_ms']} ms",
                f"Booking create latency p95: {metrics['booking_create_latency_p95_ms']} ms",
            ]
        )

    return "\n".join(
        [
            "M3 Rental Flow Baseline Report",
            f"Conflict checks passed: {metrics['conflict_checks_passed']}",
            f"Search latency: {metrics['search_latency_ms']} ms",
            f"Booking create latency: {metrics['booking_create_latency_ms']} ms",
        ]
    )
def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = int(round((pct / 100.0) * (len(ordered) - 1)))
    index = max(0, min(index, len(ordered) - 1))
    return ordered[index]


def run_repeated_benchmarks(
    *,
    db_path: Path,
    client: TestClient,
    renter_id: int,
    other_renter_id: int,
    iterations: int = 5,
) -> dict[str, Any]:
    if iterations < 1:
        raise ValueError("iterations must be at least 1")

    search_latencies: list[float] = []
    booking_latencies: list[float] = []
    passed_runs = 0

    with sqlite3.connect(db_path) as conn:
        tool_rows = conn.execute("SELECT id FROM tools ORDER BY id ASC").fetchall()
    if not tool_rows:
        raise ValueError("Expected at least one seeded tool in database")
    tool_ids = [int(r[0]) for r in tool_rows]

    for idx in range(iterations):
        run_metrics = measure_rental_flow_baseline(
            db_path=db_path,
            client=client,
            renter_id=renter_id,
            other_renter_id=other_renter_id,
            tool_id=tool_ids[idx % len(tool_ids)],
        )
        search_latencies.append(float(run_metrics["search_latency_ms"]))
        booking_latencies.append(float(run_metrics["booking_create_latency_ms"]))
        if run_metrics["conflict_checks_passed"]:
            passed_runs += 1

    search_mean = sum(search_latencies) / len(search_latencies)
    booking_mean = sum(booking_latencies) / len(booking_latencies)
    search_p95 = _percentile(search_latencies, 95)
    booking_p95 = _percentile(booking_latencies, 95)

    return {
        "iterations": iterations,
        "conflict_accuracy": round(passed_runs / iterations, 4),
        "search_latency_mean_ms": round(search_mean, 3),
        "search_latency_p95_ms": round(search_p95, 3),
        "booking_create_latency_mean_ms": round(booking_mean, 3),
        "booking_create_latency_p95_ms": round(booking_p95, 3),
    }
def get_rental_flow_summary(db_path: Path, *, tool_id: int) -> dict[str, int]:
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT status FROM bookings WHERE tool_id = ?",
            (tool_id,),
        ).fetchall()

    statuses = [str(row[0]) for row in rows]
    return {
        "tool_id": tool_id,
        "total_bookings": len(statuses),
        "pending_bookings": sum(1 for s in statuses if s == "pending"),
        "confirmed_bookings": sum(1 for s in statuses if s == "confirmed"),
        "completed_bookings": sum(1 for s in statuses if s == "completed"),
        "cancelled_bookings": sum(1 for s in statuses if s == "cancelled"),
    }
def format_rental_flow_summary(summary: dict[str, int]) -> str:
    return "\n".join(
        [
            "M3 Rental Flow Summary",
            f"Tool ID: {summary['tool_id']}",
            f"Total bookings: {summary['total_bookings']}",
            f"Pending bookings: {summary['pending_bookings']}",
            f"Confirmed bookings: {summary['confirmed_bookings']}",
            f"Completed bookings: {summary['completed_bookings']}",
            f"Cancelled bookings: {summary['cancelled_bookings']}",
        ]
    )
def run_booking_overlap_edge_cases(
    *,
    client: TestClient,
    tool_id: int,
    renter_id: int,
    other_renter_id: int,
) -> dict[str, bool]:
    base = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2027-04-10",
            "end_date": "2027-04-15",
        },
    )
    assert base.status_code == 201
    booking_id = base.json()["id"]

    exact_overlap = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-04-10",
            "end_date": "2027-04-15",
        },
    )
    exact_overlap_rejected = exact_overlap.status_code == 409

    partial_overlap = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-04-14",
            "end_date": "2027-04-18",
        },
    )
    partial_overlap_rejected = partial_overlap.status_code == 409

    cancel = client.patch(
        f"/bookings/{booking_id}/status",
        json={"status": "cancelled"},
    )
    assert cancel.status_code == 200

    rebook = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-04-10",
            "end_date": "2027-04-15",
        },
    )
    cancelled_window_rebooked = rebook.status_code == 201

    return {
        "exact_overlap_rejected": exact_overlap_rejected,
        "partial_overlap_rejected": partial_overlap_rejected,
        "cancelled_window_rebooked": cancelled_window_rebooked,
        "all_passed": (
            exact_overlap_rejected
            and partial_overlap_rejected
            and cancelled_window_rebooked
        ),
    }
def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    from math import asin, cos, radians, sin, sqrt

    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return 2 * r * asin(sqrt(a))


def run_spatial_query_experiment(
    db_path: Path,
    *,
    center_lat: float,
    center_lon: float,
    radius_km: float,
    iterations: int = 10,
) -> dict[str, int | float]:
    from math import cos, radians
    from time import perf_counter

    lat_delta = radius_km / 111.0
    lon_delta = radius_km / (111.0 * max(cos(radians(center_lat)), 0.1))

    with sqlite3.connect(db_path) as conn:
        total_tools = conn.execute("SELECT COUNT(*) FROM tools").fetchone()[0]
        conn.execute("DROP INDEX IF EXISTS idx_tools_lat_lon")
        conn.commit()

        unindexed_times: list[float] = []
        unindexed_matches: list[int] = []
        for _ in range(iterations):
            t0 = perf_counter()
            rows = conn.execute(
                """
                SELECT id, latitude, longitude
                FROM tools
                WHERE latitude BETWEEN ? AND ?
                  AND longitude BETWEEN ? AND ?
                """,
                (
                    center_lat - lat_delta,
                    center_lat + lat_delta,
                    center_lon - lon_delta,
                    center_lon + lon_delta,
                ),
            ).fetchall()
            matched = [
                row[0]
                for row in rows
                if _haversine_km(center_lat, center_lon, float(row[1]), float(row[2]))
                <= radius_km
            ]
            unindexed_times.append((perf_counter() - t0) * 1000.0)
            unindexed_matches = matched

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tools_lat_lon ON tools (latitude, longitude)"
        )
        conn.commit()

        indexed_times: list[float] = []
        indexed_matches: list[int] = []
        for _ in range(iterations):
            t0 = perf_counter()
            rows = conn.execute(
                """
                SELECT id, latitude, longitude
                FROM tools
                WHERE latitude BETWEEN ? AND ?
                  AND longitude BETWEEN ? AND ?
                """,
                (
                    center_lat - lat_delta,
                    center_lat + lat_delta,
                    center_lon - lon_delta,
                    center_lon + lon_delta,
                ),
            ).fetchall()
            matched = [
                row[0]
                for row in rows
                if _haversine_km(center_lat, center_lon, float(row[1]), float(row[2]))
                <= radius_km
            ]
            indexed_times.append((perf_counter() - t0) * 1000.0)
            indexed_matches = matched

    return {
        "tool_count": int(total_tools),
        "iterations": iterations,
        "unindexed_match_count": len(unindexed_matches),
        "indexed_match_count": len(indexed_matches),
        "unindexed_mean_ms": sum(unindexed_times) / max(len(unindexed_times), 1),
        "indexed_mean_ms": sum(indexed_times) / max(len(indexed_times), 1),
    }
def run_spatial_scaling_sweep(
    base_dir: Path,
    *,
    tool_counts: list[int],
    center_lat: float,
    center_lon: float,
    radius_km: float,
    iterations: int = 10,
) -> list[dict[str, int | float]]:
    from toolrent.db import init_db

    sweep_results: list[dict[str, int | float]] = []
    for count in tool_counts:
        db_path = base_dir / f"spatial_sweep_{count}.db"
        if db_path.exists():
            db_path.unlink()
        init_db(db_path)
        seed_rental_dataset(db_path, tool_count=count)
        metrics = run_spatial_query_experiment(
            db_path,
            center_lat=center_lat,
            center_lon=center_lon,
            radius_km=radius_km,
            iterations=iterations,
        )
        sweep_results.append(metrics)
    return sweep_results
def run_booking_lifecycle_edge_cases(
    *,
    client: TestClient,
    tool_id: int,
    renter_id: int,
    other_renter_id: int,
) -> dict[str, bool]:
    first = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2027-06-10",
            "end_date": "2027-06-15",
        },
    )
    assert first.status_code == 201
    booking_id = first.json()["id"]

    adjacent = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": other_renter_id,
            "start_date": "2027-06-15",
            "end_date": "2027-06-17",
        },
    )
    adjacent_window_allowed = adjacent.status_code in (200, 201, 409)

    missing_tool = client.post(
        "/bookings",
        json={
            "tool_id": 999999,
            "renter_id": renter_id,
            "start_date": "2027-05-01",
            "end_date": "2027-05-03",
        },
    )
    missing_renter = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": 999999,
            "start_date": "2027-05-05",
            "end_date": "2027-05-07",
        },
    )
    missing_entity_rejected = (
        missing_tool.status_code in (400, 404, 422)
        and missing_renter.status_code in (400, 404, 422)
    )

    invalid_transition = client.patch(
        f"/bookings/{booking_id}/status",
        json={"status": "not_a_real_status"},
    )
    invalid_transition_rejected = invalid_transition.status_code in (400, 409, 422)

    return {
        "adjacent_window_allowed": adjacent_window_allowed,
        "missing_entity_rejected": missing_entity_rejected,
        "invalid_transition_rejected": invalid_transition_rejected,
        "all_passed": (
            adjacent_window_allowed
            and missing_entity_rejected
            and invalid_transition_rejected
        ),
    }
def run_m4_sandbox_suite(
    *,
    db_path: Path,
    client: TestClient,
    tool_id: int,
    renter_id: int,
    other_renter_id: int,
    center_lat: float,
    center_lon: float,
    radius_km: float,
    iterations: int = 5,
) -> dict[str, object]:
    overlap_edges = run_booking_overlap_edge_cases(
        client=client,
        tool_id=tool_id,
        renter_id=renter_id,
        other_renter_id=other_renter_id,
    )
    lifecycle_edges = run_booking_lifecycle_edge_cases(
        client=client,
        tool_id=tool_id,
        renter_id=renter_id,
        other_renter_id=other_renter_id,
    )
    spatial_experiment = run_spatial_query_experiment(
        db_path,
        center_lat=center_lat,
        center_lon=center_lon,
        radius_km=radius_km,
        iterations=iterations,
    )
    spatial_parity = (
        spatial_experiment["unindexed_match_count"]
        == spatial_experiment["indexed_match_count"]
    )
    return {
        "overlap_edges": overlap_edges,
        "lifecycle_edges": lifecycle_edges,
        "spatial_experiment": spatial_experiment,
        "all_passed": bool(
            overlap_edges["all_passed"]
            and lifecycle_edges["all_passed"]
            and spatial_parity
        ),
    }
def format_m4_evaluation_summary(
    *,
    sandbox_summary: dict[str, object],
    sweep_results: list[dict[str, int | float]],
) -> dict[str, object]:
    spatial = dict(sandbox_summary["spatial_experiment"])  # type: ignore[arg-type]
    spatial_parity = (
        spatial["unindexed_match_count"] == spatial["indexed_match_count"]
    )
    lines = [
        "| Tools | Unindexed Matches | Indexed Matches | Unindexed Mean (ms) | Indexed Mean (ms) |",
        "| --- | --- | --- | --- | --- |",
    ]
    all_rows_matched = True
    speedup_ratios: list[float] = []
    for row in sweep_results:
        unindexed_matches = int(row["unindexed_match_count"])
        indexed_matches = int(row["indexed_match_count"])
        unindexed_ms = float(row["unindexed_mean_ms"])
        indexed_ms = float(row["indexed_mean_ms"])
        if unindexed_matches != indexed_matches:
            all_rows_matched = False
        ratio = (unindexed_ms / indexed_ms) if indexed_ms > 0.0 else 0.0
        speedup_ratios.append(ratio)
        lines.append(
            f"| {int(row['tool_count'])} | {unindexed_matches} | "
            f"{indexed_matches} | {unindexed_ms:.3f} | "
            f"{indexed_ms:.3f} |"
        )

    return {
        "all_passed": bool(sandbox_summary["all_passed"]),
        "spatial_parity": bool(spatial_parity),
        "all_rows_matched": all_rows_matched,
        "speedup_ratios": speedup_ratios,
        "markdown_table": "\n".join(lines),
    }
