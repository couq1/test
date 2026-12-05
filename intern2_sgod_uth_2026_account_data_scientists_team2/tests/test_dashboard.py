"""Serving marts and the dashboard: exact values, idempotence, data boundaries, generality."""

import ast
import json
import shutil
from pathlib import Path

import duckdb
import pytest
from absg_data.eda import results as eda
from absg_data.jobs import publish as publisher

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = """# Template
**A1.1. Danh mục file.** text
**A1.2. Checksum.** text
## A8. Đối chiếu
"""
ITEMS = ["A1.1", "A1.2", "A8"]


def _run(root: Path, source_id: str) -> eda.Run:
    return eda.Run(
        root=root,
        source_id=source_id,
        stage="A",
        item_ids=ITEMS,
        population="Mọi bản ghi của " + source_id,
        resources=[{"resource_id": "log", "role": "source_log", "path": "log.csv"}],
        references={"template": root / "template.md"},
        basis=lambda item_id: [{"ref_id": "template", "section": item_id}],
        libraries={},
    )


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(eda, "_display", lambda data, metadata=None: None)
    monkeypatch.setenv("ABSG_OUTPUT_ROOT", str(tmp_path / "outputs"))
    (tmp_path / "contracts").mkdir()
    shutil.copy(ROOT / publisher.MART_CONTRACT, tmp_path / publisher.MART_CONTRACT)
    (tmp_path / "template.md").write_text(TEMPLATE, encoding="utf-8")
    # Two sources with unrelated columns, units and value types: nothing is source-specific.
    first = _run(tmp_path, "demo")
    with first.measure("A1.1"):
        first.emit(
            "inventory",
            "Danh mục",
            list(eda.CHECK_COLUMNS),
            [
                eda.check_row("rule_0", 0, 10, "Vi phạm."),
                eda.check_row("rule_1", 3, 10, "Vi phạm <script>alert(1)</script>."),
            ],
        )
    with first.measure("A1.2"):
        first.skip("not_applicable", "Manifest không có checksum.")
    with first.measure("A8"):
        first.emit(
            "values",
            "Giá trị nhiều kiểu",
            [
                eda.text("name", "Tên"),
                eda.column("ratio", "Tỷ lệ", "number", "fraction", formula="a/b"),
                eda.column("flagged", "Cờ", "boolean"),
                eda.column("big", "Lớn", "integer", "byte"),
            ],
            [
                eda.row(name="a", ratio=0.125, flagged=True, big=2**62),
                eda.row(
                    reason="Không có tên và tỷ lệ.", name=None, ratio=None, flagged=False, big=0
                ),
            ],
        )
    first.finish()
    second = _run(tmp_path, "other")
    with second.measure("A1.1"):
        second.emit(
            "sizes",
            "Kích thước",
            [eda.text("file", "File"), eda.column("size", "Dung lượng", "integer", "byte")],
            [eda.row(file="x.csv", size=12)],
        )
    with second.measure("A1.2"):
        second.skip("not_measured", "Không đọc được checksum.")
    with second.measure("A8"):
        second.skip("not_applicable", "Không có tài liệu.")
    second.finish()
    # A run still in progress is excluded with its reason, never half-published.
    unfinished = _run(tmp_path, "pending")
    with unfinished.measure("A1.1"):
        unfinished.skip("not_applicable", "Chưa đo.")
    return tmp_path


def _tables(manifest: dict, outputs: Path) -> dict[str, list[dict]]:
    connection = duckdb.connect()
    tables = {}
    for table in manifest["tables"]:
        cursor = connection.execute(f"SELECT * FROM read_parquet('{outputs / table['path']}')")
        names = [c[0] for c in cursor.description]
        tables[table["name"]] = [dict(zip(names, r, strict=True)) for r in cursor.fetchall()]
    return tables


def test_mart_holds_every_cell_with_its_type(project):
    manifest = publisher.publish(project)
    tables = _tables(manifest, project / "outputs")
    published = {
        (v["source_id"], v["item_id"], v["table_id"], v["row_index"], v["column_key"]): next(
            (
                v[k]
                for k in ("value_integer", "value_number", "value_text", "value_boolean")
                if v[k] is not None
            ),
            None,
        )
        for v in tables["eda_value"]
    }
    expected = {}
    for source in ("demo", "other"):
        result = json.loads(
            (project / f"reports/eda/{source}/results_a.json").read_text(encoding="utf-8")
        )
        for item_id, item in result["items"].items():
            for table in item["tables"]:
                for index, record in enumerate(table["rows"]):
                    for key, value in record.items():
                        expected[(source, item_id, table["table_id"], index, key)] = value
    assert published == expected
    assert all(type(published[k]) is type(v) for k, v in expected.items())
    assert {(r["source_id"], r["item_id"], r["status"]) for r in tables["eda_item"]} >= {
        ("demo", "A1.1", "deviation"),
        ("other", "A1.2", "not_measured"),
    }
    assert manifest["excluded"] == [
        {"path": "reports/eda/pending/results_a.json", "reason": "execution_status:running"}
    ]


