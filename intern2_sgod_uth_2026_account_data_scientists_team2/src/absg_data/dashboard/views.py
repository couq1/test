"""View models built from the mart: what each panel shows, independent of how it is rendered.

Nothing here knows a dataset. Sources, items, tables, columns and figures come from the mart;
panels map to EDA stages; values are formatted exactly as in the notebooks.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from absg_data.dashboard.marts import Mart
from absg_data.eda.results import STATUS_COLORS, STATUS_LABELS, format_value
from absg_data.storage.files import sha256


@dataclass(frozen=True)
class PanelSpec:
    panel_id: str
    title: str
    question: str
    stage: str


PANELS = (
    PanelSpec(
        "quality",
        "Chất lượng dữ liệu",
        "Dữ liệu nguồn có đúng cấu trúc, đủ và nhất quán để dùng không?",
        "A",
    ),
    PanelSpec(
        "behavior",
        "Hành vi",
        "Hành vi của tài khoản trong development trông thế nào?",
        "B",
    ),
    PanelSpec(
        "features",
        "Feature profiling",
        "Feature có tính được, có phủ và ổn định theo thời gian không?",
        "C",
    ),
)
JOB_ORDER = ("ingest", "curated", "preregistration")
METRIC_LABELS = {
    "input_records": "Bản ghi đầu vào",
    "accepted_records": "Bản ghi được chấp nhận",
    "rejected_records": "Bản ghi bị từ chối",
    "out_of_scope_records": "Bản ghi ngoài phạm vi",
    "records": "Bản ghi",
    "accounts": "Tài khoản",
    "events": "Sự kiện",
    "positive_records": "Bản ghi dương",
    "positive_accounts": "Tài khoản dương",
    "missing_account_events": "Sự kiện thiếu tài khoản",
}
NUMERIC = ("integer", "number")


@dataclass(frozen=True)
class Status:
    code: str
    label: str
    color: str
    count: int = 0


@dataclass(frozen=True)
class Column:
    key: str
    label: str
    unit: str | None
    numeric: bool


@dataclass(frozen=True)
class Table:
    table_id: str
    title: str
    population: str | None
    filter: str | None
    columns: tuple[Column, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Figure:
    artifact_id: str
    role: str
    population: str | None
    filter: str | None
    image: str
    table_ids: tuple[str, ...]


@dataclass(frozen=True)
class Item:
    item_id: str
    title: str
    status: Status
    reason: str | None
    tables: tuple[Table, ...]
    figures: tuple[Figure, ...]


@dataclass(frozen=True)
class InputResource:
    path: str
    role: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class Stage:
    panel: PanelSpec
    run_id: str
    finished_at: str
    population: str
    snapshot_id: str | None
    statuses: tuple[Status, ...]
    resources: tuple[InputResource, ...]
    withheld_item_count: int
    items: tuple[Item, ...]


@dataclass(frozen=True)
class Count:
    job: str
    run_id: str
    metric: str
    label: str
    partition: str | None
    value: str
    unit: str


@dataclass(frozen=True)
class Flag:
    stage: str
    item_id: str
    problem: str
    count: str
    denominator: str
    unit: str | None
    reason: str | None


@dataclass(frozen=True)
class Source:
    source_id: str
    stages: tuple[Stage, ...]
    missing_stages: tuple[PanelSpec, ...]
    lineage: tuple[Count, ...]
    flags: tuple[Flag, ...]


@dataclass(frozen=True)
class Dashboard:
    mart_run_id: str
    mart_manifest_sha256: str
    published_at: str
    contract_version: str
    sources: tuple[Source, ...]
    excluded: tuple[dict, ...]
    evaluability: tuple[dict[str, str], ...]


def _rows(mart: Mart, sql: str, parameters: list[Any] | None = None) -> list[dict]:
    cursor = mart.connection.execute(sql, parameters or [])
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def _status(code: str, count: int = 0) -> Status:
    return Status(code, STATUS_LABELS[code], STATUS_COLORS[code], count)


def _cell_value(cell: dict) -> Any:
    for key in ("value_integer", "value_number", "value_text", "value_boolean"):
        if cell[key] is not None:
            return cell[key]
    return None


def _figure_image(root: Path, figure: dict) -> str:
    path = (root / figure["path"]).resolve()
    if not path.is_relative_to(root) or sha256(path) != figure["sha256"]:
        raise ValueError("figure_changed:" + figure["artifact_id"])
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _tables(mart: Mart, source: str, stage: str) -> dict[str, list[Table]]:
    key = [source, stage]
    columns: dict[tuple[str, str], list[Column]] = {}
    for c in _rows(
        mart,
        "SELECT item_id,table_id,column_key,label,unit,value_type FROM eda_column "
        "WHERE source_id=? AND stage=? ORDER BY item_id,table_id,column_order",
        key,
    ):
        columns.setdefault((c["item_id"], c["table_id"]), []).append(
            Column(c["column_key"], c["label"], c["unit"], c["value_type"] in NUMERIC)
        )
    cells: dict[tuple[str, str, int], dict[str, Any]] = {}
    for v in _rows(
        mart,
        "SELECT * FROM eda_value WHERE source_id=? AND stage=?",
        key,
    ):
        cells.setdefault((v["item_id"], v["table_id"], v["row_index"]), {})[v["column_key"]] = (
            _cell_value(v)
        )
    tables: dict[str, list[Table]] = {}
    for t in _rows(
        mart,
        "SELECT * FROM eda_table WHERE source_id=? AND stage=? ORDER BY item_id,table_order",
        key,
    ):
        table_columns = tuple(columns.get((t["item_id"], t["table_id"]), []))
        rows = tuple(
            tuple(
                format_value(cells.get((t["item_id"], t["table_id"], i), {}).get(c.key))
                for c in table_columns
            )
            for i in range(t["row_count"])
        )
        tables.setdefault(t["item_id"], []).append(
            Table(t["table_id"], t["title"], t["population"], t["filter"], table_columns, rows)
        )
    return tables


def _figures(mart: Mart, root: Path, source: str, stage: str) -> dict[str, list[Figure]]:
    key = [source, stage]
    links: dict[str, list[dict]] = {}
    for link in _rows(
        mart,
        "SELECT * FROM eda_figure_link WHERE source_id=? AND stage=? ORDER BY ALL",
        key,
    ):
        links.setdefault(link["artifact_id"], []).append(link)
    figures: dict[str, list[Figure]] = {}
    for f in _rows(
        mart,
        "SELECT * FROM eda_figure WHERE source_id=? AND stage=? ORDER BY artifact_id",
        key,
    ):
        linked = links.get(f["artifact_id"], [])
        figure = Figure(
            f["artifact_id"],
            f["role"],
            f["population"],
            f["filter"],
            _figure_image(root, f),
            tuple(sorted({x["table_id"] for x in linked if x["table_id"]})),
        )
        for item_id in sorted({x["item_id"] for x in linked}):
            figures.setdefault(item_id, []).append(figure)
    return figures


def _stage(mart: Mart, root: Path, source: str, panel: PanelSpec, run: dict) -> Stage:
    tables = _tables(mart, source, panel.stage)
    figures = _figures(mart, root, source, panel.stage)
    resources: tuple[InputResource, ...] = ()
    if panel.stage in {"B", "C"}:
        result_path = (root / run["results_path"]).resolve()
        if not result_path.is_relative_to(root) or sha256(result_path) != run["results_sha256"]:
            raise ValueError("eda_result_changed:" + run["run_id"])
        result = json.loads(result_path.read_text(encoding="utf-8"))
        resources = tuple(
            InputResource(
                resource["path"],
                resource["role"],
                resource["sha256_measured"],
                resource["size_bytes"],
            )
            for resource in result["resources"]
        )
    item_rows = _rows(
        mart,
        "SELECT * FROM eda_item WHERE source_id=? AND stage=? ORDER BY item_order",
        [source, panel.stage],
    )
    withheld = [
        i
        for i in item_rows
        if source == "cert_r4.2"
        and panel.stage == "A"
        and i["item_id"] in {"A3.5", "A3.6", "A8", "A9"}
    ]
    items = tuple(
        Item(
            i["item_id"],
            i["title"],
            _status(i["status"]),
            i["reason"],
            tuple(tables.get(i["item_id"], [])),
            tuple(figures.get(i["item_id"], [])),
        )
        for i in item_rows
        if i not in withheld
    )
    counts: dict[str, int] = {}
    for item in items:
        counts[item.status.code] = counts.get(item.status.code, 0) + 1
    return Stage(
        panel,
        run["run_id"],
        str(run["finished_at"]),
        run["population"],
        run["snapshot_id"],
        tuple(_status(code, n) for code, n in counts.items()),
        resources,
        len(withheld),
        items,
    )


def _lineage(mart: Mart, source: str) -> tuple[Count, ...]:
    rows = _rows(
        mart,
        "SELECT r.job,c.* FROM pipeline_count c JOIN pipeline_run r "
        "ON r.source_id=c.source_id AND r.run_id=c.run_id WHERE c.source_id=?",
        [source],
    )
    # Funnel order: job, then whole source before partitions, then the order of METRIC_LABELS;
    # metrics a future job adds without a label follow, alphabetically.
    metrics = list(METRIC_LABELS)
    partitions = [None, "development", "holdout"]
    rows.sort(
        key=lambda r: (
            JOB_ORDER.index(r["job"]),
            partitions.index(r["partition"]) if r["partition"] in partitions else len(partitions),
            metrics.index(r["metric"]) if r["metric"] in metrics else len(metrics),
            r["metric"],
        )
    )
    return tuple(
        Count(
            r["job"],
            r["run_id"],
            r["metric"],
            METRIC_LABELS.get(r["metric"], r["metric"]),
            r["partition"],
            format_value(r["value"]),
            r["unit"],
        )
        for r in rows
    )


def build(mart: Mart, root: Path) -> Dashboard:
    root = root.resolve()
    runs = _rows(mart, "SELECT * FROM eda_run ORDER BY source_id,stage")
    sources = []
    for source in sorted({r["source_id"] for r in runs}):
        by_stage = {r["stage"]: r for r in runs if r["source_id"] == source}
        flags = tuple(
            Flag(
                f["stage"],
                f["item_id"],
                f["problem"],
                format_value(f["count"]),
                format_value(f["denominator"]),
                f["unit"],
                f["reason"],
            )
            for f in _rows(
                mart, "SELECT * FROM eda_flag WHERE source_id=? ORDER BY stage,flag_id", [source]
            )
        )
        sources.append(
            Source(
                source,
                tuple(
                    _stage(mart, root, source, p, by_stage[p.stage])
                    for p in PANELS
                    if p.stage in by_stage
                ),
                tuple(p for p in PANELS if p.stage not in by_stage),
                _lineage(mart, source),
                flags,
            )
        )
    manifest = mart.manifest
    matrix_path = root / "research/evaluability_matrix.yaml"
    matrix = yaml.safe_load(matrix_path.read_text(encoding="utf-8")) if matrix_path.exists() else {}
    evaluability = tuple(
        {
            "hypothesis": row["id"],
            "title": row["title"],
            "observability": "; ".join(
                f"{key}: {value}" for key, value in row["dimensions"]["observability"].items()
            ),
            "label_validity": str(row["dimensions"]["label_validity"]),
            "time_validity": str(row["dimensions"]["time_validity"]),
            "sample_sufficiency": str(row["dimensions"]["sample_sufficiency"]),
            "readiness": str(row["dimensions"]["status"]),
            "limitations": "; ".join(row["dimensions"].get("limitations", [])),
        }
        for row in matrix.get("hypotheses", [])
        if row.get("dataset") in {source.source_id for source in sources}
    )
    return Dashboard(
        mart.run_id,
        mart.manifest_sha256,
        manifest["finished_at"],
        manifest["contract"]["version"],
        tuple(sources),
        tuple(manifest["excluded"]),
        evaluability,
    )
