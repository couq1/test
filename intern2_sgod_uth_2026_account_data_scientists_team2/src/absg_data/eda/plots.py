"""Build and record figures from aggregate tables, without queries or population changes."""

from __future__ import annotations

from typing import Any

from absg_data.eda import results as eda


def distribution(
    data: dict, title: str, value_label: str, unit_label: str, *, fraction: bool = False
) -> Any:
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    fig, (histogram, ecdf) = plt.subplots(1, 2, figsize=(11, 4))
    if not data["n"]:
        for ax in (histogram, ecdf):
            ax.text(0.5, 0.5, "Không có giá trị quan sát", ha="center", transform=ax.transAxes)
    else:
        bins, points = data["histogram"], data["ecdf"]
        histogram.stairs(
            [r["count"] for r in bins],
            [bins[0]["lower"], *[r["upper"] for r in bins]],
            fill=True,
        )
        ecdf.step(
            [r["value"] for r in points], [r["cumulative_fraction"] for r in points], where="post"
        )
        for ax in (histogram, ecdf):
            ax.set_xscale(
                data["scale"],
                **({"linthresh": data["linthresh"]} if data["scale"] == "symlog" else {}),
            )
    suffix = (
        f"\nThang symlog; tuyến tính khi |x| ≤ {data['linthresh']:g}"
        if data["scale"] == "symlog"
        else "\nThang log"
        if data["scale"] == "log"
        else ""
    )
    for ax in (histogram, ecdf):
        ax.set_xlabel(value_label + suffix)
        if fraction:
            ax.xaxis.set_major_formatter(PercentFormatter(1))
    histogram.set_ylabel("Số " + unit_label)
    ecdf.set_ylabel("Tỷ lệ tích lũy — ECDF")
    ecdf.set_ylim(0, 1.02)
    ecdf.yaxis.set_major_formatter(PercentFormatter(1))
    fig.suptitle(title, x=0.02, ha="left")
    return fig


def ccdf(rows: list[dict], title: str, value_label: str) -> Any:
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    fig, ax = plt.subplots()
    if rows:
        if any(r["value"] <= 0 for r in rows):
            raise ValueError("log_ccdf_requires_positive_values")
        x, y = eda.ccdf([(r["value"], r["count"]) for r in rows])
        ax.step(x, y, where="pre")
        ax.set_xscale("log")
        ax.set_yscale("log")
    else:
        ax.text(0.5, 0.5, "Không có quan sát", ha="center", transform=ax.transAxes)
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title(title)
    ax.set_xlabel(value_label + " — thang log")
    ax.set_ylabel("P(X ≥ x) — thang log")
    return fig


def lorenz(points: list[dict], summary: dict) -> Any:
    """Ascending Lorenz curve and the exact boundary of the smallest top group reaching 80%."""
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    accounts, events = summary["accounts"], summary["events"]
    fig, ax = plt.subplots()
    ax.plot(
        [0, *[p["accounts"] / accounts for p in points]],
        [0, *[p["events"] / events for p in points]],
    )
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
    x = 1 - summary["accounts_for_80pct"] / accounts
    y = 1 - summary["events_for_80pct"] / events
    ax.scatter([x], [y], color=eda.PALETTE[3], zorder=3)
    ax.annotate(
        f"Nhóm lớn nhất {1 - x:.2%} tài khoản tạo {1 - y:.2%} sự kiện (≥ 80%)",
        (x, y),
        xytext=(0.02, 0.85),
        textcoords="axes fraction",
        arrowprops={"arrowstyle": "->"},
        fontsize=9,
    )
    ax.set_title(f"Mức tập trung sự kiện — Gini {summary['gini']:.4f}")
    ax.set_xlabel("Tỷ lệ tài khoản, xếp tăng dần theo số sự kiện")
    ax.set_ylabel("Tỷ lệ sự kiện tích lũy")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    return fig


