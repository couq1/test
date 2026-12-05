"""Labels from a separate resource, relative time, evaluation scope, batching and resume.

The fixture follows the LANL layout: a headerless gzip auth log with relative seconds and a
redteam file whose rows are matched to auth events. Expected values are derived by hand below.
"""

import csv
import gzip
import hashlib
import re
import shutil
from pathlib import Path

import duckdb
import pytest
import yaml
from absg_data.jobs.ingest import ingest
from absg_data.storage.layout import Layout

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = "synthetic_lanl"
LABEL_ID = f"{SOURCE}.redteam_compromise"
DAY = 86_400

# time, source user, destination user, source computer, destination computer,
# auth type, logon type, orientation, result
AUTH = [
    ("10", "U1@D", "U1@D", "C1", "C2", "Kerberos", "Network", "LogOn", "Success"),
    ("20", "U2@D", "U2@D", "C1", "C1", "?", "?", "TGT", "Success"),
    ("100", "U1@D", "U1@D", "C1", "C2", "NTLM", "Network", "LogOn", "Success"),
    ("100", "U1@D", "U1@D", "C1", "C2", "NTLM", "Network", "LogOff", "Success"),
    (
        "300",
        "U2@D",
        "U2@D",
        "C2",
        "C2",
        "MICROSOFT_AUTHENTICATION_PACK",
        "Interactive",
        "AuthMap",
        "Fail",
    ),
    (str(DAY + 50), "U2@D", "U2@D", "C2", "C3", "Negotiate", "Service", "LogOn", "Success"),
    (str(DAY + 3600), "U3@D", "U3@D", "C3", "C3", "?", "Unlock", "ScreenUnlock", "Success"),
    (str(2 * DAY + 10), "U1@D", "U1@D", "C1", "C3", "Kerberos", "Network", "LogOn", "Success"),
    (str(2 * DAY + 100), "U1@D", "U1@D", "C1", "C3", "?", "?", "ScreenLock", "Success"),
    (str(3 * DAY + 100), "U2@D", "U2@D", "C1", "C2", "Kerberos", "Network", "LogOn", "Success"),
]
# time, user, source computer, destination computer
REDTEAM = [
    ("10", "U1@D", "C1", "C2"),  # unique: auth row 1 (development)
    ("100", "U1@D", "C1", "C2"),  # ambiguous: auth rows 3 and 4
    ("200", "U9@D", "C1", "C2"),  # unmatched
    (str(DAY + 50), "U2@D", "C2", "C3"),  # unique: auth row 6, the cutoff T
    (str(2 * DAY + 10), "U1@D", "C1", "C3"),  # unique: auth row 8 (holdout), sets T_end
]


def _write_gzip_csv(path: Path, rows: list[tuple]) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "size_bytes": path.stat().st_size,
    }


