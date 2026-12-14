from toolrent.benchmarks import run_spatial_query_experiment, seed_rental_dataset
from toolrent.db import init_db


def test_spatial_query_experiment_parity_and_metrics(tmp_path):
    db_path = tmp_path / "m4_spatial.db"
    init_db(db_path)
    seed_rental_dataset(db_path, tool_count=50)

    result = run_spatial_query_experiment(
        db_path,
        center_lat=33.7592,
        center_lon=-117.9897,
        radius_km=10.0,
        iterations=5,
    )

    assert result["tool_count"] == 50
    assert result["iterations"] == 5
    assert result["unindexed_match_count"] == result["indexed_match_count"]
    assert result["unindexed_mean_ms"] >= 0.0
    assert result["indexed_mean_ms"] >= 0.0
