"""System ingestion has no research prerequisites; publication pins explicit resource versions."""

import csv
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest
import yaml
from absg_data.ingestion.readers import load_jsonl
from absg_data.ingestion.timestamps import classify_native, compile_times, parse_native
from absg_data.jobs import batch_run as execution
from absg_data.jobs import ingest as pipeline
from absg_data.jobs.ingest import ingest
from absg_data.storage.files import atomic_json, writer_lock
from absg_data.storage.layout import Layout
from absg_data.storage.snapshots import (
    publish_dataset,
    resolve_dataset,
    resolve_resource,
    resource_files,
)

from tests.test_batch_pipeline import fixture_project


def events(root, mapping, run_id, **options):
    return ingest(
        root,
        mapping,
        cache=None,
        temp_dir=root.parent / "scratch",
        purpose="events",
        run_id=run_id,
        batch_rows=2,
        **options,
    )


def manifest(root, run_id):
    return root / "data/runs" / run_id / "manifest.json"


def refresh_source(root, source):
    path = root / "data/sources/synthetic_auth.yaml"
    doc = yaml.safe_load(path.read_text("utf-8"))
    doc["resources"][0].update(
        path=source.relative_to(root / "data").as_posix(),
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        size_bytes=source.stat().st_size,
    )
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")


def test_events_without_research_documents_or_usable_labels(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    for relative in [
        "research/holdout_rules.md",
        "contracts/label_registry.yaml",
        "contracts/dataset_labels.odcs.yaml",
    ]:
        (root / relative).unlink()
    # A malformed annotation token cannot discard an otherwise valid system event.
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    column = doc["labels"]["inline_fields"][0]["input"]
    with source.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    rows[0][column] = "not-a-label"
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=doc["source"]["columns"])
        writer.writeheader()
        writer.writerows(rows)
    refresh_source(root, source)
    result = events(root, mapping, "events")
    assert result["counts"]["accepted_records"] == 6
    assert {a["role"] for a in result["artifacts"]} == {"standardized", "dlq"}
    assert result["input"]["labels"] == []
    assert not (root / "data/runs/current/synthetic_auth.json").exists()
    pinned, path = resolve_resource(root, "synthetic_auth", doc["source"]["resource"])
    assert path == manifest(root, "events")
    assert all("/events/" in p.as_posix() for p in resource_files(root, pinned))
    assert (
        result["specifications"] and result["runtime"]["packages"]["duckdb"] == duckdb.__version__
    )