def matrix(
    rows: list[dict],
    title: str,
    *,
    left: str = "left",
    right: str = "right",
    value: str = "rho",
    cluster: bool = False,
) -> Any:
    import matplotlib.pyplot as plt
    import numpy as np

    labels = sorted({r[left] for r in rows} | {r[right] for r in rows})
    values = np.full((len(labels), len(labels)), np.nan)
    for r in rows:
        if r[value] is not None:
            i, j = labels.index(r[left]), labels.index(r[right])
            values[i, j] = values[j, i] = r[value]
    order = list(range(len(labels)))
    if cluster and len(labels) > 1:
        from scipy.cluster.hierarchy import leaves_list, linkage
        from scipy.spatial.distance import squareform

        if np.nanmax(np.abs(values), initial=0) > 1 + 1e-12:
            raise ValueError("association_outside_unit_interval")
        distance = np.clip(1 - np.nan_to_num(np.abs(values), nan=0), 0, 1)
        np.fill_diagonal(distance, 0)
        order = list(leaves_list(linkage(squareform(distance, checks=False), method="average")))
    labels = [labels[i] for i in order]
    values = values[np.ix_(order, order)]
    fig, ax = plt.subplots(figsize=(9, 7))
    if labels:
        im = ax.imshow(
            np.ma.masked_invalid(values),
            vmin=-1 if value == "rho" else 0,
            vmax=1,
            cmap="RdBu_r" if value == "rho" else "viridis",
        )
        ax.set_xticks(range(len(labels)), labels, rotation=70, ha="right")
        ax.set_yticks(range(len(labels)), labels)
        bar = fig.colorbar(im, ax=ax)
        for threshold in (-0.7, 0.7) if value == "rho" else (0.5,):
            bar.ax.axhline(threshold, color="gray", linestyle="--")
    else:
        ax.text(0.5, 0.5, "Không có cặp đủ điều kiện", ha="center", transform=ax.transAxes)
    ax.set_title(title)
    return fig


def psi(rows: list[dict], title: str, key: str) -> Any:
    import matplotlib.pyplot as plt

    available = [r for r in rows if r.get("psi") is not None]
    fig, ax = plt.subplots(figsize=(9, max(4, len(available) * 0.25)))
    if available:
        ax.barh([str(r[key]) for r in available], [r["psi"] for r in available])
    else:
        ax.text(0.5, 0.5, "Không có hai phân phối đủ dữ liệu", ha="center", transform=ax.transAxes)
    for threshold in (0.1, 0.25):
        ax.axvline(threshold, linestyle="--", color="gray", label=f"PSI {threshold:.2f}")
    ax.set_title(title)
    ax.set_xlabel("PSI")
    ax.legend()
    return fig


def plot_table(book: Any, table_id, title, columns, rows, *, population, filter=None):
    book.emit(
        table_id,
        title,
        columns,
        [eda.row("pass" if book.stage == "A" else "measured", **r) for r in rows],
        population=population,
        filter=filter,
    )


def show_plot(book: Any, name, fig, note, *, role, table_ids, series=None):
    if fig.get_layout_engine() is None:
        fig.tight_layout()
    book.figure(name, fig, note, role=role, table_ids=table_ids, series=series)


def distribution_plot(
    book: Any, data, column, table_id, *, role, unit, population, filter=None, series=None
):
    histogram_id, ecdf_id = (table_id + "_histogram", table_id + "_ecdf")
    histogram_columns = [
        eda.column("bin", "Bin", unit="bin"),
        eda.column("lower", "Cận dưới", "number", unit),
        eda.column("upper", "Cận trên", "number", unit),
        eda.column("count", "Số quan sát", unit="observation"),
        eda.column("denominator", "Mẫu số", unit="observation"),
    ]
    ecdf_columns = [
        eda.column("value", "Giá trị", "number", unit),
        eda.column("frequency", "Tần suất tại giá trị", unit="observation"),
        eda.column("cumulative_count", "Số tích lũy", unit="observation"),
        eda.column("denominator", "Mẫu số", unit="observation"),
        eda.column(
            "cumulative_fraction",
            "Tỷ lệ tích lũy",
            "number",
            "fraction",
            numerator="cumulative_count",
            denominator="denominator",
        ),
    ]
    plot_table(
        book,
        histogram_id,
        "Histogram — " + column,
        histogram_columns,
        data["histogram"],
        population=population,
        filter=filter,
    )
    parameters_id = table_id + "_parameters"
    book.emit(
        parameters_id,
        "Tham số hiển thị — " + column,
        [
            eda.text("scale", "Thang hiển thị"),
            eda.text("bin_method", "Phương pháp chia bin"),
            eda.column("linthresh", "Ngưỡng tuyến tính symlog", "number", unit),
            eda.column("observed_count", "Số quan sát", unit="observation"),
        ],
        [
            eda.row(
                "pass" if book.stage == "A" else "measured",
                reason=None
                if data["linthresh"] is not None
                else "Ngưỡng tuyến tính chỉ áp dụng cho thang symlog.",
                scale=data["scale"],
                bin_method=data["bin_method"],
                linthresh=data["linthresh"],
                observed_count=data["n"],
            )
        ],
        population=population,
        filter=filter,
    )
    plot_table(
        book,
        ecdf_id,
        "ECDF — " + column,
        ecdf_columns,
        data["ecdf"],
        population=population,
        filter=filter,
    )
    segment = f" — {series['segment']}" if series and "segment" in series else ""
    median = next((r["value"] for r in data["ecdf"] if r["cumulative_fraction"] >= 0.5), None)
    title = f"{column}{segment}: n={data['n']:,}" + (
        "; không có giá trị quan sát" if median is None else f"; trung vị {median:g}"
    )
    fig = distribution(
        data, title, column + " [" + unit + "]", "quan sát", fraction=unit == "fraction_value"
    )
    show_plot(
        book,
        table_id,
        fig,
        f"{population}; n={data['n']:,}; {data['bin_method']}; "
        f"ECDF tại các điểm vẽ chính xác, lược bước ≤ {100 / data['ecdf_steps']:g} điểm %",
        role=role,
        table_ids=[histogram_id, ecdf_id, parameters_id],
        series=series,
    )


