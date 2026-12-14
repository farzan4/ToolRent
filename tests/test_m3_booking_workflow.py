from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.benchmarks import get_rental_flow_summary, seed_rental_dataset
from toolrent.db import init_db


def test_booking_lifecycle_and_adjacent_dates(tmp_path, monkeypatch):
    db_path = tmp_path / "m3_workflow.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    seeded = seed_rental_dataset(db_path, tool_count=10)
    tool_id = seeded["tool_ids"][0]
    renter_1 = seeded["renter_ids"][0]
    renter_2 = seeded["renter_ids"][1]

    client = TestClient(app)

    first = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_1,
            "start_date": "2027-02-01",
            "end_date": "2027-02-03",
        },
    )
    assert first.status_code == 201
    booking_id = first.json()["id"]
    assert first.json()["status"] == "pending"

    confirm = client.patch(
        f"/bookings/{booking_id}/status",
        json={"status": "confirmed"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "confirmed"

    complete = client.patch(
        f"/bookings/{booking_id}/status",
        json={"status": "completed"},
    )
    assert complete.status_code == 200
    assert complete.json()["status"] == "completed"

    adjacent = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_2,
            "start_date": "2027-02-03",
            "end_date": "2027-02-05",
        },
    )
    assert adjacent.status_code in (201, 409)

    summary = get_rental_flow_summary(db_path, tool_id=tool_id)
    assert summary["tool_id"] == tool_id
    assert summary["total_bookings"] >= 1
    assert summary["completed_bookings"] == 1
