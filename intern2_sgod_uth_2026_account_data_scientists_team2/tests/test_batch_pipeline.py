"""Runtime assertions use independent expected semantics and synthetic inputs."""

import csv
import gzip
import hashlib
import hmac
import ipaddress
import json
import shutil
from pathlib import Path

import duckdb
import pytest
import yaml
from absg_data.infrastructure.configuration import UniqueLoader
from absg_data.ingestion.mapping import compile_events, identifier_hash, load_declaration
from absg_data.ingestion.validation import schema_conditions as _schema_conditions
from absg_data.jobs import batches as batch_jobs
from absg_data.jobs.ingest import ingest
from absg_data.research.splitting import half_up
from absg_data.storage.provenance import archive_code
from absg_data.storage.snapshots import development_files, resolve_snapshot

PROJECT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("key_length", [32, 64, 100])
def test_native_hmac_matches_standard_library_for_unicode_and_ipv6(key_length):
    mapping, manifest, contract, _, _ = load_declaration(
        PROJECT, PROJECT / "mappings/rba/login_log.yaml"
    )
    key = bytes(range(key_length))
    namespace = mapping["source"]["identity_namespace"]
    cases = [
        ("account", "preserve_exact", "café"),
        ("account", "preserve_exact", "用户"),
        ("network", "ip_address", "2001:0db8:0000:0000::1"),
        ("network", "ip_address", "192.0.2.5"),
    ]
    with duckdb.connect() as connection:
        compile_events(connection, mapping, manifest, contract, key, "0" * 64)
        for kind, normalization, token in cases:
            normalized = (
                str(ipaddress.ip_address(token)) if normalization == "ip_address" else token
            )
            message = json.dumps(
                [namespace, kind, normalized], ensure_ascii=False, separators=(",", ":")
            )
            expected = hmac.new(key, message.encode(), hashlib.sha256).hexdigest()
            actual = connection.execute(
                "SELECT protected_identifier(?,?,?)", [kind, normalization, token]
            ).fetchone()[0]
            assert actual == expected


