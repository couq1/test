"""Bounded-memory, independent replay oracle; never imports feature expressions."""

from __future__ import annotations

import hashlib
import math
from collections import deque
from typing import Any

from duckdb import DuckDBPyConnection


def _reference_feature(
    feature: dict,
    key: object,
    time: object,
    current: dict[str, Any],
    count: int,
    history: deque[dict[str, Any]],
    seen: dict[str, set[Any]],
) -> tuple[int | float | None, str]:
    """Value and status of one feature from committed history only (same-time rows excluded)."""
    op = feature["operation"]
    if key is None:
        return None, "missing_account"
    if time is None:
        return None, "missing_time"
    if op == "new_value" and current[feature["input"]] is None:
        return None, "missing_input"
    if count < feature["warmup"]:
        return None, "insufficient_history"
    if op == "history_count":
        return count, "computed"
    if op == "new_value":
        return int(current[feature["input"]] not in seen[feature["input"]]), "computed"
    observed = [
        row[feature["input"]]
        for row in list(history)[-feature["window_events"] :]
        if row[feature["input"]] is not None
        and (op != "ratio_previous" or row[feature["input"]] in feature["known_values"])
    ]
    if len(observed) < min(feature["window_events"], feature["warmup"]):
        return None, "missing_history_input"
    if op == "distinct_previous":
        return len(set(observed)), "computed"
    return sum(v in feature["numerator_values"] for v in observed) / len(observed), "computed"


def _matches(actual: object, expected: object, comparison: dict) -> bool:
    if isinstance(actual, float) and isinstance(expected, (int, float)):
        return math.isclose(
            actual,
            expected,
            rel_tol=comparison["relative_tolerance"],
            abs_tol=comparison["absolute_tolerance"],
        )
    return actual == expected


def validate_sample(
    connection: DuckDBPyConnection, spec: dict, size: int = 1000, seed: int = 20261130
) -> dict:
    """Compare a deterministic uniform hash sample to a separate streaming implementation.

    Inputs are the development ``events`` and materialized ``feature_values`` relations.
    Timestamp groups are committed together, so same-time rows are never prior history.
    Only target context values need lifetime membership sets; memory is bounded by sample
    size and maximum declared window, even for a very large account.
    """
    features = spec["features"]
    comparison = spec["numeric_comparison"]
    absolute_tolerance = comparison["absolute_tolerance"]
    relative_tolerance = comparison["relative_tolerance"]
    if absolute_tolerance < 0 or relative_tolerance < 0:
        raise ValueError("invalid_feature_comparison_tolerance")
    sample = connection.execute(
        "SELECT * FROM feature_values ORDER BY sha256(event_id || ?) LIMIT ?",
        [str(seed), size],
    )
    names = [c[0] for c in sample.description]
    targets = {r[0]: dict(zip(names, r, strict=True)) for r in sample.fetchall()}
    if len(targets) != size:
        raise ValueError("point_in_time_sample_too_small")
    connection.execute("CREATE TEMP TABLE validation_ids (event_id VARCHAR)")
    connection.executemany("INSERT INTO validation_ids VALUES (?)", [(v,) for v in targets])
    inputs = sorted({f["input"] for f in features if "input" in f})
    # Spec identifiers have already been validated by the feature loader.
    if any(not x.replace("_", "").isalnum() for x in inputs):
        raise ValueError("validation_input_invalid")
    target_context = connection.execute(
        "SELECT account_key,"
        + ",".join(inputs)
        + " FROM events JOIN validation_ids USING(event_id)"
    ).fetchall()
    wanted: dict[str | None, dict[str, set[Any]]] = {}
    for row in target_context:
        by_column = wanted.setdefault(row[0], {c: set() for c in inputs})
        for column, value in zip(inputs, row[1:], strict=True):
            by_column[column].add(value)
    window = max((f.get("window_events", 0) for f in features), default=0)
    cursor = connection.execute(
        "SELECT e.account_key,e._ts,e.event_id,"
        + ",".join("e." + c for c in inputs)
        + " FROM events e JOIN (SELECT DISTINCT account_key FROM events "
        "JOIN validation_ids USING(event_id)) a ON e.account_key IS NOT DISTINCT FROM "
        "a.account_key ORDER BY e.account_key,e._ts,e._ordinal"
    )
    account = object()
    timestamp = None
    count = 0
    pending_count = 0
    history: deque[dict[str, Any]] = deque(maxlen=window)
    pending: deque[dict[str, Any]] = deque(maxlen=window)
    seen: dict[str, set[Any]] = {}
    pending_seen: dict[str, set[Any]] = {}
    checked = mismatches = cold = computed_rows = 0
    history_rows = 0
    maximum_prior = 0
    for_batch = iter(lambda: cursor.fetchmany(10000), [])
    for batch in for_batch:
        for raw in batch:
            key, time, event_id = raw[:3]
            current = dict(zip(inputs, raw[3:], strict=True))
            if key != account:
                account, timestamp = key, time
                count = pending_count = 0
                history.clear()
                pending.clear()
                seen = {c: set() for c in inputs}
                pending_seen = {c: set() for c in inputs}
            elif time != timestamp:
                count += pending_count
                history.extend(pending)
                for c in inputs:
                    seen[c].update(pending_seen[c])
                    pending_seen[c].clear()
                pending_count = 0
                pending.clear()
                timestamp = time
            history_rows += 1
            if event_id in targets:
                expected = targets[event_id]
                row_ok = True
                has_cold = False
                for f in features:
                    value, status = _reference_feature(f, key, time, current, count, history, seen)
                    row_ok &= (
                        _matches(expected[f["id"]], value, comparison)
                        and expected[f["id"] + "__status"] == status
                    )
                    has_cold |= status == "insufficient_history"
                checked += 1
                mismatches += not row_ok
                cold += has_cold
                computed_rows += not has_cold
                maximum_prior = max(maximum_prior, count)
            pending_count += 1
            pending.append(current)
            for c in inputs:
                if current[c] in wanted[key][c]:
                    pending_seen[c].add(current[c])
    if checked != size:
        raise ValueError("point_in_time_reference_incomplete")
    return {
        "seed": seed,
        "sample_size": size,
        "checked_rows": checked,
        "matching_rows": checked - mismatches,
        "mismatched_rows": mismatches,
        "matching_fraction": (checked - mismatches) / checked,
        "sample_id_sha256": hashlib.sha256("\n".join(sorted(targets)).encode()).hexdigest(),
        "history_rows_streamed": history_rows,
        "sample_rows_with_cold_feature": cold,
        "sample_rows_without_cold_feature": computed_rows,
        "maximum_prior_events": maximum_prior,
        "absolute_tolerance": absolute_tolerance,
        "relative_tolerance": relative_tolerance,
        "availability_limit": (
            "Replay assumes availability at source time; actual availability unknown"
        ),
    }
