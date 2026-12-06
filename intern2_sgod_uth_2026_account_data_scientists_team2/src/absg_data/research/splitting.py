"""Explicit temporal split configuration and aggregate verification.

The machine-readable block of each source in research/holdout_rules.md is the single source of
its split parameters. Two block versions are accepted and normalized to one internal form:

- 1.0.0: positive labels are an inline column of the event file; time is a strptime format.
- 1.1.0: positive labels may come from a separate labelled resource, time may be relative
  seconds, and the evaluation scope may end at the relative day of the last positive label.

The rule hash is computed on the block exactly as written, so it identifies the registered rule
independently of the normalized form.
"""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any

import yaml
from duckdb import DuckDBPyConnection

from absg_data.infrastructure.configuration import UniqueLoader
from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.timestamps import RELATIVE_SECONDS as RELATIVE_SECONDS
from absg_data.ingestion.timestamps import source_time_sql as time_sql
from absg_data.storage.files import compact

DAY_SECONDS = 86_400

_V100_KEYS = {
    "schema_version",
    "source_id",
    "method",
    "time_field",
    "time_format",
    "order_field",
    "account_field",
    "label_field",
    "label_id",
    "positive_token",
    "fraction",
    "minimum_positive_accounts",
    "dominant_fraction",
}
_V110_KEYS = {
    "schema_version",
    "source_id",
    "method",
    "resource",
    "time",
    "account_field",
    "labels",
    "fraction",
    "scope_end",
    "minimum_positive_accounts",
    "dominant_fraction",
}
_V120_KEYS = {
    "schema_version",
    "source_id",
    "method",
    "resource",
    "account_field",
    "labels",
    "fraction",
    "strata",
    "minimum_positive_accounts",
    "dominant_fraction",
}


def _blocks(path: Path, source_id: str) -> list[dict]:
    candidates = []
    for block in re.findall(
        r"(?m)^```yaml\s*\n(.*?)^```\s*$", path.read_text(encoding="utf-8"), re.S
    ):
        value = yaml.load(block, Loader=UniqueLoader)
        if isinstance(value, dict) and value.get("source_id") == source_id:
            candidates.append(value)
    return candidates


def _normalize_v100(raw: dict) -> dict:
    if set(raw) != _V100_KEYS or raw["method"] != "positive_label_time":
        raise ValueError("invalid_split_configuration")
    return {
        "source_id": raw["source_id"],
        "resource": None,
        "time_field": raw["time_field"],
        "time_format": raw["time_format"],
        "order_field": raw["order_field"],
        "account_field": raw["account_field"],
        "label": {
            "kind": "inline",
            "label_id": raw["label_id"],
            "field": raw["label_field"],
            "positive_token": raw["positive_token"],
        },
        "fraction": raw["fraction"],
        "scope_end": None,
        "minimum_positive_accounts": raw["minimum_positive_accounts"],
        "dominant_fraction": raw["dominant_fraction"],
    }


def _normalize_v110(raw: dict) -> dict:
    if set(raw) != _V110_KEYS or raw["method"] != "positive_label_time":
        raise ValueError("invalid_split_configuration")
    time, labels = raw["time"], raw["labels"]
    if not isinstance(time, dict) or set(time) != {"field", "format"}:
        raise ValueError("invalid_split_configuration")
    if not isinstance(labels, dict):
        raise ValueError("invalid_split_configuration")
    if set(labels) == {"label_id", "field", "positive_token"}:
        label = {"kind": "inline", **labels}
    elif set(labels) == {"label_id", "resource", "time_column", "account_column"}:
        label = {"kind": "resource", **labels}
    else:
        raise ValueError("invalid_split_configuration")
    if raw["scope_end"] not in (None, "day_end_of_last_positive"):
        raise ValueError("invalid_split_scope")
    if raw["scope_end"] and time["format"] != RELATIVE_SECONDS:
        raise ValueError("invalid_split_scope")
    return {
        "source_id": raw["source_id"],
        "resource": raw["resource"],
        "time_field": time["field"],
        "time_format": time["format"],
        "order_field": None,
        "account_field": raw["account_field"],
        "label": label,
        "fraction": raw["fraction"],
        "scope_end": raw["scope_end"],
        "minimum_positive_accounts": raw["minimum_positive_accounts"],
        "dominant_fraction": raw["dominant_fraction"],
    }


