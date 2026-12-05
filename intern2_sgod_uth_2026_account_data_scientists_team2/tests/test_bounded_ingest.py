"""Resume boundaries and bounded checks use synthetic data and independent SQL oracles."""

import ast
import json
import random
import shutil

import duckdb
import pytest
from absg_data.infrastructure.database import connect, ident, literal
from absg_data.jobs import batch_run as execution
from absg_data.jobs import batches
from absg_data.jobs import ingest as pipeline
from absg_data.storage import provenance
from absg_data.storage.layout import Layout

from tests.test_batch_pipeline import fixture_project


def test_batch_closure_includes_transitive_inputs_and_excludes_final_checks():
    closure = provenance.module_closure("absg_data.jobs.batch_run")
    assert {"ingestion/mapping.py", "ingestion/timestamps.py", "research/annotations.py"} <= (
        closure.keys()
    )
    assert {"__init__.py", "research/__init__.py", "storage/__init__.py"} <= closure.keys()
    assert {"jobs/batch_run.py", "jobs/batches.py", "jobs/__init__.py"} <= closure.keys()
    assert not any(p.startswith(("eda/", "dashboard/")) for p in closure)
    assert (
        not {"jobs/ingest.py", "jobs/snapshot_checks.py", "ingestion/contract_checks.py"}
        & closure.keys()
    )


def test_ingestion_does_not_depend_on_research_or_jobs():
    package = provenance.package_root()
    for path in (package / "ingestion").glob("*.py"):
        module = "absg_data.ingestion" + ("." + path.stem if path.stem != "__init__" else "")
        closure = provenance.module_closure(module)
        assert not any(p.startswith(("research/", "jobs/")) for p in closure), path.name


