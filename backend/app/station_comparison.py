from __future__ import annotations

from math import sqrt
from statistics import mean, stdev
from typing import Iterable


def calculate_station_comparison(rows: Iterable[object], reference_station_id: str, comparison_station_id: str) -> dict:
    """Compare paired samples using correlation, regression, error and Bland-Altman agreement.

    Each row must expose sample_id, station_id and measured_value. The function pairs
    values by sample_id; it never compares unpaired observations.
    """
    reference_station_id = reference_station_id.strip().upper()
    comparison_station_id = comparison_station_id.strip().upper()
    if reference_station_id == comparison_station_id:
        raise ValueError("Choose two different stations for comparison.")

    by_sample: dict[str, dict[str, float]] = {}
    for row in rows:
        sample_id = str(row.sample_id)
        station_id = str(row.station_id).strip().upper()
        if station_id not in {reference_station_id, comparison_station_id}:
            continue
        slot = by_sample.setdefault(sample_id, {})
        if station_id in slot:
            raise ValueError(f"Duplicate measurement for sample '{sample_id}' at station '{station_id}'.")
        slot[station_id] = float(row.measured_value)

    pairs = [
        (sample_id, values[reference_station_id], values[comparison_station_id])
        for sample_id, values in sorted(by_sample.items())
        if reference_station_id in values and comparison_station_id in values
    ]
    if len(pairs) < 3:
        raise ValueError(
            f"At least three paired samples are required; found {len(pairs)} for "
            f"'{reference_station_id}' and '{comparison_station_id}'."
        )

    x = [pair[1] for pair in pairs]
    y = [pair[2] for pair in pairs]
    differences = [right - left for left, right in zip(x, y)]
    means = [(left + right) / 2 for left, right in zip(x, y)]

    mean_x, mean_y = mean(x), mean(y)
    x_var_sum = sum((value - mean_x) ** 2 for value in x)
    y_var_sum = sum((value - mean_y) ** 2 for value in y)
    covariance_sum = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y))
    if x_var_sum <= 0 or y_var_sum <= 0:
        raise ValueError("Both stations need non-zero variation to calculate correlation.")

    correlation = covariance_sum / sqrt(x_var_sum * y_var_sum)
    slope = covariance_sum / x_var_sum
    intercept = mean_y - slope * mean_x
    residuals = [actual - (slope * expected + intercept) for expected, actual in zip(x, y)]
    sst = y_var_sum
    sse = sum(value * value for value in residuals)
    r_squared = max(0.0, min(1.0, 1 - sse / sst)) if sst else None

    bias = mean(differences)
    sd_difference = stdev(differences) if len(differences) > 1 else 0.0
    mae = mean(abs(value) for value in differences)
    rmse = sqrt(mean(value * value for value in differences))
    lower_loa = bias - 1.96 * sd_difference
    upper_loa = bias + 1.96 * sd_difference

    point_rows = [
        {
            "sample_id": sample_id,
            "reference_value": round(reference, 6),
            "comparison_value": round(comparison, 6),
            "pair_mean": round(pair_mean, 6),
            "difference": round(difference, 6),
        }
        for (sample_id, reference, comparison), pair_mean, difference
        in zip(pairs, means, differences)
    ]

    return {
        "reference_station_id": reference_station_id,
        "comparison_station_id": comparison_station_id,
        "pair_count": len(pairs),
        "correlation": round(correlation, 6),
        "regression": {"slope": round(slope, 6), "intercept": round(intercept, 6), "r_squared": round(r_squared, 6) if r_squared is not None else None},
        "agreement": {
            "mean_bias": round(bias, 6),
            "standard_deviation_of_difference": round(sd_difference, 6),
            "mae": round(mae, 6),
            "rmse": round(rmse, 6),
            "lower_95_percent_limits_of_agreement": round(lower_loa, 6),
            "upper_95_percent_limits_of_agreement": round(upper_loa, 6),
        },
        "points": point_rows,
        "method_note": "Paired-sample comparison: measurements are matched by sample_id. Correlation measures association, not interchangeability; Bland-Altman bias and limits of agreement should also be reviewed. Synthetic study data only.",
        "data_notice": "All station-comparison observations are synthetic demonstration data.",
    }