def _normalize_v120(raw: dict) -> dict:
    if set(raw) != _V120_KEYS or raw["method"] != "unit":
        raise ValueError("invalid_split_configuration")
    labels = raw["labels"]
    if not isinstance(labels, dict):
        raise ValueError("invalid_split_configuration")
    if set(labels) != {
        "label_id",
        "resource",
        "account_column",
        "release_column",
        "scenario_column",
        "release_token",
        "reader",
        "columns",
    }:
        raise ValueError("invalid_split_configuration")
    if raw["strata"] != ["1", "2", "3", "none"]:
        raise ValueError("invalid_split_strata")
    return {
        "source_id": raw["source_id"],
        "method": "unit",
        "resource": raw["resource"],
        "time_field": None,
        "time_format": None,
        "order_field": None,
        "account_field": raw["account_field"],
        "label": {"kind": "unit", **labels},
        "fraction": raw["fraction"],
        "scope_end": None,
        "minimum_positive_accounts": raw["minimum_positive_accounts"],
        "dominant_fraction": raw["dominant_fraction"],
        "strata": raw["strata"],
    }


def load_split(path: Path, source_id: str) -> dict:
    candidates = _blocks(path, source_id)
    if len(candidates) != 1:
        raise ValueError("unsupported_split_configuration")
    raw = candidates[0]
    normalize = {"1.0.0": _normalize_v100, "1.1.0": _normalize_v110, "1.2.0": _normalize_v120}.get(
        str(raw.get("schema_version"))
    )
    if normalize is None:
        raise ValueError("invalid_split_configuration")
    config = normalize(raw)
    fraction = config["fraction"]
    if (
        not isinstance(fraction, dict)
        or set(fraction) != {"numerator", "denominator"}
        or not 0 < fraction["numerator"] < fraction["denominator"]
    ):
        raise ValueError("invalid_split_fraction")
    minimum = config["minimum_positive_accounts"]
    if minimum is not None and (not isinstance(minimum, int) or minimum < 1):
        raise ValueError("invalid_split_minimum")
    config["rule_sha256"] = hashlib.sha256(compact(raw).encode("utf-8")).hexdigest()
    return config


def config_hash(config: dict) -> str:
    return str(config["rule_sha256"])


def half_up(n: int, numerator: int, denominator: int) -> int:
    return (2 * numerator * n + denominator) // (2 * denominator)


def time_value_sql(value: Any, time_format: str) -> str:
    """SQL literal comparable with `time_sql` for a measured cutoff."""
    if time_format == RELATIVE_SECONDS:
        return str(int(value))
    return f"TIMESTAMP {literal(str(value))}"


def scope_sql(config: dict, measured: dict, time: str) -> str:
    """Predicate of the evaluation scope: everything, or up to the measured scope end."""
    if config.get("label", {}).get("kind") == "unit":
        return "TRUE"
    if measured.get("T_end") is None:
        return "TRUE"
    return f"{time}<={time_value_sql(measured['T_end'], config['time_format'])}"


def side_sql(config: dict, measured: dict, time: str) -> str:
    if config.get("label", {}).get("kind") == "unit":
        account = ident(config["account_field"])
        return (
            "CASE WHEN EXISTS (SELECT 1 FROM split_membership m "
            f"WHERE m.account=scoped_rows.{account} AND m.side='holdout') "
            "THEN 'holdout' ELSE 'development' END"
        )
    return (
        f"CASE WHEN {time}<={time_value_sql(measured['T'], config['time_format'])} "
        "THEN 'development' ELSE 'holdout' END"
    )


def _scalar(value: Any) -> Any:
    return value.isoformat() if hasattr(value, "isoformat") else value