def test_closure_follows_aliases_relative_imports_and_package_initializers(tmp_path):
    files = {
        "__init__.py": "from . import extra\n",
        "extra.py": "raise RuntimeError('must never execute')\n",
        "sub/__init__.py": "from absg_data import extra\n",
        "sub/start.py": "from . import sibling\nfrom absg_data import extra as alias\n",
        "sub/sibling.py": "VALUE = 1\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert provenance.module_closure("absg_data.sub.start", root=tmp_path).keys() == files.keys()


def test_resume_refuses_a_changed_compiler_invocation(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    package = tmp_path / "package"
    shutil.copytree(
        provenance.package_root(), package, ignore=shutil.ignore_patterns("__pycache__")
    )
    monkeypatch.setattr(provenance, "package_root", lambda: package)
    options = dict(
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        run_id="compiler-change",
        batch_rows=2,
        require_committed_rule=False,
    )
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, fail_after_batch=0)
    checkpoint = root / "data/runs/compiler-change/batches/00000.json"
    original_checkpoint = checkpoint.read_bytes()
    invocations = []
    for module in package.rglob("*.py"):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id == "compile_events":
                    invocations.append((module, tree, node))
    assert len(invocations) == 1
    module, tree, call = invocations[0]
    # A different compiler key changes pseudonyms, even with the same input and plan key.
    call.args[4] = ast.parse("bytes([2]) * len(key)", mode="eval").body
    module.write_text(ast.unparse(tree) + "\n", encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
        pipeline.ingest(root, mapping, **options, resume=True)
    assert checkpoint.read_bytes() == original_checkpoint


def test_plan_uses_actual_forwarded_batch_parameters(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    options = dict(
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        batch_rows=2,
        require_committed_rule=False,
    )
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, run_id="original", fail_after_batch=0)
    original = pipeline.open_batch_run

    def forward(*args, **kwargs):
        kwargs["batch_rows"] = 3
        return original(*args, **kwargs)

    monkeypatch.setattr(pipeline, "open_batch_run", forward)
    with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
        pipeline.ingest(root, mapping, **options, run_id="original", resume=True)
    result = pipeline.ingest(root, mapping, **options, run_id="fresh")
    plan = json.loads((root / "data/runs/fresh/plan.json").read_text(encoding="utf-8"))
    assert plan["batch_rows"] == result["gates"]["batch_rows"] == 3
    assert result["gates"]["batches"] == 2


@pytest.mark.parametrize("change", ["values", "input_route"])
def test_resume_pins_the_cache_actually_read(tmp_path, monkeypatch, capsys, change):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    declaration = execution.load_source_spec(root, mapping)
    columns = declaration.mapping["source"]["columns"]
    cache = root / "data/fixture-cache.parquet"
    with connect(memory="64MB", threads=1) as con:
        rejected = batches.load_resource(
            con, "cache_source", source, declaration.mapping["source"]["reader"], columns, "rejects"
        )
        assert rejected == 0
        con.execute(
            "COPY (SELECT * FROM cache_source ORDER BY rn) "
            f"TO {literal(str(cache))} (FORMAT parquet)"
        )
    original_source_sha = provenance.sha256(source)
    original_cache_sha = provenance.sha256(cache)
    cache.with_suffix(".meta.json").write_text(
        json.dumps({"fingerprint": {"sha256": original_source_sha, "columns": columns}, "rows": 6}),
        encoding="utf-8",
        newline="\n",
    )
    options = dict(
        cache=cache,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        run_id="cached",
        batch_rows=2,
        require_committed_rule=False,
    )
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, fail_after_batch=0)
    plan = json.loads((root / "data/runs/cached/plan.json").read_text(encoding="utf-8"))
    assert plan["cache_sha256"] == original_cache_sha
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, resume=True, fail_after_batch=0)
    assert any(
        json.loads(line).get("event") == "batch_reused"
        for line in capsys.readouterr().out.splitlines()
    )
    checkpoint = root / "data/runs/cached/batches/00000.json"
    original_checkpoint = checkpoint.read_bytes()
    if change == "input_route":
        options["cache"] = None
    else:
        account_column = next(
            rule["inputs"][0]
            for rule in declaration.mapping["rules"]
            if "account_key" in rule["outputs"]
        )
        replacement = cache.with_name("replacement.parquet")
        with connect(memory="64MB", threads=1) as con:
            con.execute(
                f"COPY (SELECT * REPLACE ('another-user' AS {ident(account_column)}) "
                f"FROM read_parquet({literal(str(cache))}) ORDER BY rn) "
                f"TO {literal(str(replacement))} (FORMAT parquet)"
            )
        replacement.replace(cache)
        assert provenance.sha256(cache) != original_cache_sha
    assert provenance.sha256(source) == original_source_sha
    with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
        pipeline.ingest(root, mapping, **options, resume=True)
    assert checkpoint.read_bytes() == original_checkpoint


def test_connection_setup_failure_cleans_its_owned_scratch(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)

    def fail(*args, **kwargs):
        raise RuntimeError("fixture_connect_failure")

    monkeypatch.setattr(execution, "connect", fail)
    scratch = tmp_path / "scratch"
    with pytest.raises(RuntimeError, match="^fixture_connect_failure$"):
        pipeline.ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=scratch,
            run_id="connect-failure",
            require_committed_rule=False,
        )
    assert not list(scratch.glob("absg-*"))


