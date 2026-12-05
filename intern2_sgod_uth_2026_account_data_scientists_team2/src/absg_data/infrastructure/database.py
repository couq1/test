"""DuckDB connections and safe SQL value/identifier helpers."""

from pathlib import Path
from typing import Any

import duckdb

DEFAULT_MEMORY = "2GB"


DEFAULT_THREADS = 1


def ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def literal(value: str | None) -> str:
    return "NULL" if value is None else "'" + value.replace("'", "''") + "'"


def fetch_required_row(result: duckdb.DuckDBPyConnection) -> tuple[Any, ...]:
    """Read a row required by the query contract; SQL NULL values remain valid."""
    row = result.fetchone()
    if row is None:
        raise RuntimeError("query_returned_no_row")
    return row


def connect(
    temp_dir: Path | None = None,
    memory: str = DEFAULT_MEMORY,
    threads: int = DEFAULT_THREADS,
    database: str = ":memory:",
) -> duckdb.DuckDBPyConnection:
    connection = duckdb.connect(database, config={"memory_limit": memory, "threads": threads})
    connection.execute("SET preserve_insertion_order = false")
    connection.execute("SET TimeZone = 'UTC'")
    if temp_dir is not None:
        temp_dir.mkdir(parents=True, exist_ok=True)
        connection.execute(f"SET temp_directory={literal(str(temp_dir))}")
    return connection
