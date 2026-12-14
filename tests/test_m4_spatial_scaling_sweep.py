from toolrent.benchmarks import run_spatial_scaling_sweep


def test_spatial_scaling_sweep(tmp_path):
    results = run_spatial_scaling_sweep(
        tmp_path,
        tool_counts=[25, 100],
        center_lat=33.7592,
        center_lon=-117.9897,
        radius_km=10.0,
        iterations=3,
    )

    assert len(results) == 2
    assert results[0]["tool_count"] == 25
    assert results[1]["tool_count"] == 100
    for entry in results:
        assert entry["iterations"] == 3
        assert entry["unindexed_match_count"] == entry["indexed_match_count"]
        assert entry["unindexed_mean_ms"] >= 0.0
        assert entry["indexed_mean_ms"] >= 0.0
