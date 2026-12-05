"""Run LANL notebook measurements on synthetic sources; never read real landing data."""

import csv
import gzip
import hashlib
import json
import shutil
from pathlib import Path

import duckdb
import pytest
import yaml
from absg_data.eda import results as eda
from absg_data.infrastructure.database import literal
from absg_data.jobs.ingest import ingest
from absg_data.research.preparation import curate, freeze
from absg_data.storage.files import sha256

PROJECT = Path(__file__).resolve().parents[1]
PRIVATE = "PRIVATE-LANL-USER-"


@pytest.fixture
def project(tmp_path, monkeypatch):
    for package in ["matplotlib", "scipy", "IPython", "nbformat"]:
        pytest.importorskip(package)
    import matplotlib

    matplotlib.use("Agg", force=True)
    root = tmp_path / "project"
    shutil.copytree(PROJECT / "contracts", root / "contracts")
    for relative in [
        "pyproject.toml",
        "reports/eda/_template.md",
        "research/holdout_rules.md",
        "research/datasets/datasheets/lanl_cyber1.md",
        "research/protocols/lanl_cyber1.md",
        "research/feature_specs/lanl_cyber1.yaml",
        "data/sources/lanl_cyber1.yaml",
        "mappings/lanl_cyber1/auth.yaml",
        *[
            f"notebooks/eda/lanl_cyber1/{name}.ipynb"
            for name in ["01_structure_quality", "02_behavior", "03_features"]
        ],
    ]:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / relative, target)
    manifest = yaml.safe_load((root / "data/sources/lanl_cyber1.yaml").read_text("utf-8"))
    auth = []
    orientations = ["LogOn", "TGT", "TGS", "AuthMap", "LogOff", "ScreenLock", "ScreenUnlock"]
    for i in range(1260):
        user = PRIVATE + str(0 if i < 300 else i % 80 + 1) + "@D1"
        auth.append(
            [
                str(1 + 1800 * i),
                user,
                user,
                "PRIVATE-SOURCE-" + str(i % 4),
                "PRIVATE-TARGET-" + str(i % 7),
                "?" if i % 7 == 0 else "NTLM" if i % 3 == 0 else "Kerberos",
                "Network" if i % 2 else "Interactive",
                orientations[i % 7],
                "Fail" if i % 9 == 0 else "Success",
            ]
        )
    data = {
        "auth": auth,
        "redteam": [
            [auth[i][0], auth[i][1], auth[i][3], auth[i][4]] for i in [1000, 1100, 1200, 1250, 1259]
        ],
        "proc": [
            [
                str(1 + 1800 * i),
                auth[i][1],
                auth[i][3],
                "PRIVATE-PROCESS-1",
                "Start" if i % 2 else "End",
            ]
            for i in range(0, 1260, 10)
        ],
        "dns": [[str(1 + 1800 * i), auth[i][3], auth[i][4]] for i in range(0, 1260, 20)],
        "flows": [
            [
                str(1 + 1800 * i),
                str(i % 5),
                auth[i][3],
                "P123",
                auth[i][4],
                "443",
                "6",
                str(i + 1),
                str((i + 1) * 100),
            ]
            for i in range(0, 1260, 10)
        ],
    }
    for resource in manifest["resources"]:
        path = root / "data" / resource["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows(data[resource["resource"]])
        resource.update(
            size_bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest()
        )
    (root / "data/sources/lanl_cyber1.yaml").write_text(yaml.safe_dump(manifest), "utf-8")
    monkeypatch.chdir(root)
    monkeypatch.setenv("ABSG_INPUT_ROOT", str(root / "data"))
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(root / "data"))
    monkeypatch.setenv("ABSG_DUCKDB_TEMP", str(tmp_path / "scratch"))
    monkeypatch.setenv("ABSG_DUCKDB_MEMORY", "512MB")
    monkeypatch.setenv("ABSG_DUCKDB_THREADS", "1")
    monkeypatch.setenv("ABSG_EDA_SAMPLE_ROWS", "0")
    monkeypatch.setenv("PSEUDONYM_KEY_VERSION", "K9")
    monkeypatch.setenv("PSEUDONYM_HMAC_KEY_K9", "01" * 32)
    monkeypatch.setenv("ABSG_PREREG_RUN_ID", "fixture-prereg")
    monkeypatch.setenv("PYTHONPATH", str(PROJECT / "src"))
    monkeypatch.setattr(eda, "_display", lambda *args, **kwargs: None)
    from IPython import display

    monkeypatch.setattr(display, "display", lambda *args, **kwargs: None)
    return root, data, manifest


def execute_cells(root, name):
    path = root / f"notebooks/eda/lanl_cyber1/{name}.ipynb"
    notebook = json.loads(path.read_text("utf-8"))
    context = {"__name__": "__main__"}
    try:
        for i, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] == "code":
                exec(compile("".join(cell["source"]), f"{name}:cell{i}", "exec"), context)
    except RuntimeError as error:
        if error.__context__:
            raise error.__context__ from error
        raise
    finally:
        if "con" in context:
            context["con"].close()
        if "WORK" in context and context["WORK"].is_dir():
            shutil.rmtree(context["WORK"])
    return context


