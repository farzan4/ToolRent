from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import run_booking_overlap_edge_cases, seed_rental_dataset
from toolrent.db import init_db


def test_booking_overlap_edge_cases(tmp_path, monkeypatch):
    db_path = tmp_path / "m4_booking_edges.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=5)
    client = TestClient(app)

    result = run_booking_overlap_edge_cases(
        client=client,
        tool_id=seeded["tool_ids"][0],
        renter_id=seeded["renter_ids"][0],
        other_renter_id=seeded["renter_ids"][1],
    )

    assert result["exact_overlap_rejected"] is True
    assert result["partial_overlap_rejected"] is True
    assert result["cancelled_window_rebooked"] is True
    assert result["all_passed"] is True
