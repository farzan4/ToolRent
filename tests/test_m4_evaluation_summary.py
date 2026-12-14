from toolrent.benchmarks import format_m4_evaluation_summary


def test_format_m4_evaluation_summary():
    sandbox = {
        "overlap_edges": {"all_passed": True},
        "lifecycle_edges": {"all_passed": True},
        "spatial_experiment": {
            "tool_count": 30,
            "iterations": 3,
            "unindexed_match_count": 4,
            "indexed_match_count": 4,
            "unindexed_mean_ms": 0.42,
            "indexed_mean_ms": 0.18,
        },
        "all_passed": True,
    }
    sweep = [
        {
            "tool_count": 30,
            "unindexed_match_count": 4,
            "indexed_match_count": 4,
            "unindexed_mean_ms": 0.42,
            "indexed_mean_ms": 0.18,
        }
    ]

    formatted = format_m4_evaluation_summary(sandbox_summary=sandbox, sweep_results=sweep)

    assert formatted["all_passed"] is True
    assert formatted["spatial_parity"] is True
    assert "| 30 | 4 | 4 | 0.420 | 0.180 |" in formatted["markdown_table"]