def publish(root, tmp_path):
    ingest(
        root,
        root / "mappings/lanl_cyber1/auth.yaml",
        cache=None,
        temp_dir=tmp_path / "ingest-scratch",
        run_id="fixture-auth",
        require_committed_rule=False,
    )
    curate(root, "lanl_cyber1", "fixture-curated", tmp_path / "curate-scratch")
    audit = root / "reports/fixture-audit.md"
    audit.write_text("Synthetic LANL auth audit; no holdout behavioral analysis.\n", "utf-8")
    freeze(
        root,
        "lanl_cyber1",
        "fixture-curated",
        "fixture-prereg",
        protocol_path=Path("research/protocols/lanl_cyber1.md"),
        audit_path=Path("reports/fixture-audit.md"),
    )


def assert_result(root, context, stage):
    from absg_data.storage.provenance import package_root

    result = context["RESULT"]
    assert result["run"]["execution_status"] == "completed"
    eda.validate(result, root=root)
    assert not any(i["reason"] == "Chưa thực hiện" for i in result["items"].values())
    assert result["stage"] == stage
    payload = json.dumps(result)
    assert PRIVATE not in payload
    assert "PRIVATE-PROCESS" not in payload
    assert "PRIVATE-SOURCE" not in payload
    assert "PRIVATE-TARGET" not in payload
    assert result["artifacts"]
    assert all((root / a["path"]).is_file() for a in result["artifacts"])
    expected_code = {
        "code/" + p.relative_to(package_root()).as_posix() for p in package_root().rglob("*.py")
    }
    assert {key for key in result["references"] if key.startswith("code/")} == expected_code
    for key in expected_code:
        assert (root / result["references"][key]["path"]).read_bytes() == (
            package_root() / key.removeprefix("code/")
        ).read_bytes()
    return result


def execute_kernel(root, name, stage):
    path = root / f"notebooks/eda/lanl_cyber1/{name}.ipynb"
    eda.execute(path, timeout=180)
    notebook = json.loads(path.read_text("utf-8"))
    eda.validate_notebook_outputs(notebook)
    assert PRIVATE not in json.dumps(notebook)
    result = json.loads(
        (root / f"reports/eda/lanl_cyber1/results_{stage.lower()}.json").read_text("utf-8")
    )
    return {"RESULT": result}


def test_whole_synthetic_source_and_auth_development_pipeline(project, tmp_path, monkeypatch):
    root, data, _ = project
    # Exercise portable roots as well as real fresh Jupyter kernels, without touching real data.
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    shutil.copytree(root / "data", inputs)
    monkeypatch.setenv("ABSG_INPUT_ROOT", str(inputs))
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(outputs))
    a = execute_kernel(root, "01_structure_quality", "A")
    ar = assert_result(root, a, "A")
    assert len(ar["items"]) == 44
    inventory = ar["items"]["A1.1"]["tables"][0]["rows"]
    assert {r["resource"]: r["records"] for r in inventory} == {k: len(v) for k, v in data.items()}
    matched = ar["items"]["A3.5"]["tables"][0]["rows"]
    assert all(r["matched_unique"] == 5 for r in matched)
    split = ar["items"]["A3.6"]["tables"][0]["rows"][0]
    assert split["cutoff_second"] == int(data["auth"][1250][0])
    assert all(r["path_base"] == "input_root" for r in ar["resources"])
    # Missingness over 7-day relative blocks, as template A7.3 defines for relative time.
    assert ar["items"]["A7.3"]["status"] == "pass"
    assert "fig_A7_3_monthly_missingness" in ar["items"]["A7.3"]["artifact_ids"]
    # Coverage and structure stability are measured on the four data files, not on labels.
    daily = next(t for t in ar["items"]["A7.1"]["tables"] if t["table_id"] == "daily_gaps")
    assert {r["resource"] for r in daily["rows"]} == {"auth", "proc", "flows", "dns"}
    # The protocol number is a code: excluded from numeric distributions with a reason.
    exclusions = next(
        t for t in ar["items"]["A2.6"]["tables"] if t["table_id"] == "numeric_exclusions"
    )
    assert [(r["resource"], r["field"], r["status"]) for r in exclusions["rows"]] == [
        ("flows", "protocol", "not_applicable")
    ]
    publish(root, tmp_path)
    b = execute_kernel(root, "02_behavior", "B")
    br = assert_result(root, b, "B")
    assert br["items"]["B6.4"]["status"] == "not_measured"
    assert len(br["items"]) == 24
    assert all(r["role"] == "standardized_development" for r in br["resources"])
    c = execute_kernel(root, "03_features", "C")
    cr = assert_result(root, c, "C")
    replay = cr["items"]["C5"]["tables"][0]["rows"][0]
    assert replay["checked_rows"] == 1000
    assert replay["mismatched_rows"] == 0
    manifest = json.loads((root / cr["references"]["feature_manifest"]["path"]).read_text("utf-8"))
    assert (outputs / "runs" / manifest["run_id"] / "manifest.json").is_file()
    rows = [
        r
        for t in cr["items"]["C2"]["tables"]
        if t["table_id"].startswith("feature_")
        for r in t["rows"]
    ]
    assert any(r["segment"] != "all" for r in rows)
    assert all(type(r["zero_units"]) is int for r in rows)