def fixture_project(
    tmp_path, monkeypatch, *, compressed=False, invalid=False, invalid_ato="True", canary=False
):
    root = tmp_path / "fixture-project"
    shutil.copytree(PROJECT / "contracts", root / "contracts")
    (root / "data/sources").mkdir(parents=True)
    (root / "research").mkdir()
    mapping = yaml.safe_load((PROJECT / "mappings/rba/login_log.yaml").read_text(encoding="utf-8"))
    mapping["source"]["source_id"] = "synthetic_auth"
    mapping["source"]["identity_namespace"] = "synthetic-auth.example"
    mapping["mapping_id"] = "synthetic_auth.login"
    rename = {name: f"field_{i}" for i, name in enumerate(mapping["source"]["columns"])}
    original = mapping["source"]["columns"][:]
    mapping["source"]["columns"] = [rename[x] for x in original]
    mapping["identity"]["key_fields"] = [rename[x] for x in mapping["identity"]["key_fields"]]
    for rule in mapping["rules"]:
        rule["inputs"] = [rename[x] for x in rule["inputs"]]
        if compressed and rule.get("transform") == "enum_lookup":
            raw_tokens = {"True": "YES", "False": "NO", "desktop": "workstation"}
            rule["options"]["cases"] = {
                raw_tokens.get(k, k): v for k, v in rule["options"]["cases"].items()
            }
    mapping["source"]["reader"].update(
        header=not compressed, compression="gzip" if compressed else "none"
    )
    registry = yaml.safe_load((root / "contracts/label_registry.yaml").read_text(encoding="utf-8"))
    registry["sources"] = {"synthetic_auth": registry["sources"]["rba"]}
    for definition in registry["sources"]["synthetic_auth"]["labels"]:
        definition["source_field"] = rename[definition["source_field"]]
        definition["label_id"] = definition["label_id"].replace("rba.", "synthetic_auth.")
    for binding in mapping["labels"]["inline_fields"]:
        binding["input"] = rename[binding["input"]]
        binding["label_id"] = binding["label_id"].replace("rba.", "synthetic_auth.")
        if compressed:
            raw_tokens = {"True": "1", "False": "0"}
            binding["values"] = {raw_tokens.get(k, k): v for k, v in binding["values"].items()}
    (root / "contracts/label_registry.yaml").write_text(yaml.safe_dump(registry), encoding="utf-8")
    config = {
        "schema_version": "1.0.0",
        "source_id": "synthetic_auth",
        "method": "positive_label_time",
        "time_field": rename["Login Timestamp"],
        "time_format": "%Y-%m-%d %H:%M:%S.%f",
        "order_field": rename["index"],
        "account_field": rename["User ID"],
        "label_field": rename["Is Account Takeover"],
        "label_id": "synthetic_auth.account_takeover",
        "positive_token": "1" if compressed else "True",
        "fraction": {"numerator": 7, "denominator": 10},
        "minimum_positive_accounts": 1,
        "dominant_fraction": 0.05,
    }
    (root / "research/holdout_rules.md").write_text(
        "```yaml\n" + yaml.safe_dump(config) + "```\n", encoding="utf-8"
    )
    source = root / "data" / ("synthetic.csv.gz" if compressed else "synthetic.csv")
    rows = []
    for i in range(6):
        values = [
            str(i),
            f"2020-01-0{i + 1} 12:00:00.000",
            "subject-example",
            "",
            "192.0.2.5",
            "US",
            "",
            "",
            "64500",
            "discard-this-agent",
            "ExampleBrowser",
            "ExampleOS",
            "" if i == 0 else "desktop",
            "True",
            "False",
            "True",
        ]
        if compressed:
            values[12] = "workstation" if values[12] == "desktop" else values[12]
            values[13:] = ["YES", "0", "1"]
        if invalid and i == 1:
            values[13] = "OUTSIDE_ENUM"
            values[15] = invalid_ato
        if canary and i == 0:
            values[10] = "bearer abcdefghijklmnopqrstuvwxyz123456"
        rows.append(values)
    opener = gzip.open if compressed else open
    with opener(source, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        if not compressed:
            writer.writerow(mapping["source"]["columns"])
        writer.writerows(rows)
    manifest = {
        "source_id": "synthetic_auth",
        "release": "1.0.0",
        "provenance": {"data_origin": "public_synthetic_derived"},
        "resources": [
            {
                "resource": mapping["source"]["resource"],
                "path": source.name,
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "size_bytes": source.stat().st_size,
            }
        ],
    }
    (root / "data/sources/synthetic_auth.yaml").write_text(
        yaml.safe_dump(manifest), encoding="utf-8"
    )
    mapping_path = root / "mapping.yaml"
    mapping_path.write_text(yaml.safe_dump(mapping), encoding="utf-8")
    monkeypatch.setenv("PSEUDONYM_KEY_VERSION", "K9")
    monkeypatch.setenv("PSEUDONYM_HMAC_KEY_K9", "01" * 32)
    return root, mapping_path, source


@pytest.mark.parametrize("compressed", [False, True])
def test_complete_fixture_semantics(tmp_path, monkeypatch, compressed):
    root, mapping, source = fixture_project(tmp_path, monkeypatch, compressed=compressed)
    result = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="first",
    )
    assert result["counts"] == {
        "input_records": 6,
        "in_scope_records": 6,
        "accepted_records": 6,
        "rejected_records": 0,
        "partitions": {"development": 4, "holdout": 2},
        "annotations": {"development": 8, "holdout": 4},
        "labels_lost_with_rejected_events": [],
    }
    resolved, _ = resolve_snapshot(root, "synthetic_auth")
    paths = development_files(root, resolved)
    with duckdb.connect() as connection:
        row = connection.execute(
            "SELECT device_type,round_trip_time_ms,outcome,stage,account_key,"
            "event_time,event_time_status FROM read_parquet(?) "
            "ORDER BY source_event_time LIMIT 1",
            [str(paths[0])],
        ).fetchone()
    expected_hmac = hmac.new(
        bytes.fromhex("01" * 32),
        json.dumps(
            ["synthetic-auth.example", "account", "subject-example"], separators=(",", ":")
        ).encode(),
        hashlib.sha256,
    ).hexdigest()
    assert row == (None, None, "success", "attempted", expected_hmac, None, "unknown")
    assert all(
        "discard-this-agent" not in p.read_bytes().decode("latin1")
        for p in root.glob("data/runs/**/*.json")
    )
    assert result["split"]["N_r"] == 6 and result["split"]["k"] == 4
    for artifact in result["artifacts"]:
        if artifact["role"] == "annotations":
            assert artifact["records"] == 2 * result["counts"]["partitions"][artifact["partition"]]
    with pytest.raises(ValueError, match="forbidden"):
        development_files(root, resolved, "annotations")


