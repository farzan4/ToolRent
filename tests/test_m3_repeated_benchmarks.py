from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import run_repeated_benchmarks, seed_rental_dataset
from toolrent.db import init_db


def test_repeated_benchmarks_mean_and_p95(tmp_path, monkeypatch):
    db_path = tmp_path / "repeated_bench.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=15)
    client = TestClient(app)

    summary = run_repeated_benchmarks(
        db_path=db_path,
        client=client,
        renter_id=seeded["renter_ids"][0],
        other_renter_id=seeded["renter_ids"][1],
        iterations=3,
    )

    assert summary["iterations"] == 3
    assert summary["conflict_accuracy"] == 1.0
    assert summary["search_latency_mean_ms"] >= 0.0
    assert summary["search_latency_p95_ms"] >= summary["search_latency_mean_ms"] - 1e-6
    assert summary["booking_create_latency_mean_ms"] >= 0.0
    assert (
        summary["booking_create_latency_p95_ms"]
        >= summary["booking_create_latency_mean_ms"] - 1e-6
    )
