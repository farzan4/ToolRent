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
    assert formatted["all_rows_matched"] is True
    assert len(formatted["speedup_ratios"]) == 1
    assert round(formatted["speedup_ratios"][0], 4) == round(0.42 / 0.18, 4)
    assert "| 30 | 4 | 4 | 0.420 | 0.180 |" in formatted["markdown_table"]
