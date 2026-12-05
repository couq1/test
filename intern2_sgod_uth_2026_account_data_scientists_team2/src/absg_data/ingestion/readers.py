"""Declared source readers. Values and source order are preserved at the intake boundary."""

from __future__ import annotations

import gzip
import json
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path

import duckdb

from absg_data.infrastructure.database import fetch_required_row, ident, literal


def _unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _json_token(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, Decimal) and value.is_finite():
        return str(value)
    raise ValueError("unsupported_json_value")


def _reject_constant(token: str):
    raise ValueError("nonfinite_json_number")


def _insert_batch(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    rows: Sequence[Sequence[object]],
    types: list[str],
) -> None:
    """One vectorized insert per buffer; avoid one transaction/Python call per record."""
    if not rows:
        return
    arrays = [list(values) for values in zip(*rows, strict=True)]
    expressions = ",".join(f"unnest(CAST(? AS {kind}[]))" for kind in types)
    connection.execute(f"INSERT INTO {ident(table)} SELECT {expressions}", arrays)


def load_jsonl(
    connection: duckdb.DuckDBPyConnection,
    name: str,
    path: Path,
    reader: dict,
    columns: list[str],
    rejects_table: str,
    *,
    temporary: bool = False,
    limit: int | None = None,
) -> int:
    """Read flat JSON objects in bounded inserts, rejecting schema drift and duplicate keys.

    Null stays SQL NULL; numbers retain decimal precision; no nested payload is inferred or
    flattened. Rejections store only line numbers and a safe code. Ingest refuses publication
    if any structural record was rejected, just as for CSV.
    """
    if reader["encoding"].lower().replace("_", "-") != "utf-8":
        raise ValueError("unsupported_json_encoding")
    kind = "TEMP " if temporary else ""
    data = ident(name + "_data")
    connection.execute(
        f"CREATE OR REPLACE {kind}TABLE {data} (rn BIGINT,"
        + ",".join(ident(c) + " VARCHAR" for c in columns)
        + ")"
    )
    connection.execute(
        f"CREATE OR REPLACE {kind}TABLE {ident(rejects_table)} (line BIGINT,error_code VARCHAR)"
    )
    opener = gzip.open if reader["compression"] == "gzip" else open
    batch: list[list] = []
    errors: list[tuple[int, str]] = []
    accepted = rejected = 0
    types = ["BIGINT", *["VARCHAR" for _ in columns]]
    with opener(path, "rt", encoding="utf-8") as stream:
        for line, payload in enumerate(stream, 1):
            if limit is not None and accepted >= limit:
                break
            try:
                record = json.loads(
                    payload,
                    object_pairs_hook=_unique_object,
                    parse_float=Decimal,
                    parse_constant=_reject_constant,
                )
                if not isinstance(record, dict) or bool(set(record) - set(columns)):
                    raise ValueError("json_fields_mismatch")
                values = [_json_token(record.get(c)) for c in columns]
            except (ValueError, TypeError):
                rejected += 1
                errors.append((line, "malformed_json_record"))
            else:
                accepted += 1
                batch.append([accepted, *values])
            if len(batch) >= 1000:
                _insert_batch(connection, name + "_data", batch, types)
                batch.clear()
            if len(errors) >= 1000:
                _insert_batch(connection, rejects_table, errors, ["BIGINT", "VARCHAR"])
                errors.clear()
    if batch:
        _insert_batch(connection, name + "_data", batch, types)
    if errors:
        _insert_batch(connection, rejects_table, errors, ["BIGINT", "VARCHAR"])
    connection.execute(f"CREATE OR REPLACE {kind}VIEW {ident(name)} AS SELECT * FROM {data}")
    return rejected


def load_resource(
    connection: duckdb.DuckDBPyConnection,
    name: str,
    path: Path,
    reader: dict,
    columns: list[str],
    rejects_table: str,
    *,
    temporary: bool = False,
    limit: int | None = None,
) -> int:
    loaders = {"csv": load_csv, "jsonl": load_jsonl}
    loader = loaders.get(reader["format"])
    if loader is None:
        raise ValueError("unsupported_source_format")
    return loader(
        connection, name, path, reader, columns, rejects_table, temporary=temporary, limit=limit
    )