def ccdf_plot(book: Any, table_id, title, counts, *, role, unit, population):
    rows = [dict(value=v, count=int(n)) for v, n in counts]
    plot_table(
        book,
        table_id + "_counts",
        title,
        [
            eda.column("value", "Giá trị", "number", unit),
            eda.column("count", "Số đơn vị", unit="observation"),
        ],
        rows,
        population=population,
    )
    fig = ccdf(rows, title, unit)
    show_plot(
        book,
        table_id,
        fig,
        population + f"; n={sum(r['count'] for r in rows):,}",
        role=role,
        table_ids=[table_id + "_counts"],
    )


MISSING_TOKEN = "(thiếu)"


def category_frequency(
    groups: dict[str, list[tuple[str, int]]], denominator: dict[str, int]
) -> Any:
    """A2.3: one horizontal bar panel per field, sorted by count, missing as a grey bar.

    Each panel is as tall as its number of bars and uses a log axis when its counts span more
    than three orders of magnitude, so rare tokens stay visible.
    """
    import matplotlib.pyplot as plt

    heights = [len(bars) + 1 for bars in groups.values()]
    fig, axes = plt.subplots(
        len(groups),
        1,
        figsize=(9.5, 0.8 + 0.3 * sum(heights)),
        gridspec_kw={"height_ratios": heights},
        squeeze=False,
    )
    rarest = None
    for ax, (label, bars) in zip(axes[:, 0], groups.items(), strict=True):
        ordered = sorted(bars, key=lambda bar: (bar[0] == MISSING_TOKEN, -bar[1], bar[0]))
        tokens = [token for token, _ in ordered][::-1]
        counts = [count for _, count in ordered][::-1]
        colors = [eda.MISSING_COLOR if t == MISSING_TOKEN else eda.PALETTE[0] for t in tokens]
        drawn = ax.barh(tokens, counts, color=colors)
        ax.bar_label(drawn, labels=[f"{c:,}" for c in counts], padding=3, fontsize=8)
        positive = [c for c in counts if c > 0]
        if positive and eda.needs_log_scale(min(positive), max(positive)):
            ax.set_xscale("log")
            ax.set_xlabel("Số bản ghi — thang log")
        else:
            ax.set_xlabel("Số bản ghi")
        ax.set_title(f"{label} — {len(bars)} giá trị", fontsize=10)
        ax.grid(axis="y", visible=False)
        for token, count in bars:
            share = count / denominator[label]
            if count and (rarest is None or share < rarest[0]):
                rarest = (share, label, token)
    if rarest:
        fig.suptitle(
            f"Giá trị hiếm nhất chiếm {100 * rarest[0]:.4f}% bản ghi ({rarest[1]})",
            x=0.01,
            ha="left",
            fontweight="bold",
        )
    return fig


def missing_rates(rates: list[tuple[str, float]], field_count: int) -> Any:
    """A4.1: fields with a positive missing rate only, sorted descending, on a 0–100% axis."""
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    shown = sorted((r for r in rates if r[1] > 0), key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(9.5, 0.9 + 0.32 * max(1, len(shown))))
    if shown:
        drawn = ax.barh([label for label, _ in shown], [rate for _, rate in shown])
        ax.bar_label(drawn, labels=[f"{rate:.2f}%" for _, rate in shown], padding=3, fontsize=8)
        top_label, top_rate = shown[-1]
        ax.set_title(
            f"{top_label} thiếu {top_rate:.1f}%; {len(shown)}/{field_count} trường có giá trị thiếu"
        )
    else:
        ax.text(0.5, 0.5, "Không trường nào có giá trị thiếu", ha="center", transform=ax.transAxes)
        ax.set_title(f"0/{field_count} trường có giá trị thiếu")
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.grid(axis="y", visible=False)
    return fig


