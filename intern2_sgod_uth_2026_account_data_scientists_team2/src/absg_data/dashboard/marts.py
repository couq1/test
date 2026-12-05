"""Open the current published mart as verified DuckDB views.

This is the dashboard's only storage access. Pointing it at another location, such as object
storage or a database holding the same tables, changes this module only.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import connect, ident, literal
from absg_data.storage.files import sha256
from absg_data.storage.layout import Layout

MART = "eda"


@dataclass(frozen=True)
class Mart:
    run_id: str
    manifest_sha256: str
    manifest: dict
    connection: DuckDBPyConnection


def open_mart(root: Path, run_id: str | None = None) -> Mart:
    """Attach the current mart, or a pinned run, after checking every recorded hash."""
    layout = Layout.resolve(root)
    if run_id is None:
        pointer = json.loads(
            (layout.outputs / f"marts/current/{MART}.json").read_text(encoding="utf-8")
        )
        manifest_path = layout.output_path(pointer["manifest"])
        if sha256(manifest_path) != pointer["manifest_sha256"]:
            raise ValueError("mart_pointer_invalid")
    else:
        manifest_path = layout.output_path(f"marts/{MART}/{run_id}/manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("execution_status") != "completed" or manifest.get("mart") != MART:
        raise ValueError("mart_not_complete")
    connection = connect()
    for table in manifest["tables"]:
        path = layout.output_path(table["path"])
        if sha256(path) != table["sha256"]:
            raise ValueError("mart_table_changed:" + table["name"])
        connection.execute(
            f"CREATE VIEW {ident(table['name'])} AS "
            f"SELECT * FROM read_parquet({literal(str(path))})"
        )
    return Mart(manifest["run_id"], sha256(manifest_path), manifest, connection)
