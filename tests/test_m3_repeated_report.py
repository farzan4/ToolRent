from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import format_benchmark_report, run_repeated_benchmarks, seed_rental_dataset
from toolrent.db import init_db


def test_format_repeated_benchmark_report(tmp_path, monkeypatch):
    db_path = tmp_path / "repeated_report.db"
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
    report = format_benchmark_report(summary)

    assert "Iterations: 3" in report
    assert "Conflict accuracy: 1.0" in report
    assert "Search latency mean:" in report
    assert "Search latency p95:" in report
    assert "Booking create latency mean:" in report
    assert "Booking create latency p95:" in report
