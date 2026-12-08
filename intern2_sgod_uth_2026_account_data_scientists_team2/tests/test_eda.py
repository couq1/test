"""EDA results bookkeeping: statuses, flags, references, figures and validation."""

import json
import math

import pytest
from absg_data.eda import results as eda

TEMPLATE = """# Template
**A1.1. Danh mục file.** text
**A1.2. Checksum.** text
## A8. Đối chiếu với datasheet
"""
ITEMS = ["A1.1", "A1.2", "A8"]


@pytest.fixture
def run(tmp_path, monkeypatch):
    shown: list[tuple[dict, dict | None]] = []
    monkeypatch.setattr(eda, "_display", lambda data, metadata=None: shown.append((data, metadata)))
    template = tmp_path / "template.md"
    template.write_text(TEMPLATE, encoding="utf-8")
    result = eda.Run(
        root=tmp_path,
        source_id="demo",
        stage="A",
        item_ids=ITEMS,
        population="Mọi bản ghi",
        resources=[{"resource_id": "log", "role": "source_log", "path": "log.csv"}],
        references={"template": template},
        basis=lambda item_id: [{"ref_id": "template", "section": item_id}],
        libraries={},
    )
    result.shown = shown
    return result


def checks(*violations):
    return [eda.check_row(f"rule_{i}", v, 10, "Vi phạm quy tắc.") for i, v in enumerate(violations)]


def test_complete_run_derives_statuses_flags_and_overview(run):
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(0, 3))
    with run.measure("A1.2"):
        run.skip("not_applicable", "Manifest không có checksum.")
    with run.measure("A8"):
        run.emit(
            "survey",
            "Đối chiếu",
            [eda.text("source_item_id", "Mục"), eda.text("source_table_id", "Bảng")],
            [run.reference_row("A1.1", "inventory")],
        )
    run.finish()
    saved = json.loads(run.results_path.read_text(encoding="utf-8"))
    assert saved["run"]["execution_status"] == "completed"
    assert {k: v["status"] for k, v in saved["items"].items()} == {
        "A1.1": "deviation",
        "A1.2": "not_applicable",
        "A8": "deviation",
    }
    (flag,) = saved["flags"]
    assert flag["flag_id"] == "A1.1.rule_1" and flag["count"] == 3 and flag["denominator"] == 10
    assert {"item_id": "A8", "table_id": "survey"} in flag["table_refs"]
    assert eda.validate(saved) == 2
    assert any("Tổng quan lần chạy" in data.get("text/html", "") for data, _ in run.shown)
    # The completion marker lets a saved notebook be checked for every announced figure.
    data, metadata = run.shown[-1]
    assert data == {"text/plain": f"EDA {run.run_id}: completed"}
    assert metadata == {"absg_eda": {"kind": "completion", "run_id": run.run_id, "figure_ids": []}}


def test_rerunning_an_item_replaces_its_tables_and_flags(run):
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(2))
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(0))
    assert run.results["items"]["A1.1"]["status"] == "pass"
    assert run.results["flags"] == []


def test_failed_measurement_records_only_a_safe_error(run):
    with pytest.raises(RuntimeError, match="A1.1"), run.measure("A1.1"):
        raise ValueError("secret-source-value")
    saved = run.results_path.read_text(encoding="utf-8")
    assert "secret-source-value" not in saved
    assert json.loads(saved)["run"]["execution_status"] == "failed"
    with pytest.raises(RuntimeError, match="Restart"), run.measure("A1.2"):
        pass


def test_item_without_result_or_reason_cannot_pass(run):
    with pytest.raises(RuntimeError), run.measure("A1.1"):
        pass


def test_finish_refuses_items_that_were_never_processed(run):
    with pytest.raises(RuntimeError, match="JSON"):
        run.finish()
    assert run.results["run"]["execution_status"] == "failed"


def test_finish_refuses_inconsistent_results(run):
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(1))
    run.results["flags"].clear()
    with pytest.raises(RuntimeError, match="JSON"):
        run.finish()
    assert (
        json.loads(run.results_path.read_text(encoding="utf-8"))["run"]["execution_status"]
        == "failed"
    )


