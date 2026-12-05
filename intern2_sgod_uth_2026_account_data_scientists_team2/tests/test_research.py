"""Curated evidence is measured, and freezing never writes person-authored documents."""

import json

import pytest
import yaml
from absg_data.jobs.ingest import ingest
from absg_data.research.preparation import AUDIT, PROTOCOL, curate, freeze
from absg_data.research.splitting import load_split
from absg_data.storage.files import sha256

from tests.test_batch_pipeline import fixture_project

# freeze reads each source's own documents by convention.
SOURCE_PROTOCOL = PROTOCOL.format(source="synthetic_auth")
SOURCE_AUDIT = AUDIT.format(source="synthetic_auth")


def published(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="snapshot",
    )
    return root


def test_curated_checks_are_measured_and_report_is_untouched(tmp_path, monkeypatch):
    root = published(tmp_path, monkeypatch)
    report = root / "reports/eda/synthetic_auth/report.md"
    report.parent.mkdir(parents=True)
    report.write_text("written by a person\n", encoding="utf-8")
    result = curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    quality = json.loads((root / "data/runs/curated/quality.json").read_text(encoding="utf-8"))
    assert quality["checks"] == {
        "parent_event_count_matches": True,
        "summary_rows_match_accounts": True,
        "summary_event_sum_matches": True,
        "summary_columns_exact": True,
        "label_fields_in_events": [],
        "label_fields_in_summary": [],
        "time_parse_failures": 0,
    }
    assert result["counts"]["events"] == 4
    assert report.read_text(encoding="utf-8") == "written by a person\n"
    archive = root / "data/runs/curated/code"
    assert (archive / "jobs/ingest.py").is_file()
    assert (archive / "research/preparation.py").is_file()


def test_freeze_requires_person_written_documents_and_writes_nothing_on_failure(
    tmp_path, monkeypatch
):
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    (root / SOURCE_PROTOCOL).parent.mkdir(parents=True)
    (root / SOURCE_PROTOCOL).write_text("protocol\n", encoding="utf-8")
    (root / SOURCE_AUDIT).parent.mkdir(parents=True)
    (root / "reports/eda/_template.md").write_text("template\n", encoding="utf-8")
    with pytest.raises(ValueError, match="^preregistration_document_missing:audit$"):
        freeze(root, "synthetic_auth", "curated", "prereg")
    assert not (root / "data/runs/prereg").exists()
    assert not (root / SOURCE_AUDIT).exists()

    (root / SOURCE_AUDIT).write_text("audit by a person\n", encoding="utf-8")
    result = freeze(root, "synthetic_auth", "curated", "prereg")
    assert (root / SOURCE_AUDIT).read_text(encoding="utf-8") == "audit by a person\n"
    assert set(result["references"]) == {
        "protocol",
        "holdout_rules",
        "mapping",
        "template",
        "audit",
    }
    # The fixture is not a git checkout, so nothing is reported as committed.
    assert not any(status["committed"] for status in result["commit_status"].values())

    (root / SOURCE_AUDIT).write_text("changed\n", encoding="utf-8")
    with pytest.raises(ValueError, match="^preregistration_exists$"):
        freeze(root, "synthetic_auth", "curated", "prereg")
    archived = root / "data/runs/prereg/audit.md"
    assert archived.read_text(encoding="utf-8") == "audit by a person\n"


@pytest.mark.parametrize("change", ["status", "source", "parent_hash", "parent_path"])
def test_freeze_refuses_invalid_curated_lineage_before_writing(tmp_path, monkeypatch, change):
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    path = root / "data/runs/curated/manifest.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    if change == "status":
        record["execution_status"] = "failed"
    elif change == "source":
        record["source_id"] = "another_source"
    elif change == "parent_hash":
        record["input"]["sha256"] = "0" * 64
    else:
        record["input"]["path"] = "runs/another/manifest.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="curated_(not_complete|parent_mismatch)"):
        freeze(root, "synthetic_auth", "curated", "must-not-exist")
    assert not (root / "data/runs/must-not-exist").exists()


def write_freeze_documents(root):
    for relative, content in {
        SOURCE_PROTOCOL: "protocol\n",
        "reports/eda/_template.md": "template\n",
        SOURCE_AUDIT: "audit by a person\n",
    }.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def change_split_fraction(root):
    path = root / "research/holdout_rules.md"
    # fixture_project writes exactly one fenced configuration block.
    config = yaml.safe_load("\n".join(path.read_text(encoding="utf-8").splitlines()[1:-1]))
    config["fraction"]["numerator"] = 6
    path.write_text("```yaml\n" + yaml.safe_dump(config) + "```\n", encoding="utf-8")