def create_split_views(
    connection: DuckDBPyConnection, relation: str, config: dict, label_relation: str | None
) -> None:
    """Views `split_events` (ts, account, source_order, rn) and `split_positives`."""
    if config["label"]["kind"] == "unit":
        account = ident(config["account_field"])
        connection.execute(
            f"CREATE OR REPLACE TEMP VIEW split_events AS "
            f"SELECT {account} AS account, rn AS source_order, rn "
            f"FROM {ident(relation)}"
        )
        if label_relation is None:
            raise ValueError("split_label_resource_missing")
        label = config["label"]
        release = ident(label["release_column"])
        scenario = ident(label["scenario_column"])
        label_account = ident(label["account_column"])
        release_token = literal(label["release_token"])
        connection.execute(
            f"CREATE OR REPLACE TEMP VIEW split_positives AS "
            f"SELECT {label_account} AS account, CAST({scenario} AS VARCHAR) AS scenario "
            f"FROM {ident(label_relation)} "
            f"WHERE CAST({release} AS VARCHAR)={release_token}"
        )
        connection.execute(
            "CREATE OR REPLACE TEMP TABLE unit_accounts AS "
            "SELECT e.account, "
            "CASE WHEN EXISTS (SELECT 1 FROM split_positives p WHERE p.account=e.account) "
            "THEN COALESCE((SELECT min(p.scenario) FROM split_positives p "
            "WHERE p.account=e.account), 'none') ELSE 'none' END AS stratum "
            f"FROM (SELECT DISTINCT {account} AS account FROM {ident(relation)} WHERE {account} IS NOT NULL) e"
        )
        connection.execute(
            "CREATE OR REPLACE TEMP TABLE split_membership AS "
            "SELECT account,stratum, "
            "CASE WHEN row_number() OVER (PARTITION BY stratum ORDER BY "
            "lower(sha256(CAST('absg-holdout-v1|' || ? || '|' || account AS VARCHAR)))) <= "
            "floor((3.0 * count(*) OVER (PARTITION BY stratum) + 5.0) / 10.0) "
            "THEN 'holdout' ELSE 'development' END AS side "
            "FROM unit_accounts",
            [config["source_id"]],
        )
        return
    time = time_sql(ident(config["time_field"]), config["time_format"])
    order = f"try_cast({ident(config['order_field'])} AS BIGINT)" if config["order_field"] else "rn"
    connection.execute(
        f"CREATE OR REPLACE TEMP VIEW split_events AS SELECT {time} AS ts, "
        f"{ident(config['account_field'])} AS account, {order} AS source_order, rn "
        f"FROM {ident(relation)}"
    )
    label = config["label"]
    if label["kind"] == "inline":
        connection.execute(
            "CREATE OR REPLACE TEMP VIEW split_positives AS SELECT e.ts, e.account, "
            f"e.source_order FROM split_events e JOIN {ident(relation)} r USING (rn) "
            f"WHERE r.{ident(label['field'])}={literal(label['positive_token'])}"
        )
        return
    if label_relation is None:
        raise ValueError("split_label_resource_missing")
    label_time = time_sql(ident(label["time_column"]), config["time_format"])
    connection.execute(
        f"CREATE OR REPLACE TEMP VIEW split_positives AS SELECT {label_time} AS ts, "
        f"{ident(label['account_column'])} AS account, rn AS source_order "
        f"FROM {ident(label_relation)}"
    )