def test_sample_has_no_official_split_and_preserves_existing_cache(project, monkeypatch):
    root, _, _ = project
    full = execute_cells(root, "01_structure_quality")
    # Simulate the existing published project's legacy column names and verify view reuse.
    with duckdb.connect() as con:
        for name, spec in full["SPECS"].items():
            source = full["CACHE_PATHS"][name]
            legacy = source.parent / f"{name}.parquet"
            aliases = ",".join(
                f'"{canonical}" AS "{old}"'
                for canonical, old in zip(spec["columns"], spec["legacy"], strict=True)
            )
            con.execute(
                f"COPY (SELECT rn,{aliases},t FROM read_parquet({literal(str(source))})) "
                f"TO {literal(str(legacy))} (FORMAT parquet)"
            )
            shutil.copy2(source.with_suffix(".meta.json"), legacy.with_suffix(".meta.json"))
    caches = {p: sha256(p) for p in (root / "data/cache/lanl_cyber1").glob("*") if p.is_file()}
    reused = execute_cells(root, "01_structure_quality")
    assert all(p.name == f"{name}.parquet" for name, p in reused["CACHE_PATHS"].items())
    assert all(sha256(path) == digest for path, digest in caches.items())
    monkeypatch.setenv("ABSG_EDA_SAMPLE_ROWS", "100")
    sample = execute_cells(root, "01_structure_quality")
    assert sample["RESULT"]["run"]["mode"] == "sample"
    assert sample["RESULT"]["items"]["A3.6"]["status"] == "not_measured"
    assert all(sha256(path) == digest for path, digest in caches.items())
    assert (root / "reports/eda/lanl_cyber1/results_a.json").is_file()
    assert (root / "reports/eda/lanl_cyber1/results_a.sample.json").is_file()


def measurement_setup(name, item):
    """Extract the SQL actually used in a notebook, stopping before its result presentation."""
    notebook = json.loads((PROJECT / f"notebooks/eda/lanl_cyber1/{name}.ipynb").read_text("utf-8"))
    marker = f'with BOOK.measure("{item}"):'
    source = next("".join(c["source"]) for c in notebook["cells"] if marker in "".join(c["source"]))
    return source.split(marker)[0]


def test_lifo_sessions_nested_unclosed_and_orphaned():
    with duckdb.connect() as con:
        con.execute(
            "CREATE TABLE events(account_key VARCHAR,target_device_key VARCHAR,_ts BIGINT,"
            "_ordinal BIGINT,_position BIGINT,action_type VARCHAR,outcome VARCHAR)"
        )
        actions = [
            "logout",
            "login",
            "authentication_other",
            "login",
            "authentication_other",
            "logout",
            "authentication_other",
            "logout",
            "authentication_other",
            "login",
        ]
        con.executemany(
            "INSERT INTO events VALUES ('account','device',?,?,?,?, 'success')",
            [(i + 1, i, i, action) for i, action in enumerate(actions)],
        )
        exec(measurement_setup("02_behavior", "B3.1"), {"con": con})
        assert con.execute(
            "SELECT opening_position,event_count,closing_time,duration_seconds "
            "FROM inferred_sessions ORDER BY 1"
        ).fetchall() == [(1, 4, 8, 6), (3, 3, 6, 2), (9, 1, None, None)]
        assert con.execute("SELECT _position FROM session_assignments ORDER BY 1").fetchall() == [
            (i,) for i in [1, 2, 3, 4, 5, 6, 7, 9]
        ]


def test_one_day_windows_keep_boundary_and_exclude_ties():
    from absg_data.infrastructure.database import ident

    with duckdb.connect() as con:
        con.execute(
            "CREATE TABLE events(event_id VARCHAR,account_key VARCHAR,_ts BIGINT,"
            "device_key VARCHAR,target_device_key VARCHAR,target_account_key VARCHAR)"
        )
        con.executemany(
            "INSERT INTO events VALUES (?, 'account', ?, ?, ?, 'target')",
            [
                (str(i), t, d, d)
                for i, (t, d) in enumerate([(0, "d1"), (86400, "d2"), (86400, "d3"), (86401, "d1")])
            ],
        )
        con.execute(
            "CREATE TABLE event_gaps AS SELECT event_id,NULL::BIGINT AS gap_seconds FROM events"
        )
        context = {
            "con": con,
            "ident": ident,
            "DAY": 86400,
            "CONTEXT_FIELDS": ["device_key", "target_device_key", "target_account_key"],
        }
        exec(measurement_setup("02_behavior", "B2"), context)
        assert con.execute(
            "SELECT prior_events,device_key_distinct_1d,device_key_distinct_7d,device_key_new "
            "FROM context_values ORDER BY event_id"
        ).fetchall() == [(0, 0, 0, 1), (1, 1, 1, 1), (1, 1, 1, 1), (3, 2, 3, 0)]
