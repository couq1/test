"""Validate a complete relation against its contract after batch processing."""

import math
import shutil
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.validation import schema_conditions

# About 1–2 GB of hash state per part, leaving headroom in a 6–8 GB connection.
DUPLICATE_BUCKET_ROWS = 16_000_000
Step = Callable[[str], AbstractContextManager]


def duplicate_count(
    connection: DuckDBPyConnection,
    relation: str,
    keys: list[str],
    scratch: Path | None,
    bucket_rows: int = DUPLICATE_BUCKET_ROWS,
    *,
    parquet_paths: list[Path] | None = None,
) -> int:
    """Keep equal keys together while limiting the size of each duplicate aggregation."""
    if not keys or bucket_rows < 1:
        raise ValueError("invalid_duplicate_parameters")
    columns = ",".join(ident(k) for k in keys)
    rows = fetch_required_row(connection.execute(f"SELECT count(*) FROM {relation}"))[0]
    parts = (rows + bucket_rows - 1) // bucket_rows

    def count(source: str) -> int:
        return int(
            fetch_required_row(
                connection.execute(
                    f"SELECT coalesce(sum(n-1),0)::BIGINT FROM (SELECT count(*) AS n "
                    f"FROM {source} GROUP BY {columns} HAVING count(*)>1)"
                )
            )[0]
        )

    if scratch is None:
        return count(relation)
    scratch.mkdir(parents=True, exist_ok=True)
    if parquet_paths:
        size = fetch_required_row(
            connection.execute(
                "SELECT coalesce(sum(total_compressed_size),0) FROM parquet_metadata(?) "
                "WHERE path_in_schema IN (" + ",".join("?" for _ in keys) + ")",
                [[str(p) for p in parquet_paths], *keys],
            )
        )[0]
        if shutil.disk_usage(scratch).free < math.ceil(size * 1.5):
            raise ValueError("insufficient_check_space")
    if parts <= 1:
        return count(relation)
    destination = scratch / "dup"
    if destination.exists():
        raise ValueError("duplicate_scratch_exists")
    if not destination.resolve().is_relative_to(scratch.resolve()):
        raise ValueError("duplicate_scratch_outside_root")
    try:
        connection.execute(
            f"COPY (SELECT {columns},hash({columns})%{parts} AS _bucket FROM {relation}) "
            f"TO {literal(str(destination))} "
            "(FORMAT parquet,COMPRESSION zstd,PARTITION_BY (_bucket))"
        )
        return sum(
            count(f"read_parquet({literal(str(folder / '*.parquet'))},hive_partitioning=false)")
            for folder in sorted(destination.glob("_bucket=*"))
        )
    finally:
        if destination.exists() and destination.resolve().is_relative_to(scratch.resolve()):
            shutil.rmtree(destination)


def contract_checks(
    connection: DuckDBPyConnection,
    contract: dict,
    object_name: str,
    scratch: Path | None = None,
    *,
    parquet_paths: list[Path] | None = None,
    step: Step | None = None,
) -> dict[str, int]:
    obj = next(x for x in contract["schema"] if x["name"] == object_name)
    results: dict[str, int] = {}
    expressions = []
    names = []
    for prop in obj["properties"]:
        conditions = schema_conditions(prop)
        if conditions:
            names.append(f"schema.{object_name}.{prop['name']}")
            expressions.append(f"count(*) FILTER (WHERE {' OR '.join(conditions)})")
    if expressions:
        values = fetch_required_row(
            connection.execute(f"SELECT {','.join(expressions)} FROM {ident(object_name)}")
        )
        results.update(zip(names, values, strict=True))
    for rule in obj.get("quality", []):
        if rule["type"] == "sql":
            query = rule["query"].replace("{object}", ident(object_name))
        else:
            with step("duplicate_check") if step else nullcontext():
                count = duplicate_count(
                    connection,
                    ident(object_name),
                    rule["arguments"]["properties"],
                    scratch,
                    parquet_paths=parquet_paths,
                )
        if rule["type"] == "sql":
            count = fetch_required_row(connection.execute(query))[0]
        results[rule["id"]] = count
        if count != rule["mustBe"]:
            raise ValueError(f"quality_rule_failed:{rule['id']}")
    if any(results.values()):
        raise ValueError("contract_schema_failed")
    return results