@pytest.mark.parametrize(
    "changed",
    [
        "jobs/snapshot_checks.py",
        "jobs/ingest.py",
        "jobs/batch_run.py",
        "jobs/batches.py",
        "ingestion/mapping.py",
    ],
)
def test_resume_fingerprints_only_batch_code(tmp_path, monkeypatch, changed):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    package = tmp_path / "package"
    shutil.copytree(
        provenance.package_root(), package, ignore=shutil.ignore_patterns("__pycache__")
    )
    monkeypatch.setattr(provenance, "package_root", lambda: package)
    options = dict(
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        run_id="resume",
        batch_rows=2,
        require_committed_rule=False,
    )
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, fail_after_batch=0)
    run = root / "data/runs/resume"
    checkpoint = (run / "batches/00000.json").read_bytes()
    archived = (run / "code" / changed).read_bytes()
    path = package / changed
    path.write_text(path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    if changed not in {"jobs/snapshot_checks.py", "jobs/ingest.py"}:
        with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
            pipeline.ingest(root, mapping, **options, resume=True)
        return
    result = pipeline.ingest(root, mapping, **options, resume=True)
    assert (run / "batches/00000.json").read_bytes() == checkpoint
    assert (run / "code" / changed).read_bytes() == archived
    assert (run / "code-final" / changed).read_bytes() == path.read_bytes()
    assert result["code_at_completion"]
    for ref in result["code_at_completion"]:
        assert provenance.sha256(root / "data" / ref["path"]) == ref["sha256"]


@pytest.mark.parametrize("legacy_version", [None, 2])
def test_unchanged_run_has_no_completion_archive_and_old_plan_is_refused(
    tmp_path, monkeypatch, legacy_version
):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    options = dict(
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        batch_rows=2,
        require_committed_rule=False,
    )
    result = pipeline.ingest(root, mapping, **options, run_id="fresh")
    assert "code_at_completion" not in result
    assert not (root / "data/runs/fresh/code-final").exists()
    with pytest.raises(RuntimeError, match="simulated_failure"):
        pipeline.ingest(root, mapping, **options, run_id="old", fail_after_batch=0)
    path = root / "data/runs/old/plan.json"
    plan = json.loads(path.read_text(encoding="utf-8"))
    if legacy_version is None:
        plan["code_sha256"] = plan.pop("batch_code_sha256")
        plan.pop("plan_version")
    else:
        plan["plan_version"] = legacy_version
    path.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError, match="^resume_plan_mismatch$"):
        pipeline.ingest(root, mapping, **options, run_id="old", resume=True)


def test_batch_tables_live_in_the_work_database_and_mapping_error_has_priority(tmp_path):
    from absg_data.research.annotations import stage_annotations
    from absg_data.research.specifications import ResearchSpec

    properties = [{"name": "value", "logicalType": "string", "required": True}]
    spec = ResearchSpec(
        mapping={"source": {"source_id": "fixture"}},
        source_manifest={},
        event_contract={"schema": [{"properties": properties}]},
        policy={"secret_detection": {"value_patterns": []}},
        label_contract={"schema": [{"properties": properties}]},
        registry={"sources": {}},
        split_config={"time_field": "time", "time_format": "relative_seconds"},
    )
    with connect(database=str(tmp_path / "work.duckdb")) as con:
        con.execute("CREATE TABLE scoped_rows(rn BIGINT,time VARCHAR,value VARCHAR,error VARCHAR)")
        con.execute(
            "INSERT INTO scoped_rows VALUES (1,'1',NULL,'invalid_enum'),"
            "(2,'2',NULL,NULL),(3,'3','ok',NULL)"
        )
        batches._transform_batch(con, spec, {"T": 2}, ("value", "error"), (1, 3))
        stage_annotations(con, spec)
        assert con.execute("SELECT _error FROM transformed ORDER BY _order").fetchall() == [
            ("invalid_enum",),
            ("schema_invalid_record",),
            (None,),
        ]
        assert con.execute(
            "SELECT table_name,temporary FROM duckdb_tables() "
            "WHERE table_name IN ('transformed','labels_stage') "
            "ORDER BY table_name"
        ).fetchall() == [("labels_stage", False), ("transformed", False)]
        # The next batch replaces both tables instead of adding new ones.
        batches._transform_batch(con, spec, {"T": 2}, ("value", "error"), (3, 3))
        stage_annotations(con, spec)
        assert con.execute(
            "SELECT count(*) FROM duckdb_tables() "
            "WHERE table_name IN ('transformed','labels_stage')"
        ).fetchone() == (2,)
        assert con.execute("SELECT count(*) FROM transformed").fetchone() == (1,)