def measure_split(
    connection: DuckDBPyConnection,
    relation: str,
    config: dict,
    label_relation: str | None = None,
) -> dict:
    """Cutoff T, optional scope end and aggregate counts, measured on whole-source relations."""
    create_split_views(connection, relation, config, label_relation)
    if config["label"]["kind"] == "unit":
        invalid_events = fetch_required_row(
            connection.execute(
                "SELECT count(*) FROM split_events WHERE account IS NULL"
            )
        )[0]
        if invalid_events:
            raise ValueError("split_unit_account_invalid")
        partitions: dict[str, dict[str, int]] = {
            name: {"records": 0, "accounts": 0, "positive_records": 0, "positive_accounts": 0}
            for name in ("development", "holdout")
        }
        event_counts = connection.execute(
            "SELECT m.side,count(*),count(DISTINCT e.account) "
            "FROM split_events e JOIN split_membership m ON m.account=e.account "
            "GROUP BY m.side"
        ).fetchall()
        for side, records, accounts in event_counts:
            partitions[side].update({"records": records, "accounts": accounts})
        positive_counts = connection.execute(
            "SELECT m.side,count(*),count(DISTINCT p.account) "
            "FROM split_positives p JOIN split_membership m ON m.account=p.account "
            "GROUP BY m.side"
        ).fetchall()
        for side, records, accounts in positive_counts:
            partitions[side].update({"positive_records": records, "positive_accounts": accounts})
        nr = fetch_required_row(
            connection.execute("SELECT count(DISTINCT account) FROM split_positives")
        )[0]
        if nr == 0:
            raise ValueError("split_no_positive_label")
        strata = connection.execute(
            "SELECT stratum,count(*), "
            "count(*) FILTER (WHERE side='development'), "
            "count(*) FILTER (WHERE side='holdout') "
            "FROM split_membership GROUP BY stratum ORDER BY stratum"
        ).fetchall()
        positive_by_stratum = {
            row[0]: row[1]
            for row in connection.execute(
                "SELECT m.stratum,count(DISTINCT p.account) "
                "FROM split_membership m JOIN split_positives p ON p.account=m.account "
                "WHERE m.side='holdout' GROUP BY m.stratum"
            ).fetchall()
        }
        minimum = config["minimum_positive_accounts"]
        eligible = all(
            positive_by_stratum.get(stratum, 0) >= minimum
            for stratum in ("1", "2", "3")
        )
        return {
            "N": sum(p["records"] for p in partitions.values()),
            "N_r": nr,
            "T": None,
            "T_end": None,
            "partitions": partitions,
            "strata": [
                {"stratum": stratum, "units": units, "development": development, "holdout": holdout}
                for stratum, units, development, holdout in strata
            ],
            "minimum_positive_accounts": minimum,
            "eligible": eligible,
            "interpretation": "sufficient_sample" if eligible else "Conditional",
            "rule_sha256": config_hash(config),
        }
    invalid_events, invalid_positives = fetch_required_row(
        connection.execute(
            "SELECT (SELECT count(*) FROM split_events WHERE ts IS NULL OR source_order IS NULL),"
            "(SELECT count(*) FROM split_positives WHERE ts IS NULL OR source_order IS NULL)"
        )
    )
    if invalid_events or invalid_positives:
        raise ValueError("split_time_or_order_invalid")
    nr = fetch_required_row(connection.execute("SELECT count(*) FROM split_positives"))[0]
    if nr == 0:
        raise ValueError("split_no_positive_label")
    fraction = config["fraction"]
    k = half_up(nr, fraction["numerator"], fraction["denominator"])
    if not 1 <= k <= nr:
        raise ValueError("split_empty_development_basis")
    cutoff = fetch_required_row(
        connection.execute(
            "SELECT ts FROM split_positives ORDER BY ts, source_order LIMIT 1 OFFSET ?", [k - 1]
        )
    )[0]
    scope_end = None
    if config["scope_end"] == "day_end_of_last_positive":
        last = fetch_required_row(connection.execute("SELECT max(ts) FROM split_positives"))[0]
        scope_end = math.ceil(last / DAY_SECONDS) * DAY_SECONDS
    measured: dict[str, Any] = {"T": _scalar(cutoff), "T_end": scope_end}
    in_scope = scope_sql(config, measured, "ts")
    side = side_sql(config, measured, "ts")
    partitions: dict[str, dict[str, int]] = {
        name: {"records": 0, "accounts": 0, "positive_records": 0, "positive_accounts": 0}
        for name in ("development", "holdout")
    }
    for view, records_key, accounts_key in (
        ("split_events", "records", "accounts"),
        ("split_positives", "positive_records", "positive_accounts"),
    ):
        for name, records, accounts in connection.execute(
            f"SELECT {side}, count(*), count(DISTINCT account) FROM {view} "
            f"WHERE {in_scope} GROUP BY 1"
        ).fetchall():
            partitions[name].update({records_key: records, accounts_key: accounts})
    out_of_scope = fetch_required_row(
        connection.execute(f"SELECT count(*) FROM split_events WHERE NOT ({in_scope})")
    )[0]
    minimum = config["minimum_positive_accounts"]
    eligible = None if minimum is None else partitions["holdout"]["positive_accounts"] >= minimum
    return {
        "N": sum(p["records"] for p in partitions.values()),
        "N_r": nr,
        "k": k,
        **measured,
        "out_of_scope_records": out_of_scope,
        "partitions": partitions,
        "minimum_positive_accounts": minimum,
        "eligible": eligible,
        "interpretation": "sufficient_sample" if eligible else "Conditional",
        "rule_sha256": config_hash(config),
    }
