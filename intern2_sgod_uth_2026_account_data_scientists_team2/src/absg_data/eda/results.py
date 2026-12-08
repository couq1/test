"""Results bookkeeping, inline display and figures for EDA notebooks.

The notebook is the primary artifact: every table and required figure is displayed where it is
measured, and the same values are written to the results JSON specified at the end of
reports/eda/_template.md. Measurements themselves stay in the notebooks; this module only records,
displays and validates them, so notebooks of every source and stage share one output form.
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import math
import os
import platform
import re
import shutil
import subprocess
import textwrap
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from absg_data.storage.files import sha256


class ResultValidationError(ValueError):
    """An EDA artifact violates its declared measurement invariants."""


SCHEMA_VERSION = "1.1.0"
STAGE_STATUSES = {
    "A": ("pass", "deviation", "not_applicable", "not_measured"),
    "B": ("measured", "not_applicable", "not_measured"),
    "C": ("measured", "not_applicable", "not_measured"),
}
STATUSES = tuple(dict.fromkeys(s for states in STAGE_STATUSES.values() for s in states))
STATUS_LABELS = {
    "pass": "Đạt",
    "deviation": "Lệch",
    "measured": "Đã đo",
    "not_applicable": "Không áp dụng",
    "not_measured": "Không đo được",
}
STATUS_COLORS = {
    "pass": "#1b7837",
    "deviation": "#b2182b",
    "measured": "#0072B2",
    "not_applicable": "#6b6b6b",
    "not_measured": "#b35806",
}
# Okabe-Ito: distinguishable with the common forms of colour blindness.
PALETTE = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000"]
MISSING_COLOR = "#999999"
SCROLL_ROWS = 15


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def scalar(value: Any) -> Any:
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: scalar(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scalar(v) for v in value]
    return value


def percent(numerator: float, denominator: float) -> float | None:
    return 100 * numerator / denominator if denominator else None


# Table columns and rows ---------------------------------------------------------------------


def column(
    key: str,
    label: str,
    kind: str = "integer",
    unit: str = "record",
    denominator: str | None = None,
    numerator: str | None = None,
    formula: str | None = None,
    reason: str | None = None,
) -> dict:
    """A numeric column states its unit and denominator (template JSON section 4)."""
    result: dict[str, Any] = {"key": key, "label": label, "type": kind}
    if kind in ("integer", "number"):
        result["unit"] = unit
        if formula is not None:
            result["formula"] = formula
        else:
            result["denominator_key"] = denominator
            if denominator is None:
                result["denominator_reason"] = reason or (
                    "Số tuyệt đối hoặc phân vị trên tổng thể và đơn vị nêu tại scope; "
                    "phân vị thực nghiệm dùng nearest rank ceil(p*N)."
                )
        if numerator is not None:
            result["numerator_key"] = numerator
    return result


def text(key: str, label: str) -> dict:
    return column(key, label, "string")


def row(status: str = "pass", reason: str | None = None, **values: Any) -> dict:
    if status not in STATUSES:
        raise ValueError("unknown_status")
    if status not in ("pass", "measured") and not reason:
        raise ValueError("Trạng thái cần lý do cụ thể.")
    return {**scalar(values), "status": status, "reason": reason}


def check_row(
    rule_id: str, violation_count: int, evaluated_count: int, problem: str, **extra: Any
) -> dict:
    return row(
        "deviation" if violation_count else "pass",
        problem if violation_count else None,
        rule_id=rule_id,
        violation_count=int(violation_count),
        evaluated_count=int(evaluated_count),
        **extra,
    )


CHECK_COLUMNS = [
    text("rule_id", "Quy tắc"),
    column("violation_count", "Số vi phạm", denominator="evaluated_count"),
    column("evaluated_count", "Số đã kiểm tra"),
]


def summarize_rows(records: list[dict], stage: str = "A") -> tuple[str, str | None]:
    """Item status from its rows: any deviation, else any unmeasured, else applicable or not."""
    if not records:
        raise ValueError("Không thể tổng hợp một bảng không có kết quả.")
    states = [r["status"] for r in records]
    if any(s not in STAGE_STATUSES[stage] for s in states):
        raise ValueError("status_invalid_for_stage")
    status = (
        "deviation"
        if "deviation" in states
        else "not_measured"
        if "not_measured" in states
        else "not_applicable"
        if all(s == "not_applicable" for s in states)
        else "pass"
        if stage == "A"
        else "measured"
    )
    reasons = dict.fromkeys(r["reason"] for r in records if r["status"] == status and r["reason"])
    return status, " ".join(reasons) if status not in ("pass", "measured") else None


def resolve_reference(
    result: dict, item_id: str, table_id: str | None, trail: tuple = ()
) -> tuple[str, str | None, set[str]]:
    """Status, reason and flags of a referenced measurement; never copies its values."""
    key = (item_id, table_id)
    if key in trail:
        raise ValueError("Phát hiện vòng tham chiếu kết quả.")
    item = result["items"][item_id]
    if table_id is None:
        if (
            item["tables"]
            or item["status"] not in ("not_applicable", "not_measured")
            or not item["reason"]
        ):
            raise ValueError("Chỉ dẫn tới cả mục khi mục không có bảng và có lý do.")
        return item["status"], item["reason"], set()
    tables = [t for t in item["tables"] if t["table_id"] == table_id]
    if len(tables) != 1:
        raise ValueError("Bảng được dẫn chiếu không tồn tại hoặc không duy nhất.")
    status, reason = summarize_rows(tables[0]["rows"], result.get("stage", "A"))
    flag_ids: set[str] = set()
    for record in tables[0]["rows"]:
        if "source_item_id" in record:
            inherited, _, flags = resolve_reference(
                result, record["source_item_id"], record["source_table_id"], (*trail, key)
            )
            if record["status"] != inherited:
                raise ValueError("Trạng thái dẫn chiếu khác kết quả nguồn.")
            flag_ids.update(flags)
        elif record["status"] == "deviation":
            flag_ids.add(f"{item_id}.{record['rule_id']}")
    return status, reason, flag_ids


# Inline display --------------------------------------------------------------------------------


def _display(data: dict[str, str], metadata: dict[str, Any] | None = None) -> None:
    """The single writer of notebook output, keyed by MIME type.

    Only this function needs IPython, so recording and validating results stays usable and
    testable without a notebook kernel.
    """
    from IPython.display import display

    display(data, raw=True, metadata=metadata or {})


def _display_html(markup: str) -> None:
    _display({"text/html": markup})


def format_value(value: Any) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Có" if value else "Không"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.4g}" if abs(value) < 1 else f"{value:,.2f}"
    return STATUS_LABELS.get(str(value), str(value))


def table_html(title: str, columns: list[dict], rows: list[dict], note: str | None = None) -> str:
    """Every row is shown; tables longer than SCROLL_ROWS scroll inside a fixed height."""
    head = "".join(f"<th>{html.escape(c['label'])}</th>" for c in columns)
    body = []
    for record in rows:
        cells = []
        for c in columns:
            value = record.get(c["key"])
            content = html.escape(format_value(value))
            if c["key"] == "status":
                color = STATUS_COLORS.get(str(value), "#000")
                content = f'<b style="color:{color}">{content}</b>'
            align = "right" if c["type"] in ("integer", "number") else "left"
            cells.append(f'<td style="text-align:{align}">{content}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    height = "max-height:420px;overflow:auto;" if len(rows) > SCROLL_ROWS else ""
    caption = f"<div style='color:#555;font-size:90%'>{html.escape(note)}</div>" if note else ""
    return (
        f"<h4 style='margin-bottom:2px'>{html.escape(title)}</h4>{caption}"
        f"<div style='{height}'><table>"
        f"<thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
        f"<div style='color:#555;font-size:85%'>{len(rows):,} dòng</div>"
    )


def status_badge(item_id: str, status: str, reason: str | None) -> str:
    color = STATUS_COLORS[status]
    detail = f" — {html.escape(reason)}" if reason else ""
    return (
        f"<p><b>{html.escape(item_id)}</b>: "
        f"<b style='color:{color}'>{STATUS_LABELS[status]}</b>{detail}</p>"
    )


# Figures -----------------------------------------------------------------------------------------


def apply_theme() -> None:
    """One plotting style for every EDA notebook."""
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    from cycler import cycler

    plt.rcdefaults()
    mpl.rcParams.update(
        {
            "figure.figsize": (9, 4.2),
            "figure.dpi": 110,
            "savefig.dpi": 150,
            "savefig.bbox": "tight",
            "axes.prop_cycle": cycler(color=PALETTE),
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.3,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "font.size": 10,
            "legend.frameon": False,
        }
    )


def _thousands(fig: Any) -> None:
    """Thousands separators on every plain numeric axis (dates, percents and logs keep theirs)."""
    from matplotlib.ticker import FuncFormatter, ScalarFormatter

    def label(value: float, _: Any) -> str:
        return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:g}"

    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            if axis.get_scale() == "linear" and type(axis.get_major_formatter()) is ScalarFormatter:
                axis.set_major_formatter(FuncFormatter(label))


def freedman_diaconis_width(q1: float, q3: float, n: int) -> float | None:
    """Bin width 2·IQR·n^(-1/3); None when the IQR is zero and the rule is undefined."""
    if n < 2 or q3 <= q1:
        return None
    return 2 * (q3 - q1) / n ** (1 / 3)


def needs_log_scale(low: float, high: float, skewness: float | None = None) -> bool:
    """Template rule: more than three orders of magnitude, or |skewness| > 2."""
    spread = low > 0 and high / low > 1_000
    return spread or (skewness is not None and abs(skewness) > 2)


def matches_scale_claim(
    measured: int, documented: int, *, lower_bound: bool = False, rounding_unit: int | None = None
) -> bool:
    """A1.4: within 0.5%, at least a documented "more than N", or equal after the same rounding.

    Integer cross-multiplication keeps the 0.5% boundary exact for counts.
    """
    if measured < 0 or documented < 0:
        raise ValueError("scale_must_be_nonnegative")
    if rounding_unit is not None and rounding_unit <= 0:
        raise ValueError("rounding_unit_must_be_positive")
    within_tolerance = abs(measured - documented) * 200 <= documented
    above_lower_bound = lower_bound and measured >= documented
    matches_rounding = rounding_unit is not None and (
        (2 * measured + rounding_unit) // (2 * rounding_unit)
        == (2 * documented + rounding_unit) // (2 * rounding_unit)
    )
    return within_tolerance or above_lower_bound or matches_rounding


def psi(reference: dict, comparison: dict) -> float:
    """Population Stability Index over the union of bins, smoothed by half a count per bin.

    Bins are keys (tokens, a missing bin, or quantile bins chosen on the reference); smoothing
    keeps bins that are empty on one side finite. Classification thresholds follow B5.1.
    """
    bins = set(reference) | set(comparison)
    first, second = sum(reference.values()), sum(comparison.values())
    if not first or not second:
        raise ValueError("psi_requires_two_nonempty_distributions")
    value = 0.0
    for key in bins:
        a = (reference.get(key, 0) + 0.5) / (first + 0.5 * len(bins))
        b = (comparison.get(key, 0) + 0.5) / (second + 0.5 * len(bins))
        value += (b - a) * math.log(b / a)
    return value


def psi_class(value: float) -> str:
    return "stable" if value < 0.10 else "moderate_shift" if value <= 0.25 else "large_shift"


def wilson_half_width(n: int, p: float = 0.5, z: float = 1.959963984540054) -> float | None:
    """Half width of the 95% Wilson interval for a proportion p estimated on n units."""
    if n <= 0:
        return None
    return z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)


def ccdf(counts: list[tuple[float, int]]) -> tuple[list[float], list[float]]:
    """P(X ≥ x) from aggregated (value, number of units) pairs."""
    pairs = sorted(counts)
    total = sum(n for _, n in pairs)
    xs, ys, remaining = [], [], total
    for value, n in pairs:
        xs.append(value)
        ys.append(remaining / total)
        remaining -= n
    return xs, ys


def exact_quantiles(
    connection: Any, values: str, probabilities: list[float], *, interpolate: bool = False
) -> list[Any]:
    """Exact quantiles of column ``v`` in relation ``values``, read from its frequency table.

    DuckDB's quantile_disc and quantile_cont keep every input value in memory and cannot spill,
    so they fail on relations larger than memory; grouping by value spills. The results equal
    quantile_disc (nearest rank ceil(p*N), exact for decimal probabilities) or, with
    ``interpolate``, quantile_cont (linear between ranks at (N-1)*p). NULL values are ignored;
    with no values every quantile is None.
    """
    if not probabilities or any(not 0 <= p <= 1 for p in probabilities):
        raise ValueError("invalid_quantile_probabilities")
    if interpolate:
        wanted = ", ".join(f"({i}, {float(p)!r}::DOUBLE)" for i, p in enumerate(probabilities))
        position = "(n-1)*p"
        ranks = f"floor({position})::BIGINT+1 AS low, ceil({position})::BIGINT+1 AS high, "
        ranks += f"{position}-floor({position}) AS fraction"
        value = "low_value+fraction*(high_value-low_value)"
    else:
        wanted = ", ".join(
            f"({i}, CAST('{p!r}' AS DECIMAL(38,18)))" for i, p in enumerate(probabilities)
        )
        ranks = "greatest(1, ceil(n*p))::BIGINT AS low, NULL::BIGINT AS high, NULL AS fraction"
        value = "low_value"
    rows = connection.execute(
        f"WITH frequencies AS (SELECT v,count(*) AS frequency FROM {values} "
        "WHERE v IS NOT NULL GROUP BY v), "
        "cumulative AS MATERIALIZED (SELECT v,sum(frequency) OVER (ORDER BY v "
        "ROWS UNBOUNDED PRECEDING)::BIGINT AS through FROM frequencies), "
        "total AS (SELECT max(through) AS n FROM cumulative), "
        f"targets AS (SELECT i,{ranks} FROM total, (VALUES {wanted}) AS w(i,p)), "
        "located AS (SELECT i,fraction,"
        "(SELECT min(v) FROM cumulative WHERE through>=low) AS low_value,"
        "(SELECT min(v) FROM cumulative WHERE through>=high) AS high_value FROM targets) "
        f"SELECT {value} FROM located ORDER BY i"
    ).fetchall()
    return [row[0] for row in rows]


def distribution_tables(
    connection: Any,
    relation: str,
    column_name: str,
    *,
    where: str = "true",
    max_bins: int = 200,
    ecdf_steps: int = 1000,
) -> dict:
    """Bounded plot tables; CDF values are exact, selected independently of histogram bins.

    ECDF retains the minimum and values crossing a probability grid, including the maximum.
    The count at each retained value is exact. Omitted staircase steps have mass at most
    1/ecdf_steps; that display resolution is stated on the figure, never inferred from bins.
    """
    from absg_data.infrastructure.database import fetch_required_row, ident

    if max_bins < 1 or ecdf_steps < 1:
        raise ValueError("invalid_distribution_resolution")
    values = (
        f"(SELECT {ident(column_name)} AS v FROM {relation} "
        f"WHERE ({where}) AND {ident(column_name)} IS NOT NULL)"
    )
    n, low, high, skew, nonzero_min = fetch_required_row(
        connection.execute(
            f"SELECT count(*),min(v),max(v),skewness(v),"
            f"min(abs(v)) FILTER (WHERE v<>0) FROM {values}"
        )
    )
    if not n:
        return {
            "n": 0,
            "histogram": [],
            "ecdf": [],
            "log_scale": False,
            "scale": "linear",
            "linthresh": None,
            "bin_method": "no_observed_values",
            "ecdf_steps": ecdf_steps,
        }
    wide_magnitude = nonzero_min is not None and max(abs(low), abs(high)) / nonzero_min > 1000
    nonlinear = needs_log_scale(low, high, skew) or wide_magnitude
    scale = "log" if nonlinear and low > 0 else "symlog" if nonlinear and nonzero_min else "linear"
    linthresh = float(nonzero_min) if scale == "symlog" else None
    # Matplotlib symlog(base=10,linscale=1), divided by linthresh. This positive constant
    # factor preserves equal display-width bins and the Freedman-Diaconis calculation.
    adjusted_linear = 10 / 9
    x = (
        f"CASE WHEN abs(v)<={linthresh!r} THEN (v/{linthresh!r})*{adjusted_linear!r} "
        f"ELSE sign(v)*({adjusted_linear!r}+log10(abs(v))-log10({linthresh!r})) END"
        if scale == "symlog"
        else "log10(v)"
        if scale == "log"
        else "CAST(v AS DOUBLE)"
    )
    lo, hi = fetch_required_row(connection.execute(f"SELECT min({x}),max({x}) FROM {values}"))
    # The transform is strictly increasing, so its quantiles come from its own frequency table.
    q1, q3 = exact_quantiles(
        connection, f"(SELECT {x} AS v FROM {values})", [0.25, 0.75], interpolate=True
    )
    width = freedman_diaconis_width(q1, q3, n)
    desired = max(1, math.ceil((hi - lo) / width)) if width else max_bins
    bins = 1 if lo == hi else min(desired, max_bins)
    step = (hi - lo) / bins or 1.0
    counts = dict(
        connection.execute(
            f"SELECT least(CAST(floor(({x}-({lo!r}))/{step}) AS BIGINT),{bins - 1}),"
            f"count(*) FROM {values} GROUP BY 1"
        ).fetchall()
    )

    def transform(value: float) -> float:
        if scale == "log":
            return 10**value
        if scale == "symlog":
            assert linthresh is not None
            if abs(value) <= adjusted_linear:
                return linthresh * value / adjusted_linear
            magnitude = math.exp(
                math.log(linthresh) + (abs(value) - adjusted_linear) * math.log(10)
            )
            return math.copysign(magnitude, value)
        return value

    histogram = [
        dict(
            bin=i,
            lower=transform(lo + i * step),
            upper=transform(lo + (i + 1) * step),
            count=counts.get(i, 0),
            denominator=n,
        )
        for i in range(bins)
    ]
    ecdf = [
        dict(
            value=value if isinstance(value, (int, float)) else float(value),
            frequency=frequency,
            cumulative_count=cumulative,
            denominator=n,
            cumulative_fraction=cumulative / n,
        )
        for value, frequency, cumulative in connection.execute(
            f"WITH frequencies AS (SELECT v,count(*) AS frequency FROM {values} GROUP BY v), "
            "cumulative AS (SELECT *,sum(frequency) OVER (ORDER BY v "
            "ROWS UNBOUNDED PRECEDING)::BIGINT AS cumulative_count FROM frequencies) "
            "SELECT v,frequency,cumulative_count FROM cumulative WHERE v=(SELECT min(v) "
            "FROM frequencies) OR "
            f"floor(cumulative_count*{ecdf_steps}::DOUBLE/{n})>"
            f"floor((cumulative_count-frequency)*{ecdf_steps}::DOUBLE/{n}) ORDER BY v"
        ).fetchall()
    ]
    return {
        "n": n,
        "histogram": histogram,
        "ecdf": ecdf,
        "log_scale": scale != "linear",
        "scale": scale,
        "linthresh": linthresh,
        "ecdf_steps": ecdf_steps,
        "bin_method": "constant"
        if lo == hi
        else "IQR_zero_equal_width"
        if width is None
        else "Freedman_Diaconis_capped"
        if desired > max_bins
        else "Freedman_Diaconis",
    }


# Run -------------------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    except OSError:
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def template_titles(template: Path, item_ids: list[str]) -> dict[str, str]:
    content = template.read_text(encoding="utf-8")
    titles = {}
    for item_id in item_ids:
        pattern = (
            rf"^\*\*{re.escape(item_id)}\. (.*?)\.\*\*"
            if "." in item_id
            else rf"^## {re.escape(item_id)}\. (.+)$"
        )
        match = re.search(pattern, content, flags=re.M)
        if not match:
            raise ValueError(f"Không tìm được mục {item_id} trong template.")
        titles[item_id] = match.group(1)
    return titles


def template_requirements(template: Path, item_ids: list[str]) -> dict:
    """Read the explicit machine-readable block, never infer requirements from prose."""
    match = re.search(r"<!-- EDA_REQUIREMENTS\s*(\{.*?\})\s*-->", template.read_text("utf-8"), re.S)
    requirements = json.loads(match.group(1)) if match else {}
    return {item: requirements[item] for item in item_ids if item in requirements}


class Run:
    """One results file of one stage: items, tables, flags, artifacts and inline display."""

    def __init__(
        self,
        *,
        root: Path,
        source_id: str,
        stage: str,
        item_ids: list[str],
        population: str,
        resources: list[dict],
        references: dict[str, Path],
        basis: Callable[[str], list[dict]],
        libraries: dict[str, str],
        sample: dict | None = None,
        snapshot_id: str | None = None,
        evaluation_protocol_ref: str | None = None,
    ) -> None:
        if stage not in ("A", "B", "C"):
            raise ValueError("invalid_stage")
        self.root = root
        self.stage = stage
        self.item_ids = list(item_ids)
        self.report_dir = root / "reports/eda" / source_id
        suffix = ".sample.json" if sample else ".json"
        self.results_path = self.report_dir / f"results_{stage.lower()}{suffix}"
        timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.run_id = f"{source_id}-{stage}-{timestamp}-{os.urandom(6).hex()}"
        self.figures_dir = (
            self.report_dir / ("figures_sample" if sample else "figures") / self.run_id
        )
        self.active: str | None = None
        self.processed: set[str] = set()
        commit = _git(root, "rev-parse", "HEAD")
        tree = _git(root, "status", "--porcelain", "--untracked-files=normal")
        dirty = None if tree is None else bool(tree)
        pin = dirty is not False or commit is None
        titles = template_titles(references["template"], self.item_ids)
        pinned_references = {}
        for key, original in references.items():
            path = original.resolve()
            external = not path.is_relative_to(root.resolve())
            if external:
                archive = self.report_dir / "runs" / self.run_id / "inputs"
                archive.mkdir(parents=True, exist_ok=True)
                path = archive / (re.sub(r"[^a-zA-Z0-9_-]", "_", key) + original.suffix)
                shutil.copy2(original, path)
            pinned_references[key] = {
                "path": path.relative_to(root.resolve()).as_posix(),
                "sha256": sha256(path) if pin or external else None,
            }
        self.results: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "source_id": source_id,
            "stage": stage,
            "run": {
                "run_id": self.run_id,
                "mode": "sample" if sample else "full",
                "execution_status": "running",
                "started_at": utc_now(),
                "finished_at": None,
                "git_commit": commit,
                "git_dirty": dirty,
                "environment": {"python": platform.python_version(), "libraries": libraries},
                "sample": sample,
                "requested_items": list(self.item_ids),
                "error": None,
                "requirements": template_requirements(references["template"], self.item_ids),
            },
            "scope": {
                "population": population,
                "resource_ids": [r["resource_id"] for r in resources],
                "snapshot_id": snapshot_id,
                "evaluation_protocol_ref": evaluation_protocol_ref,
            },
            "references": pinned_references,
            "resources": resources,
            "items": {
                item_id: {
                    "title": titles[item_id],
                    "status": "not_measured",
                    "reason": "Chưa thực hiện",
                    "basis": basis(item_id),
                    "tables": [],
                    "artifact_ids": [],
                }
                for item_id in self.item_ids
            },
            "artifacts": [],
            "flags": [],
        }
        if commit is None or dirty is None:
            self.results["run"]["provenance_reason"] = (
                "Git không cung cấp đủ commit/trạng thái làm việc."
            )
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.figures_dir.mkdir(parents=True, exist_ok=True)
        self._archive_existing()
        self.checkpoint()

    # Persistence ---------------------------------------------------------------------------

    def _archive_existing(self) -> None:
        """Keep the previous results file of this stage under runs/<its run_id>/."""
        if not self.results_path.is_file():
            return
        data = self.results_path.read_bytes()
        try:
            prior_id = json.loads(data).get("run", {}).get("run_id")
        except (ValueError, AttributeError):
            prior_id = None
        # Directory names come from a safe token, never from a path stored in old JSON.
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", str(prior_id)) if prior_id else None
        archive = (
            self.report_dir / "runs" / (safe or "legacy-" + hashlib.sha256(data).hexdigest()[:16])
        )
        archive.mkdir(parents=True, exist_ok=True)
        destination = archive / self.results_path.name
        if destination.exists() and destination.read_bytes() != data:
            destination = archive / (hashlib.sha256(data).hexdigest()[:16] + "-" + destination.name)
        if not destination.exists():
            destination.write_bytes(data)

    def checkpoint(self) -> None:
        payload = json.dumps(self.results, ensure_ascii=False, indent=2, allow_nan=False)
        temporary = self.results_path.with_name(f"{self.results_path.name}.{self.run_id}.tmp")
        temporary.write_text(payload, encoding="utf-8")
        os.replace(temporary, self.results_path)

    # Measurement -----------------------------------------------------------------------------

    @contextmanager
    def measure(self, item_id: str) -> Iterator[None]:
        """Run one item: reset it, record its tables, derive its status and save the file."""
        if self.results["run"]["execution_status"] != "running":
            raise RuntimeError("Lần chạy đã dừng; hãy Restart & Run All để tạo lần chạy mới.")
        item = self.results["items"][item_id]
        self.active = item_id
        item.update(status="not_measured", reason="Đang thực hiện", tables=[], artifact_ids=[])
        self.results["flags"] = [f for f in self.results["flags"] if f["item_id"] != item_id]
        for problem in self.results["flags"]:
            problem["table_refs"] = [r for r in problem["table_refs"] if r["item_id"] != item_id]
        self.results["artifacts"] = [
            a for a in self.results["artifacts"] if a["item_ids"] != [item_id]
        ]
        try:
            yield
            self._aggregate(item)
            validate_requirements(self.results, item_ids=[item_id])
            self.processed.add(item_id)
            self.checkpoint()
            _display_html(status_badge(item_id, item["status"], item["reason"]))
        except (Exception, KeyboardInterrupt) as error:
            # Engine messages may quote source values, so only the error class is kept.
            item["status"], item["reason"] = "not_measured", "Phép đo bị gián đoạn do lỗi thực thi."
            self._fail(
                item_id, type(error).__name__, "Phép đo bị gián đoạn; kiểm tra mã và đầu vào."
            )
            raise RuntimeError(
                f"Mục {item_id} bị gián đoạn ({type(error).__name__}); đã lưu lỗi an toàn."
            ) from None
        finally:
            self.active = None

    def _require_active(self) -> str:
        if self.active is None:
            raise RuntimeError("Chỉ ghi kết quả bên trong measure(item_id).")
        return self.active

    def _aggregate(self, item: dict) -> None:
        records = [r for t in item["tables"] for r in t["rows"]]
        if not records:
            if item["status"] in ("pass", "measured") or item["reason"] in (
                "Chưa thực hiện",
                "Đang thực hiện",
            ):
                raise ValueError("Mục không có kết quả hoặc lý do bỏ qua.")
            return
        item["status"], item["reason"] = summarize_rows(records, self.stage)

    def _fail(self, item_id: str | None, code: str, message: str) -> None:
        self.results["run"].update(
            execution_status="failed",
            finished_at=utc_now(),
            error={"item_id": item_id, "code": code, "message": message},
        )
        self.checkpoint()

    def flag(
        self,
        rule_id: str,
        problem: str,
        count: int | None,
        denominator: int | None,
        unit: str,
        table_ids: list[str],
        reason: str | None = None,
    ) -> None:
        """Record a quality problem; `reason` states its basis when it differs from `problem`."""
        item_id = self._require_active()
        flag_id = f"{item_id}.{rule_id}"
        if any(f["flag_id"] == flag_id for f in self.results["flags"]):
            raise ValueError("Trùng mã flag; cần quy tắc riêng cho từng phạm vi đo.")
        self.results["flags"].append(
            {
                "flag_id": flag_id,
                "item_id": item_id,
                "table_refs": [{"item_id": item_id, "table_id": t} for t in table_ids],
                "problem": problem,
                "count": count,
                "denominator": denominator,
                "unit": unit,
                "reason": reason or problem,
            }
        )

    def emit(
        self,
        table_id: str,
        title: str,
        columns: list[dict],
        rows: list[dict],
        population: str | None = None,
        filter: str | None = None,
    ) -> None:
        """Record a table of the active item, raise its flags and display it in full."""
        item_id = self._require_active()
        item = self.results["items"][item_id]
        if any(t["table_id"] == table_id for t in item["tables"]):
            raise ValueError("Trùng table_id trong mục.")
        columns = [*columns, text("status", "Trạng thái"), text("reason", "Lý do")]
        keys = {c["key"] for c in columns}
        rows = scalar(rows)
        if any(set(r) != keys for r in rows):
            raise ValueError(f"Cột và giá trị không khớp tại {item_id}/{table_id}.")
        scope_population = population or self.results["scope"]["population"]
        item["tables"].append(
            {
                "table_id": table_id,
                "title": title,
                "scope": {
                    "resource_ids": self.results["scope"]["resource_ids"],
                    "population": scope_population,
                    "filter": filter,
                },
                "columns": columns,
                "rows": rows,
            }
        )
        table_ref = {"item_id": item_id, "table_id": table_id}
        for record in rows:
            if "source_item_id" in record:
                status, _, inherited = resolve_reference(
                    self.results, record["source_item_id"], record["source_table_id"]
                )
                if record["status"] != status:
                    raise ValueError("Trạng thái dẫn chiếu khác kết quả nguồn.")
                # The flag stays owned by the source measurement; this table is added as a user.
                for problem in self.results["flags"]:
                    if problem["flag_id"] in inherited and table_ref not in problem["table_refs"]:
                        problem["table_refs"].append(table_ref)
            elif record["status"] == "deviation":
                if not record.get("rule_id"):
                    raise ValueError("Bản ghi deviation phải có rule_id để truy vết flag.")
                violation = next((c for c in columns if c["key"] == "violation_count"), {})
                denominator_key = violation.get("denominator_key")
                self.flag(
                    record["rule_id"],
                    record["reason"],
                    record.get("violation_count"),
                    record.get(denominator_key) if denominator_key else None,
                    violation.get("unit", "record"),
                    [table_id],
                )
        note = scope_population + (f" · {filter}" if filter else "")
        _display_html(table_html(title, columns, rows, note))

    def reference_row(
        self, source_item_id: str, source_table_id: str | None, **values: Any
    ) -> dict:
        status, reason, _ = resolve_reference(self.results, source_item_id, source_table_id)
        target = source_item_id + ("/" + source_table_id if source_table_id else "")
        return row(
            status,
            f"Dẫn chiếu {target}." + (" " + reason if reason else ""),
            source_item_id=source_item_id,
            source_table_id=source_table_id,
            **values,
        )

    def skip(self, status: str, reason: str) -> None:
        """Mark the active item as not applicable or not measurable, with its reason."""
        if status not in ("not_applicable", "not_measured") or not reason:
            raise ValueError("skip_requires_reason")
        item = self.results["items"][self._require_active()]
        item["status"], item["reason"] = status, reason

    def figure(
        self,
        name: str,
        fig: Any,
        note: str,
        *,
        role: str | None = None,
        table_ids: list[str] | None = None,
        series: dict[str, str] | None = None,
    ) -> None:
        """Display a required figure inline, save it as PNG and register it for the active item.

        `name` is a stable ASCII id; `note` states the population and denominator, and the
        run_id is appended.
        """
        import matplotlib.pyplot as plt

        item_id = self._require_active()
        if not re.fullmatch("[a-z][a-z0-9_]*", name):
            raise ValueError("figure_name_must_be_a_stable_ascii_id")
        source_tables = self.results["items"][item_id]["tables"]
        selected = [t for t in source_tables if t["table_id"] in (table_ids or [])]
        if table_ids is not None and (not table_ids or len(selected) != len(set(table_ids))):
            raise ValueError("figure_requires_existing_data_tables")
        if role and not selected:
            raise ValueError("figure_role_requires_data_tables")
        scopes = [t["scope"] for t in selected]
        same_scope = bool(scopes) and all(s == scopes[0] for s in scopes)
        if (
            role in ("numeric_distribution", "window_distribution", "failure_distribution")
            and not same_scope
        ):
            raise ValueError("distribution_tables_have_different_scopes")
        figure_scope = (
            scopes[0]
            if same_scope
            else {
                "table_scopes": [{"table_id": t["table_id"], "scope": t["scope"]} for t in selected]
            }
        )
        fig.text(
            0.0,
            -0.02,
            textwrap.fill(f"{note} · run {self.run_id}", width=135),
            fontsize=8,
            color="#555",
            ha="left",
            va="top",
        )
        _thousands(fig)
        stem = f"{item_id}_{name}"
        path = self.figures_dir / f"{stem}.png"
        fig.savefig(path)
        # Explicit PNG output works in both Jupyter and headless/Agg execution. The notebook
        # embeds the exact file registered below instead of relying on a backend repr.
        artifact_id = "fig_" + stem.replace(".", "_")
        _display(
            {"image/png": base64.b64encode(path.read_bytes()).decode("ascii")},
            {"absg_eda": {"kind": "figure", "run_id": self.run_id, "artifact_id": artifact_id}},
        )
        plt.close(fig)
        self.results["artifacts"].append(
            {
                "artifact_id": artifact_id,
                "kind": "figure",
                "path": path.relative_to(self.root).as_posix(),
                "item_ids": [item_id],
                "contains_source_data": False,
                **(
                    {
                        "role": role,
                        "table_refs": [
                            {"item_id": item_id, "table_id": t["table_id"]} for t in selected
                        ],
                        "scope": figure_scope,
                        "series": series or {},
                    }
                    if role
                    else {}
                ),
            }
        )
        self.results["items"][item_id]["artifact_ids"].append(artifact_id)

    def add_artifact(
        self, artifact_id: str, kind: str, path: Path, item_ids: list[str], source_data: bool
    ) -> None:
        self.results["artifacts"].append(
            {
                "artifact_id": artifact_id,
                "kind": kind,
                "path": path.relative_to(self.root).as_posix(),
                "item_ids": item_ids,
                "contains_source_data": source_data,
            }
        )
        for item_id in item_ids:
            self.results["items"][item_id]["artifact_ids"].append(artifact_id)

    # Completion ------------------------------------------------------------------------------

    def finish(self) -> None:
        """Validate the whole file, mark it completed and display the overview."""
        try:
            if self.processed != set(self.item_ids):
                raise ValueError("unprocessed_requested_items")
            validate(self.results, root=self.root)
            self.results["run"].update(execution_status="completed", finished_at=utc_now())
            validate(self.results, root=self.root)
            self.checkpoint()
        except (Exception, KeyboardInterrupt) as error:
            self._fail(
                None,
                type(error).__name__,
                "Kiểm tra tính nhất quán JSON chưa đạt; cần kiểm tra mã xuất kết quả.",
            )
            raise RuntimeError(
                "JSON chưa đạt kiểm tra nhất quán; lần chạy đã ghi failed."
            ) from None
        self.display_overview()
        _display(
            {"text/plain": f"EDA {self.run_id}: completed"},
            {
                "absg_eda": {
                    "kind": "completion",
                    "run_id": self.run_id,
                    "figure_ids": [
                        a["artifact_id"] for a in self.results["artifacts"] if a["kind"] == "figure"
                    ],
                }
            },
        )

    def display_overview(self) -> None:
        """Overview of the run: status of every item, flags and figures."""
        items = self.results["items"]
        counts = {s: sum(1 for i in items.values() if i["status"] == s) for s in STATUSES}
        tiles = "".join(
            f"<div style='display:inline-block;margin:0 18px 8px 0'>"
            f"<div style='font-size:22px;font-weight:bold;color:{STATUS_COLORS[s]}'>{n}</div>"
            f"<div>{STATUS_LABELS[s]}</div></div>"
            for s, n in counts.items()
        )
        figures = [a for a in self.results["artifacts"] if a["kind"] == "figure"]
        _display_html(
            f"<h3>Tổng quan lần chạy {html.escape(self.run_id)}</h3>{tiles}"
            f"<p>{len(self.results['flags'])} flags · {len(figures)} hình · kết quả: "
            f"<code>{html.escape(self.results_path.relative_to(self.root).as_posix())}</code></p>"
        )
        status_rows = [
            {"item_id": k, "title": v["title"], "status": v["status"], "reason": v["reason"]}
            for k, v in items.items()
        ]
        _display_html(
            table_html(
                "Trạng thái từng mục",
                [
                    text("item_id", "Mục"),
                    text("title", "Nội dung"),
                    text("status", "Trạng thái"),
                    text("reason", "Lý do"),
                ],
                status_rows,
            )
        )
        if self.results["flags"]:
            _display_html(
                table_html(
                    "Flags để đối chiếu với Data Quality Log trong report.md",
                    [
                        text("flag_id", "ID"),
                        text("problem", "Vấn đề"),
                        column("count", "Số lượng"),
                        column("denominator", "Mẫu số"),
                        text("unit", "Đơn vị"),
                    ],
                    self.results["flags"],
                )
            )


def validate(result: dict, *, root: Path | None = None) -> int:
    """Structural and arithmetic checks of a results file; returns the number of tables."""
    if not (
        set(result)
        == {
            "schema_version",
            "source_id",
            "stage",
            "run",
            "scope",
            "references",
            "resources",
            "items",
            "artifacts",
            "flags",
        }
    ):
        raise ResultValidationError("Sai khóa cấp gốc.")
    if not (result["schema_version"] == SCHEMA_VERSION and result["stage"] in ("A", "B", "C")):
        raise ResultValidationError("invalid_eda_result")
    run = result["run"]
    if root is not None:
        template = root / result["references"]["template"]["path"]
        if not (run.get("requirements") == template_requirements(template, run["requested_items"])):
            raise ResultValidationError("template_requirements_mismatch")
    if not (set(result["items"]) == set(run["requested_items"])):
        raise ResultValidationError("invalid_eda_result")
    if run["execution_status"] not in ("running", "completed", "failed"):
        raise ResultValidationError("invalid_eda_result")
    if not (
        run["mode"] in ("full", "sample") and (run["sample"] is None) == (run["mode"] == "full")
    ):
        raise ResultValidationError("invalid_eda_result")
    if not (run["started_at"].endswith("Z")):
        raise ResultValidationError("invalid_eda_result")
    if not (run["execution_status"] == "running" or run["finished_at"].endswith("Z")):
        raise ResultValidationError("invalid_eda_result")
    if not (run["execution_status"] != "completed" or run["error"] is None):
        raise ResultValidationError("invalid_eda_result")
    for reference in result["references"].values():
        if not (not Path(reference["path"]).is_absolute()):
            raise ResultValidationError("invalid_eda_result")
        pinned = run["git_dirty"] is not False or run["git_commit"] is None
        if not (not pinned or bool(reference["sha256"])):
            raise ResultValidationError("invalid_eda_result")
    resource_ids = {r["resource_id"] for r in result["resources"]}
    if not (len(resource_ids) == len(result["resources"])):
        raise ResultValidationError("invalid_eda_result")
    for resource in result["resources"]:
        if not (not Path(resource["path"]).is_absolute()):
            raise ResultValidationError("invalid_eda_result")
        if resource.get("path_base", "project") not in ("project", "input_root", "output_root"):
            raise ResultValidationError("invalid_eda_result")
    if not (set(result["scope"]["resource_ids"]) <= resource_ids):
        raise ResultValidationError("invalid_eda_result")
    artifact_ids = {a["artifact_id"] for a in result["artifacts"]}
    if not (len(artifact_ids) == len(result["artifacts"])):
        raise ResultValidationError("invalid_eda_result")
    tables: set[tuple[str, str]] = set()
    expected_flags: dict[str, set[tuple[str, str]]] = {}
    for item_id, item in result["items"].items():
        if not (set(item) == {"title", "status", "reason", "basis", "tables", "artifact_ids"}):
            raise ResultValidationError("invalid_eda_result")
        if not (
            item["status"] in STAGE_STATUSES[result["stage"]]
            and (item["status"] in ("pass", "measured") or item["reason"])
        ):
            raise ResultValidationError("invalid_eda_result")
        if not (all(ref["ref_id"] in result["references"] for ref in item["basis"])):
            raise ResultValidationError("invalid_eda_result")
        if not (set(item["artifact_ids"]) <= artifact_ids):
            raise ResultValidationError("invalid_eda_result")
        states = []
        for table in item["tables"]:
            key = (item_id, table["table_id"])
            if not (key not in tables and re.fullmatch("[a-z][a-z0-9_]*", table["table_id"])):
                raise ResultValidationError("invalid_eda_result")
            tables.add(key)
            columns = {c["key"]: c for c in table["columns"]}
            if not (len(columns) == len(table["columns"]) and {"status", "reason"} <= set(columns)):
                raise ResultValidationError("invalid_eda_result")
            for name, spec in columns.items():
                _check_column(name, spec, columns)
            for record in table["rows"]:
                if not (set(record) == set(columns)):
                    raise ResultValidationError(key)
                if not (
                    record["status"] in STAGE_STATUSES[result["stage"]]
                    and (record["status"] in ("pass", "measured") or record["reason"])
                ):
                    raise ResultValidationError(key)
                states.append(record["status"])
                for name, value in record.items():
                    _check_value(key, name, value, columns[name], record)
                if "source_item_id" in record:
                    if not ("rule_id" not in record):
                        raise ResultValidationError("Dòng dẫn chiếu không tạo quy tắc mới.")
                    status, _, inherited = resolve_reference(
                        result, record["source_item_id"], record["source_table_id"], (key,)
                    )
                    if not (record["status"] == status):
                        raise ResultValidationError("invalid_eda_result")
                    if not (record["status"] != "deviation" or inherited):
                        raise ResultValidationError("invalid_eda_result")
                    for flag_id in inherited:
                        expected_flags.setdefault(flag_id, set()).add(key)
                elif record["status"] == "deviation":
                    expected_flags.setdefault(f"{item_id}.{record['rule_id']}", set()).add(key)
        if states:
            if not (
                item["status"]
                == summarize_rows([{"status": s, "reason": "x"} for s in states], result["stage"])[
                    0
                ]
            ):
                raise ResultValidationError(item_id)
        else:
            if not (item["status"] not in ("pass", "measured") and item["reason"]):
                raise ResultValidationError("invalid_eda_result")
    flags = {}
    for problem in result["flags"]:
        if not (
            set(problem)
            == {
                "flag_id",
                "item_id",
                "table_refs",
                "problem",
                "count",
                "denominator",
                "unit",
                "reason",
            }
        ):
            raise ResultValidationError("invalid_eda_result")
        if not (problem["flag_id"].startswith(problem["item_id"] + ".")):
            raise ResultValidationError("invalid_eda_result")
        if not (problem["flag_id"] not in flags and problem["table_refs"]):
            raise ResultValidationError("invalid_eda_result")
        flags[problem["flag_id"]] = problem
        for name in ("count", "denominator"):
            if not (problem[name] is None or type(problem[name]) is int and problem[name] >= 0):
                raise ResultValidationError("invalid_eda_result")
        for ref in problem["table_refs"]:
            if (ref["item_id"], ref["table_id"]) not in tables:
                raise ResultValidationError("invalid_eda_result")
    for flag_id, keys in expected_flags.items():
        if flag_id not in flags:
            raise ResultValidationError(flag_id)
        refs = {(r["item_id"], r["table_id"]) for r in flags[flag_id]["table_refs"]}
        if not (keys <= refs):
            raise ResultValidationError(flag_id)
    for artifact in result["artifacts"]:
        if artifact["kind"] not in ("cache", "figure", "table", "other"):
            raise ResultValidationError("invalid_eda_result")
        if not (set(artifact["item_ids"]) <= set(result["items"])):
            raise ResultValidationError("invalid_eda_result")
        if not (not Path(artifact["path"]).is_absolute()):
            raise ResultValidationError("invalid_eda_result")
        if type(artifact["contains_source_data"]) is not bool:
            raise ResultValidationError("invalid_eda_result")
        if artifact.get("role"):
            if not (artifact["kind"] == "figure" and artifact.get("table_refs")):
                raise ResultValidationError("invalid_eda_result")
            for ref in artifact["table_refs"]:
                if ref["item_id"] not in artifact["item_ids"]:
                    raise ResultValidationError("invalid_eda_result")
                table = next(
                    t
                    for t in result["items"][ref["item_id"]]["tables"]
                    if t["table_id"] == ref["table_id"]
                )
                scope = artifact["scope"]
                if "table_scopes" in scope:
                    table_scope = {"table_id": table["table_id"], "scope": table["scope"]}
                    if table_scope not in scope["table_scopes"]:
                        raise ResultValidationError("figure_scope_mismatch")
                else:
                    if not (table["scope"] == scope):
                        raise ResultValidationError("figure_scope_mismatch")
        if root is not None and artifact["kind"] == "figure":
            path = (root / artifact["path"]).resolve()
            if not (path.is_relative_to(root.resolve()) and path.is_file()):
                raise ResultValidationError("missing_figure_file")
            if not (path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")):
                raise ResultValidationError("invalid_figure_png")
    validate_requirements(result)
    json.dumps(result, ensure_ascii=False, allow_nan=False)
    return len(tables)


def validate_requirements(result: dict, *, item_ids: list[str] | None = None) -> None:
    """Applicable measurements need their declared figures; feature plots cover every segment."""
    requirements = result["run"].get("requirements")
    if not (isinstance(requirements, dict)):
        raise ResultValidationError("missing_requirements_manifest")
    for item_id, spec in requirements.items():
        if item_ids is not None and item_id not in item_ids:
            continue
        item = result["items"][item_id]
        if item["status"] in ("not_applicable", "not_measured"):
            continue
        figures = [
            a for a in result["artifacts"] if a["kind"] == "figure" and item_id in a["item_ids"]
        ]
        for role in spec.get("figure_roles", []):
            if not (any(a.get("role") == role for a in figures)):
                raise ResultValidationError(
                    (
                        item_id,
                        "missing_required_figure",
                        role,
                    )
                )
        for requirement in spec.get("figures_if_table", []):
            matching = [
                t for t in item["tables"] if fnmatchcase(t["table_id"], requirement["table"])
            ]
            if requirement.get("positive_column"):
                matching = [
                    t
                    for t in matching
                    if any((r[requirement["positive_column"]] or 0) > 0 for r in t["rows"])
                ]
            if not (sum(a.get("role") == requirement["role"] for a in figures) >= len(matching)):
                raise ResultValidationError(
                    (
                        item_id,
                        "missing_required_figure",
                        requirement["role"],
                    )
                )
        if "numeric_feature_columns" in spec:
            distributions = [t for t in item["tables"] if t["table_id"].startswith("feature_")]
            if not (distributions):
                raise ResultValidationError((item_id, "missing_feature_tables"))
            expected: dict[str, set[tuple[str, str]]] = {"numeric": set(), "categorical": set()}
            for table in distributions:
                for row in table["rows"]:
                    kind = row["feature_type"]
                    if kind not in expected:
                        raise ResultValidationError("unknown_feature_type")
                    if not (
                        set(spec[kind + "_feature_columns"]) <= {c["key"] for c in table["columns"]}
                    ):
                        raise ResultValidationError((item_id, "missing_required_columns"))
                    expected[kind].add((row["feature"], row["segment"]))
                    for key in ("distinct_values", "observed_count", "denominator"):
                        if not (type(row[key]) is int and row[key] >= 0):
                            raise ResultValidationError((item_id, key))
                    if not (row["observed_count"] <= row["denominator"]):
                        raise ResultValidationError("invalid_eda_result")
                    if kind == "numeric":
                        if not (
                            type(row["zero_units"]) is int
                            and 0 <= row["zero_units"] <= row["observed_count"]
                        ):
                            raise ResultValidationError("invalid_eda_result")
                    if kind == "numeric" and row["observed_count"]:
                        if not (
                            row["distinct_values"] > 0
                            and all(
                                row[k] is not None
                                for k in ("p50", "p90", "p99", "maximum", "zero_fraction_observed")
                            )
                        ):
                            raise ResultValidationError("uncomputed_feature_statistics")
            for kind, pairs in expected.items():
                actual = {
                    (a.get("series", {}).get("feature"), a.get("series", {}).get("segment"))
                    for a in figures
                    if a.get("role") == kind + "_distribution"
                }
                if not (pairs == actual):
                    raise ResultValidationError(
                        (item_id, "incomplete_feature_segment_figures", kind)
                    )


def _check_column(name: str, spec: dict, columns: dict) -> None:
    if not (re.fullmatch("[a-z][a-z0-9_]*", name)):
        raise ResultValidationError(name)
    if spec["type"] not in ("string", "integer", "number", "boolean"):
        raise ResultValidationError("invalid_eda_result")
    if spec["type"] not in ("integer", "number"):
        return
    if not (spec.get("unit")):
        raise ResultValidationError("invalid_eda_result")
    if "formula" in spec:
        return
    denominator = spec.get("denominator_key")
    if not (denominator in columns if denominator else spec.get("denominator_reason")):
        raise ResultValidationError("invalid_eda_result")
    if spec["unit"] in ("percent", "fraction"):
        numerator = spec.get("numerator_key")
        if not (numerator in columns and denominator in columns):
            raise ResultValidationError("invalid_eda_result")


def _check_value(key: tuple, name: str, value: Any, spec: dict, record: dict) -> None:
    if value is None:
        if not (name == "reason" or record["reason"]):
            raise ResultValidationError((key, name, "null thiếu lý do"))
        return
    kind = spec["type"]
    valid = (
        isinstance(value, str)
        if kind == "string"
        else type(value) is int
        if kind == "integer"
        else type(value) is bool
        if kind == "boolean"
        else type(value) in (int, float) and math.isfinite(value)
    )
    if not (valid):
        raise ResultValidationError((key, name))
    if name.endswith("_count"):
        if not (value >= 0):
            raise ResultValidationError((key, name))
    if spec.get("unit") in ("percent", "fraction") and "formula" not in spec:
        numerator, denominator = record[spec["numerator_key"]], record[spec["denominator_key"]]
        if not (denominator > 0):
            raise ResultValidationError("invalid_eda_result")
        scale = 100 if spec["unit"] == "percent" else 1
        if not (0 <= value <= scale):
            raise ResultValidationError("invalid_eda_result")
        if not (math.isclose(value, scale * numerator / denominator, rel_tol=1e-14, abs_tol=1e-14)):
            raise ResultValidationError("invalid_eda_result")
    if spec.get("formula") == "(measured - documented) / documented * 100":
        expected = 100 * (record["measured"] - record["documented"]) / record["documented"]
        if not (math.isclose(value, expected, rel_tol=1e-14, abs_tol=1e-14)):
            raise ResultValidationError("invalid_eda_result")


def execute(path: Path, timeout: int | None = None) -> None:
    """Run a notebook from a fresh kernel and save it with its outputs, also when a cell fails.

    Saving the outputs is what makes the notebook the readable primary artifact.
    """
    import nbformat
    from nbclient import NotebookClient

    notebook = nbformat.read(path, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=timeout,
        kernel_name="python3",
        resources={"metadata": {"path": str(path.parent)}},
    )
    try:
        client.execute()
        validate_notebook_outputs(notebook)
    finally:
        nbformat.write(notebook, path)


def validate_notebook_outputs(notebook: Any) -> None:
    """A saved executed notebook must embed all figures announced by each completed EDA run."""
    images: dict[str, set[str]] = {}
    completions = []
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code" or not "".join(cell["source"]).strip():
            continue
        if not (cell.get("execution_count") is not None):
            raise ResultValidationError("unexecuted_notebook_cell")
        for output in cell.get("outputs", []):
            if not (output["output_type"] != "error"):
                raise ResultValidationError("notebook_error_output")
            tag = output.get("metadata", {}).get("absg_eda", {})
            if tag.get("kind") == "figure":
                if not (output.get("data", {}).get("image/png")):
                    raise ResultValidationError("missing_inline_png")
                images.setdefault(tag["run_id"], set()).add(tag["artifact_id"])
            elif tag.get("kind") == "completion":
                completions.append(tag)
    if not (completions):
        raise ResultValidationError("missing_notebook_completion")
    for completed in completions:
        if not (set(completed["figure_ids"]) == images.get(completed["run_id"], set())):
            raise ResultValidationError("incomplete_inline_figures")
