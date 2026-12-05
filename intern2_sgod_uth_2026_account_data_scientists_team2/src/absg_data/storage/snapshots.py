"""Immutable artifact references and publication. Independent of ingestion and research."""

from __future__ import annotations

import json
import re
from pathlib import Path

from absg_data.storage.files import atomic_json, resource_reference, sha256, writer_lock
from absg_data.storage.layout import STORAGE_DOCUMENT_VERSION, Layout
from absg_data.storage.provenance import utc_now


def validate_component(value: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
        raise ValueError("invalid_storage_identifier")


def _replace_pointer(layout: Layout, path: Path, manifest_path: Path, manifest: dict) -> None:
    for name in ("source_id", "run_id"):
        validate_component(manifest[name])
    if manifest.get("execution_status") != "completed" or manifest.get("mode", "full") != "full":
        raise ValueError("cannot_publish_incomplete_or_sample")
    if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
        raise ValueError("published_manifest_mismatch")
    with writer_lock(layout.outputs / "runs/locks", "pointer:" + layout.relative_output(path)):
        atomic_json(
            path,
            {
                "schema_version": STORAGE_DOCUMENT_VERSION,
                "source_id": manifest["source_id"],
                "run_id": manifest["run_id"],
                "manifest": layout.relative_output(manifest_path),
                "manifest_sha256": sha256(manifest_path),
            },
        )


def resolve_snapshot(
    root: Path, source_id: str, manifest_path: Path | None = None, *, allow_sample: bool = False
) -> tuple[dict, Path]:
    """Resolve the published snapshot, or a pinned manifest; sample runs need explicit consent."""
    validate_component(source_id)
    layout = Layout.resolve(root)
    pointer: dict | None = None
    if manifest_path is None:
        pointer = json.loads(
            (layout.outputs / f"runs/current/{source_id}.json").read_text(encoding="utf-8")
        )
        manifest_path = layout.output_reference(pointer, pointer["manifest"])
        if sha256(manifest_path) != pointer["manifest_sha256"] or pointer["source_id"] != source_id:
            raise ValueError("snapshot_pointer_invalid")
    else:
        manifest_path = layout.output_path(layout.relative_output(manifest_path))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["execution_status"] != "completed" or manifest["source_id"] != source_id:
        raise ValueError("snapshot_not_complete")
    if pointer is not None and manifest["run_id"] != pointer["run_id"]:
        raise ValueError("snapshot_run_mismatch")
    if manifest.get("mode") != "full" and not allow_sample:
        raise ValueError("snapshot_is_sample")
    return manifest, manifest_path


def development_files(root: Path, manifest: dict, role: str = "standardized") -> list[Path]:
    if role != "standardized":
        raise ValueError("development_role_forbidden")
    layout = Layout.resolve(root)
    allowed = layout.output_path(
        f"development/{manifest['source_id']}/snapshots/{manifest['run_id']}/standardized"
    )
    result = []
    for artifact in manifest["artifacts"]:
        if artifact["partition"] == "development" and artifact["role"] == "standardized":
            path = layout.output_reference(manifest, artifact["path"])
            if not path.is_relative_to(allowed) or path.suffix != ".parquet":
                raise ValueError("development_artifact_forbidden")
            if sha256(path) != artifact["sha256"]:
                raise ValueError("development_artifact_changed")
            result.append(path)
    if not result:
        raise ValueError("no_development_artifact")
    return result


def publish_pointer(root: Path, manifest_path: Path, manifest: dict) -> None:
    if manifest["execution_status"] != "completed":
        raise ValueError("cannot_publish_incomplete")
    layout = Layout.resolve(root)
    _replace_pointer(
        layout,
        layout.outputs / f"runs/current/{manifest['source_id']}.json",
        manifest_path,
        manifest,
    )


def publish_resource_pointer(root: Path, manifest_path: Path, manifest: dict) -> None:
    if manifest.get("job") != "normalize" or manifest.get("purpose") != "events":
        raise ValueError("resource_snapshot_required")
    validate_component(manifest["resource"])
    layout = Layout.resolve(root)
    path = (
        layout.outputs
        / f"runs/current/resources/{manifest['source_id']}/{manifest['resource']}.json"
    )
    _replace_pointer(layout, path, manifest_path, manifest)


def resolve_resource(
    root: Path,
    source_id: str,
    resource: str,
    manifest_path: Path | None = None,
    *,
    allow_sample: bool = False,
) -> tuple[dict, Path]:
    validate_component(source_id)
    validate_component(resource)
    layout = Layout.resolve(root)
    pointer = None
    if manifest_path is None:
        pointer = json.loads(
            (layout.outputs / f"runs/current/resources/{source_id}/{resource}.json").read_text(
                "utf-8"
            )
        )
        manifest_path = layout.output_reference(pointer, pointer["manifest"])
        if sha256(manifest_path) != pointer["manifest_sha256"]:
            raise ValueError("snapshot_pointer_invalid")
    manifest, path = resolve_snapshot(root, source_id, manifest_path, allow_sample=allow_sample)
    if manifest.get("resource") != resource or manifest.get("job") != "normalize":
        raise ValueError("resource_snapshot_required")
    if pointer is not None and (
        pointer["source_id"] != source_id or pointer["run_id"] != manifest["run_id"]
    ):
        raise ValueError("snapshot_pointer_invalid")
    return manifest, path


def resource_files(root: Path, manifest: dict) -> list[Path]:
    """Runtime readers accept only events snapshots, never research partitions or annotations."""
    if manifest.get("job") != "normalize" or manifest.get("execution_status") != "completed":
        raise ValueError("resource_snapshot_required")
    layout = Layout.resolve(root)
    allowed = layout.output_path(
        f"events/{manifest['source_id']}/{manifest['resource']}/snapshots/{manifest['run_id']}/standardized"
    )
    files = []
    for artifact in manifest["artifacts"]:
        if artifact["role"] != "standardized":
            continue
        path = layout.output_reference(manifest, artifact["path"])
        if (
            artifact["partition"] != "events"
            or not path.is_relative_to(allowed)
            or path.suffix != ".parquet"
        ):
            raise ValueError("resource_artifact_forbidden")
        if sha256(path) != artifact["sha256"]:
            raise ValueError("resource_artifact_changed")
        files.append(path)
    if not files or len(files) != len(set(files)):
        raise ValueError("resource_inventory_invalid")
    return files


def publish_dataset(
    root: Path,
    source_id: str,
    run_id: str,
    manifests: list[Path],
    *,
    required_resources: tuple[str, ...],
) -> dict:
    """Pin a source's exact resource versions in one immutable, reference-only manifest.

    Required resources are explicit. This operation does not infer completeness from event
    timestamps and never joins identities across independent sources or key versions.
    """
    validate_component(source_id)
    validate_component(run_id)
    layout = Layout.resolve(root)
    members = []
    identities = set()
    for path in manifests:
        member, pinned = resolve_snapshot(root, source_id, path)
        resource_files(root, member)
        identities.add(
            (
                member.get("identity_namespace"),
                member.get("key_version"),
                member.get("source_release"),
                member["versions"]["events"],
                member.get("identity_key_check"),
            )
        )
        members.append(
            {
                "resource": member["resource"],
                "run_id": member["run_id"],
                "snapshot": resource_reference(layout.outputs, pinned),
                "coverage": member.get("coverage"),
            }
        )
    names = [m["resource"] for m in members]
    if not names or len(names) != len(set(names)):
        raise ValueError("dataset_resource_inventory_invalid")
    if len(identities) != 1 or any(next(iter(identities))[i] is None for i in (0, 1, 3, 4)):
        raise ValueError("dataset_identity_mismatch")
    if not set(required_resources) <= set(names):
        raise ValueError("required_resource_missing")
    namespace, key_version, release, event_version, key_check = next(iter(identities))
    result = {
        "schema_version": STORAGE_DOCUMENT_VERSION,
        "job": "dataset",
        "source_id": source_id,
        "run_id": run_id,
        "execution_status": "completed",
        "mode": "full",
        "finished_at": utc_now(),
        "required_resources": list(required_resources),
        "resources": sorted(members, key=lambda m: m["resource"]),
        "identity_namespace": namespace,
        "key_version": key_version,
        "source_release": release,
        "event_schema_version": event_version,
        "identity_key_check": key_check,
    }
    with writer_lock(layout.outputs / "runs/locks", "run:" + run_id):
        folder = layout.outputs / "runs" / run_id
        if folder.exists():
            raise ValueError("run_already_exists")
        folder.mkdir(parents=True)
        path = folder / "manifest.json"
        atomic_json(path, result)
        _replace_pointer(
            layout, layout.outputs / f"runs/current/datasets/{source_id}.json", path, result
        )
    return result


def resolve_dataset(
    root: Path,
    source_id: str,
    manifest_path: Path | None = None,
) -> tuple[dict, dict[str, list[Path]]]:
    """Resolve once and verify every pinned member; later current-pointer changes are irrelevant."""
    validate_component(source_id)
    layout = Layout.resolve(root)
    pointer = None
    if manifest_path is None:
        pointer = json.loads(
            (layout.outputs / f"runs/current/datasets/{source_id}.json").read_text("utf-8")
        )
        manifest_path = layout.output_reference(pointer, pointer["manifest"])
        if sha256(manifest_path) != pointer["manifest_sha256"]:
            raise ValueError("snapshot_pointer_invalid")
        if pointer["source_id"] != source_id:
            raise ValueError("snapshot_pointer_invalid")
    bundle, _ = resolve_snapshot(root, source_id, manifest_path)
    if pointer is not None and pointer["run_id"] != bundle["run_id"]:
        raise ValueError("snapshot_pointer_invalid")
    if bundle.get("job") != "dataset":
        raise ValueError("dataset_snapshot_required")
    files = {}
    for member in bundle["resources"]:
        path = layout.output_reference(bundle, member["snapshot"]["path"])
        if sha256(path) != member["snapshot"]["sha256"]:
            raise ValueError("dataset_member_changed")
        snapshot, _ = resolve_resource(root, source_id, member["resource"], path)
        if snapshot["run_id"] != member["run_id"] or member["resource"] in files:
            raise ValueError("dataset_resource_inventory_invalid")
        files[member["resource"]] = resource_files(root, snapshot)
    if not files or not set(bundle["required_resources"]) <= set(files):
        raise ValueError("required_resource_missing")
    return bundle, files