@pytest.mark.parametrize("external", [False, True])
@pytest.mark.parametrize("change", ["mapping", "split_rule"])
def test_freeze_refuses_specs_changed_after_ingest_before_writing(
    tmp_path, monkeypatch, change, external
):
    outputs = tmp_path / ("outputs" if external else "fixture-project/data")
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(outputs))
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    write_freeze_documents(root)
    parent_path = outputs / "runs/snapshot/manifest.json"
    parent_bytes = parent_path.read_bytes()
    parent = json.loads(parent_bytes)
    if change == "mapping":
        path = root / parent["mapping"]["path"]
        mapping = yaml.safe_load(path.read_text(encoding="utf-8"))
        mapping["mapping_version"] = "9.0.0"
        path.write_text(yaml.safe_dump(mapping), encoding="utf-8")
    else:
        change_split_fraction(root)
        path = root / "research/holdout_rules.md"
    changed_bytes = path.read_bytes()
    with pytest.raises(ValueError, match=f"^preregistration_{change}_mismatch$"):
        freeze(root, "synthetic_auth", "curated", "must-not-exist")
    assert not (outputs / "runs/must-not-exist").exists()
    assert parent_path.read_bytes() == parent_bytes
    assert path.read_bytes() == changed_bytes


@pytest.mark.parametrize("external", [False, True])
def test_freeze_accepts_unrelated_split_document_edits_and_keeps_matching_specs(
    tmp_path, monkeypatch, external
):
    outputs = tmp_path / ("outputs" if external else "fixture-project/data")
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(outputs))
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    write_freeze_documents(root)
    rules = root / "research/holdout_rules.md"
    rules.write_text(
        rules.read_text(encoding="utf-8")
        + "\nUpdated explanatory prose.\n\n```yaml\nsource_id: another_dataset\n```\n",
        encoding="utf-8",
    )
    parent = json.loads((outputs / "runs/snapshot/manifest.json").read_text(encoding="utf-8"))
    frozen = freeze(root, "synthetic_auth", "curated", "prereg")
    archive = outputs / "runs/prereg"
    assert frozen["execution_status"] == "completed"
    assert sha256(archive / "mapping.yaml") == parent["mapping"]["sha256"]
    assert frozen["references"]["mapping"]["sha256"] == parent["mapping"]["sha256"]
    archived_rule = load_split(archive / "holdout_rules.md", "synthetic_auth")
    assert archived_rule["rule_sha256"] == parent["rule_sha256"]
    assert (archive / "holdout_rules.md").read_bytes() == rules.read_bytes()


def test_curate_refuses_changed_split_rule_before_writing(tmp_path, monkeypatch):
    root = published(tmp_path, monkeypatch)
    change_split_fraction(root)
    with pytest.raises(ValueError, match="^curated_split_rule_mismatch$"):
        curate(root, "synthetic_auth", "must-not-exist", tmp_path / "scratch")
    assert not (root / "data/runs/must-not-exist").exists()
    assert not (root / "data/development/synthetic_auth/curated/must-not-exist").exists()


def test_source_documents_are_frozen_without_using_other_source_defaults(tmp_path, monkeypatch):
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    write_freeze_documents(root)
    protocol = root / "research/protocols/synthetic_auth.md"
    audit = root / "reports/synthetic_auth/audit.md"
    for path, content in [(protocol, "source protocol\n"), (audit, "source audit\n")]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    result = freeze(
        root,
        "synthetic_auth",
        "curated",
        "prereg",
        protocol_path=protocol.relative_to(root),
        audit_path=audit.relative_to(root),
    )
    assert result["references"]["protocol"]["sha256"] == sha256(protocol)
    assert result["references"]["audit"]["sha256"] == sha256(audit)
    assert (root / "data/runs/prereg/protocol.md").read_bytes() == protocol.read_bytes()
    assert (root / "data/runs/prereg/audit.md").read_bytes() == audit.read_bytes()


def test_freeze_refuses_outside_project_documents_before_writing(tmp_path, monkeypatch):
    root = published(tmp_path, monkeypatch)
    curate(root, "synthetic_auth", "curated", tmp_path / "scratch")
    write_freeze_documents(root)
    outside = tmp_path / "outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    with pytest.raises(ValueError, match="^preregistration_document_outside_project$"):
        freeze(root, "synthetic_auth", "curated", "must-not-exist", protocol_path=outside)
    assert not (root / "data/runs/must-not-exist").exists()
