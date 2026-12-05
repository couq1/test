"""Fingerprint the complete path from verified inputs to checkpointed batches.

Post-batch checks run outside this module's import closure. Keeping verification, planning,
compiler invocation and execution together prevents a changed caller from reusing old batches.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import shutil
import tempfile
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from time import perf_counter
from typing import Literal

from duckdb import DuckDBPyConnection

from absg_data.infrastructure.database import connect, literal
from absg_data.ingestion.mapping import compile_events, key_from_environment, manifest_resource
from absg_data.ingestion.specifications import SourceSpec, load_source_spec
from absg_data.jobs.batches import _prepare_source, _process_batches
from absg_data.research.specifications import SPLIT_RULES, ResearchSpec, load_research_spec
from absg_data.research.splitting import config_hash
from absg_data.storage.files import atomic_json, compact, resource_reference, sha256, writer_lock
from absg_data.storage.layout import Layout
from absg_data.storage.provenance import (
    archive_code,
    document_commit_status,
    log_event,
    module_closure,
    runtime_fingerprint,
    utc_now,
)
from absg_data.storage.snapshots import validate_component

# Inventory event identity requires the mapping version that defines per-artifact ordinals.
INVENTORY_MAPPING_SPEC = "0.4.0"


def error_code(error: BaseException) -> str:
    """Only short codes raised by this package are safe to persist; engine text may hold data."""
    text = str(error)
    if isinstance(error, (ValueError, RuntimeError)) and len(text) < 120 and " " not in text:
        return text
    return "engine_or_io_failure"


@contextmanager
def _step(name: str, *, temp_dir: Path, state: dict) -> Iterator[None]:
    """Keep the innermost failed step without persisting engine messages or payloads."""
    previous = state.get("active")
    state["active"] = name
    started = perf_counter()
    log_event("step_started", step=name, temp_free_bytes=shutil.disk_usage(temp_dir).free)
    try:
        yield
    except BaseException as error:
        state.setdefault("failed", name)
        log_event(
            "step_failed",
            step=name,
            seconds=perf_counter() - started,
            temp_free_bytes=shutil.disk_usage(temp_dir).free,
            error_class=type(error).__name__,
            error_code=error_code(error),
        )
        raise
    else:
        log_event(
            "step_finished",
            step=name,
            seconds=perf_counter() - started,
            temp_free_bytes=shutil.disk_usage(temp_dir).free,
        )
    finally:
        state["active"] = previous


def _source_fingerprint(
    layout: Layout, declaration: SourceSpec, csv_path: Path | None, cache: Path | None
) -> tuple[Path | list[Path], dict, dict | None, dict | None]:
    """Verify the declared artifact and, when used, the cache derived from it."""
    expected = manifest_resource(declaration.source_manifest, declaration.resource)
    if "artifacts" in expected:
        if declaration.mapping["mapping_spec_version"] != INVENTORY_MAPPING_SPEC:
            raise ValueError("inventory_requires_mapping_v040")
        if csv_path or cache or "path" in expected:
            raise ValueError("ambiguous_inventory_input")
        inventory = expected["artifacts"]
        if not isinstance(inventory, list) or not inventory:
            raise ValueError("input_inventory_invalid")
        paths, references = [], []
        for artifact in inventory:
            path = (layout.inputs / artifact["path"]).resolve()
            if not path.is_relative_to(layout.inputs):
                raise ValueError("input_outside_input_root")
            reference = resource_reference(layout.inputs, path)
            if (
                reference["sha256"] != artifact["sha256"]
                or reference["size_bytes"] != artifact["size_bytes"]
            ):
                raise ValueError("source_fingerprint_mismatch")
            paths.append(path)
            references.append(reference)
        if len(paths) != len(set(paths)) or len({r["sha256"] for r in references}) != len(paths):
            raise ValueError("duplicate_input_artifact")
        digest = hashlib.sha256(compact(references).encode("utf-8")).hexdigest()
        return (
            paths,
            {"resource": declaration.resource, "sha256": digest, "artifacts": references},
            None,
            None,
        )
    source = csv_path or layout.inputs / expected["path"]
    actual_sha = sha256(source)
    if actual_sha != expected["sha256"] or source.stat().st_size != expected["size_bytes"]:
        raise ValueError("source_fingerprint_mismatch")
    input_ref = {
        "resource": declaration.resource,
        "path": source.resolve().relative_to(layout.inputs).as_posix(),
        "sha256": actual_sha,
        "size_bytes": source.stat().st_size,
    }
    cache_meta = cache_ref = None
    if cache:
        cache_meta = json.loads(
            cache.with_name(cache.stem + ".meta.json").read_text(encoding="utf-8")
        )
        if (
            cache_meta["fingerprint"]["sha256"] != actual_sha
            or cache_meta["fingerprint"]["columns"] != declaration.mapping["source"]["columns"]
            or cache_meta.get("rejected_count")
        ):
            raise ValueError("cache_provenance_invalid")
        cache_ref = resource_reference(layout.inputs, cache)
    return source, input_ref, cache_ref, cache_meta


def _plan(
    declaration: SourceSpec,
    input_ref: dict,
    cache_ref: dict | None,
    label_refs: list[dict],
    measured: dict,
    key_version: str,
    key: bytes,
    options: dict,
    project: Path,
) -> dict:
    """Everything that must be identical for checkpoints of an earlier attempt to be reused."""
    return {
        "source_id": declaration.source_id,
        "resource": declaration.resource,
        "mapping": compact(declaration.mapping),
        "specifications_sha256": hashlib.sha256(
            compact(
                [
                    declaration.event_contract,
                    declaration.label_contract if isinstance(declaration, ResearchSpec) else None,
                    declaration.policy,
                    declaration.registry if isinstance(declaration, ResearchSpec) else None,
                    declaration.source_manifest,
                ]
            ).encode("utf-8")
        ).hexdigest(),
        "plan_version": 3,
        "batch_code_sha256": module_closure("absg_data.jobs.batch_run"),
        "runtime": runtime_fingerprint(project),
        "versions": [
            declaration.event_contract["version"],
            declaration.label_contract["version"]
            if isinstance(declaration, ResearchSpec)
            else None,
            declaration.registry["registry_version"]
            if isinstance(declaration, ResearchSpec)
            else None,
            declaration.policy["policy_version"],
        ],
        "input_sha256": input_ref["sha256"],
        "cache_sha256": cache_ref["sha256"] if cache_ref is not None else None,
        "label_sha256": sorted(x["sha256"] for x in label_refs),
        "rule_sha256": config_hash(declaration.split_config)
        if isinstance(declaration, ResearchSpec)
        else None,
        "T": measured.get("T"),
        "T_end": measured.get("T_end"),
        "key_version": key_version,
        # Domain-separated key check; no key material is written to the plan.
        "key_check": hmac.new(key, b"ABSG/resume-key-check/v1", hashlib.sha256).hexdigest(),
        **options,
    }


def _open_run(layout: Layout, run_id: str, plan: dict, resume: bool) -> tuple[Path, list[dict]]:
    run_folder = layout.outputs / "runs" / run_id
    plan_path = run_folder / "plan.json"
    if run_folder.exists():
        if not resume or not plan_path.is_file():
            raise ValueError("run_already_exists")
        failure_path = run_folder / "failure.json"
        if failure_path.is_file():
            failure = json.loads(failure_path.read_text(encoding="utf-8"))
            if failure.get("error_code") == "input_changed_during_run":
                # Batches from a potentially mixed input are never eligible for reuse.
                raise ValueError("resume_input_integrity_failed")
        if json.loads(plan_path.read_text(encoding="utf-8")) != plan:
            raise ValueError("resume_plan_mismatch")
        if (run_folder / "manifest.json").exists():
            raise ValueError("run_already_complete")
        code_refs = json.loads((run_folder / "code.json").read_text(encoding="utf-8"))
        for ref in code_refs:
            if sha256(layout.output_path(ref["path"])) != ref["sha256"]:
                raise ValueError("resume_archived_code_changed")
        return run_folder, code_refs
    run_folder.mkdir(parents=True)
    code_refs = archive_code(layout.outputs, run_folder)
    atomic_json(run_folder / "code.json", code_refs)
    atomic_json(plan_path, plan)
    return run_folder, code_refs


def _archive_specifications(
    layout: Layout, declaration: SourceSpec, mapping: Path, folder: Path
) -> list[dict]:
    paths = [
        mapping,
        layout.project / f"data/sources/{declaration.source_id}.yaml",
        layout.project / declaration.mapping["target"]["contract"],
        layout.project / "contracts/mapping.schema.json",
        layout.project / "contracts/privacy_policy.yaml",
    ]
    if isinstance(declaration, ResearchSpec):
        paths.extend(
            layout.project / name
            for name in (
                "contracts/dataset_labels.odcs.yaml",
                "contracts/label_registry.yaml",
                SPLIT_RULES,
            )
        )
    references = []
    for index, source in enumerate(paths):
        target = folder / "specifications" / f"{index:02d}-{source.name}"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if sha256(target) != sha256(source):
                raise ValueError("resume_specification_changed")
        else:
            shutil.copy2(source, target)
        references.append(resource_reference(layout.outputs, target))
    return references


def _record_inventory_positions(connection: DuckDBPyConnection, reference: dict) -> None:
    """Keep raw_ref's existing resource:ordinal contract, locating artifacts in the manifest."""
    inventory = reference.get("artifacts", [])
    if not inventory:
        return
    measured = {
        row[0]: row[1:]
        for row in connection.execute(
            "SELECT _artifact_sha,min(rn),max(rn),count(*) FROM source_rows GROUP BY _artifact_sha"
        ).fetchall()
    }
    for artifact in inventory:
        low, high, records = measured.get(artifact["sha256"], (None, None, 0))
        artifact["first_record_ordinal"] = low
        artifact["last_record_ordinal"] = high
        artifact["records"] = records


