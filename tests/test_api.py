from fastapi.testclient import TestClient

from toolrent.api import app
from toolrent.db import init_db


def test_health_and_tool_booking_flow(tmp_path, monkeypatch):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    monkeypatch.setenv("TOOLRENT_DB_PATH", str(db_path))

    client = TestClient(app)

    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

    owner = client.post(
        "/users",
        json={"name": "Owner One", "email": "owner1@example.com"},
    )
    assert owner.status_code == 201
    owner_id = owner.json()["id"]

    renter = client.post(
        "/users",
        json={"name": "Renter One", "email": "renter1@example.com"},
    )
    assert renter.status_code == 201
    renter_id = renter.json()["id"]

    tool = client.post(
        "/tools",
        json={
            "owner_id": owner_id,
            "title": "Angle Grinder",
            "category": "Grinders",
            "latitude": 33.7592,
            "longitude": -117.9973,
        },
    )
    assert tool.status_code == 201
    tool_id = tool.json()["id"]

    search = client.get(
        "/tools/available",
        params={
            "latitude": 33.7592,
            "longitude": -117.9973,
            "radius_km": 10.0,
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
        },
    )
    assert search.status_code == 200
    assert [t["id"] for t in search.json()] == [tool_id]

    booking = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
        },
    )
    assert booking.status_code == 201

    conflict = client.post(
        "/bookings",
        json={
            "tool_id": tool_id,
            "renter_id": renter_id,
            "start_date": "2026-12-21",
            "end_date": "2026-12-23",
        },
    )
    assert conflict.status_code == 409