def load_inventory(
    connection: duckdb.DuckDBPyConnection,
    paths: list[Path],
    references: list[dict],
    reader: dict,
    columns: list[str],
) -> int:
    """Combine sealed input artifacts without changing their per-artifact identity.

    Each reader materializes its artifact once. The union is a view over those tables;
    global ordinals serve batching while artifact ordinals serve identity and provenance.
    """
    if len(paths) != len(references) or not paths:
        raise ValueError("input_inventory_invalid")
    branches = []
    offset = rejected = 0
    for index, (path, reference) in enumerate(zip(paths, references, strict=True)):
        name = f"artifact_{index}"
        rejected += load_resource(connection, name, path, reader, columns, f"rejects_{index}")
        branches.append(
            f"SELECT rn+{offset} AS rn, {','.join(ident(c) for c in columns)}, "
            f"{literal(reference['sha256'])} AS _artifact_sha, "
            f"rn AS _artifact_rn FROM {ident(name)}"
        )
        offset += fetch_required_row(connection.execute(f"SELECT count(*) FROM {ident(name)}"))[0]
    connection.execute("CREATE VIEW source_rows AS " + " UNION ALL ".join(branches))
    return rejected


def load_csv(
    connection: duckdb.DuckDBPyConnection,
    name: str,
    path: Path,
    reader: dict,
    columns: list[str],
    rejects_table: str,
    *,
    temporary: bool = False,
    limit: int | None = None,
) -> int:
    """Materialize a declared CSV as view `name` with the logical record ordinal `rn` from 1.

    Returns the number of distinct source lines the reader rejected. The table keeps the file's
    record order: it is filled with `preserve_insertion_order` enabled for that one statement,
    and `rn` is its rowid. The default (buffered) reader is used because `parallel=false`
    accumulates memory on large gzip files; order comes from the insertion guarantee instead.
    `limit` keeps the first records of the file in that order.
    """
    types = "{" + ",".join(f"{literal(x)}:'VARCHAR'" for x in columns) + "}"
    source = (
        f"read_csv({literal(str(path))},columns={types},"
        f"header={str(reader['header']).lower()},delim={literal(reader['delimiter'])},"
        # RFC 4180 escapes a quote inside a quoted field by doubling it. The escape is stated,
        # not detected: detection samples the file head, and when no doubled quote occurs there
        # later fields ending in one are rejected (743 RBA user agents).
        f"quote={literal(reader['quotechar'])},escape={literal(reader['quotechar'])},"
        f"encoding={literal(reader['encoding'])},"
        f"compression={literal('gzip' if reader['compression'] == 'gzip' else 'none')},"
        f"nullstr='',force_not_null=[{','.join(literal(x) for x in columns)}],"
        "strict_mode=true,ignore_errors=true,store_rejects=true,"
        f"rejects_table={literal(rejects_table)},"
        # Each reader owns its scan table, so several resources can be read on one connection.
        f"rejects_scan={literal(rejects_table + '_scans')})"
    )
    kind = "TEMP " if temporary else ""
    data = ident(name + "_data")
    previous = fetch_required_row(
        connection.execute("SELECT current_setting('preserve_insertion_order')")
    )[0]
    connection.execute("SET preserve_insertion_order = true")
    try:
        connection.execute(
            f"CREATE OR REPLACE {kind}TABLE {data} AS SELECT * FROM {source}"
            + (f" LIMIT {int(limit)}" if limit else "")
        )
    finally:
        connection.execute(f"SET preserve_insertion_order = {str(previous).lower()}")
    connection.execute(
        f"CREATE OR REPLACE {kind}VIEW {ident(name)} AS SELECT rowid + 1 AS rn, * FROM {data}"
    )
    return int(
        fetch_required_row(
            connection.execute(f"SELECT count(DISTINCT line) FROM {ident(rejects_table)}")
        )[0]
    )
