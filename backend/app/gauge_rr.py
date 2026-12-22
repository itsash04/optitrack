from __future__ import annotations

from collections import defaultdict
from math import floor, sqrt
from statistics import mean
from typing import Any


def calculate_crossed_gauge_rr(rows: list[Any]) -> dict[str, Any]:
    """Calculate a balanced crossed Gauge R&R study using a two-way random-effects ANOVA.

    Design: every part is measured by every operator for the same number of trials.
    A single station/instrument is required for this study. Negative method-of-moments
    variance components are truncated to zero and reported in the method note.
    """
    if not rows:
        raise ValueError("No observations were supplied for this Gauge R&R study.")

    station_ids = {str(row.station_id) for row in rows}
    instrument_ids = {str(row.instrument_id) for row in rows}
    metric_names = {str(row.metric_name) for row in rows}
    units = {str(row.unit) for row in rows}
    spec_lowers = {float(row.spec_lower) for row in rows}
    spec_uppers = {float(row.spec_upper) for row in rows}
    if any(len(items) != 1 for items in (station_ids, instrument_ids, metric_names, units, spec_lowers, spec_uppers)):
        raise ValueError("A crossed Gauge R&R study must use one station, instrument, metric, unit, and specification pair.")

    parts = sorted({str(row.part_id) for row in rows})
    operators = sorted({str(row.operator_id) for row in rows})
    if len(parts) < 2 or len(operators) < 2:
        raise ValueError("At least two parts and two operators are required for a crossed Gauge R&R study.")

    cell_values: dict[tuple[str, str], list[float]] = defaultdict(list)
    seen_trials: set[tuple[str, str, int]] = set()
    for row in rows:
        part = str(row.part_id)
        operator = str(row.operator_id)
        trial = int(row.trial)
        key = (part, operator, trial)
        if key in seen_trials:
            raise ValueError(f"Duplicate trial detected for part '{part}', operator '{operator}', trial {trial}.")
        seen_trials.add(key)
        cell_values[(part, operator)].append(float(row.measured_value))

    counts = {len(values) for values in cell_values.values()}
    expected_cells = len(parts) * len(operators)
    if len(cell_values) != expected_cells or len(counts) != 1:
        raise ValueError("The study is not balanced: every part/operator pair must have the same number of trials.")
    trials = next(iter(counts))
    if trials < 2:
        raise ValueError("At least two repeated trials per part/operator pair are required.")

    p = len(parts)
    o = len(operators)
    r = trials
    all_values = [float(row.measured_value) for row in rows]
    grand_mean = mean(all_values)
    part_means = {part: mean(v for operator in operators for v in cell_values[(part, operator)]) for part in parts}
    operator_means = {operator: mean(v for part in parts for v in cell_values[(part, operator)]) for operator in operators}
    cell_means = {(part, operator): mean(cell_values[(part, operator)]) for part in parts for operator in operators}

    ss_part = o * r * sum((part_means[part] - grand_mean) ** 2 for part in parts)
    ss_operator = p * r * sum((operator_means[operator] - grand_mean) ** 2 for operator in operators)
    ss_interaction = r * sum(
        (cell_means[(part, operator)] - part_means[part] - operator_means[operator] + grand_mean) ** 2
        for part in parts for operator in operators
    )
    ss_repeatability = sum(
        (value - cell_means[(part, operator)]) ** 2
        for part in parts for operator in operators
        for value in cell_values[(part, operator)]
    )

    df_part = p - 1
    df_operator = o - 1
    df_interaction = (p - 1) * (o - 1)
    df_repeatability = p * o * (r - 1)
    ms_part = ss_part / df_part
    ms_operator = ss_operator / df_operator
    ms_interaction = ss_interaction / df_interaction
    ms_repeatability = ss_repeatability / df_repeatability

    var_repeatability = max(ms_repeatability, 0.0)
    var_interaction = max((ms_interaction - ms_repeatability) / r, 0.0)
    var_operator = max((ms_operator - ms_interaction) / (p * r), 0.0)
    var_part = max((ms_part - ms_interaction) / (o * r), 0.0)
    var_reproducibility = var_operator + var_interaction
    var_grr = var_repeatability + var_reproducibility
    var_total = var_grr + var_part

    if var_total <= 0:
        raise ValueError("Total estimated variance is zero; Gauge R&R cannot be calculated.")

    components = {
        "repeatability": var_repeatability,
        "operator": var_operator,
        "part_operator_interaction": var_interaction,
        "reproducibility": var_reproducibility,
        "total_gauge_rr": var_grr,
        "part_to_part": var_part,
        "total_variation": var_total,
    }
    component_details = {}
    total_sd = sqrt(var_total)
    tolerance = next(iter(spec_uppers)) - next(iter(spec_lowers))
    for name, variance in components.items():
        sd = sqrt(variance)
        component_details[name] = {
            "variance": variance,
            "standard_deviation": sd,
            "study_variation_6_sigma": 6 * sd,
            "percent_contribution": 100 * variance / var_total,
            "percent_study_variation": 100 * sd / total_sd,
            "percent_tolerance": 100 * (6 * sd) / tolerance if tolerance > 0 else None,
        }

    ndc = floor(1.41 * sqrt(var_part / var_grr)) if var_grr > 0 else None
    spec_lower = next(iter(spec_lowers))
    spec_upper = next(iter(spec_uppers))
    return {
        "study_design": "crossed_two_way_random_effects_anova",
        "station_id": next(iter(station_ids)),
        "instrument_id": next(iter(instrument_ids)),
        "metric_name": next(iter(metric_names)),
        "unit": next(iter(units)),
        "measurement_count": len(all_values),
        "part_count": p,
        "operator_count": o,
        "trials_per_part_operator": r,
        "specification": {"lower": spec_lower, "upper": spec_upper, "tolerance": tolerance},
        "grand_mean": grand_mean,
        "variance_components": component_details,
        "key_results": {
            "total_gauge_rr_percent_contribution": component_details["total_gauge_rr"]["percent_contribution"],
            "total_gauge_rr_percent_study_variation": component_details["total_gauge_rr"]["percent_study_variation"],
            "total_gauge_rr_percent_tolerance": component_details["total_gauge_rr"]["percent_tolerance"],
            "repeatability_percent_contribution": component_details["repeatability"]["percent_contribution"],
            "reproducibility_percent_contribution": component_details["reproducibility"]["percent_contribution"],
            "part_to_part_percent_contribution": component_details["part_to_part"]["percent_contribution"],
            "number_of_distinct_categories": ndc,
        },
        "operator_means": [
            {"operator_id": operator, "mean": operator_means[operator]}
            for operator in operators
        ],
        "part_means": [
            {"part_id": part, "mean": part_means[part]}
            for part in parts
        ],
        "anova": {
            "part": {"df": df_part, "sum_squares": ss_part, "mean_square": ms_part},
            "operator": {"df": df_operator, "sum_squares": ss_operator, "mean_square": ms_operator},
            "part_operator_interaction": {"df": df_interaction, "sum_squares": ss_interaction, "mean_square": ms_interaction},
            "repeatability": {"df": df_repeatability, "sum_squares": ss_repeatability, "mean_square": ms_repeatability},
        },
        "method_note": (
            "Balanced crossed Gauge R&R estimated with a two-way random-effects ANOVA. "
            "Negative method-of-moments variance components are truncated to zero. "
            "This is a synthetic demonstration; acceptance criteria must be defined for the actual measurement process."
        ),
        "data_notice": "All observations in this Gauge R&R study are synthetic demonstration data.",
    }