@pytest.mark.parametrize("keys", [["a"], ["a", "b"]])
@pytest.mark.parametrize("bucket_rows", [3, 100])
@pytest.mark.parametrize("repeated", [False, True])
def test_bucketed_duplicates_match_group_by_and_clean_scratch(
    tmp_path, keys, bucket_rows, repeated
):
    from absg_data.ingestion.contract_checks import duplicate_count

    with duckdb.connect() as con:
        con.execute("CREATE TABLE v(a VARCHAR,b BIGINT)")
        con.executemany(
            "INSERT INTO v VALUES (?,?)",
            [
                (None, None),
                (None, None),
                ("x", 1),
                ("x", 1),
                ("x", 2),
                ("y", 2),
                ("z", 3),
                ("a", 4),
                ("b", 5),
                ("c", 6),
            ],
        )
        if not repeated:
            con.execute("CREATE OR REPLACE TABLE v AS SELECT DISTINCT * FROM v")
            if keys == ["a"]:
                con.execute("CREATE OR REPLACE TABLE v AS SELECT a,min(b) AS b FROM v GROUP BY a")
        columns = ",".join(keys)
        expected = con.execute(
            f"SELECT coalesce(sum(n-1),0) FROM (SELECT count(*) AS n "
            f"FROM v GROUP BY {columns} HAVING count(*)>1)"
        ).fetchone()[0]
        assert duplicate_count(con, "v", keys, tmp_path, bucket_rows) == expected
        assert not (tmp_path / "dup").exists()
        assert duplicate_count(con, "v", keys, None, bucket_rows) == expected


def test_duplicate_preflight_stops_before_copy_when_space_is_short(tmp_path, monkeypatch):
    from absg_data.ingestion import contract_checks as checks

    path = tmp_path / "input.parquet"
    with duckdb.connect() as con:
        con.execute(
            f"COPY (SELECT i::VARCHAR AS a FROM range(10) t(i)) "
            f"TO {literal(str(path))} (FORMAT parquet)"
        )
        con.execute(f"CREATE VIEW v AS SELECT * FROM read_parquet({literal(str(path))})")
        usage = shutil.disk_usage(tmp_path)
        monkeypatch.setattr(checks.shutil, "disk_usage", lambda _: usage._replace(free=0))

        class Guard:
            def execute(self, sql, *args):
                assert not sql.startswith("COPY"), "COPY ran before the space gate"
                return con.execute(sql, *args)

        with pytest.raises(ValueError, match="^insufficient_check_space$"):
            checks.duplicate_count(
                Guard(), "v", ["a"], tmp_path / "checks", 3, parquet_paths=[path]
            )
        assert not (tmp_path / "checks/dup").exists()


def test_duplicate_scratch_is_removed_when_partition_query_fails(tmp_path):
    from absg_data.ingestion.contract_checks import duplicate_count

    with duckdb.connect() as con:
        con.execute("CREATE TABLE v AS SELECT i AS a FROM range(10) t(i)")

        class FailRead:
            def execute(self, sql, *args):
                if "hive_partitioning=false" in sql:
                    raise RuntimeError("fixture_read_failure")
                return con.execute(sql, *args)

        with pytest.raises(RuntimeError, match="fixture_read_failure"):
            duplicate_count(FailRead(), "v", ["a"], tmp_path, 3)
        assert not (tmp_path / "dup").exists()


