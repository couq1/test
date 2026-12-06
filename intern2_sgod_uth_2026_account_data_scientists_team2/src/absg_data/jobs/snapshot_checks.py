"""Whole-snapshot checks, independent of the code that produces checkpointed batches."""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path
from typing import Any

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.contract_checks import Step, contract_checks
from absg_data.ingestion.mapping import SQL_TYPES
from absg_data.ingestion.specifications import SourceSpec
from absg_data.research.specifications import ResearchSpec
from absg_data.research.splitting import half_up, time_sql
from absg_data.storage.layout import Layout


def _part_relation(artifacts: list[dict], layout: Layout, role: str) -> str | None:
    paths = [
        str(layout.output_path(a["path"])) for a in artifacts if a["role"] == role and a["records"]
    ]
    if not paths:
        return None
    return "read_parquet([" + ",".join(literal(p) for p in paths) + "])"


def _empty_relation(properties: list[dict]) -> str:
    columns = ",".join(
        f"CAST(NULL AS {SQL_TYPES[p['logicalType']]}) AS {ident(p['name'])}" for p in properties
    )
    return f"(SELECT {columns} WHERE false)"


def _snapshot_checks(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    artifacts: list[dict],
    scratch: Path | None = None,
    *,
    step: Step | None = None,
) -> dict[str, int]:
    """Contract and quality checks over the whole snapshot, across every batch part."""
    events = _part_relation(artifacts, layout, "standardized")
    if events is None:
        raise ValueError("no_accepted_events")
    connection.execute(f"CREATE OR REPLACE VIEW account_events AS SELECT * FROM {events}")

    def paths(role: str) -> list[Path]:
        return [
            layout.output_path(a["path"]) for a in artifacts if a["role"] == role and a["records"]
        ]

    checks = contract_checks(
        connection,
        declaration.event_contract,
        "account_events",
        scratch,
        parquet_paths=paths("standardized"),
        step=step,
    )
    if not isinstance(declaration, ResearchSpec):
        return checks
    label_schema = declaration.label_contract["schema"]
    annotations = _part_relation(artifacts, layout, "annotations")
    connection.execute(
        "CREATE OR REPLACE VIEW dataset_labels AS SELECT * FROM "
        + (annotations or _empty_relation(label_schema[0]["properties"]))
    )
    connection.execute(
        "CREATE OR REPLACE VIEW dataset_label_links AS SELECT * FROM "
        + _empty_relation(label_schema[1]["properties"])
    )
    with step("label_checks") if step else nullcontext():
        for obj in label_schema:
            checks.update(
                contract_checks(
                    connection,
                    declaration.label_contract,
                    obj["name"],
                    scratch,
                    parquet_paths=paths("annotations"),
                    step=step,
                )
            )
    return checks


def _iso(value: Any) -> Any:
    return value.isoformat() if hasattr(value, "isoformat") else value


def _development_cv_boundaries(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    artifacts: list[dict],
) -> list[Any]:
    """Block boundaries of holdout_rules 2.3 over accepted development events, in source order."""
    if not isinstance(declaration, ResearchSpec):
        raise ValueError("research_snapshot_required")
    if declaration.split_config.get("label", {}).get("kind") == "unit":
        return [None] * 5
    development = [
        a for a in artifacts if a["partition"] == "development" and a["role"] == "standardized"
    ]
    relation = _part_relation(development, layout, "standardized")
    if relation is None:
        return [None] * 5
    total = sum(a["records"] for a in development)
    ranks = [max(1, half_up(total, j, 6)) for j in range(1, 6)]
    time = time_sql("source_event_time", declaration.split_config["time_format"])
    values = f"(SELECT {time} AS ts FROM {relation})"
    if fetch_required_row(
        connection.execute(f"SELECT count(*) FILTER (WHERE ts IS NULL) FROM {values}")
    )[0]:
        raise ValueError("cv_time_missing")
    # Like eda.results.exact_quantiles, cumulative frequencies avoid ranking every row.
    rows = dict(
        connection.execute(
            f"WITH f AS (SELECT ts,count(*) AS n FROM {values} GROUP BY ts), "
            "c AS MATERIALIZED (SELECT ts,sum(n) OVER (ORDER BY ts ROWS UNBOUNDED PRECEDING) "
            "AS through FROM f) SELECT r,(SELECT min(ts) FROM c WHERE through>=r) "
            f"FROM (VALUES {','.join(f'({r})' for r in ranks)}) t(r)"
        ).fetchall()
    )
    return [_iso(rows.get(rank)) for rank in ranks]


def _coverage(connection: DuckDBPyConnection) -> dict:
    result = {}
    for field in ("event_time", "observed_at", "available_at"):
        low, high, n = fetch_required_row(
            connection.execute(
                f"SELECT min({field}),max({field}),count({field}) FROM account_events"
            )
        )
        result[field] = {"minimum": _iso(low), "maximum": _iso(high), "observed_records": n}
    return result
