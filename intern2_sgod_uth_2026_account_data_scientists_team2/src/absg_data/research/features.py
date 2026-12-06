"""Causal feature expressions shared by batch research and scoring callers."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from absg_data.infrastructure.configuration import read_yaml
from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.timestamps import source_time_sql as time_sql


def load_feature_spec(path: Path) -> dict:
    spec = read_yaml(path)
    seen = set()
    for feature in spec["features"]:
        name = feature["id"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name in seen:
            raise ValueError("feature_id_invalid")
        seen.add(name)
        if feature["operation"] not in {
            "history_count",
            "distinct_previous",
            "ratio_previous",
            "new_value",
        }:
            raise ValueError("unsupported_feature_operation")
        if feature["warmup"] < 0 or not isinstance(feature["warmup"], int):
            raise ValueError("invalid_feature_warmup")
        if "input" in feature and not re.fullmatch(r"[a-z][a-z0-9_]*", feature["input"]):
            raise ValueError("invalid_feature_input")
        if feature["operation"] in {"distinct_previous", "ratio_previous"}:
            if not isinstance(feature["window_events"], int) or feature["window_events"] < 1:
                raise ValueError("invalid_feature_window")
    return spec


def write_dictionary(spec_path: Path, destination: Path) -> None:
    """The dictionary is generated solely from the versioned machine-readable spec."""
    spec = load_feature_spec(spec_path)
    lines = [
        "# Từ điển feature",
        "",
        f"Sinh từ `{spec_path.as_posix()}`, phiên bản {spec['version']}. "
        "Sửa đặc tả rồi sinh lại, không sửa công thức trong tài liệu này.",
        "",
        "| Feature | Định nghĩa | Phép tính | Cửa sổ | Warm-up | Căn cứ |",
        "|---|---|---|---|---|---|",
    ]
    for f in spec["features"]:
        lines.append(
            f"| `{f['id']}` | {f['description']} | `{f['operation']}` | "
            f"{f.get('window_events', 'toàn lịch sử trước cutoff')} | "
            f"{f['warmup']} | {f['basis']} |"
        )
    lines.extend(
        [
            "",
            "Cutoff: thời gian nguồn nhỏ hơn thời gian lần chấm; "
            "timestamp hòa không là lịch sử. Missing/warm-up giữ null và trạng thái. "
            "Khả dụng thực chưa biết, replay theo giả định trong protocol.",
            "",
        ]
    )
    destination.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def attach_events(
    connection,
    paths: list[Path],
    time_format: str,
    *,
    require_all_times: bool = True,
) -> None:
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("invalid_event_file_inventory")
    files = "[" + ",".join(literal(str(p)) for p in paths) + "]"
    offsets = []
    offset = 0
    for path in paths:
        offsets.append(f"WHEN filename={literal(str(path))} THEN {offset}")
        offset += fetch_required_row(
            connection.execute(f"SELECT count(*) FROM read_parquet({literal(str(path))})")
        )[0]
    ordinal = "file_row_number+1+(CASE " + " ".join(offsets) + " END)"
    connection.execute(
        f"CREATE VIEW events_input AS SELECT *, {ordinal} AS _ordinal, "
        f"{time_sql('source_event_time', time_format)} AS _ts "
        f"FROM read_parquet({files},file_row_number=true,filename=true)"
    )
    invalid = fetch_required_row(
        connection.execute("SELECT count(*) FROM events_input WHERE _ts IS NULL")
    )[0]
    if invalid and require_all_times:
        raise ValueError("source_time_unusable_for_history")
    connection.execute(
        "CREATE VIEW events AS SELECT *, row_number() OVER (ORDER BY "
        "_ts,_ordinal) AS _position FROM events_input"
    )


def feature_query(spec: dict, relation: str = "events") -> str:
    expressions = []
    for feature in spec["features"]:
        name = ident(feature["id"])
        operation = feature["operation"]
        warmup = feature["warmup"]
        status_conditions = [
            "WHEN account_key IS NULL THEN 'missing_account'",
            "WHEN _ts IS NULL THEN 'missing_time'",
        ]
        if operation == "new_value":
            column = ident(feature["input"])
            status_conditions.append(f"WHEN {column} IS NULL THEN 'missing_input'")
            value = (
                f"CASE WHEN min(_ts) OVER (PARTITION BY account_key,{column}) < "
                f"_ts THEN 0 ELSE 1 END"
            )
        elif operation == "history_count":
            value = "_time_rank-1"
        else:
            column = ident(feature["input"])
            window = feature["window_events"]
            # End before the entire current timestamp group, not merely before this row.
            frame = (
                f"PARTITION BY account_key ORDER BY _ts,_ordinal ROWS BETWEEN "
                f"(_account_row-_time_rank+{window}) PRECEDING AND "
                f"(_account_row-_time_rank+1) PRECEDING"
            )
            if operation == "distinct_previous":
                valid_count = f"count({column}) OVER ({frame})"
                value = f"count(DISTINCT {column}) OVER ({frame})"
            else:
                known = ",".join(literal(v) for v in feature["known_values"])
                positive = ",".join(literal(v) for v in feature["numerator_values"])
                valid_count = f"count(*) FILTER (WHERE {column} IN ({known})) OVER ({frame})"
                numerator = f"count(*) FILTER (WHERE {column} IN ({positive})) OVER ({frame})"
                value = f"({numerator})::DOUBLE/nullif({valid_count},0)"
            status_conditions.append(
                f"WHEN _time_rank-1>={warmup} AND "
                f"{valid_count}<{min(window, warmup)} THEN 'missing_history_input'"
            )
        status_conditions.append(f"WHEN _time_rank-1<{warmup} THEN 'insufficient_history'")
        status = "CASE " + " ".join(status_conditions) + " ELSE 'computed' END"
        expressions.extend(
            [
                f"CASE WHEN ({status})='computed' THEN {value} ELSE NULL END AS {name}",
                f"{status} AS {ident(feature['id'] + '__status')}",
            ]
        )
    return (
        (
            "WITH ranked AS (SELECT *, row_number() OVER (PARTITION BY "
            "account_key ORDER BY _ts,_ordinal) AS _account_row, rank() OVER "
            "(PARTITION BY account_key ORDER BY _ts) AS _time_rank FROM "
        )
        + ident(relation)
        + ") SELECT event_id,account_key,source_event_time,_position,"
        + ",".join(expressions)
        + " FROM ranked"
    )


def reference_values(
    history: list[dict], current: dict, spec: dict
) -> dict[str, int | float | str | None]:
    """Simple independent implementation for validation, intentionally not SQL."""
    prior = sorted(
        [
            r
            for r in history
            if r["account_key"] == current["account_key"] and r["_ts"] < current["_ts"]
        ],
        key=lambda r: (r["_ts"], r["_ordinal"]),
    )
    values: dict[str, int | float | str | None] = {}
    for feature in spec["features"]:
        operation = feature["operation"]
        status = "computed"
        value: int | float | None = None
        if current["account_key"] is None:
            status = "missing_account"
        elif operation == "new_value" and current.get(feature["input"]) is None:
            status = "missing_input"
        elif len(prior) < feature["warmup"]:
            status = "insufficient_history"
        elif operation == "history_count":
            value = len(prior)
        elif operation == "new_value":
            value = int(
                not any(r.get(feature["input"]) == current[feature["input"]] for r in prior)
            )
        else:
            rows = prior[-feature["window_events"] :]
            observed = [
                r[feature["input"]]
                for r in rows
                if r.get(feature["input"]) is not None
                and (
                    operation != "ratio_previous" or r[feature["input"]] in feature["known_values"]
                )
            ]
            if len(observed) < min(feature["window_events"], feature["warmup"]):
                status = "missing_history_input"
            elif operation == "distinct_previous":
                value = len(set(observed))
            else:
                value = sum(v in feature["numerator_values"] for v in observed) / len(observed)
        values[feature["id"]] = value
        values[feature["id"] + "__status"] = status
    return values


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--dictionary", type=Path, required=True)
    arguments = parser.parse_args()
    write_dictionary(arguments.spec, arguments.dictionary)
