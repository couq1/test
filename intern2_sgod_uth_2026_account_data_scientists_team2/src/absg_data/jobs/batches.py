"""Batch operations composing source ingestion and optional research partitions."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from time import perf_counter

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import fetch_required_row, ident, literal
from absg_data.ingestion.readers import load_csv, load_inventory, load_resource
from absg_data.ingestion.mapping import manifest_resource
from absg_data.ingestion.specifications import SourceSpec
from absg_data.ingestion.validation import schema_conditions as _schema_conditions
from absg_data.research import annotations as labels
from absg_data.research.specifications import ResearchSpec
from absg_data.research.splitting import measure_split, scope_sql, side_sql, time_sql
from absg_data.storage.files import atomic_json, resource_reference, sha256
from absg_data.storage.layout import Layout
from absg_data.storage.provenance import log_event

# DLQ is for rare malformed records; a larger share indicates a wrong mapping.
MAX_REJECTED_FRACTION = 0.01
DEFAULT_BATCH_ROWS = 20_000_000
SIZE_SAMPLE_ROWS = 100_000
SIZE_SAFETY_FACTOR = 1.25
PARQUET_OPTIONS = "FORMAT parquet,COMPRESSION zstd,COMPRESSION_LEVEL 9,ROW_GROUP_SIZE 122880"
PARTITIONS = ("development", "holdout")


def _attach_cache(connection: DuckDBPyConnection, declaration: SourceSpec, cache: Path) -> None:
    """Expose a verified Parquet cache, which already carries `rn`, as `source_rows`."""
    columns = declaration.mapping["source"]["columns"]
    described = [
        row[0]
        for row in connection.execute(
            f"DESCRIBE SELECT * FROM read_parquet({literal(str(cache))})"
        ).fetchall()
    ]
    if described != ["rn", *columns]:
        raise ValueError("cache_schema_invalid")
    connection.execute(
        f"CREATE VIEW source_rows AS SELECT * FROM read_parquet({literal(str(cache))})"
    )


def _prepare_source(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    source: Path | list[Path],
    cache: Path | None,
    cache_meta: dict | None,
    limit: int | None,
    input_reference: dict,
) -> tuple[dict, list[dict], list[dict], int]:
    """Expose source rows, label resources and scoped rows; the split is measured on the whole
    source, never on a sample."""
    if isinstance(source, list):
        references = input_reference["artifacts"]
        rejected = load_inventory(
            connection,
            source,
            references,
            declaration.mapping["source"]["reader"],
            declaration.mapping["source"]["columns"],
        )
        if rejected:
            raise ValueError("malformed_source_record")
    elif cache is None:
        # Materialize once: the reader's reject table is only complete after a full read.
        mapping_source = declaration.mapping["source"]
        rejected = load_resource(
            connection,
            "source_rows",
            source,
            mapping_source["reader"],
            mapping_source["columns"],
            "reader_rejects",
        )
        if rejected:
            raise ValueError("malformed_source_record")
    else:
        _attach_cache(connection, declaration, cache)
        total = fetch_required_row(connection.execute("SELECT count(*) FROM source_rows"))[0]
        if cache_meta is not None and total != cache_meta["rows"]:
            raise ValueError("cache_count_invalid")
    if not isinstance(declaration, ResearchSpec):
        connection.execute(
            "CREATE VIEW scoped_rows AS SELECT * FROM source_rows"
            + (f" WHERE rn<={int(limit)}" if limit else "")
        )
        scoped = fetch_required_row(connection.execute("SELECT count(*) FROM scoped_rows"))[0]
        return {}, [], [], scoped
    label_refs = labels.register_label_resources(connection, layout, declaration)
    config = declaration.split_config
    label_relation = None
    if config["label"]["kind"] == "resource":
        label_relation = labels.label_relation_name(config["label"]["resource"])
    elif config["label"]["kind"] == "unit":
        label = config["label"]
        resource = manifest_resource(declaration.source_manifest, label["resource"])
        path = layout.inputs / resource["path"]
        if sha256(path) != resource["sha256"] or path.stat().st_size != resource["size_bytes"]:
            raise ValueError("label_fingerprint_mismatch")
        label_relation = labels.label_relation_name(label["resource"])
        rejected = load_csv(
            connection,
            label_relation,
            path,
            label["reader"],
            label["columns"],
            f"label_rejects_{label['resource']}",
            temporary=True,
        )
        if rejected:
            raise ValueError("malformed_label_record")
        label_refs.append(
            {
                "resource": label["resource"],
                "path": resource["path"],
                "sha256": resource["sha256"],
                "size_bytes": resource["size_bytes"],
            }
        )
    measured = measure_split(connection, "source_rows", config, label_relation)
    time = (
        "TRUE"
        if config["label"]["kind"] == "unit"
        else time_sql(ident(config["time_field"]), config["time_format"])
    )
    connection.execute(
        "CREATE VIEW scoped_rows AS SELECT * FROM source_rows WHERE "
        + scope_sql(config, measured, time)
        + (f" AND rn<={int(limit)}" if limit else "")
    )
    imports = labels.match_external_labels(connection, declaration)
    for item in imports:
        item["targets_out_of_scope"] = fetch_required_row(
            connection.execute(
                f"SELECT count(*) FROM {labels.EXTERNAL_TARGETS} x WHERE x.label_id=? AND NOT "
                "EXISTS (SELECT 1 FROM scoped_rows s WHERE s.rn=x.event_rn)",
                [item["label_id"]],
            )
        )[0]
    scoped = fetch_required_row(connection.execute("SELECT count(*) FROM scoped_rows"))[0]
    log_event("split_measured", N=measured["N"], N_r=measured["N_r"], scoped=scoped)
    return measured, label_refs, imports, scoped


def _batch_ranges(connection: DuckDBPyConnection, batch_rows: int) -> list[tuple[int, int]]:
    low, high = fetch_required_row(connection.execute("SELECT min(rn),max(rn) FROM scoped_rows"))
    if low is None:
        return []
    return [
        (start, min(start + batch_rows - 1, high)) for start in range(low, high + 1, batch_rows)
    ]


def _transform_batch(
    connection: DuckDBPyConnection,
    declaration: SourceSpec,
    measured: dict,
    compiled: tuple[str, str],
    rows: tuple[int, int],
) -> None:
    """Build `transformed` for one batch and move schema-invalid records to DLQ.

    The batch is a table of the work database, not a temporary table: a batch larger than the
    memory limit is then stored compressed, while temporary tables spill uncompressed and every
    output query rereads them (2.5x slower per LANL batch).
    """
    fields, errors = compiled
    partition = "'events'"
    if isinstance(declaration, ResearchSpec):
        config = declaration.split_config
        time = (
            "TRUE"
            if config.get("label", {}).get("kind") == "unit"
            else time_sql(ident(config["time_field"]), config["time_format"])
        )
        partition = side_sql(config, measured, time)
    properties = declaration.event_contract["schema"][0]["properties"]
    conditions = [condition for prop in properties for condition in _schema_conditions(prop)]
    projection = (
        "* REPLACE (CASE WHEN _error IS NULL AND ("
        + " OR ".join(conditions)
        + ") THEN 'schema_invalid_record' ELSE _error END AS _error)"
        if conditions
        else "*"
    )
    connection.execute(
        f"CREATE OR REPLACE TABLE transformed AS SELECT {projection} FROM ("
        f"SELECT {fields},rn AS _order,{partition} AS _partition,{errors} AS _error "
        f"FROM scoped_rows WHERE rn BETWEEN {int(rows[0])} AND {int(rows[1])})"
    )
    string_fields = [ident(p["name"]) for p in properties if p["logicalType"] == "string"]
    for pattern in declaration.policy["secret_detection"]["value_patterns"]:
        sql_pattern = literal("(?i)" + pattern)
        if fetch_required_row(
            connection.execute(
                "SELECT count(*) FROM transformed WHERE _error IS NULL AND ("
                + " OR ".join(f"regexp_matches({x},{sql_pattern})" for x in string_fields)
                + ")"
            )
        )[0]:
            raise ValueError("secret_value_in_output")


def _output_queries(declaration: SourceSpec, partition: str) -> dict[str, str]:
    event_names = ",".join(
        ident(p["name"]) for p in declaration.event_contract["schema"][0]["properties"]
    )
    result = {
        "standardized": (
            f"SELECT {event_names} FROM transformed "
            f"WHERE _error IS NULL AND _partition={literal(partition)} ORDER BY _order"
        ),
        "dlq": (
            "SELECT raw_ref AS reference,_error AS error_code FROM transformed "
            f"WHERE _error IS NOT NULL AND _partition={literal(partition)} ORDER BY _order"
        ),
    }
    if isinstance(declaration, ResearchSpec):
        label_names = ",".join(
            ident(p["name"]) for p in declaration.label_contract["schema"][0]["properties"]
        )
        result["annotations"] = (
            f"SELECT {label_names} FROM labels_stage WHERE _partition={literal(partition)} "
            "ORDER BY target_key,label_id"
        )
    return result


def _estimated_batch_bytes(
    connection: DuckDBPyConnection, declaration: SourceSpec, scratch: Path
) -> int:
    """Size of the current batch's outputs, extrapolated from a sample with production settings."""
    estimate = 0
    for partition in PARTITIONS if isinstance(declaration, ResearchSpec) else ("events",):
        for role, query in _output_queries(declaration, partition).items():
            total = fetch_required_row(connection.execute(f"SELECT count(*) FROM ({query})"))[0]
            if not total:
                continue
            sampled = min(total, SIZE_SAMPLE_ROWS)
            sample = scratch / f"size-{partition}-{role}.parquet"
            connection.execute(
                f"COPY ({query} LIMIT {sampled}) TO {literal(str(sample))} ({PARQUET_OPTIONS})"
            )
            estimate += math.ceil(sample.stat().st_size / sampled * total)
            sample.unlink()
    return estimate