def write_redteam(root: Path, rows: list[tuple]) -> None:
    """Write the label resource and refresh its fingerprint in the source manifest."""
    path = root / "data/sources" / f"{SOURCE}.yaml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    fingerprint = _write_gzip_csv(root / "data/labels/redteam.txt.gz", rows)
    manifest["resources"][1].update(fingerprint)
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "fixture-project"
    shutil.copytree(PROJECT / "contracts", root / "contracts")
    (root / "data/sources").mkdir(parents=True)
    (root / "research").mkdir()
    mapping = yaml.safe_load(
        (PROJECT / "mappings/lanl_cyber1/auth.yaml").read_text(encoding="utf-8")
    )
    mapping["mapping_id"] = f"{SOURCE}.auth"
    mapping["source"]["source_id"] = SOURCE
    mapping["source"]["identity_namespace"] = "synthetic-lanl.example"
    mapping_path = root / "mapping.yaml"
    mapping_path.write_text(yaml.safe_dump(mapping), encoding="utf-8")

    registry_path = root / "contracts/label_registry.yaml"
    registry = yaml.safe_load(registry_path.read_text(encoding="utf-8"))
    registry["sources"] = {SOURCE: registry["sources"]["lanl_cyber1"]}
    registry["sources"][SOURCE]["labels"][0]["label_id"] = LABEL_ID
    registry_path.write_text(yaml.safe_dump(registry), encoding="utf-8")

    rules = (PROJECT / "research/holdout_rules.md").read_text(encoding="utf-8")
    block = next(
        b
        for b in re.findall(r"(?m)^```yaml\s*\n(.*?)^```\s*$", rules, re.S)
        if "source_id: lanl_cyber1" in b
    )
    config = yaml.safe_load(block)
    config["source_id"] = SOURCE
    config["labels"]["label_id"] = LABEL_ID
    (root / "research/holdout_rules.md").write_text(
        "```yaml\n" + yaml.safe_dump(config) + "```\n", encoding="utf-8"
    )

    auth = _write_gzip_csv(root / "data/landing/auth.txt.gz", AUTH)
    manifest = {
        "source_id": SOURCE,
        "release": mapping["source"]["release"],
        "provenance": {"data_origin": "public_observed"},
        "resources": [
            {"resource": "auth", "path": "landing/auth.txt.gz", **auth},
            {"resource": "redteam", "path": "labels/redteam.txt.gz"},
        ],
    }
    (root / "data/sources" / f"{SOURCE}.yaml").write_text(
        yaml.safe_dump(manifest), encoding="utf-8"
    )
    write_redteam(root, REDTEAM)
    monkeypatch.setenv("PSEUDONYM_KEY_VERSION", "K9")
    monkeypatch.setenv("PSEUDONYM_HMAC_KEY_K9", "01" * 32)
    return root, mapping_path


def run(root: Path, mapping: Path, run_id: str, **options) -> dict:
    return ingest(
        root,
        mapping,
        cache=None,
        temp_dir=root.parent / "scratch",
        require_committed_rule=False,
        run_id=run_id,
        **options,
    )


def parts(root: Path, result: dict, role: str, partition: str | None = None) -> list[str]:
    layout = Layout.resolve(root)
    return [
        str(layout.output_path(a["path"]))
        for a in result["artifacts"]
        if a["role"] == role and a["records"] and partition in (None, a["partition"])
    ]


def contents(root: Path, result: dict) -> dict[tuple[str, str], list[tuple]]:
    """Rows of each role and partition, independent of how they were split into parts."""
    with duckdb.connect() as connection:
        return {
            (role, partition): sorted(
                connection.execute(
                    "SELECT * FROM read_parquet(?)", [parts(root, result, role, partition)]
                ).fetchall(),
                key=repr,
            )
            for role in ("standardized", "annotations")
            for partition in ("development", "holdout")
        }


def test_external_labels_scope_and_relative_time(project):
    root, mapping = project
    result = run(root, mapping, "full")
    split = result["split"]
    # N_r = 5, k = half_up(5 * 0.7) = 4: T is the 4th label time; T_end ends the last label's day.
    assert (split["N_r"], split["k"], split["T"], split["T_end"]) == (5, 4, DAY + 50, 3 * DAY)
    assert split["out_of_scope_records"] == 1
    assert split["partitions"]["development"]["positive_records"] == 4
    assert split["partitions"]["holdout"]["positive_accounts"] == 1
    assert split["eligible"] is None
    assert result["label_imports"] == [
        {
            "label_id": LABEL_ID,
            "label_rows": 5,
            "matched_unique": 3,
            "unmatched": 1,
            "ambiguous": 1,
            "targets_out_of_scope": 0,
        }
    ]
    assert result["counts"] == {
        "input_records": 10,
        "in_scope_records": 9,
        "accepted_records": 9,
        "rejected_records": 0,
        "partitions": {"development": 6, "holdout": 3},
        "annotations": {"development": 2, "holdout": 1},
        "labels_lost_with_rejected_events": [],
    }
    events = parts(root, result, "standardized")
    annotations = parts(root, result, "annotations")
    with duckdb.connect() as connection:
        connection.read_parquet(events).create_view("e")
        connection.read_parquet(annotations).create_view("l")
        authmap = connection.execute(
            "SELECT event_class,stage,outcome,auth_method,logon_type,event_time_status "
            "FROM e WHERE action_type='authentication_other'"
        ).fetchall()
        ticket = connection.execute(
            "SELECT auth_method,logon_type,device_key=target_device_key,raw_ref "
            "FROM e WHERE action_type='authentication_ticket'"
        ).fetchall()
        labelled = connection.execute(
            "SELECT e.raw_ref,l.evidence_ref,l.verification_status "
            "FROM e JOIN l ON l.target_key=e.event_id ORDER BY e.raw_ref"
        ).fetchall()
    assert authmap == [
        ("authentication", "attempted", "failure", "msv1_0", "interactive", "unknown")
    ]
    assert ticket == [(None, None, True, "auth:2")]
    assert labelled == [
        ("auth:1", "redteam:1", "source_reported"),
        ("auth:6", "redteam:4", "source_reported"),
        ("auth:8", "redteam:5", "source_reported"),
    ]


