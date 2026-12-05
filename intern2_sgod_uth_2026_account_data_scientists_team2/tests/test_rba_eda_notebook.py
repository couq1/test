"""Regression checks for the inline RBA EDA notebook; no source dataset is required."""

import copy
import csv
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "notebooks/eda/rba/01_structure_quality.ipynb"


def notebook_cells():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    return ["".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"]


@pytest.mark.parametrize(
    ("sample_rows", "missing_count", "ato_count", "expected"),
    [
        (0, 1526, 87, "pass"),
        (0, 1525, 87, "deviation"),
        (0, 1526, 86, "pass"),
        (1000, 1526, 87, "not_measured"),
    ],
)
def test_notebook_end_to_end(
    tmp_path, monkeypatch, sample_rows, missing_count, ato_count, expected
):
    """Execute every code cell on a controlled CSV, including the JSON validator."""
    for package in ("duckdb", "IPython", "matplotlib", "nbformat", "yaml"):
        pytest.importorskip(package)
    import nbformat
    import yaml
    from absg_data.eda import results as eda

    cells = notebook_cells()
    project = tmp_path / "p"
    for relative in (
        "reports/eda/_template.md",
        "research/datasets/datasheets/rba.md",
        "research/holdout_rules.md",
        "contracts/label_registry.yaml",
        "notebooks/eda/rba/01_structure_quality.ipynb",
        "src/absg_data/eda/results.py",
        "src/absg_data/research/splitting.py",
    ):
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
    nbformat.validate(nbformat.read(NOTEBOOK, as_version=4))
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("ABSG_EDA_SAMPLE_ROWS", str(sample_rows))
    monkeypatch.setenv("ABSG_DUCKDB_THREADS", "1")
    monkeypatch.setenv("ABSG_DUCKDB_MEMORY", "512MB")
    monkeypatch.setenv("MPLBACKEND", "Agg")
    # Environment changes alone do not switch pyplot if another test already imported it.
    import matplotlib

    matplotlib.use("Agg", force=True)
    context = {"__name__": "__main__"}
    exec(compile(cells[0], str(NOTEBOOK), "exec"), context)
    source = project / "data/landing/rba/rba-dataset/rba-dataset.csv"
    source.parent.mkdir(parents=True)
    # Test both agreement and disagreement with the published ATO count.
    with source.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(context["COLS"])
        for i in range(1600):
            writer.writerow(
                [
                    i,
                    f"2020-02-01 00:{i // 60:02}:{i % 60:02}.001",
                    f"user{i % 100}",
                    1 + i % 200,
                    "192.0.2.1",
                    "NO",
                    "region",
                    "city",
                    1000 + i % 100,
                    "agent",
                    "browser",
                    "os",
                    "" if i < missing_count else "desktop",
                    "True",
                    "False",
                    "True" if i >= 1600 - ato_count else "False",
                ]
            )
    manifest = yaml.safe_load((ROOT / "data/sources/rba.yaml").read_text(encoding="utf-8"))
    manifest["resources"][0].update(
        size_bytes=source.stat().st_size,
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    )
    manifest_path = project / "data/sources/rba.yaml"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    context.update(
        ROOT=project,
        NOTEBOOK_PATH=project / "notebooks/eda/rba/01_structure_quality.ipynb",
        display=lambda *args: None,
    )
    for index, cell in enumerate(cells[1:], start=1):
        exec(compile(cell, f"{NOTEBOOK}:code_cell_{index}", "exec"), context)
    result = json.loads(context["RESULTS_PATH"].read_text(encoding="utf-8"))
    assert result["run"]["execution_status"] == "completed"
    assert result["run"]["mode"] == ("sample" if sample_rows else "full")
    assert eda.validate(result)
    assert len(result["items"]) == 44
    figures = {a["artifact_id"] for a in result["artifacts"] if a["kind"] == "figure"}
    assert figures == {
        "fig_A2_3_category_tokens",
        "fig_A2_6_distribution_round_trip_time_ms",
        "fig_A3_6_records_per_account_ccdf",
        "fig_A4_1_missing_rate",
        "fig_A4_2_missing_patterns",
        "fig_A7_1_daily_volume",
        "fig_A7_3_monthly_missingness",
    }
    assert all(
        (project / a["path"]).is_file() for a in result["artifacts"] if a["kind"] == "figure"
    )
    cut = result["items"]["A3.6"]["tables"][
        next(
            i
            for i, t in enumerate(result["items"]["A3.6"]["tables"])
            if t["table_id"] == "time_cut"
        )
    ]["rows"][0]
    if sample_rows:
        assert cut["status"] == "not_measured"  # The first rows carry no positive label.
    else:
        # Registered rule: k = half_up(0.7 * N_r) over positive labels, T at that label.
        assert (cut["positive_count"], cut["k"]) == (ato_count, (14 * ato_count + 10) // 20)
    assert result["items"]["A7.6"]["status"] == "not_measured"  # One monthly block only.
    a4 = next(
        r for r in result["items"]["A4.1"]["tables"][0]["rows"] if r["field"] == "Device Type"
    )
    assert a4["documented_missing_count"] == 1526
    assert a4["status"] == expected
    index_row = next(
        t["rows"][0] for t in result["items"]["A2.3"]["tables"] if t["table_id"] == "numeric_index"
    )
    assert (index_row["min"], index_row["p50"], index_row["max"]) == (
        (0, 499, 999) if sample_rows else (0, 799, 1599)
    )
    a8_tables = {t["table_id"]: t for t in result["items"]["A8"]["tables"]}
    assert len(a8_tables["survey_checks"]["rows"]) == 4
    assert a8_tables["survey_ato"]["rows"][0]["status"] == (
        "not_measured" if sample_rows else "pass" if ato_count == 87 else "deviation"
    )
    flags = {flag["flag_id"]: flag for flag in result["flags"]}
    assert len(flags) == len(result["flags"])
    a8_flags = {key for key in flags if key.startswith("A8.")}
    assert a8_flags == (
        {"A8.published_ato_count"} if not sample_rows and ato_count != 87 else set()
    )
    if a8_flags:
        assert flags["A8.published_ato_count"]["table_refs"] == [
            {"item_id": "A8", "table_id": "survey_ato"},
            {"item_id": "A8", "table_id": "survey_checks"},
        ]
    if not sample_rows:
        assert "A1.4.readme_login_count" in flags
        assert {"item_id": "A8", "table_id": "survey_checks"} in (
            flags["A1.4.readme_login_count"]["table_refs"]
        )
    missing_flag = "A4.1.published_device_type_missing_count"
    assert (missing_flag in flags) == (expected == "deviation")
    if missing_flag in flags:
        assert flags[missing_flag]["count"] == flags[missing_flag]["denominator"] == 1
        assert {"item_id": "A8", "table_id": "survey_checks"} in flags[missing_flag]["table_refs"]
    # A borrowed result must not claim a status inconsistent with its source.
    broken = copy.deepcopy(result)
    ref = broken["items"]["A8"]["tables"][-1]["rows"][0]
    ref["status"] = "pass" if ref["status"] != "pass" else "not_measured"
    item = broken["items"]["A8"]
    item["status"], item["reason"] = eda.summarize_rows(
        [r for t in item["tables"] for r in t["rows"]]
    )
    with pytest.raises((AssertionError, ValueError)):
        eda.validate(broken)
