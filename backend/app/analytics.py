from __future__ import annotations

from datetime import datetime
from math import sqrt
from statistics import mean, stdev
from typing import Any

# Constants for an Individuals / Moving Range chart with a moving-range size of 2.
# d2 estimates within-process sigma from the average moving range.
D2 = 1.128
MR_UCL_FACTOR = 3.267


def _measurement_value(row: Any) -> float:
    return float(row.measured_value)


def _measurement_time(row: Any) -> datetime:
    return row.measured_at


def calculate_imr_chart(rows: list[Any]) -> dict[str, Any]:
    """Calculate Individuals and Moving Range chart data for ordered measurements."""
    ordered = sorted(rows, key=lambda row: (_measurement_time(row), getattr(row, "id", 0)))
    if len(ordered) < 2:
        raise ValueError("At least two measurements are required to calculate an I-MR chart.")

    values = [_measurement_value(row) for row in ordered]
    moving_ranges = [abs(values[index] - values[index - 1]) for index in range(1, len(values))]
    center_line = mean(values)
    mr_bar = mean(moving_ranges)
    sigma_within = mr_bar / D2

    individuals_ucl = center_line + (3 * sigma_within)
    individuals_lcl = center_line - (3 * sigma_within)
    mr_ucl = MR_UCL_FACTOR * mr_bar

    points = []
    for index, row in enumerate(ordered):
        value = values[index]
        points.append(
            {
                "measurement_id": getattr(row, "id", None),
                "timestamp": _measurement_time(row).isoformat(),
                "sample_id": getattr(row, "sample_id", None),
                "value": value,
                "moving_range": moving_ranges[index - 1] if index > 0 else None,
                "individual_out_of_control": value > individuals_ucl or value < individuals_lcl,
                "moving_range_out_of_control": index > 0 and moving_ranges[index - 1] > mr_ucl,
            }
        )

    individual_signal_count = sum(point["individual_out_of_control"] for point in points)
    moving_range_signal_count = sum(point["moving_range_out_of_control"] for point in points)

    return {
        "chart_type": "individuals_moving_range",
        "subgroup_size": 1,
        "measurement_count": len(values),
        "center_line": center_line,
        "individuals": {
            "center_line": center_line,
            "ucl": individuals_ucl,
            "lcl": individuals_lcl,
            "out_of_control_count": individual_signal_count,
        },
        "moving_range": {
            "center_line": mr_bar,
            "ucl": mr_ucl,
            "lcl": 0.0,
            "out_of_control_count": moving_range_signal_count,
        },
        "within_process_sigma_estimate": sigma_within,
        "points": points,
        "method_note": (
            "Individuals / Moving Range limits use the average consecutive moving range. "
            "Only the basic three-sigma point rule is evaluated; run and trend rules are not included."
        ),
    }