@dataclass(frozen=True)
class BatchRun:
    """Verified inputs, checkpoints and live resources for final snapshot checks."""

    connection: DuckDBPyConnection
    layout: Layout
    declaration: SourceSpec
    mapping_path: Path
    run_folder: Path
    plan: dict
    code_refs: list[dict]
    specifications: list[dict]
    input_ref: dict
    cache_ref: dict | None
    label_refs: list[dict]
    imports: list[dict]
    measured: dict
    batches: list[dict]
    scoped: int
    rule_status: dict | None
    started: str
    work_dir: Path
    step: Callable[[str], AbstractContextManager[None]]
    publishes: bool
    require_committed_rule: bool


@contextmanager
def open_batch_run(
    root: Path,
    mapping_path: Path,
    *,
    cache: Path | None,
    temp_dir: Path,
    run_id: str | None,
    csv_path: Path | None,
    memory: str,
    threads: int,
    publish: bool,
    limit: int | None,
    batch_rows: int,
    resume: bool,
    max_rejected_fraction: float,
    require_committed_rule: bool,
    fail_after_batch: int | None,
    purpose: Literal["research", "events"],
    max_temp_size: str | None,
) -> Iterator[BatchRun]:
    """Own every batch-producing decision and keep its locks/resources through final checks."""
    root = root.resolve()
    layout = Layout.resolve(root)
    cache = cache.resolve() if cache else None
    csv_path = csv_path.resolve() if csv_path else None
    mapping_path = mapping_path.resolve()
    if not 0 <= max_rejected_fraction < 1 or batch_rows < 1 or (limit is not None and limit < 1):
        raise ValueError("invalid_run_parameter")
    if purpose not in ("research", "events"):
        raise ValueError("invalid_ingest_purpose")
    declaration = (
        load_research_spec(root, mapping_path)
        if purpose == "research"
        else load_source_spec(root, mapping_path)
    )
    source, input_ref, cache_ref, cache_meta = _source_fingerprint(
        layout, declaration, csv_path, cache
    )
    validate_component(declaration.source_id)
    validate_component(declaration.resource)
    key_version, key = key_from_environment(declaration.policy)
    publishes = publish and limit is None
    rule_status = document_commit_status(root, SPLIT_RULES) if purpose == "research" else None
    if (
        publishes
        and require_committed_rule
        and rule_status is not None
        and not rule_status["committed"]
    ):
        raise ValueError("split_rule_not_committed")
    run_id = run_id or f"{declaration.source_id}-ingest-{uuid.uuid4().hex[:12]}"
    validate_component(run_id)
    scope = (
        f"research:{declaration.source_id}"
        if purpose == "research"
        else f"events:{declaration.source_id}:{declaration.resource}"
    )
    with (
        writer_lock(layout.outputs / "runs/locks", "run:" + run_id),
        writer_lock(layout.outputs / "runs/locks", scope),
    ):
        if (layout.outputs / "runs" / run_id).exists() and not resume:
            raise ValueError("run_already_exists")
        log_event("preflight_complete", source_id=declaration.source_id, run_id=run_id)
        temp_dir.mkdir(parents=True, exist_ok=True)
        layout.outputs.mkdir(parents=True, exist_ok=True)
        work_dir = Path(tempfile.mkdtemp(prefix="absg-", dir=temp_dir))
        connection: DuckDBPyConnection | None = None
        run_folder: Path | None = None
        step_state: dict = {}
        step = partial(_step, temp_dir=work_dir, state=step_state)
        try:
            connection = connect(work_dir / "spill", memory, threads, str(work_dir / "work.duckdb"))
            started = utc_now()
            if max_temp_size is not None:
                connection.execute(f"SET max_temp_directory_size={literal(max_temp_size)}")
            with step("prepare_source"):
                measured, label_refs, imports, scoped = _prepare_source(
                    connection, layout, declaration, source, cache, cache_meta, limit, input_ref
                )
            _record_inventory_positions(connection, input_ref)
            plan = _plan(
                declaration,
                input_ref,
                cache_ref,
                label_refs,
                measured,
                key_version,
                key,
                {
                    "batch_rows": batch_rows,
                    "limit": limit,
                    "max_rejected_fraction": max_rejected_fraction,
                    "purpose": purpose,
                },
                root,
            )
            run_folder, code_refs = _open_run(layout, run_id, plan, resume)
            specifications = _archive_specifications(layout, declaration, mapping_path, run_folder)
            compiled = compile_events(
                connection,
                declaration.mapping,
                declaration.source_manifest,
                declaration.event_contract,
                key,
                input_ref["sha256"],
                validate_labels=purpose == "research",
                artifact_context=isinstance(source, list),
            )
            with step("batches"):
                batches = _process_batches(
                    connection,
                    layout,
                    declaration,
                    measured,
                    compiled,
                    run_folder,
                    scoped,
                    {
                        "batch_rows": batch_rows,
                        "max_rejected_fraction": max_rejected_fraction,
                        "fail_after_batch": fail_after_batch,
                    },
                    work_dir,
                )
            yield BatchRun(
                connection=connection,
                layout=layout,
                declaration=declaration,
                mapping_path=mapping_path,
                run_folder=run_folder,
                plan=plan,
                code_refs=code_refs,
                specifications=specifications,
                input_ref=input_ref,
                cache_ref=cache_ref,
                label_refs=label_refs,
                imports=imports,
                measured=measured,
                batches=batches,
                scoped=scoped,
                rule_status=rule_status,
                started=started,
                work_dir=work_dir,
                step=step,
                publishes=publishes,
                require_committed_rule=require_committed_rule,
            )
        except Exception as error:
            if run_folder is not None:
                atomic_json(
                    run_folder / "failure.json",
                    {
                        "run_id": run_id,
                        "execution_status": "failed",
                        "error_class": type(error).__name__,
                        "error_code": error_code(error),
                        "step": step_state.get("failed") or step_state.get("active"),
                        "finished_at": utc_now(),
                    },
                )
            raise
        finally:
            try:
                if connection is not None:
                    connection.close()
            finally:
                # Remove only this task-owned directory, including when connection setup fails.
                if work_dir.resolve().is_relative_to(
                    temp_dir.resolve()
                ) and work_dir.name.startswith("absg-"):
                    shutil.rmtree(work_dir)