def _write_batch(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    run_id: str,
    index: int,
) -> list[dict]:
    artifacts = []
    for partition in PARTITIONS if isinstance(declaration, ResearchSpec) else ("events",):
        relative = (
            f"{partition}/{declaration.source_id}/snapshots/{run_id}"
            if isinstance(declaration, ResearchSpec)
            else f"events/{declaration.source_id}/{declaration.resource}/snapshots/{run_id}"
        )
        folder = layout.output_path(relative)
        for role, query in _output_queries(declaration, partition).items():
            destination = folder / role / f"part-{index:05d}.parquet"
            destination.parent.mkdir(parents=True, exist_ok=True)
            connection.execute(f"COPY ({query}) TO {literal(str(destination))} ({PARQUET_OPTIONS})")
            records = fetch_required_row(
                connection.execute(
                    f"SELECT count(*) FROM read_parquet({literal(str(destination))})"
                )
            )[0]
            artifacts.append(
                {
                    "role": role,
                    "partition": partition,
                    "batch": index,
                    "records": records,
                    **resource_reference(layout.outputs, destination),
                }
            )
    return artifacts


def _checkpoint_valid(layout: Layout, checkpoint: dict) -> bool:
    for artifact in checkpoint["artifacts"]:
        path = layout.output_path(artifact["path"])
        if not path.is_file() or sha256(path) != artifact["sha256"]:
            return False
    return True