def missing_patterns(
    distributions: dict[str, list[tuple[int, int]]],
    combinations: dict[str, list[tuple[str, int]]],
    totals: dict[str, int],
) -> Any:
    """A4.2: per file, records by number of missing fields and the five commonest combinations
    of at least two fields missing together."""
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(
        len(distributions),
        2,
        figsize=(12, 3.6 * len(distributions)),
        gridspec_kw={"width_ratios": [1, 1.6]},
        squeeze=False,
    )
    incomplete = []
    for (left, right), (label, distribution) in zip(axes, distributions.items(), strict=True):
        counts = [count for _, count in distribution]
        left.bar([str(n) for n, _ in distribution], counts)
        positive = [c for c in counts if c > 0]
        log = bool(positive) and eda.needs_log_scale(min(positive), max(positive))
        if log:
            left.set_yscale("log")
        left.set_ylabel("Số bản ghi" + (" — thang log" if log else ""))
        left.set_xlabel("Số trường thiếu trên một bản ghi")
        left.set_title(label, fontsize=10)
        complete = next((c for n, c in distribution if n == 0), 0)
        incomplete.append((1 - complete / totals[label], label))
        combos = combinations.get(label, [])
        if combos:
            names = [fields.replace("; ", "\n+ ") for fields, _ in combos][::-1]
            values = [count for _, count in combos][::-1]
            drawn = right.barh(names, values, color=eda.PALETTE[1])
            right.bar_label(drawn, labels=[f"{c:,}" for c in values], padding=3, fontsize=8)
            if eda.needs_log_scale(min(values), max(values)):
                right.set_xscale("log")
                right.set_xlabel("Số bản ghi — thang log")
            else:
                right.set_xlabel("Số bản ghi")
            right.tick_params(axis="y", labelsize=8)
            right.set_title("5 tổ hợp ≥ 2 trường cùng thiếu", fontsize=10)
        else:
            right.text(
                0.5,
                0.5,
                "Không có bản ghi thiếu ≥ 2 trường",
                ha="center",
                transform=right.transAxes,
            )
            right.set_axis_off()
    worst = max(incomplete)
    fig.suptitle(
        f"{100 * worst[0]:.1f}% bản ghi của {worst[1]} thiếu ít nhất một trường",
        x=0.01,
        ha="left",
        fontweight="bold",
    )
    return fig


def missing_heatmap(
    fields: list[str], blocks: list[str], percents: list[list[float | None]], block_label: str
) -> Any:
    """A7.3: field × time block missing rate on a fixed 0–100% colour scale; empty blocks blank."""
    import matplotlib.pyplot as plt
    import numpy as np

    grid = np.array([[np.nan if v is None else v for v in row] for row in percents], dtype=float)
    fig, ax = plt.subplots(figsize=(min(14, 2.5 + 0.6 * len(blocks)), 1.2 + 0.45 * len(fields)))
    image = ax.imshow(np.ma.masked_invalid(grid), aspect="auto", cmap="viridis", vmin=0, vmax=100)
    ax.set_xticks(range(len(blocks)), blocks, rotation=45, ha="right")
    ax.set_yticks(range(len(fields)), fields)
    ax.set_xlabel(block_label)
    ax.grid(False)
    for i, row in enumerate(grid):
        for j, value in enumerate(row):
            if not np.isnan(value):
                ax.text(
                    j,
                    i,
                    f"{value:.0f}",
                    ha="center",
                    va="center",
                    fontsize=7,
                    color="white" if value < 60 else "black",
                )
    fig.colorbar(image, ax=ax, label="Tỷ lệ thiếu (%)")
    spreads = [
        (float(np.nanmax(row) - np.nanmin(row)), field)
        for field, row in zip(fields, grid, strict=True)
        if not np.all(np.isnan(row))
    ]
    if spreads:
        spread, field = max(spreads)
        ax.set_title(f"Biến động lớn nhất theo thời gian: {field} ({spread:.1f} điểm %)")
    return fig