def test_percent_columns_must_match_their_numerator_and_denominator(run):
    columns = [
        eda.column("missing", "Thiếu", denominator="total"),
        eda.column("total", "Tổng"),
        eda.column("rate", "Tỷ lệ", "number", "percent", denominator="total", numerator="missing"),
    ]
    with run.measure("A1.1"):
        run.emit("missing", "Thiếu", columns, [eda.row(missing=1, total=4, rate=30.0)])
    with pytest.raises(eda.ResultValidationError):
        eda.validate(run.results)


def test_percent_columns_require_numerator_metadata(run):
    columns = [
        eda.column("missing", "Thiếu", denominator="total"),
        eda.column("total", "Tổng"),
        eda.column("rate", "Tỷ lệ", "number", "percent", denominator="total"),
    ]
    with run.measure("A1.1"):
        run.emit("missing", "Thiếu", columns, [eda.row(missing=1, total=4, rate=25.0)])
    with pytest.raises(eda.ResultValidationError, match="invalid_eda_result"):
        eda.validate(run.results)


def test_previous_results_are_archived_before_a_new_run(run, tmp_path):
    first = run.run_id
    second = eda.Run(
        root=tmp_path,
        source_id="demo",
        stage="A",
        item_ids=ITEMS,
        population="Mọi bản ghi",
        resources=[],
        references={"template": tmp_path / "template.md"},
        basis=lambda item_id: [],
        libraries={},
    )
    assert second.run_id != first
    assert (tmp_path / f"reports/eda/demo/runs/{first}/results_a.json").is_file()


def test_figure_is_saved_registered_and_displayed(run):
    pytest.importorskip("matplotlib")
    pytest.importorskip("IPython")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    eda.apply_theme()
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(0))
        fig, ax = plt.subplots()
        ax.plot([1, 2], [3, 4])
        run.figure("daily_volume", fig, "Mọi bản ghi")
        with pytest.raises(ValueError, match="ascii"):
            run.figure("Khối lượng", fig, "Mọi bản ghi")
    (artifact,) = run.results["artifacts"]
    assert artifact["artifact_id"] == "fig_A1_1_daily_volume"
    assert (run.root / artifact["path"]).is_file()
    assert run.results["items"]["A1.1"]["artifact_ids"] == [artifact["artifact_id"]]


def test_missing_required_figure_cannot_mark_a_measurement_complete(run):
    run.results["run"]["requirements"] = {"A1.1": {"figure_roles": ["account_volume"]}}
    with pytest.raises(RuntimeError, match="A1.1"), run.measure("A1.1"):
        run.emit("inventory", "Counts", list(eda.CHECK_COLUMNS), checks(0))
    assert run.results["run"]["execution_status"] == "failed"


def test_explicit_table_schema_does_not_fill_missing_values(run):
    from absg_data.eda import tables as eda_tables

    with (
        pytest.raises(RuntimeError, match="A1.1"),
        eda_tables.record(
            run,
            "A1.1",
            "Counts",
            [{"accounts": 1}, {"events": 2}],
            status="pass",
            pending_flags=[],
            value_units={},
            observation_units={},
        ),
    ):
        pass
    assert run.results["items"]["A1.1"]["tables"] == []
    assert run.results["run"]["execution_status"] == "failed"


def test_all_null_numeric_columns_keep_declared_type_and_unit():
    from absg_data.eda import tables as eda_tables

    columns = eda_tables.table_columns(
        ["p50", "observed_count"], unit="account", value_unit="event_per_account"
    )
    assert columns[0]["type"] == "number" and columns[0]["unit"] == "event_per_account"
    assert columns[1]["type"] == "integer" and columns[1]["unit"] == "account"


@pytest.mark.parametrize("values", [[], [None, None], [3, 3, 3], [0, 1, 10, 10000]])
def test_distribution_empty_constant_and_long_tail(values):
    import duckdb
    from absg_data.eda import plots as eda_plots

    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt

    with duckdb.connect() as con:
        con.execute("CREATE TABLE v(x DOUBLE)")
        if values:
            con.executemany("INSERT INTO v VALUES (?)", [(v,) for v in values])
        data = eda.distribution_tables(con, "v", "x")
        assert sum(r["count"] for r in data["histogram"]) == data["n"]
        assert not data["n"] or data["ecdf"][-1]["cumulative_fraction"] == 1
        fig = eda_plots.distribution(data, "Synthetic", "x", "observations")
        assert fig.axes[1].yaxis.get_major_formatter()(0.5) == "50%"
        plt.close(fig)