def _run_batch(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    measured: dict,
    compiled: tuple[str, str],
    run_id: str,
    index: int,
    rows: tuple[int, int],
    work_dir: Path,
    remaining_rows: int,
    bytes_per_row: float | None,
    rejected_allowance: float,
) -> dict:
    """Transform, gate and write one batch; every gate is checked before anything is written."""
    _transform_batch(connection, declaration, measured, compiled, rows)
    batch_records, accepted, rejected = fetch_required_row(
        connection.execute(
            "SELECT count(*),count(*) FILTER (WHERE _error IS NULL),"
            "count(*) FILTER (WHERE _error IS NOT NULL) FROM transformed"
        )
    )
    if rejected > rejected_allowance:
        raise ValueError("rejected_fraction_exceeded")
    lost = []
    if isinstance(declaration, ResearchSpec):
        labels.stage_annotations(connection, declaration)
        lost = labels.lost_labels(connection, declaration)
    if any(item["evidence"] for item in lost):
        raise ValueError("evidence_label_lost_to_dlq")
    if bytes_per_row is None and batch_records:
        bytes_per_row = _estimated_batch_bytes(connection, declaration, work_dir) / batch_records
    required = math.ceil((bytes_per_row or 0) * remaining_rows * SIZE_SAFETY_FACTOR)
    if shutil.disk_usage(layout.outputs).free < required:
        raise ValueError("insufficient_output_space")
    artifacts = _write_batch(connection, layout, declaration, run_id, index)
    return {
        "batch": index,
        "rows": list(rows),
        "records": batch_records,
        "accepted_records": accepted,
        "rejected_records": rejected,
        "labels_lost_with_rejected_events": lost,
        "required_output_bytes": required,
        "artifacts": artifacts,
    }


def _process_batches(
    connection: DuckDBPyConnection,
    layout: Layout,
    declaration: SourceSpec,
    measured: dict,
    compiled: tuple[str, str],
    run_folder: Path,
    scoped: int,
    options: dict,
    work_dir: Path,
) -> list[dict]:
    """Run or reuse every batch, enforcing the rejection gate as soon as it is exceeded."""
    batches: list[dict] = []
    done_rows = rejected = 0
    bytes_per_row: float | None = None
    for index, rows in enumerate(_batch_ranges(connection, options["batch_rows"])):
        checkpoint_path = run_folder / "batches" / f"{index:05d}.json"
        checkpoint = None
        if checkpoint_path.is_file():
            stored = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            if stored["rows"] == list(rows) and _checkpoint_valid(layout, stored):
                checkpoint = stored
                log_event("batch_reused", batch=index)
        if checkpoint is None:
            started = perf_counter()
            checkpoint = _run_batch(
                connection,
                layout,
                declaration,
                measured,
                compiled,
                run_folder.name,
                index,
                rows,
                work_dir,
                scoped - done_rows,
                bytes_per_row,
                options["max_rejected_fraction"] * scoped - rejected,
            )
            atomic_json(checkpoint_path, checkpoint)
            log_event(
                "batch_written",
                batch=index,
                records=checkpoint["records"],
                seconds=perf_counter() - started,
            )
        batches.append(checkpoint)
        done_rows += checkpoint["records"]
        rejected += checkpoint["rejected_records"]
        written = sum(a["size_bytes"] for b in batches for a in b["artifacts"])
        bytes_per_row = written / done_rows if done_rows else bytes_per_row
        if options["fail_after_batch"] == index:
            raise RuntimeError("simulated_failure_after_batch")
    return batches
