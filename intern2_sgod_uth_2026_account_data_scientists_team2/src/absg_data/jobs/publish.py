"""Publish validated EDA results and their pinned pipeline lineage as versioned serving marts.

Marts are the only interface for dashboards, BI tools and databases: they hold aggregates already
measured by the notebooks, in long form so any source, item or table fits one schema
(contracts/eda_marts.odcs.yaml). Each publication is an immutable folder under
`<outputs>/marts/eda/` with a manifest; `marts/current/eda.json` points at the latest one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from duckdb import DuckDBPyConnection

from absg_data.eda import results as eda
from absg_data.infrastructure.configuration import read_yaml
from absg_data.infrastructure.database import connect, ident, literal
from absg_data.ingestion.contract_checks import contract_checks
from absg_data.ingestion.mapping import SQL_TYPES
from absg_data.storage.files import atomic_json, compact, resource_reference, sha256, writer_lock
from absg_data.storage.layout import STORAGE_DOCUMENT_VERSION, Layout
from absg_data.storage.provenance import archive_code, runtime_fingerprint, utc_now

MART = "eda"
MART_CONTRACT = "contracts/eda_marts.odcs.yaml"
RESULTS_GLOB = "reports/eda/*/results_[abc].json"
# Stages B and C must read only published development events (holdout_rules.md, principle 2).
DEVELOPMENT_ROLES = {"B": {"standardized_development"}, "C": {"standardized_development"}}
INT64 = (-(2**63), 2**63 - 1)


def _cell(value: Any) -> dict:
    """One typed cell; bool is tested before int because Python booleans are integers."""
    cell: dict[str, Any] = dict.fromkeys(
        ("value_integer", "value_number", "value_text", "value_boolean")
    )
    if value is None:
        return cell
    if isinstance(value, bool):
        cell["value_boolean"] = value
    elif isinstance(value, int):
        if not INT64[0] <= value <= INT64[1]:
            raise ValueError("cell_integer_out_of_range")
        cell["value_integer"] = value
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("cell_number_not_finite")
        cell["value_number"] = value
    elif isinstance(value, str):
        cell["value_text"] = value
    else:
        raise ValueError("cell_value_not_scalar")
    return cell


def _load_result(root: Path, path: Path) -> tuple[dict | None, str | None]:
    """Return a publishable result, or the reason it is excluded.

    Incomplete or sample runs are excluded and recorded; a structurally invalid or
    out-of-scope result stops the publication, since it would mean a corrupted input.
    """
    result = json.loads(path.read_text(encoding="utf-8"))
    eda.validate(result, root=root)
    if (
        result["source_id"] != path.parent.name
        or path.name != f"results_{result['stage'].lower()}.json"
    ):
        raise ValueError("result_location_mismatch")
    run = result["run"]
    if run["execution_status"] != "completed":
        return None, "execution_status:" + run["execution_status"]
    if run["mode"] != "full":
        return None, "sample_run"
    allowed = DEVELOPMENT_ROLES.get(result["stage"])
    if allowed is not None and any(r["role"] not in allowed for r in result["resources"]):
        raise ValueError("result_reads_outside_development")
    return result, None


def _result_rows(root: Path, result: dict, path: Path) -> tuple[dict[str, list[dict]], list[Path]]:
    source, stage, run = result["source_id"], result["stage"], result["run"]
    key = {"source_id": source, "stage": stage}
    rows: dict[str, list[dict]] = {
        name: []
        for name in (
            "eda_run",
            "eda_item",
            "eda_table",
            "eda_column",
            "eda_value",
            "eda_figure",
            "eda_figure_link",
            "eda_flag",
        )
    }
    rows["eda_run"].append(
        {
            **key,
            "run_id": run["run_id"],
            "results_schema_version": result["schema_version"],
            "started_at": run["started_at"],
            "finished_at": run["finished_at"],
            "git_commit": run["git_commit"],
            "git_dirty": run["git_dirty"],
            "population": result["scope"]["population"],
            "snapshot_id": result["scope"].get("snapshot_id"),
            "results_path": path.relative_to(root).as_posix(),
            "results_sha256": sha256(path),
        }
    )
    for order, item_id in enumerate(run["requested_items"]):
        item = result["items"][item_id]
        rows["eda_item"].append(
            {
                **key,
                "item_id": item_id,
                "item_order": order,
                "title": item["title"],
                "status": item["status"],
                "reason": item["reason"],
            }
        )
        for table_order, table in enumerate(item["tables"]):
            table_key = {**key, "item_id": item_id, "table_id": table["table_id"]}
            scope = table.get("scope") or {}
            rows["eda_table"].append(
                {
                    **table_key,
                    "table_order": table_order,
                    "title": table["title"],
                    "population": scope.get("population"),
                    "filter": scope.get("filter"),
                    "row_count": len(table["rows"]),
                }
            )
            for column_order, column in enumerate(table["columns"]):
                rows["eda_column"].append(
                    {
                        **table_key,
                        "column_key": column["key"],
                        "column_order": column_order,
                        "label": column["label"],
                        "value_type": column["type"],
                        "unit": column.get("unit"),
                        "denominator_key": column.get("denominator_key"),
                        "numerator_key": column.get("numerator_key"),
                        "formula": column.get("formula"),
                    }
                )
            for row_index, record in enumerate(table["rows"]):
                rows["eda_value"].extend(
                    {**table_key, "row_index": row_index, "column_key": k, **_cell(v)}
                    for k, v in record.items()
                )
    figures = []
    for artifact in result["artifacts"]:
        if artifact["kind"] != "figure":
            continue
        figure = root / artifact["path"]
        if not figure.resolve().is_relative_to(root) or not figure.is_file():
            raise ValueError("figure_missing:" + artifact["artifact_id"])
        figures.append(figure)
        scope = artifact.get("scope") or {}
        rows["eda_figure"].append(
            {
                **key,
                "artifact_id": artifact["artifact_id"],
                "role": artifact["role"],
                "path": artifact["path"],
                "sha256": sha256(figure),
                "population": scope.get("population"),
                "filter": scope.get("filter"),
            }
        )
        linked = {(r["item_id"], r["table_id"]) for r in artifact.get("table_refs") or []}
        linked |= {(i, None) for i in artifact["item_ids"] if all(i != j for j, _ in linked)}
        rows["eda_figure_link"].extend(
            {**key, "artifact_id": artifact["artifact_id"], "item_id": i, "table_id": t}
            for i, t in sorted(linked, key=lambda x: (x[0], x[1] or ""))
        )
    for flag in result["flags"]:
        rows["eda_flag"].append(
            {
                **key,
                "flag_id": flag["flag_id"],
                "item_id": flag["item_id"],
                "problem": flag["problem"],
                "count": flag.get("count"),
                "denominator": flag.get("denominator"),
                "unit": flag.get("unit"),
                "reason": flag.get("reason"),
            }
        )
    return rows, figures


def _pinned(root: Path, result: dict, name: str) -> tuple[dict, Path]:
    reference = result["references"][name]
    path = root / reference["path"]
    if sha256(path) != reference["sha256"]:
        raise ValueError("lineage_reference_changed:" + name)
    return json.loads(path.read_text(encoding="utf-8")), path


def _lineage_rows(
    root: Path, layout: Layout, result: dict
) -> tuple[dict[str, list[dict]], list[Path]]:
    """Follow the chain the EDA result pinned: ingest snapshot, preregistration, curated run."""
    source = result["source_id"]
    ingest, ingest_path = _pinned(root, result, "parent")
    prereg, prereg_path = _pinned(root, result, "preregistration")
    curated_path = layout.output_reference(prereg, prereg["curated"]["path"])
    if not curated_path.is_file() or sha256(curated_path) != prereg["curated"]["sha256"]:
        raise ValueError("lineage_input_missing:curated")
    curated = json.loads(curated_path.read_text(encoding="utf-8"))
    if prereg["parent_snapshot"]["sha256"] != sha256(ingest_path):
        raise ValueError("lineage_chain_mismatch")
    runs = [
        ("ingest", ingest["run_id"], ingest["finished_at"], None, ingest_path),
        ("curated", curated["run_id"], curated["finished_at"], ingest["run_id"], curated_path),
        ("preregistration", prereg["run_id"], prereg["frozen_at"], curated["run_id"], prereg_path),
    ]
    pipeline_run = [
        {
            "source_id": source,
            "job": job,
            "run_id": run_id,
            "finished_at": finished,
            "parent_run_id": parent,
            "manifest_sha256": sha256(path),
        }
        for job, run_id, finished, parent, path in runs
    ]
    counts, split = ingest["counts"], ingest["split"]
    measured: list[tuple[str, str, str | None, int, str]] = [
        (ingest["run_id"], "input_records", None, counts["input_records"], "record"),
        (ingest["run_id"], "accepted_records", None, counts["accepted_records"], "record"),
        (ingest["run_id"], "rejected_records", None, counts["rejected_records"], "record"),
        (ingest["run_id"], "out_of_scope_records", None, split["out_of_scope_records"], "record"),
    ]
    for partition, values in split["partitions"].items():
        measured += [
            (ingest["run_id"], "records", partition, values["records"], "record"),
            (ingest["run_id"], "accounts", partition, values["accounts"], "account"),
        ]
    # Label counts of the holdout stay sealed; only development positives are published.
    development = split["partitions"]["development"]
    measured += [
        (
            ingest["run_id"],
            "positive_records",
            "development",
            development["positive_records"],
            "record",
        ),
        (
            ingest["run_id"],
            "positive_accounts",
            "development",
            development["positive_accounts"],
            "account",
        ),
        (curated["run_id"], "events", "development", curated["counts"]["events"], "event"),
        (curated["run_id"], "accounts", "development", curated["counts"]["accounts"], "account"),
        (
            curated["run_id"],
            "missing_account_events",
            "development",
            curated["counts"]["missing_account_events"],
            "event",
        ),
    ]
    pipeline_count = [
        {
            "source_id": source,
            "run_id": run_id,
            "metric": metric,
            "partition": partition,
            "value": value,
            "unit": unit,
        }
        for run_id, metric, partition, value, unit in measured
    ]
    return {"pipeline_run": pipeline_run, "pipeline_count": pipeline_count}, [
        ingest_path,
        prereg_path,
        curated_path,
    ]


def _objects(contract: dict) -> dict[str, dict]:
    return {obj["name"]: obj for obj in contract["schema"]}


def _create_tables(connection: DuckDBPyConnection, contract: dict) -> None:
    for name, obj in _objects(contract).items():
        columns = ",".join(
            f"{ident(p['name'])} {SQL_TYPES[p['logicalType']]}" for p in obj["properties"]
        )
        connection.execute(f"CREATE TABLE {ident(name)} ({columns})")


def _load(
    connection: DuckDBPyConnection, contract: dict, rows: dict[str, list[dict]], staging: Path
) -> None:
    """Load rows through typed NDJSON; the contract, not the data, decides each column type."""
    for name, obj in _objects(contract).items():
        if not rows[name]:
            continue
        path = staging / f"{name}.ndjson"
        path.write_text("".join(compact(r) + "\n" for r in rows[name]), encoding="utf-8")
        types = (
            "{"
            + ",".join(
                f"{literal(p['name'])}:{literal(SQL_TYPES[p['logicalType']])}"
                for p in obj["properties"]
            )
            + "}"
        )
        connection.execute(
            f"INSERT INTO {ident(name)} BY NAME SELECT * FROM read_json({literal(str(path))},"
            f"format='newline_delimited',columns={types})"
        )


def _order(obj: dict) -> str:
    keys = sorted(
        (p for p in obj["properties"] if p.get("primaryKey")), key=lambda p: p["primaryKeyPosition"]
    )
    return ",".join(ident(p["name"]) for p in (keys or obj["properties"]))


def _portable(root: Path, layout: Layout, path: Path) -> dict:
    """Input reference independent of where the project and output volumes are mounted."""
    resolved = path.resolve()
    if resolved.is_relative_to(root):
        location = resolved.relative_to(root).as_posix()
    else:
        location = "outputs:" + layout.relative_output(resolved)
    return {"path": location, "sha256": sha256(resolved)}


def _fingerprint(inputs: list[dict], excluded: list[dict], contract_path: Path) -> str:
    """Inputs, exclusions, contract content and this job's code together decide the publication."""
    material = compact(
        {
            "inputs": inputs,
            "excluded": excluded,
            "contract": sha256(contract_path),
            "code": sha256(Path(__file__)),
        }
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _current_manifest(layout: Layout, pointer_path: Path) -> dict | None:
    if not pointer_path.is_file():
        return None
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    path = layout.output_path(pointer["manifest"])
    if not path.is_file() or sha256(path) != pointer["manifest_sha256"]:
        raise ValueError("mart_pointer_invalid")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_tables(
    layout: Layout,
    contract: dict,
    rows: dict[str, list[dict]],
    destination: Path,
    temp_dir: Path | None,
) -> tuple[list[dict], dict[str, int]]:
    """Check every contract rule, then write each table sorted by its key for stable files."""
    staging_root = temp_dir or destination
    staging_root.mkdir(parents=True, exist_ok=True)
    staging = staging_root / "_eda_publish_staging"
    staging.mkdir(exist_ok=True)
    connection = connect(temp_dir)
    try:
        connection.execute("SET preserve_insertion_order = true")
        _create_tables(connection, contract)
        _load(connection, contract, rows, staging)
        for path in staging.glob("*.ndjson"):
            path.unlink()
        staging.rmdir()
        checks: dict[str, int] = {}
        for name in _objects(contract):
            checks.update(contract_checks(connection, contract, name))
        tables = []
        for name, obj in _objects(contract).items():
            path = destination / f"{name}.parquet"
            connection.execute(
                f"COPY (SELECT * FROM {ident(name)} ORDER BY {_order(obj)}) TO "
                f"{literal(str(path))} (FORMAT parquet, COMPRESSION zstd)"
            )
            tables.append(
                {"name": name, "rows": len(rows[name]), **resource_reference(layout.outputs, path)}
            )
    finally:
        connection.close()
    return tables, checks


def publish(root: Path, *, temp_dir: Path | None = None) -> dict:
    """Publish every completed full EDA result under reports/eda; return the mart manifest.

    Idempotent: when the current mart was built from identical inputs it is returned unchanged.
    """
    root = root.resolve()
    layout = Layout.resolve(root)
    contract_path = root / MART_CONTRACT
    contract = read_yaml(contract_path)
    rows: dict[str, list[dict]] = {name: [] for name in _objects(contract)}
    inputs: list[Path] = []
    excluded: list[dict] = []
    lineage: dict[str, dict] = {}
    for path in sorted(root.glob(RESULTS_GLOB)):
        result, reason = _load_result(root, path)
        if result is None:
            excluded.append({"path": path.relative_to(root).as_posix(), "reason": reason})
            continue
        result_rows, figures = _result_rows(root, result, path)
        for name, values in result_rows.items():
            rows[name].extend(values)
        inputs += [path, *figures]
        if result["stage"] in DEVELOPMENT_ROLES:
            # Older EDA runs pin an ingest -> curated -> preregistration chain. Newer
            # development-only B/C runs pin immutable standardized resource files directly
            # in ``resources`` and may not have those legacy references.
            if {"parent", "preregistration"} <= result["references"].keys():
                chain, documents = _lineage_rows(root, layout, result)
                previous = lineage.setdefault(result["source_id"], chain)
                if previous != chain:
                    raise ValueError("inconsistent_lineage:" + result["source_id"])
                inputs += documents
    for chain in lineage.values():
        for name, values in chain.items():
            rows[name].extend(values)
    portable = [_portable(root, layout, p) for p in dict.fromkeys(inputs)]
    fingerprint = _fingerprint(portable, excluded, contract_path)
    pointer_path = layout.outputs / f"marts/current/{MART}.json"
    with writer_lock(layout.outputs / "runs/locks", "marts:" + MART):
        current = _current_manifest(layout, pointer_path)
        if current is not None and current["input_fingerprint"] == fingerprint:
            return current
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        run_id = f"{MART}-marts-{stamp}-{fingerprint[:12]}"
        destination = layout.output_path(f"marts/{MART}/{run_id}")
        destination.mkdir(parents=True)
        try:
            tables, checks = _write_tables(layout, contract, rows, destination, temp_dir)
            manifest = {
                "schema_version": STORAGE_DOCUMENT_VERSION,
                "job": "publish_marts",
                "mart": MART,
                "run_id": run_id,
                "execution_status": "completed",
                "finished_at": utc_now(),
                "contract": {
                    "version": contract["version"],
                    **resource_reference(root, contract_path),
                },
                "input_fingerprint": fingerprint,
                "inputs": portable,
                "excluded": excluded,
                "tables": tables,
                "checks": checks,
                "runtime": runtime_fingerprint(root),
                "code": archive_code(layout.outputs, destination),
            }
            manifest_path = destination / "manifest.json"
            atomic_json(manifest_path, manifest)
        except BaseException:
            # An unpublished folder is never referenced; remove it so failures leave no output.
            shutil.rmtree(destination, ignore_errors=True)
            raise
        atomic_json(
            pointer_path,
            {
                "schema_version": STORAGE_DOCUMENT_VERSION,
                "mart": MART,
                "run_id": run_id,
                "manifest": layout.relative_output(manifest_path),
                "manifest_sha256": sha256(manifest_path),
            },
        )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--temp-dir", type=Path)
    arguments = parser.parse_args()
    manifest = publish(arguments.root, temp_dir=arguments.temp_dir)
    print(
        compact(
            {
                "run_id": manifest["run_id"],
                "tables": {t["name"]: t["rows"] for t in manifest["tables"]},
                "excluded": manifest["excluded"],
            }
        )
    )


if __name__ == "__main__":
    main()