def test_lorenz_80_percent_marker_uses_the_exact_top_group():
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from absg_data.eda import plots as eda_plots

    # Four accounts contribute 1,1,2,16 events: top one reaches exactly 80%.
    summary = {
        "accounts": 4,
        "events": 20,
        "accounts_for_80pct": 1,
        "events_for_80pct": 16,
        "gini": 0.575,
    }
    points = [{"accounts": i, "events": n} for i, n in [(1, 1), (2, 2), (3, 4), (4, 20)]]
    fig = eda_plots.lorenz(points, summary)
    assert tuple(fig.axes[0].collections[0].get_offsets()[0]) == pytest.approx((0.75, 0.2))
    plt.close(fig)


@pytest.mark.parametrize("values", [[0, 1, 2, 1000000], [-1000000, -1, 0, 1, 1000000]])
def test_nonpositive_long_tail_uses_the_actual_symlog_display_transform(values):
    pytest.importorskip("matplotlib")
    import duckdb
    import numpy as np
    from matplotlib.scale import SymmetricalLogTransform

    with duckdb.connect() as con:
        con.execute("CREATE TABLE v(x DOUBLE)")
        con.executemany("INSERT INTO v VALUES (?)", [(v,) for v in values])
        data = eda.distribution_tables(con, "v", "x", max_bins=7)
    assert data["scale"] == "symlog" and data["linthresh"] == 1
    assert sum(r["count"] for r in data["histogram"]) == len(values)
    assert data["ecdf"][0]["value"] == min(values) and data["ecdf"][-1]["value"] == max(values)
    edges = np.array([data["histogram"][0]["lower"], *[r["upper"] for r in data["histogram"]]])
    displayed = SymmetricalLogTransform(10, data["linthresh"], 1).transform(edges)
    assert np.diff(displayed) == pytest.approx(
        np.repeat((displayed[-1] - displayed[0]) / (len(edges) - 1), len(edges) - 1)
    )


def test_saved_notebook_rejects_missing_rich_output():
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "source": ["pass"],
                "execution_count": 1,
                "outputs": [
                    {
                        "output_type": "display_data",
                        "data": {"text/plain": "completed"},
                        "metadata": {
                            "absg_eda": {
                                "kind": "completion",
                                "run_id": "r",
                                "figure_ids": ["fig_x"],
                            }
                        },
                    }
                ],
            }
        ]
    }
    with pytest.raises(eda.ResultValidationError, match="incomplete_inline_figures"):
        eda.validate_notebook_outputs(notebook)


def test_numeric_helpers():
    assert eda.ccdf([(1, 2), (10, 1), (5, 1)]) == ([1, 5, 10], [1.0, 0.5, 0.25])
    assert eda.freedman_diaconis_width(1, 3, 8) == pytest.approx(2.0)
    assert eda.freedman_diaconis_width(2, 2, 100) is None
    assert eda.needs_log_scale(1, 5_000) and eda.needs_log_scale(1, 2, skewness=-3)
    assert not eda.needs_log_scale(0, 10, skewness=1)


@pytest.mark.parametrize("stage", ["B", "C"])
def test_descriptive_stages_use_measured_not_pass(tmp_path, monkeypatch, stage):
    monkeypatch.setattr(eda, "_display", lambda data, metadata=None: None)
    template = tmp_path / "template.md"
    template.write_text(f"## {stage}0. Input\n", encoding="utf-8")
    run = eda.Run(
        root=tmp_path,
        source_id="demo",
        stage=stage,
        item_ids=[stage + "0"],
        population="synthetic",
        resources=[],
        references={"template": template},
        basis=lambda item: [],
        libraries={},
    )
    with run.measure(stage + "0"):
        run.emit("counts", "Counts", [eda.column("n", "n")], [eda.row("measured", n=3)])
    run.finish()
    assert run.results["items"][stage + "0"]["status"] == "measured"
    run.results["items"][stage + "0"]["tables"][0]["rows"][0]["status"] = "pass"
    with pytest.raises(eda.ResultValidationError):
        eda.validate(run.results)