def test_jsonl_native_time_and_batch_invariance(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    with source.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    column = doc["rules"][1]["inputs"][
        0
    ]  # identify actual timestamp rule below, independently of names
    column = next(r["inputs"][0] for r in doc["rules"] if r["outputs"] == ["source_event_time"])
    doc["mapping_spec_version"] = "0.4.0"
    doc["source"]["reader"] = {"format": "jsonl", "encoding": "utf-8", "compression": "none"}
    doc["time"]["event_time"] = {
        "input": column,
        "status": "native",
        "formats": ["%Y-%m-%d %H:%M:%S.%f"],
        "timezone": "UTC",
        "evidence": "synthetic fixture clock is UTC",
    }
    mapping.write_text(yaml.safe_dump(doc), encoding="utf-8")
    source = source.with_suffix(".jsonl")
    source.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    refresh_source(root, source)
    first = events(root, mapping, "first")
    second = ingest(
        root,
        mapping,
        cache=None,
        temp_dir=tmp_path / "scratch",
        purpose="events",
        run_id="second",
        batch_rows=5,
    )
    with duckdb.connect() as con:
        actual = []
        for result in [first, second]:
            paths = [str(p) for p in resource_files(root, result)]
            actual.append(
                con.execute(
                    "SELECT event_id,event_time,event_time_status "
                    "FROM read_parquet(?) ORDER BY event_id",
                    [paths],
                ).fetchall()
            )
    assert actual[0] == actual[1] and len(actual[0]) == 6
    assert {r[2] for r in actual[0]} == {"native"}
    assert first["coverage"]["event_time"]["observed_records"] == 6
    assert min(r[1] for r in actual[0]) == datetime(2020, 1, 1, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    "payload",
    [
        '{"a":"x","a":"y"}',
        '{"a":{"nested":"payload"}}',
        '{"a":NaN}',
        '{"a":"x","extra":"secret"}',
        "[]",
        "",
    ],
)
def test_jsonl_rejects_ambiguous_or_unclassified_records(tmp_path, payload):
    path = tmp_path / "input.jsonl"
    path.write_text(payload + "\n", encoding="utf-8")
    reader = {"format": "jsonl", "encoding": "utf-8", "compression": "none"}
    with duckdb.connect() as con:
        assert load_jsonl(con, "rows", path, reader, ["a"], "rejects") == 1
        assert con.execute("SELECT * FROM rejects").fetchall() == [(1, "malformed_json_record")]


def test_jsonl_preserves_decimal_precision_null_and_order(tmp_path):
    path = tmp_path / "input.jsonl"
    path.write_text('{"a":12345678901234567890.0123456789}\n{"a":null}\n', encoding="utf-8")
    with duckdb.connect() as con:
        load_jsonl(
            con,
            "rows",
            path,
            {"format": "jsonl", "encoding": "utf-8", "compression": "none"},
            ["a"],
            "r",
        )
        assert con.execute("SELECT * FROM rows ORDER BY rn").fetchall() == [
            (1, "12345678901234567890.0123456789"),
            (2, None),
        ]


@pytest.mark.parametrize(
    "value,zone,expected",
    [
        ("2020-01-01T12:00:00+07:00", "source_offset", datetime(2020, 1, 1, 5, tzinfo=UTC)),
        ("2020-01-01T12:00:00", "source_offset", None),
        ("2020-01-01T12:00:00", "Asia/Ho_Chi_Minh", datetime(2020, 1, 1, 5, tzinfo=UTC)),
        ("2020-11-01T01:30:00", "America/New_York", None),
        ("2020-03-08T02:30:00", "America/New_York", None),
        ("2020-11-01T01:30:00-04:00", "America/New_York", datetime(2020, 11, 1, 5, 30, tzinfo=UTC)),
        ("invalid", "UTC", None),
    ],
)
def test_native_time_does_not_guess(value, zone, expected):
    assert parse_native(value, {"formats": ["iso8601"], "timezone": zone}) == expected


def test_dataset_pins_each_resource_and_refuses_mixed_keys(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    first = events(root, mapping, "one")
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    original_resource = doc["source"]["resource"]
    doc["source"]["resource"] = "other"
    mapping.write_text(yaml.safe_dump(doc), encoding="utf-8")
    path = root / "data/sources/synthetic_auth.yaml"
    source = yaml.safe_load(path.read_text("utf-8"))
    source["resources"].append({**source["resources"][0], "resource": "other"})
    path.write_text(yaml.safe_dump(source), encoding="utf-8")
    events(root, mapping, "two")
    inputs = [manifest(root, "one"), manifest(root, "two")]
    result = publish_dataset(
        root, "synthetic_auth", "bundle", inputs, required_resources=(original_resource, "other")
    )
    _, files = resolve_dataset(root, "synthetic_auth")
    assert set(files) == {original_resource, "other"}
    events(root, mapping, "new-two")
    pinned, still_files = resolve_dataset(root, "synthetic_auth", manifest(root, "bundle"))
    assert pinned == result and files == still_files
    with pytest.raises(ValueError, match="required_resource_missing"):
        publish_dataset(root, "synthetic_auth", "missing", inputs, required_resources=("absent",))
    assert not manifest(root, "missing").exists()
    monkeypatch.setenv("PSEUDONYM_HMAC_KEY_K9", "02" * 32)
    # A key value changed without changing its version is also incompatible.
    events(root, mapping, "key-changed")
    with pytest.raises(ValueError, match="dataset_identity_mismatch"):
        publish_dataset(
            root,
            "synthetic_auth",
            "bad-key",
            [manifest(root, "one"), manifest(root, "key-changed")],
            required_resources=(original_resource, "other"),
        )
    assert not manifest(root, "bad-key").exists()
    assert first["identity_namespace"] == result["identity_namespace"]


def test_local_writer_lock_excludes_other_process_and_releases(tmp_path):
    script = """from pathlib import Path
import sys
from absg_data.storage.layout import Layout
from absg_data.storage.files import atomic_json, writer_lock
try:
    with writer_lock(Path(sys.argv[1]), "resource"): pass
except RuntimeError:
    raise SystemExit(7)
"""
    env = {**os.environ, "PYTHONPATH": str(Path(pipeline.__file__).parents[2])}
    with writer_lock(tmp_path, "resource"):
        assert (
            subprocess.run([sys.executable, "-c", script, str(tmp_path)], env=env).returncode == 7
        )
    assert subprocess.run([sys.executable, "-c", script, str(tmp_path)], env=env).returncode == 0


def test_eda_validation_remains_enabled_under_optimization():
    script = """from absg_data.eda.results import _check_value, ResultValidationError
try:
    _check_value(("item","table"),"rate",999,{"type":"number","unit":"percent","numerator_key":"n","denominator_key":"d"},{"n":1,"d":10,"reason":None})
except ResultValidationError:
    raise SystemExit(0)
raise SystemExit(2)
"""
    env = {**os.environ, "PYTHONPATH": str(Path(pipeline.__file__).parents[2])}
    assert subprocess.run([sys.executable, "-O", "-c", script], env=env).returncode == 0


def test_resume_refuses_a_different_runtime(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="simulated_failure"):
        events(root, mapping, "attempt", fail_after_batch=0)
    original = execution.runtime_fingerprint
    monkeypatch.setattr(
        execution, "runtime_fingerprint", lambda root: {**original(root), "python": "different"}
    )
    with pytest.raises(ValueError, match="resume_plan_mismatch"):
        events(root, mapping, "attempt", resume=True)


def test_sealed_inventory_preserves_event_identity_when_reordered(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    mapping_doc = yaml.safe_load(mapping.read_text("utf-8"))
    mapping_doc["mapping_spec_version"] = "0.4.0"
    mapping_doc["identity"] = {"strategy": "file_record", "key_fields": [], "scope_fields": []}
    mapping.write_text(yaml.safe_dump(mapping_doc), encoding="utf-8")
    other = source.with_name("second.csv")
    # Distinct sealed artifacts; timestamps and account identities can legitimately repeat.
    other.write_text(source.read_text("utf-8").replace("2020-01-", "2020-02-"), encoding="utf-8")
    path = root / "data/sources/synthetic_auth.yaml"
    doc = yaml.safe_load(path.read_text("utf-8"))
    resource = mapping_doc["source"]["resource"]
    artifacts = [
        {
            "path": p.relative_to(root / "data").as_posix(),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "size_bytes": p.stat().st_size,
        }
        for p in [source, other]
    ]
    doc["resources"] = [{"resource": resource, "artifacts": artifacts}]
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    first = events(root, mapping, "inventory-one")
    doc["resources"][0]["artifacts"].reverse()
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    second = events(root, mapping, "inventory-two")
    with duckdb.connect() as con:
        rows = [
            con.execute(
                "SELECT event_id FROM read_parquet(?) ORDER BY event_id",
                [[str(p) for p in resource_files(root, r)]],
            ).fetchall()
            for r in [first, second]
        ]
        refs = con.execute(
            "SELECT raw_ref FROM read_parquet(?)", [[str(p) for p in resource_files(root, first)]]
        ).fetchall()
    assert rows[0] == rows[1] and len(set(rows[0])) == 12
    assert sorted(int(r[0].split(":")[1]) for r in refs) == list(range(1, 13))
    assert [
        (a["first_record_ordinal"], a["last_record_ordinal"], a["records"])
        for a in first["input"]["source"]["artifacts"]
    ] == [(1, 6, 6), (7, 12, 6)]
    doc["resources"][0]["artifacts"].append(artifacts[0])
    path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate_input_artifact"):
        events(root, mapping, "duplicate")
    assert not manifest(root, "duplicate").exists()


def test_failed_system_run_keeps_the_resource_pointer(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    first = events(root, mapping, "good")
    with pytest.raises(RuntimeError, match="simulated_failure_before_pointer"):
        events(root, mapping, "failed", fail_at="before_pointer")
    resolved, _ = resolve_resource(root, "synthetic_auth", first["resource"])
    assert resolved["run_id"] == "good"
    sample = events(root, mapping, "sample", limit=2)
    assert sample["mode"] == "sample"
    with pytest.raises(ValueError, match="snapshot_is_sample"):
        resolve_resource(root, "synthetic_auth", first["resource"], manifest(root, "sample"))
    resolved, _ = resolve_resource(root, "synthetic_auth", first["resource"])
    assert resolved["run_id"] == "good"


def test_system_canary_does_not_publish(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch, canary=True)
    with pytest.raises(ValueError, match="secret_value_in_output"):
        events(root, mapping, "secret")
    assert not (root / "data/runs/current").exists()


def test_compatibility_imports_are_the_same_spec_types():
    from absg_data import declaration
    from absg_data.ingestion.specifications import SourceSpec
    from absg_data.research import specifications

    assert declaration.SourceDeclaration is SourceSpec
    assert declaration.Declaration is specifications.ResearchSpec
    assert declaration.load is specifications.load_research_spec


def test_nullable_json_field_can_be_absent(tmp_path):
    path = tmp_path / "input.jsonl"
    path.write_text('{"a":"x"}\n', encoding="utf-8")
    with duckdb.connect() as con:
        assert (
            load_jsonl(
                con,
                "rows",
                path,
                {"format": "jsonl", "encoding": "utf-8", "compression": "none"},
                ["a", "optional"],
                "rejects",
            )
            == 0
        )
        assert con.execute("SELECT * FROM rows").fetchall() == [(1, "x", None)]


@pytest.mark.parametrize(
    "value,zone,expected",
    [
        (None, "UTC", "missing"),
        ("2020-01-01T12:00:00", "Asia/Ho_Chi_Minh", "parsed"),
        # 01:30 happens twice when New York falls back: valid but two instants.
        ("2020-11-01T01:30:00", "America/New_York", "ambiguous"),
        # 02:30 never happens when New York springs forward: contradicts the zone.
        ("2020-03-08T02:30:00", "America/New_York", "invalid"),
        # An offset that disagrees with the declared zone is a contradiction, not a guess.
        ("2020-07-01T12:00:00+00:00", "America/New_York", "invalid"),
        ("2020-01-01T12:00:00", "source_offset", "invalid"),
        ("invalid", "UTC", "invalid"),
    ],
)
def test_native_time_classification(value, zone, expected):
    assert classify_native(value, {"formats": ["iso8601"], "timezone": zone})[0] == expected


def test_ambiguous_local_time_keeps_the_event_without_an_instant(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    time_column = next(
        r["inputs"][0] for r in doc["rules"] if r["outputs"] == ["source_event_time"]
    )
    doc["time"]["event_time"] = {
        "input": time_column,
        "status": "native",
        "formats": ["%Y-%m-%d %H:%M:%S.%f"],
        "timezone": "America/New_York",
        "evidence": "synthetic New York clock",
    }
    mapping.write_text(yaml.safe_dump(doc), encoding="utf-8")
    source.write_text(
        source.read_text("utf-8").replace("2020-01-01 12:00:00.000", "2020-11-01 01:30:00.000"),
        encoding="utf-8",
    )
    refresh_source(root, source)
    result = events(root, mapping, "ambiguous-time")
    assert result["counts"]["accepted_records"] == 6 and result["counts"]["rejected_records"] == 0
    paths = [
        str(Layout.resolve(root).output_path(a["path"]))
        for a in result["artifacts"]
        if a["role"] == "standardized"
    ]
    with duckdb.connect() as con:
        rows = con.execute(
            "SELECT source_event_time, event_time IS NULL, event_time_status "
            "FROM read_parquet(?) ORDER BY source_event_time",
            [paths],
        ).fetchall()
    assert rows[-1] == ("2020-11-01 01:30:00.000", True, "unknown")
    assert all(not empty and status == "native" for _, empty, status in rows[:-1])


def test_native_invalid_timestamp_enters_dlq_with_safe_code(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    time_column = next(
        r["inputs"][0] for r in doc["rules"] if r["outputs"] == ["source_event_time"]
    )
    doc["time"]["event_time"] = {
        "input": time_column,
        "status": "native",
        "formats": ["%Y-%m-%d %H:%M:%S.%f"],
        "timezone": "UTC",
        "evidence": "synthetic UTC clock",
    }
    mapping.write_text(yaml.safe_dump(doc), encoding="utf-8")
    source.write_text(
        source.read_text("utf-8").replace("2020-01-01 12:00:00.000", "not-a-timestamp"),
        encoding="utf-8",
    )
    refresh_source(root, source)
    result = events(root, mapping, "invalid-time", max_rejected_fraction=0.2)
    assert result["counts"]["accepted_records"] == 5 and result["counts"]["rejected_records"] == 1
    paths = [
        str(Layout.resolve(root).output_path(a["path"]))
        for a in result["artifacts"]
        if a["role"] == "dlq"
    ]
    with duckdb.connect() as con:
        assert con.execute("SELECT error_code FROM read_parquet(?)", [paths]).fetchall() == [
            ("invalid_timestamp",)
        ]


def test_dataset_detects_changed_member_manifest(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    member = events(root, mapping, "member")
    publish_dataset(
        root,
        "synthetic_auth",
        "bundle",
        [manifest(root, "member")],
        required_resources=(member["resource"],),
    )
    member["counts"]["accepted_records"] = 0
    atomic_json(manifest(root, "member"), member)
    with pytest.raises(ValueError, match="dataset_member_changed"):
        resolve_dataset(root, "synthetic_auth")


@pytest.mark.parametrize(
    "change,error",
    [
        ("duplicate", "duplicate_mapping_output"),
        ("system_field", "mapping_output_forbidden"),
        ("unprotected_identifier", "identifier_requires_hmac"),
    ],
)
def test_output_ownership_is_checked_before_data_write(tmp_path, monkeypatch, change, error):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    doc = yaml.safe_load(mapping.read_text("utf-8"))
    if change == "duplicate":
        next(r for r in doc["rules"] if r["outputs"] == ["client_os"])["outputs"] = [
            "client_browser"
        ]
    elif change == "system_field":
        doc["constants"]["source"] = "override"
    else:
        rule = next(r for r in doc["rules"] if r["outputs"] == ["account_key"])
        rule.update(category="client_context", action="keep", transform="copy")
        rule.pop("options")
    mapping.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        events(root, mapping, "bad-mapping")
    assert not (root / "data/runs").exists()


def test_each_clock_uses_its_own_declared_rule():
    mapping = {
        "source": {"columns": ["a", "b", "c"], "null_values": [""]},
        "rules": [
            {"inputs": [c], "category": "behavior_context", "action": "drop"}
            for c in ["a", "b", "c"]
        ],
        "time": {
            name: {"input": col, "status": "native", "timezone": zone, "formats": ["iso8601"]}
            for name, col, zone in [
                ("event_time", "a", "UTC"),
                ("observed_at", "b", "source_offset"),
                ("available_at", "c", "Asia/Ho_Chi_Minh"),
            ]
        },
    }
    with duckdb.connect() as con:
        values, errors = compile_times(con, mapping)
        row = con.execute(
            "SELECT "
            + ",".join(values[name] for name in ["event_time", "observed_at", "available_at"])
            + " FROM (SELECT '2020-01-01T01:00:00' AS a, "
            "'2020-01-01T02:00:00+00:00' AS b, '2020-01-01T10:00:00' AS c)"
        ).fetchone()
    assert row == tuple(datetime(2020, 1, 1, h, tzinfo=UTC) for h in [1, 2, 3])
    assert len(errors) == 3


def test_input_changed_while_running_cannot_be_published(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    original_bytes = source.read_bytes()
    original = pipeline._snapshot_checks

    def change_after_processing(*args, **kwargs):
        checks = original(*args, **kwargs)
        source.write_bytes(source.read_bytes() + b"changed-after-read\n")
        return checks

    monkeypatch.setattr(pipeline, "_snapshot_checks", change_after_processing)
    with pytest.raises(ValueError, match="input_changed_during_run"):
        events(root, mapping, "changed-input")
    assert not (root / "data/runs/current").exists()
    source.write_bytes(original_bytes)
    monkeypatch.setattr(pipeline, "_snapshot_checks", original)
    with pytest.raises(ValueError, match="resume_input_integrity_failed"):
        events(root, mapping, "changed-input", resume=True)
    assert events(root, mapping, "fresh-after-integrity-failure")["counts"]["accepted_records"] == 6


def test_jsonl_buffers_preserve_order_across_flush_boundaries(tmp_path):
    path = tmp_path / "input.jsonl"
    path.write_text(
        "".join(json.dumps({"a": str(i)}) + "\n" for i in range(2103)), encoding="utf-8"
    )
    with duckdb.connect() as con:
        assert (
            load_jsonl(
                con,
                "rows",
                path,
                {"format": "jsonl", "encoding": "utf-8", "compression": "none"},
                ["a"],
                "rejects",
            )
            == 0
        )
        assert con.execute(
            "SELECT count(*),min(rn),max(rn),sum((a::BIGINT+1<>rn)::INT) FROM rows"
        ).fetchone() == (2103, 1, 2103, 0)


def test_dataset_pointer_run_identity_must_match_manifest(tmp_path, monkeypatch):
    root, mapping, _ = fixture_project(tmp_path, monkeypatch)
    member = events(root, mapping, "member")
    publish_dataset(
        root,
        "synthetic_auth",
        "bundle",
        [manifest(root, "member")],
        required_resources=(member["resource"],),
    )
    path = root / "data/runs/current/datasets/synthetic_auth.json"
    pointer = json.loads(path.read_text("utf-8"))
    pointer["run_id"] = "different-run"
    atomic_json(path, pointer)
    with pytest.raises(ValueError, match="snapshot_pointer_invalid"):
        resolve_dataset(root, "synthetic_auth")
