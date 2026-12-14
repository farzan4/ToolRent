from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import run_m4_sandbox_suite, seed_rental_dataset
from toolrent.db import init_db


def test_m4_sandbox_suite(tmp_path, monkeypatch):
    db_path = tmp_path / "m4_sandbox.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=30)
    client = TestClient(app)

    summary = run_m4_sandbox_suite(
        db_path=db_path,
        client=client,
        tool_id=seeded["tool_ids"][0],
        renter_id=seeded["renter_ids"][0],
        other_renter_id=seeded["renter_ids"][1],
        center_lat=33.7592,
        center_lon=-117.9897,
        radius_km=10.0,
        iterations=3,
    )

    assert summary["overlap_edges"]["all_passed"] is True
    assert summary["lifecycle_edges"]["all_passed"] is True
    assert summary["spatial_experiment"]["unindexed_match_count"] == summary[
        "spatial_experiment"
    ]["indexed_match_count"]
    assert summary["all_passed"] is True