def test_ecdf_values_are_exact_and_independent_of_histogram_bins():
    import duckdb

    with duckdb.connect() as con:
        con.execute("CREATE TABLE v AS SELECT unnest([0.0,0.0,1.0,2.0,100.0]) AS x")
        fine = eda.distribution_tables(con, "v", "x", max_bins=200)
        coarse = eda.distribution_tables(con, "v", "x", max_bins=1)
        assert fine["ecdf"] == coarse["ecdf"]
        assert [(r["value"], r["cumulative_fraction"]) for r in fine["ecdf"]] == [
            (0.0, 0.4),
            (1.0, 0.6),
            (2.0, 0.8),
            (100.0, 1.0),
        ]
        assert sum(r["count"] for r in fine["histogram"]) == 5


def test_psi_and_wilson_closed_forms():
    assert eda.psi({"a": 5, "b": 5}, {"a": 5, "b": 5}) == 0
    # Two bins, half-count smoothing: a = (1.5/3, 1.5/3), b = (2.5/3, 0.5/3).
    expected = (2.5 / 3 - 0.5) * math.log((2.5 / 3) / 0.5) + (0.5 / 3 - 0.5) * math.log(
        (0.5 / 3) / 0.5
    )
    assert eda.psi({"a": 1, "b": 1}, {"a": 2}) == pytest.approx(expected)
    assert eda.psi_class(0.05) == "stable" and eda.psi_class(0.3) == "large_shift"
    with pytest.raises(ValueError):
        eda.psi({}, {"a": 1})
    assert eda.wilson_half_width(100) == pytest.approx(0.09617, rel=1e-3)
    assert eda.wilson_half_width(0) is None


def test_reference_chain_reuses_the_original_flag_and_its_denominator(run):
    columns = [
        eda.text("rule_id", "Rule"),
        eda.column("violation_count", "Sai lệch", unit="comparison", denominator="comparisons"),
        eda.column("comparisons", "Số đối chiếu", unit="comparison"),
        eda.column("evaluated_count", "Bản ghi"),
    ]
    with run.measure("A1.1"):
        run.emit(
            "scale",
            "Quy mô",
            columns,
            [
                eda.row(
                    "deviation",
                    "Quy mô công bố khác.",
                    rule_id="readme_count",
                    violation_count=1,
                    comparisons=1,
                    evaluated_count=1000,
                )
            ],
        )
    references = [eda.text("source_item_id", "Mục"), eda.text("source_table_id", "Bảng")]
    with run.measure("A8"):
        run.emit("source_checks", "Nguồn", references, [run.reference_row("A1.1", "scale")])
        run.emit("survey", "Khảo sát", references, [run.reference_row("A8", "source_checks")])
    (flag,) = run.results["flags"]
    assert flag["denominator"] == 1  # The comparison denominator, not the 1000 records.
    assert flag["table_refs"] == [
        {"item_id": "A1.1", "table_id": "scale"},
        {"item_id": "A8", "table_id": "source_checks"},
        {"item_id": "A8", "table_id": "survey"},
    ]


def test_reference_rejects_missing_tables_cycles_and_stale_status():
    result = {"items": {"A1": {"tables": []}, "A8": {"tables": []}}}
    with pytest.raises(ValueError, match="không tồn tại"):
        eda.resolve_reference(result, "A1", "missing")
    cycle = {"source_item_id": "A8", "source_table_id": "cycle", "status": "pass", "reason": "x"}
    result["items"]["A8"]["tables"] = [{"table_id": "cycle", "rows": [cycle]}]
    with pytest.raises(ValueError, match="vòng tham chiếu"):
        eda.resolve_reference(result, "A8", "cycle")
    result["items"]["A1"]["tables"] = [
        {"table_id": "source", "rows": [{"status": "pass", "reason": None}]}
    ]
    cycle.update(source_item_id="A1", source_table_id="source", status="not_measured")
    with pytest.raises(ValueError, match="khác kết quả nguồn"):
        eda.resolve_reference(result, "A8", "cycle")


