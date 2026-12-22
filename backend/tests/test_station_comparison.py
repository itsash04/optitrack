from types import SimpleNamespace

import pytest

from app.station_comparison import calculate_station_comparison


def make_rows(count=12):
    rows = []
    for i in range(count):
        reference = 49.5 + i * 0.04 + ((i % 3) - 1) * 0.01
        comparison = reference + 0.10 + ((i % 4) - 1.5) * 0.008
        rows.append(SimpleNamespace(sample_id=f"P-{i:02d}", station_id="OPT-01", measured_value=reference))
        rows.append(SimpleNamespace(sample_id=f"P-{i:02d}", station_id="OPT-02", measured_value=comparison))
    return rows


def test_station_comparison_uses_paired_samples_and_returns_agreement_metrics():
    result = calculate_station_comparison(make_rows(), "OPT-01", "OPT-02")
    assert result["pair_count"] == 12
    assert result["correlation"] > 0.99
    assert result["agreement"]["mean_bias"] == pytest.approx(0.10, abs=0.02)
    assert result["agreement"]["mae"] >= 0
    assert result["agreement"]["rmse"] >= result["agreement"]["mae"]
    assert len(result["points"]) == 12


def test_station_comparison_rejects_same_station():
    with pytest.raises(ValueError, match="two different stations"):
        calculate_station_comparison(make_rows(), "OPT-01", "OPT-01")


def test_station_comparison_rejects_insufficient_pairs():
    rows = make_rows(2)
    with pytest.raises(ValueError, match="At least three paired samples"):
        calculate_station_comparison(rows, "OPT-01", "OPT-02")


def test_station_comparison_rejects_duplicate_station_sample():
    rows = make_rows()
    rows.append(SimpleNamespace(sample_id="P-00", station_id="OPT-01", measured_value=49.5))
    with pytest.raises(ValueError, match="Duplicate measurement"):
        calculate_station_comparison(rows, "OPT-01", "OPT-02")


def test_station_comparison_only_pairs_intersection():
    rows = make_rows(5)
    rows = [row for row in rows if not (row.sample_id == "P-04" and row.station_id == "OPT-02")]
    result = calculate_station_comparison(rows, "OPT-01", "OPT-02")
    assert result["pair_count"] == 4
