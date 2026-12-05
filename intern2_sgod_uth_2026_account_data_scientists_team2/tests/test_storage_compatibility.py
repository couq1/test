"""Storage references are versioned; historical files are read without mutation."""

import pytest
from absg_data.jobs.ingest import ingest
from absg_data.storage.files import atomic_json, sha256
from absg_data.storage.layout import Layout
from absg_data.storage.snapshots import development_files, resolve_snapshot

from tests.test_batch_pipeline import fixture_project


def test_legacy_project_references_remain_readable(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    result = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        run_id="historical",
        require_committed_rule=False,
    )
    manifest = root / "data/runs/historical/manifest.json"
    pointer = root / "data/runs/current/synthetic_auth.json"
    result["schema_version"] = "1.0.0"
    for ref in [*result["artifacts"], *result["code"]]:
        ref["path"] = "data/" + ref["path"]
    atomic_json(manifest, result)
    atomic_json(
        pointer,
        dict(
            schema_version="1.0.0",
            source_id="synthetic_auth",
            run_id="historical",
            manifest="data/runs/historical/manifest.json",
            manifest_sha256=sha256(manifest),
        ),
    )
    before = (pointer.read_bytes(), manifest.read_bytes())
    resolved, path = resolve_snapshot(root, "synthetic_auth")
    assert path == manifest
    assert development_files(root, resolved)[0].is_file()
    assert before == (pointer.read_bytes(), manifest.read_bytes())


def test_reference_versions_are_not_guessed_from_existing_files(tmp_path):
    layout = Layout(tmp_path, tmp_path / "data", tmp_path / "data")
    destination = tmp_path / "data/runs/x/manifest.json"
    destination.parent.mkdir(parents=True)
    destination.write_text("{}", encoding="utf-8")
    assert (
        layout.output_reference({"schema_version": "1.0.0"}, "data/runs/x/manifest.json")
        == destination
    )
    assert (
        layout.output_reference({"schema_version": "2.0.0"}, "runs/x/manifest.json") == destination
    )
    # A v2 reference is not silently reinterpreted as a project-relative legacy reference.
    assert not layout.output_reference(
        {"schema_version": "2.0.0"}, "data/runs/x/manifest.json"
    ).exists()
    with pytest.raises(ValueError, match="unsupported_storage_document_version"):
        layout.output_reference({"schema_version": "9.0.0"}, "runs/x/manifest.json")
    with pytest.raises(ValueError, match="outside_output_root"):
        layout.output_reference({"schema_version": "2.0.0"}, "../private.txt")