def calculate_process_capability(rows: list[Any]) -> dict[str, Any]:
    """Calculate within-process Cp/Cpk and overall Pp/Ppk for one station and metric."""
    ordered = sorted(rows, key=lambda row: (_measurement_time(row), getattr(row, "id", 0)))
    if len(ordered) < 2:
        raise ValueError("At least two measurements are required for process capability estimates.")

    values = [_measurement_value(row) for row in ordered]
    lower_specs = {float(row.spec_lower) for row in ordered}
    upper_specs = {float(row.spec_upper) for row in ordered}
    if len(lower_specs) != 1 or len(upper_specs) != 1:
        raise ValueError("The selected measurements contain inconsistent specification limits.")

    lsl = next(iter(lower_specs))
    usl = next(iter(upper_specs))
    if lsl >= usl:
        raise ValueError("The lower specification limit must be below the upper limit.")

    average = mean(values)
    overall_sigma = stdev(values)
    moving_ranges = [abs(values[index] - values[index - 1]) for index in range(1, len(values))]
    mr_bar = mean(moving_ranges)
    within_sigma = mr_bar / D2

    if within_sigma <= 0 or overall_sigma <= 0:
        raise ValueError("Capability cannot be estimated when measured variation is zero.")

    cp = (usl - lsl) / (6 * within_sigma)
    cpu = (usl - average) / (3 * within_sigma)
    cpl = (average - lsl) / (3 * within_sigma)
    cpk = min(cpu, cpl)
    pp = (usl - lsl) / (6 * overall_sigma)
    ppu = (usl - average) / (3 * overall_sigma)
    ppl = (average - lsl) / (3 * overall_sigma)
    ppk = min(ppu, ppl)

    chart = calculate_imr_chart(ordered)
    out_of_spec_count = sum(value < lsl or value > usl for value in values)
    stable_under_basic_rule = (
        chart["individuals"]["out_of_control_count"] == 0
        and chart["moving_range"]["out_of_control_count"] == 0
    )

    return {
        "measurement_count": len(values),
        "specification": {"lower": lsl, "upper": usl},
        "mean": average,
        "sample_standard_deviation": overall_sigma,
        "within_process_sigma_estimate": within_sigma,
        "cp": cp,
        "cpk": cpk,
        "pp": pp,
        "ppk": ppk,
        "out_of_spec_count": out_of_spec_count,
        "out_of_spec_rate": out_of_spec_count / len(values),
        "basic_i_mr_stability_check": "no_3sigma_signals" if stable_under_basic_rule else "signals_detected",
        "interpretation_note": (
            "Capability indices are descriptive until process stability and distribution assumptions are assessed. "
            "The stability check here only tests individual and moving-range points against three-sigma limits."
        ),
    }


def calculate_drift(rows: list[Any], slope_threshold_per_hour: float = 0.25) -> dict[str, Any]:
    """Estimate a linear time trend and compare early/late measurement windows."""
    ordered = sorted(rows, key=lambda row: (_measurement_time(row), getattr(row, "id", 0)))
    if len(ordered) < 3:
        raise ValueError("At least three measurements are required for drift analysis.")

    timestamps = [_measurement_time(row) for row in ordered]
    values = [_measurement_value(row) for row in ordered]
    first_time = timestamps[0]
    hours = [(timestamp - first_time).total_seconds() / 3600.0 for timestamp in timestamps]

    x_mean = mean(hours)
    y_mean = mean(values)
    denominator = sum((x - x_mean) ** 2 for x in hours)
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(hours, values)) / denominator if denominator else 0.0
    intercept = y_mean - slope * x_mean
    predicted = [intercept + slope * x for x in hours]
    ss_total = sum((value - y_mean) ** 2 for value in values)
    ss_residual = sum((value - estimate) ** 2 for value, estimate in zip(values, predicted))
    r_squared = 1 - (ss_residual / ss_total) if ss_total > 0 else 0.0

    window_size = min(20, max(1, len(values) // 4))
    early_mean = mean(values[:window_size])
    late_mean = mean(values[-window_size:])
    window_shift = late_mean - early_mean
    drift_detected = abs(slope) >= slope_threshold_per_hour and abs(window_shift) >= 0.5
    direction = "increasing" if slope > 0 else "decreasing" if slope < 0 else "flat"

    return {
        "measurement_count": len(values),
        "start_time": timestamps[0].isoformat(),
        "end_time": timestamps[-1].isoformat(),
        "slope_per_hour": slope,
        "r_squared": r_squared,
        "early_window_size": window_size,
        "late_window_size": window_size,
        "early_window_mean": early_mean,
        "late_window_mean": late_mean,
        "late_minus_early_mean": window_shift,
        "slope_alert_threshold_per_hour": slope_threshold_per_hour,
        "window_shift_alert_threshold": 0.5,
        "direction": direction,
        "drift_detected": drift_detected,
        "method_note": (
            "Exploratory linear-trend heuristic: drift is flagged when the absolute slope and "
            "early-to-late window shift both exceed their configured thresholds. This is not a validated "
            "change-point detector; tune thresholds using process knowledge and backtesting."
        ),
    }