def test_batch_size_does_not_change_outputs(project):
    root, mapping = project
    single = run(root, mapping, "single")
    batched = run(root, mapping, "batched", batch_rows=2)
    assert batched["gates"]["batches"] == 5
    assert contents(root, batched) == contents(root, single)
    assert batched["counts"] == single["counts"]
    assert (
        batched["split"]["development_cv_boundaries"]
        == (single["split"]["development_cv_boundaries"])
    )


def test_resume_reuses_checkpoints_and_matches_a_fresh_run(project):
    root, mapping = project
    with pytest.raises(RuntimeError, match="simulated_failure_after_batch"):
        run(root, mapping, "resumed", batch_rows=2, fail_after_batch=1)
    batches = root / "data/runs/resumed/batches"
    before = {p.name: p.stat().st_mtime_ns for p in batches.glob("*.json")}
    assert sorted(before) == ["00000.json", "00001.json"]
    with pytest.raises(ValueError, match="^run_already_exists$"):
        run(root, mapping, "resumed", batch_rows=2)
    resumed = run(root, mapping, "resumed", batch_rows=2, resume=True)
    assert {p: batches.joinpath(p).stat().st_mtime_ns for p in before} == before
    fresh = run(root, mapping, "fresh", batch_rows=2)
    assert contents(root, resumed) == contents(root, fresh)
    with pytest.raises(ValueError, match="^run_already_complete$"):
        run(root, mapping, "resumed", batch_rows=2, resume=True)


@pytest.mark.parametrize("change", ["batch_rows", "labels", "key", "policy", "code", "nested_code"])
def test_resume_refuses_a_different_plan(project, change, monkeypatch):
    root, mapping = project
    with pytest.raises(RuntimeError, match="simulated_failure_after_batch"):
        run(root, mapping, "attempt", batch_rows=2, fail_after_batch=0)
    batch_rows = 2
    if change == "batch_rows":
        batch_rows = 3
    elif change == "labels":
        # Same N_r cutoff and scope (k stays 4), but the label evidence differs.
        write_redteam(root, [*REDTEAM, REDTEAM[2]])
    elif change == "key":
        monkeypatch.setenv("PSEUDONYM_HMAC_KEY_K9", "02" * 32)
    elif change == "policy":
        path = root / "contracts/privacy_policy.yaml"
        policy = yaml.safe_load(path.read_text(encoding="utf-8"))
        policy["secret_detection"]["value_patterns"].append("resume-policy-regression")
        path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    else:
        from absg_data.storage import provenance

        original = provenance.sha256
        changed_module = "batches.py" if change == "code" else "mapping.py"
        monkeypatch.setattr(
            provenance, "sha256", lambda p: "f" * 64 if p.name == changed_module else original(p)
        )
    with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
        run(root, mapping, "attempt", batch_rows=batch_rows, resume=True)


def test_changed_label_file_without_manifest_update_is_refused(project):
    root, mapping = project
    _write_gzip_csv(root / "data/labels/redteam.txt.gz", REDTEAM[:-1])
    with pytest.raises(ValueError, match="^label_fingerprint_mismatch$"):
        run(root, mapping, "tampered")
    assert not (root / "data/runs/current").exists()