def test_flag_keeps_its_basis_separate_from_the_problem(run):
    with run.measure("A1.1"):
        run.emit("inventory", "Danh mục", list(eda.CHECK_COLUMNS), checks(0))
        run.flag(
            "artifact", "Có artifact.", 3, 10, "record", ["inventory"], reason="Datasheet 8.4."
        )
    (flag,) = run.results["flags"]
    assert (flag["problem"], flag["reason"]) == ("Có artifact.", "Datasheet 8.4.")


@pytest.mark.parametrize(
    ("measured", "documented", "options", "expected"),
    [
        (995, 1000, {"lower_bound": True}, True),
        (994, 1000, {"lower_bound": True}, False),
        (1005, 1000, {}, True),
        (1006, 1000, {}, False),
        (10_050_000, 10_000_000, {"rounding_unit": 100_000}, True),
        (149_999, 100_000, {"rounding_unit": 100_000}, True),
        (2000, 1000, {"lower_bound": True}, True),
        (31_269_264, 31_300_000, {"rounding_unit": 100_000}, True),
        (31_269_264, 33_000_000, {"lower_bound": True}, False),
        (1_648_274_558, 1_648_275_307, {}, True),
        (0, 0, {}, True),
        (1, 0, {}, False),
    ],
)
def test_scale_claim_alternatives(measured, documented, options, expected):
    assert eda.matches_scale_claim(measured, documented, **options) is expected


def test_part_a_figures_follow_the_template_conventions():
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    from absg_data.eda import plots as eda_plots

    fig = eda_plots.category_frequency(
        {"auth.orientation": [("LogOn", 468_170_253), ("ScreenLock", 99_556)], "x.y": [("a", 5)]},
        {"auth.orientation": 468_269_809, "x.y": 5},
    )
    first, second = fig.axes
    assert first.get_xscale() == "log" and second.get_xscale() == "linear"
    assert "auth.orientation" in fig._suptitle.get_text()
    fig = eda_plots.missing_rates([("a", 0.0), ("b", 55.0), ("c", 1.5)], 3)
    labels = [t.get_text() for t in fig.axes[0].get_yticklabels()]
    assert labels == ["c", "b"]  # Zero rates are omitted; the largest is drawn on top.
    fig = eda_plots.missing_patterns(
        {"auth": [(0, 90), (1, 9), (2, 1)]}, {"auth": [("u; v", 1)]}, {"auth": 100}
    )
    assert "10.0% bản ghi của auth" in fig._suptitle.get_text()


def test_exact_quantiles_match_duckdb_holistic_quantiles():
    duckdb = pytest.importorskip("duckdb")
    import random

    rng = random.Random(7)
    probabilities = [0, 0.01, 0.05, 0.07, 0.1, 0.25, 0.29, 0.5, 0.57, 0.75, 0.9, 0.95, 0.99, 1]
    disc = ",".join(f"quantile_disc(v,{p})" for p in probabilities)
    cont = ",".join(f"quantile_cont(v,{p})" for p in probabilities)
    with duckdb.connect() as con:
        for trial in range(300):
            n = rng.choice([1, 2, 3, 7, 10, 100, rng.randint(1, 2000)])
            values = [
                None if rng.random() < 0.05 else rng.randint(-50, 50) if trial % 2 else rng.random()
                for _ in range(n)
            ]
            con.execute("CREATE OR REPLACE TABLE t(v DOUBLE)")
            con.executemany("INSERT INTO t VALUES (?)", [[v] for v in values])
            expected = con.execute(f"SELECT {disc} FROM t").fetchone()
            assert eda.exact_quantiles(con, "t", probabilities) == list(expected)
            expected = con.execute(f"SELECT {cont} FROM t").fetchone()
            actual = eda.exact_quantiles(con, "t", probabilities, interpolate=True)
            assert [a is None for a in actual] == [e is None for e in expected]
            assert [a for a in actual if a is not None] == pytest.approx(
                [e for e in expected if e is not None], rel=1e-12, abs=1e-12
            )
        con.execute("CREATE OR REPLACE TABLE t AS SELECT NULL::BIGINT AS v")
        assert eda.exact_quantiles(con, "t", [0.5, 0.9]) == [None, None]
        with pytest.raises(ValueError, match="invalid_quantile_probabilities"):
            eda.exact_quantiles(con, "t", [1.5])
