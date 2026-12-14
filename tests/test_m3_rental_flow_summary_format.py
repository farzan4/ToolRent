from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import (
    format_rental_flow_summary,
    get_rental_flow_summary,
    seed_rental_dataset,
)
from toolrent.db import init_db


def test_format_rental_flow_summary(tmp_path, monkeypatch):
    db_path = tmp_path / "m3_summary_format.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=5)
    tool_id = seeded["tool_ids"][0]
    renter_id = seeded["renter_ids"][0]

    client = TestClient(app)
    resp = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2027-03-01",
            "end_date": "2027-03-03",
        },
    )
    assert resp.status_code == 201

    summary = get_rental_flow_summary(db_path, tool_id=tool_id)
    formatted = format_rental_flow_summary(summary)

    assert f"Tool ID: {tool_id}" in formatted
    assert "Total bookings: 1" in formatted
    assert "Pending bookings: 1" in formatted
    assert "Confirmed bookings: 0" in formatted
    assert "Completed bookings: 0" in formatted
    assert "Cancelled bookings: 0" in formatted
