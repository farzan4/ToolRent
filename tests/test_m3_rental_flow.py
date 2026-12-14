import time
from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.db import init_db
from toolrent.tools import create_tool


def _insert_user(db_path, name: str, email: str) -> int:
    import sqlite3

    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            (name, email),
        )
        return int(cur.lastrowid)


def test_seed_rental_flow_conflict_accuracy_and_baseline_latency(tmp_path, monkeypatch):
    from toolrent.benchmarks import measure_rental_flow_baseline

    db_path = tmp_path / "m3_baseline.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    owner_a = _insert_user(db_path, "Owner A", "ownera@example.com")
    owner_b = _insert_user(db_path, "Owner B", "ownerb@example.com")
    renter_1 = _insert_user(db_path, "Renter 1", "renter1@example.com")
    renter_2 = _insert_user(db_path, "Renter 2", "renter2@example.com")

    for i in range(25):
        create_tool(
            db_path,
            owner_id=owner_a if i % 2 == 0 else owner_b,
            title=f"Seed Tool {i}",
            category="Power Tools" if i % 2 == 0 else "Hand Tools",
            latitude=33.7592 + (i * 0.001),
            longitude=-117.9973 - (i * 0.001),
        )

    client = TestClient(app)
    t0 = time.perf_counter()
    metrics = measure_rental_flow_baseline(
        db_path=db_path,
        client=client,
        renter_id=renter_1,
        other_renter_id=renter_2,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000

    assert metrics["conflict_checks_passed"] is True
    assert metrics["search_latency_ms"] >= 0.0
    assert metrics["booking_create_latency_ms"] >= 0.0
    assert elapsed_ms < 5000.0
