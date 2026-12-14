from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import format_benchmark_report, measure_rental_flow_baseline, seed_rental_dataset
from toolrent.db import init_db


def test_repeatable_seed_and_formatted_report(tmp_path, monkeypatch):
    db_path = tmp_path / "seed_report.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=20)
    assert len(seeded["owner_ids"]) == 2
    assert len(seeded["renter_ids"]) == 2
    assert len(seeded["tool_ids"]) == 20

    client = TestClient(app)
    metrics = measure_rental_flow_baseline(
        db_path=db_path,
        client=client,
        renter_id=seeded["renter_ids"][0],
        other_renter_id=seeded["renter_ids"][1],
    )
    report = format_benchmark_report(metrics)

    assert "Conflict checks passed: True" in report
    assert "Search latency:" in report
    assert "Booking create latency:" in report
