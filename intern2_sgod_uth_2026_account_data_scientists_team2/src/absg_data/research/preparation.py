"""Development-only curated checks and immutable preregistration evidence.

Code writes measured evidence as JSON only. Narrative documents (the EDA report and the data
integrity audit) are written by people and are frozen here, never generated.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.configuration import read_yaml
from absg_data.infrastructure.database import (
    DEFAULT_MEMORY,
    connect,
    fetch_required_row,
    ident,
    literal,
)
from absg_data.research.features import attach_events
from absg_data.research.specifications import SPLIT_RULES
from absg_data.research.splitting import config_hash, load_split
from absg_data.storage.files import atomic_json, resource_reference, sha256
from absg_data.storage.layout import STORAGE_DOCUMENT_VERSION, Layout
from absg_data.storage.provenance import archive_code, document_commit_status, utc_now
from absg_data.storage.snapshots import development_files, resolve_snapshot

# Each source owns its protocol and integrity audit; explicit paths override for one run.
PROTOCOL = "research/protocols/{source}.md"
AUDIT = "reports/eda/{source}/data_integrity_audit.md"
SUMMARY_COLUMNS = ["account_key", "event_count"]


def _label_fields(root: Path) -> set[str]:
    """Field names that only label records may carry, from the label contract."""
    contract = read_yaml(root / "contracts/dataset_labels.odcs.yaml")
    event_contract = read_yaml(root / "contracts/account_events.odcs.yaml")
    event_fields = {p["name"] for p in event_contract["schema"][0]["properties"]}
    label_fields = {p["name"] for obj in contract["schema"] for p in obj["properties"]}
    return label_fields - event_fields


def _columns(connection: DuckDBPyConnection, relation: str) -> list[str]:
    return [row[0] for row in connection.execute(f"DESCRIBE SELECT * FROM {relation}").fetchall()]


def curate(
    root: Path,
    source: str,
    run_id: str,
    temp_dir: Path,
    *,
    snapshot_manifest: Path | None = None,
) -> dict:
    root = root.resolve()
    manifest, manifest_path = resolve_snapshot(root, source, snapshot_manifest)
    rules = load_split(root / SPLIT_RULES, source)
    if config_hash(rules) != manifest.get("rule_sha256"):
        raise ValueError("curated_split_rule_mismatch")
    files = development_files(root, manifest)
    layout = Layout.resolve(root)
    folder = layout.outputs / f"development/{source}/curated/{run_id}"
    run_folder = layout.outputs / "runs" / run_id
    if folder.exists() or run_folder.exists():
        raise ValueError("derived_run_exists")
    folder.mkdir(parents=True)
    run_folder.mkdir(parents=True)
    code_refs = archive_code(layout.outputs, run_folder)
    temp_dir.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix="absg-curated-", dir=temp_dir))
    try:
        with connect(
            scratch / "spill", memory=DEFAULT_MEMORY, database=str(scratch / "work.duckdb")
        ) as connection:
            # Curated must preserve and count events with unknown or missing source time.
            # Feature replay remains strict because its causal ordering depends on time.
            attach_events(
                connection,
                files,
                rules["time_format"],
                require_all_times=False,
            )
            n, accounts, missing_accounts, time_failures = fetch_required_row(
                connection.execute(
                    "SELECT count(*),count(DISTINCT account_key),"
                    "count(*) FILTER (WHERE account_key IS NULL),"
                    "count(*) FILTER (WHERE _ts IS NULL) FROM events_input"
                )
            )
            summary_path = folder / "account_summary.parquet"
            connection.execute(
                f"COPY (SELECT account_key,count(*)::BIGINT AS event_count FROM "
                f"events_input WHERE account_key IS NOT NULL GROUP BY account_key ORDER "
                f"BY account_key) TO {literal(str(summary_path))} (FORMAT "
                f"parquet,COMPRESSION zstd,COMPRESSION_LEVEL 9)"
            )
            summary_relation = f"read_parquet({literal(str(summary_path))})"
            summary_count, total = fetch_required_row(
                connection.execute(
                    f"SELECT count(*),sum(event_count)::BIGINT FROM {summary_relation}"
                )
            )
            event_columns = [
                name
                for name in _columns(connection, "events_input")
                if not name.startswith("_") and name not in {"file_row_number", "filename"}
            ]
            label_fields = _label_fields(root)
            checks = {
                "parent_event_count_matches": n == manifest["counts"]["partitions"]["development"],
                "summary_rows_match_accounts": summary_count == accounts,
                "summary_event_sum_matches": total == n - missing_accounts,
                "summary_columns_exact": _columns(connection, summary_relation) == SUMMARY_COLUMNS,
                "label_fields_in_events": sorted(label_fields & set(event_columns)),
                "label_fields_in_summary": sorted(
                    label_fields & set(_columns(connection, summary_relation))
                ),
                "time_parse_failures": time_failures,
            }
            if not (
                checks["parent_event_count_matches"]
                and checks["summary_rows_match_accounts"]
                and checks["summary_event_sum_matches"]
                and checks["summary_columns_exact"]
            ) or (checks["label_fields_in_events"] or checks["label_fields_in_summary"]):
                raise ValueError("curated_reconciliation_failed")
            nulls = fetch_required_row(
                connection.execute(
                    "SELECT "
                    + ",".join(f"count(*) FILTER (WHERE {ident(c)} IS NULL)" for c in event_columns)
                    + " FROM events_input"
                )
            )
            provenance = connection.execute(
                "SELECT event_time_status,observed_at_status,availability_status,count(*) "
                "FROM events_input GROUP BY ALL ORDER BY ALL"
            ).fetchall()
        parent_reference = resource_reference(layout.outputs, manifest_path)
        quality = {
            "schema_version": STORAGE_DOCUMENT_VERSION,
            "document_type": "curated_quality",
            "source_id": source,
            "run_id": run_id,
            "parent_run_id": manifest["run_id"],
            "code": code_refs,
            "scope": "development only",
            "counts": {
                "events": n,
                "accounts": accounts,
                "missing_account_events": missing_accounts,
                "account_summary_rows": summary_count,
                "summary_event_sum": total,
            },
            "missing": [
                {"field": name, "count": value, "denominator": n, "unit": "event"}
                for name, value in zip(event_columns, nulls, strict=True)
            ],
            "provenance": [
                {
                    "event_time_status": row[0],
                    "observed_at_status": row[1],
                    "availability_status": row[2],
                    "events": row[3],
                }
                for row in provenance
            ],
            "checks": checks,
            "parent_validations": manifest["checks"],
            "parent_reference": parent_reference,
            "measured_at": utc_now(),
        }
        quality_path = run_folder / "quality.json"
        atomic_json(quality_path, quality)
        timeline_path = folder / "timeline.json"
        atomic_json(
            timeline_path,
            {
                "schema_version": STORAGE_DOCUMENT_VERSION,
                "kind": "pinned_timeline_view",
                "parent_manifest": layout.relative_output(manifest_path),
                "parent_manifest_sha256": parent_reference["sha256"],
                "inputs": [layout.relative_output(p) for p in files],
                "ordering": [
                    "account_key",
                    "parsed source_event_time",
                    "physical source order within manifest files",
                ],
                "where": "account_key IS NOT NULL",
                "availability": "unknown; no reconstructed timestamp",
                "materialized": False,
            },
        )
        result = {
            "schema_version": STORAGE_DOCUMENT_VERSION,
            "job": "curated",
            "run_id": run_id,
            "source_id": source,
            "execution_status": "completed",
            "finished_at": utc_now(),
            "input": parent_reference,
            "code": code_refs,
            "counts": quality["counts"],
            "artifacts": [
                resource_reference(layout.outputs, summary_path),
                resource_reference(layout.outputs, timeline_path),
                resource_reference(layout.outputs, quality_path),
            ],
        }
        atomic_json(run_folder / "manifest.json", result)
        return result
    finally:
        if scratch.resolve().is_relative_to(temp_dir.resolve()) and scratch.name.startswith(
            "absg-curated-"
        ):
            shutil.rmtree(scratch)


def freeze(
    root: Path,
    source: str,
    curated_run: str,
    run_id: str,
    *,
    protocol_path: Path | None = None,
    audit_path: Path | None = None,
) -> dict:
    """Archive the documents that must be fixed before behavioural EDA.

    Mapping bytes and this source's split configuration must match the parent snapshot.
    All preconditions are checked before anything is written. The audit is a person-written
    document and must already exist; this function never creates or edits it.
    """
    root = root.resolve()
    layout = Layout.resolve(root)
    destination = layout.outputs / "runs" / run_id
    if destination.exists():
        raise ValueError("preregistration_exists")
    parent, manifest_path = resolve_snapshot(root, source)
    curated_manifest = layout.outputs / "runs" / curated_run / "manifest.json"
    if not curated_manifest.is_file():
        raise ValueError("curated_not_complete")
    curated = json.loads(curated_manifest.read_text(encoding="utf-8"))
    if (
        curated.get("execution_status") != "completed"
        or curated.get("job") != "curated"
        or curated.get("source_id") != source
        or curated.get("run_id") != curated_run
    ):
        raise ValueError("curated_not_complete")
    parent_ref = curated.get("input", {})
    if (
        not parent_ref.get("path")
        or layout.output_reference(curated, parent_ref["path"]) != manifest_path
        or parent_ref.get("sha256") != sha256(manifest_path)
    ):
        raise ValueError("curated_parent_mismatch")
    documents = {
        "protocol": (root / (protocol_path or PROTOCOL.format(source=source))).resolve(),
        "holdout_rules": root / SPLIT_RULES,
        "mapping": root / parent["mapping"]["path"],
        "template": root / "reports/eda/_template.md",
        "audit": (root / (audit_path or AUDIT.format(source=source))).resolve(),
    }
    if any(not path.is_relative_to(root) for path in documents.values()):
        raise ValueError("preregistration_document_outside_project")
    missing = sorted(name for name, path in documents.items() if not path.is_file())
    if missing:
        raise ValueError("preregistration_document_missing:" + ",".join(missing))
    if sha256(documents["mapping"]) != parent["mapping"].get("sha256"):
        raise ValueError("preregistration_mapping_mismatch")
    if config_hash(load_split(documents["holdout_rules"], source)) != parent.get("rule_sha256"):
        raise ValueError("preregistration_split_rule_mismatch")
    destination.mkdir(parents=True)
    references = {}
    for name, path in documents.items():
        archive = destination / (name + path.suffix)
        shutil.copy2(path, archive)
        references[name] = resource_reference(layout.outputs, archive)
    result = {
        "schema_version": STORAGE_DOCUMENT_VERSION,
        "job": "preregistration",
        "execution_status": "completed",
        "run_id": run_id,
        "source_id": source,
        "frozen_at": utc_now(),
        "parent_snapshot": resource_reference(layout.outputs, manifest_path),
        "curated": resource_reference(layout.outputs, curated_manifest),
        "references": references,
        "commit_status": {
            name: document_commit_status(root, path.relative_to(root).as_posix())
            for name, path in documents.items()
        },
    }
    atomic_json(destination / "manifest.json", result)
    return result
