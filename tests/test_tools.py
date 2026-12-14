import sqlite3

import pytest

from toolrent.db import init_db
from toolrent.tools import (
    create_tool,
    delete_tool,
    get_tool,
    search_tools_within_radius,
    update_tool,
)


def seed_user(db_path, *, name="Alex Rivera", email="alex@example.com"):
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            (name, email),
        )
        return cur.lastrowid


def test_create_and_get_tool(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    owner_id = seed_user(db_path)

    created = create_tool(
        db_path,
        owner_id=owner_id,
        title="Rotary Hammer Drill",
        category="Power Tools",
        latitude=33.7592,
        longitude=-117.9973,
        description="SDS-plus corded hammer drill",
    )

    assert created["id"] is not None
    assert created["owner_id"] == owner_id
    assert created["title"] == "Rotary Hammer Drill"
    assert created["category"] == "Power Tools"
    assert created["latitude"] == pytest.approx(33.7592)
    assert created["longitude"] == pytest.approx(-117.9973)
    assert created["description"] == "SDS-plus corded hammer drill"

    fetched = get_tool(db_path, created["id"])
    assert fetched is not None
    assert fetched["id"] == created["id"]
    assert fetched["title"] == "Rotary Hammer Drill"


def test_get_missing_tool_returns_none(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)

    assert get_tool(db_path, 9999) is None


def test_create_tool_rejects_unknown_owner(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)

    with pytest.raises(sqlite3.IntegrityError):
        create_tool(
            db_path,
            owner_id=999,
            title="Angle Grinder",
            category="Power Tools",
            latitude=33.7592,
            longitude=-117.9973,
        )


def test_update_and_delete_tool(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    owner_id = seed_user(db_path)

    tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Tile Saw",
        category="Saws",
        latitude=33.7592,
        longitude=-117.9973,
        description="Wet tile saw",
    )

    updated = update_tool(
        db_path,
        tool["id"],
        title="7-inch Wet Tile Saw",
        description="Includes diamond blade",
    )
    assert updated is not None
    assert updated["title"] == "7-inch Wet Tile Saw"
    assert updated["description"] == "Includes diamond blade"
    assert updated["category"] == "Saws"

    assert delete_tool(db_path, tool["id"]) is True
    assert get_tool(db_path, tool["id"]) is None
    assert delete_tool(db_path, tool["id"]) is False


def test_search_tools_within_radius_filters_and_sorts_by_distance(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    owner_id = seed_user(db_path)

    # Origin: Westminster, CA
    origin_lat, origin_lon = 33.7592, -117.9973

    near_tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Pressure Washer",
        category="Cleaning",
        latitude=33.7879,
        longitude=-118.0267,
    )
    mid_tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Concrete Mixer",
        category="Concrete",
        latitude=33.8366,
        longitude=-117.9143,
    )
    far_tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Miter Saw",
        category="Saws",
        latitude=34.0522,
        longitude=-118.2437,
    )

    within_15km = search_tools_within_radius(
        db_path,
        latitude=origin_lat,
        longitude=origin_lon,
        radius_km=15.0,
    )
    ids = [item["id"] for item in within_15km]

    assert near_tool["id"] in ids
    assert mid_tool["id"] in ids
    assert far_tool["id"] not in ids
    assert ids.index(near_tool["id"]) < ids.index(mid_tool["id"])
def test_search_tools_edge_cases_and_category_filter(tmp_path):
    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    owner_id = seed_user(db_path, name="Spatial Tester", email="spatial@example.com")

    origin_lat, origin_lon = 33.7592, -117.9973
    exact_tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Laser Level",
        category="Measuring",
        latitude=origin_lat,
        longitude=origin_lon,
    )
    saw_tool = create_tool(
        db_path,
        owner_id=owner_id,
        title="Circular Saw",
        category="Saws",
        latitude=33.7650,
        longitude=-117.9973,
    )

    zero_radius = search_tools_within_radius(
        db_path,
        latitude=origin_lat,
        longitude=origin_lon,
        radius_km=0.0,
    )
    assert [t["id"] for t in zero_radius] == [exact_tool["id"]]

    saws_only = search_tools_within_radius(
        db_path,
        latitude=origin_lat,
        longitude=origin_lon,
        radius_km=10.0,
        category="Saws",
    )
    assert [t["id"] for t in saws_only] == [saw_tool["id"]]

    with pytest.raises(ValueError):
        search_tools_within_radius(
            db_path,
            latitude=origin_lat,
            longitude=origin_lon,
            radius_km=-1.0,
        )


def test_search_tools_benchmark_latency(tmp_path):
    import time

    db_path = tmp_path / "toolrent_bench.db"
    init_db(db_path)
    owner_id = seed_user(db_path, name="Bench Owner", email="bench@example.com")

    for i in range(250):
        create_tool(
            db_path,
            owner_id=owner_id,
            title=f"Tool {i}",
            category="Power Tools" if i % 2 == 0 else "Hand Tools",
            latitude=33.70 + (i % 25) * 0.01,
            longitude=-118.10 + (i // 25) * 0.01,
        )

    start = time.perf_counter()
    results = search_tools_within_radius(
        db_path,
        latitude=33.7592,
        longitude=-117.9973,
        radius_km=15.0,
    )
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert len(results) > 0
    assert elapsed_ms < 500.0
def test_search_available_tools_within_radius_filters_booked_tools(tmp_path):
    from toolrent.bookings import create_booking, update_booking_status
    from toolrent.tools import search_available_tools_within_radius

    db_path = tmp_path / "toolrent.db"
    init_db(db_path)
    owner_id = seed_user(db_path, name="Owner One", email="owner1@example.com")
    renter_id = seed_user(db_path, name="Renter One", email="renter1@example.com")

    drill = create_tool(
        db_path,
        owner_id=owner_id,
        title="Cordless Drill",
        category="Drills",
        latitude=33.7592,
        longitude=-117.9973,
    )
    sander = create_tool(
        db_path,
        owner_id=owner_id,
        title="Orbital Sander",
        category="Sanders",
        latitude=33.7610,
        longitude=-117.9980,
    )

    booking = create_booking(
        db_path,
        tool_id=drill["id"],
        renter_id=renter_id,
        start_date="2026-12-20",
        end_date="2026-12-23",
    )

    available_during_booking = search_available_tools_within_radius(
        db_path,
        latitude=33.7592,
        longitude=-117.9973,
        radius_km=10.0,
        start_date="2026-12-21",
        end_date="2026-12-22",
    )
    assert [t["id"] for t in available_during_booking] == [sander["id"]]

    update_booking_status(db_path, booking["id"], "cancelled")
    available_after_cancel = search_available_tools_within_radius(
        db_path,
        latitude=33.7592,
        longitude=-117.9973,
        radius_km=10.0,
        start_date="2026-12-21",
        end_date="2026-12-22",
    )
    assert {t["id"] for t in available_after_cancel} == {drill["id"], sander["id"]}
