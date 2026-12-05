"""Evidence-backed timestamp parsing; ambiguous local times are never guessed."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from duckdb import DuckDBPyConnection
from duckdb.func import FunctionNullHandling

from absg_data.infrastructure.database import ident, literal

TIME_FIELDS = {
    "event_time": "event_time_status",
    "observed_at": "observed_at_status",
    "available_at": "availability_status",
}


def validate_time_rules(mapping: dict, policy: dict | None = None) -> None:
    columns = set(mapping["source"]["columns"])
    excluded = {
        name
        for rule in mapping["rules"]
        if rule["category"] != "behavior_context"
        for name in rule["inputs"]
    }
    excluded.update(b["input"] for b in (mapping.get("labels") or {}).get("inline_fields", []))
    if policy is not None:
        excluded.update(
            name
            for name in columns
            if any(
                re.search(pattern, name, re.I)
                for pattern in policy["secret_detection"]["field_name_patterns"]
            )
        )
    for rule in mapping["time"].values():
        if rule["status"] == "unknown":
            if rule.get("input") is not None:
                raise ValueError("unsupported_absolute_time_rule")
            continue
        # Reconstructed timestamps need an implemented method, not just a name in YAML.
        if rule["status"] != "native":
            raise ValueError("unsupported_time_reconstruction")
        if rule["input"] not in columns or rule["input"] in excluded:
            raise ValueError("time_input_forbidden")
        if rule["timezone"] != "source_offset":
            try:
                ZoneInfo(rule["timezone"])
            except (ZoneInfoNotFoundError, ValueError):
                raise ValueError("unknown_time_zone") from None


def classify_native(value: str | None, rule: dict) -> tuple[str, datetime | None]:
    """Classify a source timestamp as `missing`, `parsed`, `ambiguous` or `invalid`.

    `ambiguous`: the value is valid for the declared formats and zone but denotes more than
    one instant (a repeated local hour, or formats that disagree); the contract keeps such an
    event with `event_time` NULL. `invalid`: no declared format reads it, or it contradicts the
    declared zone or offset (for example a skipped local hour); such a record is rejected.
    """
    if value is None:
        return "missing", None
    candidates = set()
    for fmt in rule["formats"]:
        try:
            parsed = (
                datetime.fromisoformat(value) if fmt == "iso8601" else datetime.strptime(value, fmt)
            )
        except (ValueError, OverflowError):
            continue
        zone_name = rule["timezone"]
        if parsed.tzinfo is not None:
            instant = parsed.astimezone(UTC)
            if zone_name != "source_offset":
                local = instant.astimezone(ZoneInfo(zone_name))
                if local.replace(tzinfo=None) != parsed.replace(tzinfo=None):
                    continue
            candidates.add(instant)
        elif zone_name != "source_offset":
            zone = ZoneInfo(zone_name)
            for fold in (0, 1):
                instant = parsed.replace(tzinfo=zone, fold=fold).astimezone(UTC)
                if instant.astimezone(zone).replace(tzinfo=None) == parsed:
                    candidates.add(instant)
    if len(candidates) == 1:
        return "parsed", next(iter(candidates))
    return ("ambiguous" if candidates else "invalid"), None


def parse_native(value: str | None, rule: dict) -> datetime | None:
    """Return one unambiguous UTC instant; missing, ambiguous or invalid input returns NULL."""
    return classify_native(value, rule)[1]


def compile_times(
    connection: DuckDBPyConnection, mapping: dict
) -> tuple[dict[str, str], list[tuple[str, str]]]:
    validate_time_rules(mapping)
    values: dict[str, str] = {}
    errors = []
    for name, status in TIME_FIELDS.items():
        rule = mapping["time"].get(name, {"status": "unknown", "input": None})
        if rule["status"] == "unknown":
            values.update({name: "NULL", status: "'unknown'"})
            continue
        raw = ident(rule["input"])
        tokens = mapping["source"]["null_values"]
        if tokens:
            token_list = ",".join(literal(t) for t in tokens)
            raw = f"CASE WHEN {raw} IN ({token_list}) THEN NULL ELSE {raw} END"
        function = "parse_" + name
        # Each closure owns its rule; no per-row clock or ingest timestamp is substituted.
        connection.create_function(
            function,
            _parser_for(rule),
            ["VARCHAR"],
            "TIMESTAMPTZ",
            null_handling=FunctionNullHandling.SPECIAL,
        )
        connection.create_function(
            function + "_class",
            _classifier_for(rule),
            ["VARCHAR"],
            "VARCHAR",
            null_handling=FunctionNullHandling.SPECIAL,
        )
        expression = f"{function}({raw})"
        values[name] = expression
        values[status] = f"CASE WHEN {expression} IS NULL THEN 'unknown' ELSE 'native' END"
        # Only unreadable or contradictory values are record errors; an ambiguous instant
        # keeps the event with NULL time and status unknown, as the contract specifies.
        errors.append((f"({function}_class({raw})='invalid')", "invalid_timestamp"))
    return values, errors


def _parser_for(rule: dict):
    def parser(value: str | None) -> datetime | None:
        return parse_native(value, rule)

    return parser


def _classifier_for(rule: dict):
    def classifier(value: str | None) -> str:
        return classify_native(value, rule)[0]

    return classifier


RELATIVE_SECONDS = "relative_seconds"


def source_time_sql(column: str, time_format: str) -> str:
    """Analysis coordinate of a historical source, independent of research split rules."""
    if time_format == RELATIVE_SECONDS:
        return f"try_cast({column} AS BIGINT)"
    return f"try_strptime({column}, {literal(time_format)})"