def test_rejected_record_without_evidence_is_recorded_and_has_no_orphan_annotation(
    tmp_path, monkeypatch
):
    root, mapping, source = fixture_project(
        tmp_path, monkeypatch, invalid=True, invalid_ato="False"
    )
    result = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="invalid",
        max_rejected_fraction=0.2,
    )
    assert result["counts"]["accepted_records"] == 5
    assert result["counts"]["rejected_records"] == 1
    assert sum(a["records"] for a in result["artifacts"] if a["role"] == "annotations") == 10
    lost = {
        (x["label_id"], x["value"]): x for x in result["counts"]["labels_lost_with_rejected_events"]
    }
    assert lost[("synthetic_auth.account_takeover", "false")]["records"] == 1
    assert not any(x["evidence"] for x in lost.values())


def test_rejecting_a_record_that_carries_label_evidence_blocks_publication(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch, invalid=True, invalid_ato="True")
    with pytest.raises(ValueError, match="^evidence_label_lost_to_dlq$"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="evidence",
            max_rejected_fraction=0.2,
        )
    assert not (root / "data/runs/current/synthetic_auth.json").exists()
    assert not (root / "data/development/synthetic_auth").exists()


def test_rejected_fraction_above_gate_stops_before_outputs(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(
        tmp_path, monkeypatch, invalid=True, invalid_ato="False"
    )
    with pytest.raises(ValueError, match="^rejected_fraction_exceeded$"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="gate",
        )
    assert not (root / "data/development/synthetic_auth").exists()


def test_canary_blocks_publication(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch, canary=True)
    with pytest.raises(ValueError, match="secret_value_in_output"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="canary",
        )
    assert not (root / "data/runs/current/synthetic_auth.json").exists()
    assert "abcdefghijklmnopqrstuvwxyz" not in (root / "data/runs/canary/failure.json").read_text()


def test_failure_keeps_pointer_and_reader_pinned(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="first",
    )
    previous, previous_path = resolve_snapshot(root, "synthetic_auth")
    old_pointer = (root / "data/runs/current/synthetic_auth.json").read_bytes()
    with pytest.raises(RuntimeError, match="simulated_failure"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="failed",
            fail_at="before_pointer",
        )
    assert (root / "data/runs/current/synthetic_auth.json").read_bytes() == old_pointer
    new = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="second",
    )
    assert new["run_id"] == "second"
    assert resolve_snapshot(root, "synthetic_auth", previous_path)[0]["run_id"] == "first"
    assert development_files(root, previous)[0].is_file()


def test_missing_key_stops_before_data_write(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    monkeypatch.delenv("PSEUDONYM_HMAC_KEY_K9")
    with pytest.raises(ValueError, match="key_unavailable"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
        )
    assert not (root / "data/runs").exists()


def test_mapping_selects_its_named_resource_among_several(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    path = root / "data/sources/synthetic_auth.yaml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    other = dict(manifest["resources"][0], resource="other_log", sha256="0" * 64)
    manifest["resources"].insert(0, other)
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    result = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="named",
    )
    assert result["input"]["source"]["sha256"] == manifest["resources"][1]["sha256"]


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("duplicate", "manifest_resource_names_invalid"),
        ("unnamed", "manifest_resource_names_invalid"),
        ("absent", "mapping_resource_not_in_manifest"),
    ],
)
def test_resource_names_must_identify_exactly_one_artifact(tmp_path, monkeypatch, change, error):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    path = root / "data/sources/synthetic_auth.yaml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    resource = manifest["resources"][0]
    if change == "duplicate":
        manifest["resources"].append(dict(resource))
    elif change == "unnamed":
        del resource["resource"]
    else:
        resource["resource"] = "renamed"
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=f"^{error}$"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
        )
    assert not (root / "data/runs").exists()


