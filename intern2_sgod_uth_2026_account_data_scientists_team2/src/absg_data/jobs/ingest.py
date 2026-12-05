"""Validate and publish snapshots after the fingerprinted batch lifecycle."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from absg_data.infrastructure.database import DEFAULT_MEMORY, DEFAULT_THREADS, fetch_required_row
from absg_data.ingestion.specifications import SourceSpec
from absg_data.jobs.batch_run import error_code as error_code
from absg_data.jobs.batch_run import open_batch_run
from absg_data.jobs.batches import DEFAULT_BATCH_ROWS, MAX_REJECTED_FRACTION, PARTITIONS
from absg_data.jobs.snapshot_checks import _coverage, _development_cv_boundaries, _snapshot_checks
from absg_data.research import annotations as labels
from absg_data.research.specifications import ResearchSpec
from absg_data.research.splitting import config_hash
from absg_data.storage.files import atomic_json, resource_reference, sha256
from absg_data.storage.layout import STORAGE_DOCUMENT_VERSION, Layout
from absg_data.storage.provenance import completion_code, log_event, utc_now
from absg_data.storage.snapshots import publish_pointer, publish_resource_pointer


def _totals(batches: list[dict], scoped: int, partitions: tuple[str, ...] = PARTITIONS) -> dict:
    totals: dict[str, Any] = {
        "in_scope_records": scoped,
        "accepted_records": sum(b["accepted_records"] for b in batches),
        "rejected_records": sum(b["rejected_records"] for b in batches),
        "partitions": dict.fromkeys(partitions, 0),
        "annotations": dict.fromkeys(partitions, 0),
        "labels_lost_with_rejected_events": [],
    }
    for batch in batches:
        totals["labels_lost_with_rejected_events"] = labels.merge_lost(
            totals["labels_lost_with_rejected_events"], batch["labels_lost_with_rejected_events"]
        )
        for artifact in batch["artifacts"]:
            if artifact["role"] == "standardized":
                totals["partitions"][artifact["partition"]] += artifact["records"]
            elif artifact["role"] == "annotations":
                totals["annotations"][artifact["partition"]] += artifact["records"]
    if (
        totals["in_scope_records"] != totals["accepted_records"] + totals["rejected_records"]
        or sum(totals["partitions"].values()) != totals["accepted_records"]
    ):
        raise ValueError("record_reconciliation_failed")
    return totals


def _declaration_record(layout: Layout, declaration: SourceSpec, mapping_path: Path) -> dict:
    """Versions and identities that define what this run means."""
    return {
        "identity_namespace": declaration.mapping["source"]["identity_namespace"],
        "mapping": resource_reference(layout.project, mapping_path),
        "versions": {
            "events": declaration.event_contract["version"],
            "labels": declaration.label_contract["version"]
            if isinstance(declaration, ResearchSpec)
            else None,
            "registry": declaration.registry["registry_version"]
            if isinstance(declaration, ResearchSpec)
            else None,
            "policy": declaration.policy["policy_version"],
            "mapping": declaration.mapping["mapping_version"],
        },
        "rule_sha256": config_hash(declaration.split_config)
        if isinstance(declaration, ResearchSpec)
        else None,
        "raw_ref_recipe": "<resource>:<logical record ordinal from 1>; artifact in input",
    }


def _verify_inputs_unchanged(
    layout: Layout, source: dict, cache: dict | None, label_references: list[dict]
) -> None:
    references = [*source.get("artifacts", [source]), *label_references]
    if cache is not None:
        references.append(cache)
    for reference in references:
        path = (layout.inputs / reference["path"]).resolve()
        if (
            not path.is_relative_to(layout.inputs)
            or not path.is_file()
            or path.stat().st_size != reference["size_bytes"]
            or sha256(path) != reference["sha256"]
        ):
            raise ValueError("input_changed_during_run")


def ingest(
    root: Path,
    mapping_path: Path,
    *,
    cache: Path | None,
    temp_dir: Path,
    run_id: str | None = None,
    csv_path: Path | None = None,
    memory: str = DEFAULT_MEMORY,
    threads: int = DEFAULT_THREADS,
    publish: bool = True,
    limit: int | None = None,
    batch_rows: int = DEFAULT_BATCH_ROWS,
    resume: bool = False,
    max_rejected_fraction: float = MAX_REJECTED_FRACTION,
    require_committed_rule: bool = True,
    fail_at: str | None = None,
    fail_after_batch: int | None = None,
    purpose: Literal["research", "events"] = "research",
    max_temp_size: str | None = None,
) -> dict:
    with open_batch_run(
        root,
        mapping_path,
        cache=cache,
        temp_dir=temp_dir,
        run_id=run_id,
        csv_path=csv_path,
        memory=memory,
        threads=threads,
        publish=publish,
        limit=limit,
        batch_rows=batch_rows,
        resume=resume,
        max_rejected_fraction=max_rejected_fraction,
        require_committed_rule=require_committed_rule,
        fail_after_batch=fail_after_batch,
        purpose=purpose,
        max_temp_size=max_temp_size,
    ) as run:
        connection, layout, declaration = run.connection, run.layout, run.declaration
        root, mapping_path, run_folder = layout.project, run.mapping_path, run.run_folder
        run_id = run_folder.name
        plan = run.plan
        purpose, limit = plan["purpose"], plan["limit"]
        batch_rows, max_rejected_fraction = plan["batch_rows"], plan["max_rejected_fraction"]
        key_version = plan["key_version"]
        input_ref, cache_ref, label_refs = run.input_ref, run.cache_ref, run.label_refs
        measured, imports, batches, scoped = run.measured, run.imports, run.batches, run.scoped
        code_refs, specifications = run.code_refs, run.specifications
        rule_status, started = run.rule_status, run.started
        work_dir, step = run.work_dir, run.step
        publishes, require_committed_rule = run.publishes, run.require_committed_rule
        artifacts = [a for batch in batches for a in batch["artifacts"]]
        with step("contract_checks"):
            checks = _snapshot_checks(
                connection,
                layout,
                declaration,
                artifacts,
                scratch=work_dir / "checks",
                step=step,
            )
        counts = _totals(batches, scoped, PARTITIONS if purpose == "research" else ("events",))
        counts["input_records"] = fetch_required_row(
            connection.execute("SELECT count(*) FROM source_rows")
        )[0]
        if purpose == "research":
            with step("cv_boundaries"):
                measured["development_cv_boundaries"] = _development_cv_boundaries(
                    connection, layout, declaration, artifacts
                )
            split_output = (
                layout.outputs / f"holdout/{declaration.source_id}/snapshots/{run_id}/split.json"
            )
            atomic_json(split_output, measured)
            artifacts.append(
                {
                    "role": "split",
                    "partition": "holdout",
                    **resource_reference(layout.outputs, split_output),
                }
            )
        with step("verify_inputs"):
            _verify_inputs_unchanged(layout, input_ref, cache_ref, label_refs)
        with step("coverage"):
            coverage = _coverage(connection)
        with step("manifest"):
            if fail_at == "before_manifest":
                raise RuntimeError("simulated_failure_before_manifest")
            result = {
                "schema_version": STORAGE_DOCUMENT_VERSION,
                "job": "ingest" if purpose == "research" else "normalize",
                "resource": declaration.resource,
                "purpose": purpose,
                "runtime": plan["runtime"],
                "run_id": run_id,
                "source_id": declaration.source_id,
                "source_release": declaration.mapping["source"].get("release"),
                "execution_status": "completed",
                "started_at": started,
                "finished_at": utc_now(),
                "key_version": key_version,
                "identity_key_check": plan["key_check"],
                **_declaration_record(layout, declaration, mapping_path),
                "code": code_refs,
                "specifications": specifications,
                "input": {"source": input_ref, "cache": cache_ref, "labels": label_refs},
                "split_rule": rule_status,
                "split": measured,
                "label_imports": imports,
                "counts": counts,
                "checks": checks,
                "gates": {
                    "max_rejected_fraction": max_rejected_fraction,
                    "require_committed_rule": require_committed_rule,
                    "batch_rows": batch_rows,
                    "batches": len(batches),
                },
                "artifacts": artifacts,
                "mode": "sample" if limit else "full",
            }
            final_code = completion_code(layout.outputs, run_folder, code_refs)
            if final_code is not None:
                result["code_at_completion"] = final_code
            result["coverage"] = coverage
            manifest_path = run_folder / "manifest.json"
            atomic_json(manifest_path, result)
            if fail_at == "before_pointer":
                raise RuntimeError("simulated_failure_before_pointer")
            if publishes:
                if purpose == "research":
                    publish_pointer(root, manifest_path, result)
                else:
                    publish_resource_pointer(root, manifest_path, result)
        log_event("snapshot_complete", run_id=run_id, counts=counts, published=publishes)
        return result
