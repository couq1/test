"""Execute B/C on synthetic published events only, including external output roots."""

import copy
import json
import os
import shutil
import sys
from pathlib import Path

import duckdb
import pytest
from absg_data.eda import results as eda
from absg_data.research.splitting import load_split
from absg_data.storage.files import atomic_json, resource_reference

PROJECT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("external", [False, True])
def test_behavior_and_features_on_synthetic_snapshot(tmp_path, monkeypatch, external):
    for package in ("matplotlib", "scipy", "IPython", "nbformat"):
        pytest.importorskip(package)
    root = tmp_path / "project"
    for relative in (
        "contracts/account_events.odcs.yaml",
        "reports/eda/_template.md",
        "research/protocols/rba.md",
        "research/holdout_rules.md",
        "research/feature_specs/rba.yaml",
        "research/datasets/datasheets/rba.md",
        "research/system_context.md",
        "research/scenarios/catalog.yaml",
        "data/sources/rba.yaml",
        "notebooks/eda/rba/02_behavior.ipynb",
        "notebooks/eda/rba/03_features.ipynb",
    ):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / relative, target)
    outputs = tmp_path / "external-outputs" if external else root / "data"
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(outputs))
    monkeypatch.setenv("ABSG_PREREG_RUN_ID", "synthetic-prereg")
    monkeypatch.setenv("MPLBACKEND", "Agg")
    import matplotlib

    matplotlib.use("Agg", force=True)
    monkeypatch.chdir(root)
    artifact = outputs / "development/rba/snapshots/synthetic/standardized/part.parquet"
    artifact.parent.mkdir(parents=True)
    with duckdb.connect() as con:
        con.execute("""
            CREATE TABLE events AS SELECT
              md5(i::VARCHAR) AS event_id,
              md5((CASE WHEN i<300 THEN 0 ELSE i%100+1 END)::VARCHAR) AS account_key,
              md5((i%7)::VARCHAR) AS network_key,
              CASE WHEN i%2=0 THEN 'US' ELSE 'NO' END AS geo_country,
              CASE WHEN i%2=0 THEN 'success' ELSE 'failure' END AS outcome,
              CASE WHEN i%2=0 THEN 'desktop' ELSE 'mobile' END AS device_type,
              'Browser' AS client_browser, 'OS' AS client_os,
              CASE WHEN i%10=0 THEN NULL ELSE i+1 END::DOUBLE AS round_trip_time_ms,
              (64500+i%2)::BIGINT AS network_asn,
              NULL::VARCHAR AS session_key, 'login' AS action_type,
              'request' AS stage,
              strftime(TIMESTAMP '2020-01-01'+i*INTERVAL 1 SECOND,
                       '%Y-%m-%d %H:%M:%S.%g') AS source_event_time
            FROM range(1260) t(i)
        """)
        con.execute("COPY events TO ? (FORMAT parquet)", [str(artifact)])
    parent_path = outputs / "runs/synthetic/manifest.json"
    parent = {
        "schema_version": "2.0.0",
        "execution_status": "completed",
        "source_id": "rba",
        "run_id": "synthetic",
        "mode": "full",
        "rule_sha256": load_split(root / "research/holdout_rules.md", "rba")["rule_sha256"],
        "artifacts": [
            dict(
                resource_reference(outputs, artifact), partition="development", role="standardized"
            )
        ],
    }
    atomic_json(parent_path, parent)
    atomic_json(
        outputs / "runs/current/rba.json",
        {
            "schema_version": "2.0.0",
            "source_id": "rba",
            "run_id": "synthetic",
            "manifest": "runs/synthetic/manifest.json",
            "manifest_sha256": resource_reference(outputs, parent_path)["sha256"],
        },
    )
    protocol = outputs / "runs/synthetic-prereg/protocol.md"
    protocol.parent.mkdir(parents=True)
    shutil.copy2(root / "research/protocols/rba.md", protocol)
    atomic_json(
        protocol.parent / "manifest.json",
        {
            "schema_version": "2.0.0",
            "parent_snapshot": resource_reference(outputs, parent_path),
            "references": {"protocol": resource_reference(outputs, protocol)},
        },
    )
    monkeypatch.setattr(eda, "_display", lambda *args, **kwargs: None)
    if not external:
        # Run the actual saved notebooks in fresh kernels using this test interpreter.
        # This tests rich output persistence, which exec(code) cannot verify.
        kernels = tmp_path / "jupyter/kernels/python3"
        kernels.mkdir(parents=True)
        (kernels / "kernel.json").write_text(
            json.dumps(
                {
                    "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                    "display_name": "EDA fixture",
                    "language": "python",
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("JUPYTER_PATH", str(kernels.parents[1]))
        monkeypatch.setenv(
            "PYTHONPATH", str(PROJECT / "src") + os.pathsep + os.environ.get("PYTHONPATH", "")
        )
    for name, stage in (("02_behavior", "B"), ("03_features", "C")):
        notebook_path = root / f"notebooks/eda/rba/{name}.ipynb"
        notebook = json.loads(notebook_path.read_text("utf-8"))
        context = {"__name__": "__main__"}
        for index, cell in enumerate(notebook["cells"] if external else []):
            if cell["cell_type"] == "code":
                try:
                    exec(compile("".join(cell["source"]), f"{name}:cell{index}", "exec"), context)
                except RuntimeError as error:
                    # Only synthetic values exist here; expose the cause hidden in production.
                    if error.__context__ is not None:
                        raise error.__context__ from error
                    raise
        if external:
            result = context["RESULT"]
        else:
            eda.execute(notebook_path, timeout=180)
            notebook = json.loads(notebook_path.read_text("utf-8"))
            eda.validate_notebook_outputs(notebook)
            result = json.loads(
                (root / f"reports/eda/rba/results_{stage.lower()}.json").read_text("utf-8")
            )
            embedded = [
                o
                for c in notebook["cells"]
                for o in c.get("outputs", [])
                if "image/png" in o.get("data", {})
            ]
            assert len(embedded) == len(result["artifacts"])
        assert result["run"]["execution_status"] == "completed"
        from absg_data.storage.provenance import package_root

        expected_code = {
            "code/" + p.relative_to(package_root()).as_posix() for p in package_root().rglob("*.py")
        }
        assert {key for key in result["references"] if key.startswith("code/")} == expected_code
        eda.validate(result)
        assert all(i["reason"] != "Chưa thực hiện" for i in result["items"].values())
        assert result["artifacts"]
        assert all((root / a["path"]).is_file() for a in result["artifacts"])
        if stage == "B":
            assert result["items"]["B5.3"]["status"] == "measured"
            assert result["items"]["B6.6"]["status"] == "measured"
            assert any(
                r.get("u_left_given_right") == 1
                for t in result["items"]["B6.2"]["tables"]
                for r in t["rows"]
            )
        else:
            replay = result["items"]["C5"]["tables"][0]["rows"][0]
            assert replay["mismatched_rows"] == 0
            profiles = [
                r
                for t in result["items"]["C2"]["tables"]
                if t["table_id"].startswith("feature_")
                for r in t["rows"]
            ]
            assert any(r["segment"] != "all" for r in profiles)
            assert all(
                type(r["zero_units"]) is int and type(r["distinct_values"]) is int for r in profiles
            )
            for figure in (a for a in result["artifacts"] if a["item_ids"] == ["C2"]):
                segment = figure["series"]["segment"]
                assert segment in figure["scope"]["population"]
                assert figure["scope"]["filter"]
            missing = copy.deepcopy(result)
            removed = next(a for a in missing["artifacts"] if a["item_ids"] == ["C2"])
            missing["artifacts"].remove(removed)
            missing["items"]["C2"]["artifact_ids"].remove(removed["artifact_id"])
            with pytest.raises(
                eda.ResultValidationError, match="incomplete_feature_segment_figures"
            ):
                eda.validate(missing)
            # A direct independent SQL query checks the segment values, not their schema alone.
            feature_manifest = json.loads(
                (outputs / f"runs/{result['run']['run_id']}-features/manifest.json").read_text(
                    "utf-8"
                )
            )
            feature_path = outputs / feature_manifest["artifact"]["path"]
            with duckdb.connect() as check:
                check.read_parquet(str(feature_path)).create_view("f")
                check.read_parquet(str(artifact)).create_view("e")
                check.execute(
                    "CREATE VIEW v AS SELECT f.*,e.* EXCLUDE(event_id) "
                    "FROM f JOIN e USING(event_id)"
                )
                for profile in profiles:
                    column = '"' + profile["feature"] + '"'
                    field, _, token = profile["segment"].partition("=")
                    condition = "true" if profile["segment"] == "all" else '"' + field + '"=?'
                    expected = check.execute(
                        f"SELECT count({column}),count(DISTINCT {column}),"
                        f"count(*) FILTER (WHERE {column}=0),quantile_disc({column},.5),"
                        f"quantile_disc({column},.9),quantile_disc({column},.99),"
                        f"max({column}) FROM v WHERE {condition}",
                        [] if condition == "true" else [token],
                    ).fetchone()
                    assert (
                        tuple(
                            profile[k]
                            for k in (
                                "observed_count",
                                "distinct_values",
                                "zero_units",
                                "p50",
                                "p90",
                                "p99",
                                "maximum",
                            )
                        )
                        == expected
                    )
