"""Explicit schemas and recording of aggregate research tables, without measurements or plots."""

from __future__ import annotations

import math
from contextlib import contextmanager
from typing import Any

from absg_data.eda import results as eda


def _clean(value: Any) -> Any:
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return eda.scalar(value)


TEXT_KEYS = {
    "snapshot",
    "protocol_sha256",
    "protocol_commit",
    "authorization",
    "time_scope",
    "group",
    "measure",
    "grain",
    "classification",
    "basis",
    "action",
    "class_filter",
    "segment",
    "segment_field",
    "segment_value",
    "left",
    "right",
    "node_type",
    "kind",
    "expected_direction",
    "basis_rule",
    "conclusion",
    "field",
    "candidate",
    "definition",
    "benign_explanation",
    "recipient",
    "evidence",
    "content",
    "feature",
    "feature_type",
    "feature_status",
    "feature_version",
    "feature_code_sha256",
    "unit",
    "availability",
    "retained",
    "excluded",
    "selection_reason",
    "comparison",
    "analyst_description",
    "behavior_basis",
    "target_inputs",
    "target_evidence",
    "limit",
    "status",
    "reason",
    "selection",
    "complement_reason",
    "segment_reason",
    "sample_id_sha256",
    "availability_limit",
}
BOOLEAN_KEYS = {"over_threshold", "reversal", "within_20pct_relative", "near_constant"}
INTEGER_UNITS = {
    **dict.fromkeys(
        [
            "events",
            "events_top_1pct",
            "events_for_80pct",
            "eligible_attempts",
            "observed_attempts",
            "event_denominator",
            "new_count",
            "reference_new_count_at_100",
            "reference_observed_count_at_100",
            "missing_count",
            "units",
            "denominator",
            "zero_units",
            "largest_value_units",
            "checked_rows",
            "matching_rows",
            "mismatched_rows",
            "sample_size",
            "history_rows_streamed",
            "sample_rows_with_cold_feature",
            "sample_rows_without_cold_feature",
            "segment_events",
            "all_events",
        ],
        "event",
    ),
    **dict.fromkeys(
        [
            "accounts",
            "accounts_for_80pct",
            "dominant_accounts",
            "accounts_below_k",
            "accounts_population",
        ],
        "account",
    ),
    **dict.fromkeys(["nodes", "all_nodes", "largest_component_nodes"], "node"),
    **dict.fromkeys(
        ["warmup", "warmup_k", "prior_event_count", "maximum_prior_events"], "historical_event"
    ),
    "edges": "edge",
    "components": "component",
    "pairs": "pair",
    "bins": "bin",
    "distinct_values": "distinct_value",
    "left_categories": "category",
    "right_categories": "category",
    "window": "window",
    "seed": "random_seed",
}
NUMBER_KEYS = {
    "p50",
    "p90",
    "p99",
    "maximum",
    "lower",
    "upper",
    "psi",
    "rho",
    "coefficient",
    "u_left_given_right",
    "u_right_given_left",
    "overall_fraction",
    "stability_psi",
    "absolute_tolerance",
    "relative_tolerance",
    "gini",
}
FRACTIONS = {
    "fraction": ("units", "denominator"),
    "matching_fraction": ("matching_rows", "checked_rows"),
    "zero_fraction_observed": ("zero_units", "observed_count"),
    "largest_value_fraction_all": ("largest_value_units", "denominator"),
    "largest_value_fraction_observed": ("largest_value_units", "observed_count"),
    "account_fraction_for_80pct": ("accounts_for_80pct", "accounts"),
    "event_fraction_top_1pct": ("events_top_1pct", "events"),
    "new_fraction": ("new_count", "observed_count"),
    "reference_fraction_at_100": ("reference_new_count_at_100", "reference_observed_count_at_100"),
    "accounts_below_k_fraction": ("accounts_below_k", "accounts_population"),
    "missing_fraction": ("missing_count", "events"),
    "largest_component_fraction": ("largest_component_nodes", "all_nodes"),
}


def table_columns(keys, *, unit, value_unit):
    columns = []
    for key in keys:
        if key in ("status", "reason"):
            continue
        if key in TEXT_KEYS:
            spec = eda.text(key, key)
        elif key in BOOLEAN_KEYS:
            spec = eda.column(key, key, "boolean")
        elif key in FRACTIONS:
            numerator, denominator = FRACTIONS[key]
            if not {numerator, denominator} <= set(keys):
                raise ValueError("fraction_requires_declared_counts:" + key)
            spec = eda.column(
                key, key, "number", "fraction", numerator=numerator, denominator=denominator
            )
        elif (
            key in INTEGER_UNITS
            or key
            in (
                "observed_count",
                "outlier_count",
                "first_n",
                "second_n",
                "window_units",
                "excluded_middle_units",
            )
            or key.startswith(("segment_observed_", "complement_observed_"))
        ):
            spec = eda.column(key, key, unit=INTEGER_UNITS.get(key, unit))
        elif (
            key in NUMBER_KEYS
            or key.startswith(("segment_p", "complement_p"))
            or key in ("segment_maximum", "complement_maximum")
        ):
            numerical_unit = (
                value_unit
                if key in ("p50", "p90", "p99", "maximum", "lower", "upper")
                or key.startswith(("segment_", "complement_"))
                else "dimensionless"
            )
            spec = eda.column(key, key, "number", numerical_unit)
        else:
            raise ValueError("undeclared_column:" + key)
        columns.append(spec)
    return columns


@contextmanager
def record(
    book: Any,
    item,
    title,
    rows=None,
    reason=None,
    status="measured",
    table_id="measurements",
    unit="event",
    value_unit=None,
    population=None,
    group_by=None,
    *,
    pending_flags,
    value_units,
    observation_units,
):
    """Display/store already measured rows. Plotting is explicit in the calling cell."""
    records = [
        {
            **{k: _clean(v) for k, v in r.items()},
            "status": status,
            "reason": r.get("reason") or reason,
        }
        for r in rows or []
    ]
    with book.measure(item):
        if not records:
            book.skip(
                status if status in ("not_applicable", "not_measured") else "not_measured",
                reason or "Không có quan sát đủ điều kiện cho phép đo này.",
            )
        else:
            groups: dict[Any, list[dict]] = {}
            for r in records:
                groups.setdefault(r[group_by] if group_by else None, []).append(r)
            for group, values in groups.items():
                keys = list(values[0])
                if any(set(r) != set(keys) for r in values):
                    raise ValueError("inconsistent_measurement_columns:" + item)
                if any(
                    any((v is None for k, v in r.items() if k != "reason")) and (not r["reason"])
                    for r in values
                ):
                    raise ValueError("undefined_statistic_requires_specific_reason:" + item)
                group_value_unit = value_units.get(group, value_unit or unit)
                tid = group_by + "_" + eda.slug(str(group)) if group_by else table_id
                book.emit(
                    tid,
                    title + (f" — {group}" if group else ""),
                    table_columns(
                        keys, unit=observation_units.get(group, unit), value_unit=group_value_unit
                    ),
                    values,
                    population=population or book.results["scope"]["population"],
                )
            for pending in list(pending_flags):
                if pending["item"] == item:
                    book.flag(
                        pending["rule"],
                        pending["problem"],
                        pending["count"],
                        pending["denominator"],
                        pending["unit"],
                        [pending["table_id"]],
                        pending["reason"],
                    )
                    pending_flags.remove(pending)
        yield records