def test_publication_is_idempotent_and_pointer_tracks_it(project):
    first = publisher.publish(project)
    second = publisher.publish(project)
    assert second == first
    assert len(list((project / "outputs/marts/eda").iterdir())) == 1
    pointer = json.loads((project / "outputs/marts/current/eda.json").read_text(encoding="utf-8"))
    assert pointer["run_id"] == first["run_id"]


def test_behaviour_stages_must_read_only_development(project, monkeypatch):
    path = project / "reports/eda/demo/results_a.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    result["stage"] = "B"
    result["resources"] = [{"resource_id": "h", "role": "standardized_holdout", "path": "h"}]
    moved = project / "reports/eda/demo/results_b.json"
    moved.write_text(json.dumps(result), encoding="utf-8")
    # The schema itself is covered by eda.validate; this checks the publication boundary.
    monkeypatch.setattr(publisher.eda, "validate", lambda result, root=None: 0)
    with pytest.raises(ValueError, match="result_reads_outside_development"):
        publisher.publish(project)
    assert not (project / "outputs/marts/current/eda.json").exists()


def test_contract_refuses_holdout_label_counts():
    from absg_data.infrastructure.configuration import read_yaml
    from absg_data.ingestion.contract_checks import contract_checks

    contract = read_yaml(ROOT / publisher.MART_CONTRACT)
    connection = duckdb.connect()
    publisher._create_tables(connection, contract)
    connection.execute(
        "INSERT INTO pipeline_count VALUES ('s','r','positive_accounts','holdout',42,'account')"
    )
    with pytest.raises(ValueError, match="q_no_holdout_label_count"):
        contract_checks(connection, contract, "pipeline_count")


def test_dashboard_renders_every_source_escaped_and_complete(project):
    pytest.importorskip("jinja2")
    from absg_data.dashboard.marts import open_mart
    from absg_data.dashboard.render import render_html
    from absg_data.dashboard.views import build

    publisher.publish(project)
    mart = open_mart(project)
    try:
        dashboard = build(mart, project)
    finally:
        mart.connection.close()
    assert [s.source_id for s in dashboard.sources] == ["demo", "other"]
    demo = dashboard.sources[0]
    assert [p.stage for p in demo.missing_stages] == ["B", "C"]
    values = next(t for i in demo.stages[0].items for t in i.tables if t.table_id == "values")
    # emit appends the row status and reason columns to every table.
    assert values.rows[0] == ("a", "0.125", "Có", f"{2**62:,}", "Đạt", "—")
    assert values.rows[1][:2] == ("—", "—") and values.rows[1][-1] == "Không có tên và tỷ lệ."
    page = render_html(dashboard, "2026-12-01T00:00:00Z")
    assert "<script>" not in page and "&lt;script&gt;" in page
    assert "reports/eda/pending/results_a.json" in page
    assert "Không đo được" in page and "Dung lượng" in page


def test_dashboard_refuses_a_changed_mart_table(project):
    from absg_data.dashboard.marts import open_mart

    manifest = publisher.publish(project)
    table = project / "outputs" / manifest["tables"][0]["path"]
    table.write_bytes(table.read_bytes() + b"\0")
    with pytest.raises(ValueError, match="mart_table_changed"):
        open_mart(project)


def test_dashboard_depends_only_on_lower_layers():
    allowed = (
        "absg_data.dashboard",
        "absg_data.eda",
        "absg_data.infrastructure",
        "absg_data.storage",
    )
    for module in (ROOT / "src/absg_data/dashboard").rglob("*.py"):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("absg_data"):
                assert node.module.startswith(allowed), (module.name, node.module)


def test_contract_content_change_creates_a_new_publication(project):
    first = publisher.publish(project)
    contract = project / publisher.MART_CONTRACT
    # Same version, different content: the mart must not claim the old contract hash.
    contract.write_text(contract.read_text(encoding="utf-8") + "# clarified\n", encoding="utf-8")
    second = publisher.publish(project)
    assert second["run_id"] != first["run_id"]
    assert second["contract"]["sha256"] != first["contract"]["sha256"]