@pytest.mark.parametrize("count", [1, 5, 6, 7, 1000])
def test_cv_frequency_boundaries_match_old_row_number(tmp_path, count):
    from absg_data.jobs.snapshot_checks import _development_cv_boundaries
    from absg_data.research.specifications import ResearchSpec
    from absg_data.research.splitting import half_up

    rng = random.Random(17)
    spec = ResearchSpec(
        mapping={},
        source_manifest={},
        event_contract={},
        policy={},
        label_contract={},
        registry={"sources": {}},
        split_config={"time_format": "relative_seconds"},
    )
    layout = Layout(tmp_path, tmp_path, tmp_path)
    path = tmp_path / "events.parquet"
    with duckdb.connect() as con:
        con.execute("CREATE TABLE events(source_event_time VARCHAR,raw_ref VARCHAR)")
        con.executemany(
            "INSERT INTO events VALUES (?,?)",
            [(str(rng.randrange(1, 20)), f"auth:{i + 1}") for i in range(count)],
        )
        ranks = [max(1, half_up(count, j, 6)) for j in range(1, 6)]
        rows = dict(
            con.execute(
                "SELECT position,ts FROM (SELECT "
                "source_event_time::BIGINT AS ts,row_number() OVER (ORDER BY "
                "source_event_time::BIGINT,split_part(raw_ref,':',2)::BIGINT) "
                "AS position FROM events)"
            ).fetchall()
        )
        con.execute(f"COPY events TO {literal(str(path))} (FORMAT parquet)")
        artifacts = [
            dict(path=path.name, role="standardized", partition="development", records=count)
        ]
        assert _development_cv_boundaries(con, layout, spec, artifacts) == [rows[r] for r in ranks]


@pytest.mark.parametrize("timestamp", [None, "not-a-time"])
def test_cv_rejects_missing_or_invalid_time(tmp_path, timestamp):
    from absg_data.jobs.snapshot_checks import _development_cv_boundaries
    from absg_data.research.specifications import ResearchSpec

    spec = ResearchSpec(
        mapping={},
        source_manifest={},
        event_contract={},
        policy={},
        label_contract={},
        registry={},
        split_config={"time_format": "relative_seconds"},
    )
    path = tmp_path / "events.parquet"
    with duckdb.connect() as con:
        con.execute("CREATE TABLE events(source_event_time VARCHAR)")
        con.execute("INSERT INTO events VALUES (?)", [timestamp])
        con.execute(f"COPY events TO {literal(str(path))} (FORMAT parquet)")
        artifacts = [dict(path=path.name, role="standardized", partition="development", records=1)]
        with pytest.raises(ValueError, match="^cv_time_missing$"):
            _development_cv_boundaries(con, Layout(tmp_path, tmp_path, tmp_path), spec, artifacts)


def test_spill_setting_is_applied_but_not_part_of_plan(tmp_path, monkeypatch):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)
    original = execution._prepare_source
    observed = []

    def inspect(con, *args):
        observed.append(
            con.execute("SELECT current_setting('max_temp_directory_size')").fetchone()[0]
        )
        return original(con, *args)

    monkeypatch.setattr(execution, "_prepare_source", inspect)
    pipeline.ingest(
        root,
        mapping,
        cache=None,
        csv_path=source,
        temp_dir=tmp_path / "scratch",
        require_committed_rule=False,
        run_id="spill",
        max_temp_size="40GB",
    )
    assert observed == ["37.2 GiB"]
    plan = json.loads((root / "data/runs/spill/plan.json").read_text(encoding="utf-8"))
    assert "max_temp_size" not in plan and "max-temp-size" not in plan


def test_snapshot_failure_records_the_innermost_step(tmp_path, monkeypatch, capsys):
    root, mapping, source = fixture_project(tmp_path, monkeypatch)

    def fail(*args, **kwargs):
        with kwargs["step"]("duplicate_check"):
            raise ValueError("fixture_failure")

    monkeypatch.setattr(pipeline, "_snapshot_checks", fail)
    with pytest.raises(ValueError, match="fixture_failure"):
        pipeline.ingest(
            root,
            mapping,
            cache=None,
            csv_path=source,
            temp_dir=tmp_path / "scratch",
            require_committed_rule=False,
            run_id="failed",
        )
    failure = json.loads((root / "data/runs/failed/failure.json").read_text(encoding="utf-8"))
    assert failure["step"] == "duplicate_check"
    logs = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert any(r["event"] == "step_failed" and r["step"] == "duplicate_check" for r in logs)
    assert all("message" not in r for r in logs)