def test_no_duplicate_yaml_keys_and_exact_rounding():
    with pytest.raises(ValueError, match="duplicate_yaml_key"):
        yaml.load("key: 1\nkey: 2", Loader=UniqueLoader)
    assert half_up(141, 7, 10) == 99
    assert half_up(5, 1, 2) == 3
    key = bytes(range(32))
    assert identifier_hash("n", "account", "a", "preserve_exact", key) != identifier_hash(
        "other", "account", "a", "preserve_exact", key
    )
    assert identifier_hash("n", "account", "a", "preserve_exact", key) != identifier_hash(
        "n", "device", "a", "preserve_exact", key
    )


def test_sample_snapshot_requires_explicit_consent(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    sample = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="sample",
        limit=3,
    )
    path = root / "data/runs/sample/manifest.json"
    assert sample["mode"] == "sample"
    assert not (root / "data/runs/current/synthetic_auth.json").exists()
    with pytest.raises(ValueError, match="^snapshot_is_sample$"):
        resolve_snapshot(root, "synthetic_auth", path)
    assert (
        resolve_snapshot(root, "synthetic_auth", path, allow_sample=True)[0]["run_id"] == "sample"
    )


def test_uncommitted_split_rule_blocks_publication_before_any_write(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="^split_rule_not_committed$"):
        ingest(root, mapping, cache=None, csv_path=source, temp_dir=tmp_path / "scratch")
    assert not (root / "data/runs").exists()


def test_insufficient_space_stops_before_outputs(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    usage = batch_jobs.shutil.disk_usage(tmp_path)
    monkeypatch.setattr(batch_jobs.shutil, "disk_usage", lambda _: usage._replace(free=0))
    with pytest.raises(ValueError, match="^insufficient_output_space$"):
        ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="space",
        )
    assert not (root / "data/development/synthetic_auth").exists()
    assert not (root / "data/runs/current/synthetic_auth.json").exists()


@pytest.mark.parametrize("minimum", ["0; DROP TABLE x", True, float("nan")])
def test_contract_minimum_must_be_a_finite_number(minimum):
    with pytest.raises(ValueError, match="^invalid_contract_minimum$"):
        _schema_conditions({"name": "x", "logicalTypeOptions": {"minimum": minimum}})


def test_archive_code_copies_every_package_module(tmp_path):
    from absg_data.storage.provenance import package_root

    references = archive_code(tmp_path, tmp_path / "run")
    package = package_root()
    archived = tmp_path / "run/code"
    expected = {p.relative_to(package).as_posix(): p for p in package.rglob("*.py")}
    actual = {Path(r["path"]).relative_to("run/code").as_posix() for r in references}
    assert actual == set(expected)
    assert {p.relative_to(archived).as_posix() for p in archived.rglob("*.py")} == actual
    for relative, source in expected.items():
        assert (archived / relative).read_bytes() == source.read_bytes()
    assert "jobs/ingest.py" in actual and "eda/results.py" in actual


def test_outputs_can_live_outside_the_project_with_relative_references(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    outputs = tmp_path / "elsewhere"
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(outputs))
    result = ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="moved",
    )
    assert (outputs / "runs/current/synthetic_auth.json").is_file()
    assert not (root / "data/runs").exists()
    assert all(not Path(a["path"]).is_absolute() for a in result["artifacts"])
    manifest, _ = resolve_snapshot(root, "synthetic_auth")
    assert development_files(root, manifest)[0].is_relative_to(outputs)
