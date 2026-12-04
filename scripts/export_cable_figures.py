"""Recreate the public Gantt/CSV from the bundled teaching fixture only.

uv run --with matplotlib python scripts/export_cable_figures.py
"""

from __future__ import annotations

import csv
import re
from datetime import timedelta
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib import font_manager

from aps_agent_foundry.connectors.cable_files import load_cable_sample
from aps_agent_foundry.schemas import CablePlan, CableScenario
from aps_agent_foundry.services.cable_run import training_scenario
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "assets"
COLORS = {"CBL-01": "#117367", "CBL-02": "#a55426", "CBL-03": "#426993"}


def export_csv(plans: list[CablePlan]) -> None:
    path = OUTPUT / "schedule-comparison.csv"
    with path.open("w", encoding="utf-8", newline="") as out:
        out.write("\ufeff")
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "方案",
                "快照",
                "版本",
                "类型",
                "订单行",
                "盘号",
                "盘长米",
                "工序",
                "机台",
                "开始分钟",
                "生产开始分钟",
                "结束分钟",
            ]
        )
        for label, plan in zip(("基线", "检修并提权"), plans, strict=True):
            prefix = [label, plan.snapshot_id, plan.plan_version]
            for task in plan.tasks:
                writer.writerow(
                    [
                        *prefix,
                        "生产",
                        task.order_id,
                        task.reel_no,
                        task.length_m,
                        task.process_name,
                        task.machine_id,
                        task.start_min,
                        task.run_start_min,
                        task.end_min,
                    ]
                )
            for stop in plan.scenario.downtime:
                writer.writerow(
                    [
                        *prefix,
                        "检修",
                        "",
                        "",
                        "",
                        "",
                        stop.machine_id,
                        stop.start_min,
                        "",
                        stop.end_min,
                    ]
                )


def main() -> None:
    snapshot = load_cable_sample()
    plans = [
        solve_cable_schedule(snapshot, case) for case in (CableScenario(), training_scenario())
    ]
    if not all(p.validation.passed and p.tasks for p in plans):
        raise ValueError("教学情景未得到通过复核的工序，保留已有插图。")
    export_csv(plans)
    font = next(
        (
            name
            for name in ("Microsoft YaHei", "Noto Sans CJK SC", "PingFang SC")
            if any(f.name == name for f in font_manager.fontManager.ttflist)
        ),
        None,
    )
    if font is None:
        raise RuntimeError(
            "生成中文图表需要安装 Microsoft YaHei、Noto Sans CJK SC 或 PingFang SC。"
        )
    background = "#f7f9f6"
    mpl.rcParams.update(
        {
            "font.family": font,
            "svg.fonttype": "path",
            "svg.hashsalt": "cable-pilot",
            "text.color": "#173c39",
        }
    )
    fig, axes = plt.subplots(2, 1, figsize=(12, 6.4))
    fig.set_facecolor(background)
    fig.subplots_adjust(top=0.77, bottom=0.13, left=0.13, right=0.95, hspace=0.72)
    fig.text(0.055, 0.915, "一班线缆订单的两版草案", fontsize=24, weight="bold")
    fig.text(
        0.055,
        0.85,
        "同色块为同一工单，块内为单号末两位 / 盘号。每道工序包含准备与加工。",
        fontsize=12,
    )
    machines = ["TWIST-1", "SHEATH-1", "QC-1"]
    stop_time = max(s.end_min for s in snapshot.shifts)
    for ax, plan, title in zip(axes, plans, ("常规基线", "护套线检修 · 优先 CBL-02"), strict=True):
        ax.set_facecolor(background)
        ax.set_title(title, loc="left", fontsize=14, weight="bold")
        ax.set_title(
            f"合计延期 {sum(o.delay_min for o in plan.orders)} 分钟", loc="right", fontsize=11
        )
        for t in plan.tasks:
            y = machines.index(t.machine_id)
            ax.barh(
                y,
                t.end_min - t.start_min,
                left=t.start_min,
                height=0.72,
                color=COLORS[t.order_id],
                edgecolor=background,
            )
            ax.text(
                (t.start_min + t.end_min) / 2,
                y,
                f"{t.order_id[-2:]}/{t.reel_no}",
                color="white",
                ha="center",
                va="center",
                fontsize=8,
            )
        for stop in plan.scenario.downtime:
            ax.barh(
                machines.index(stop.machine_id),
                stop.end_min - stop.start_min,
                left=stop.start_min,
                height=0.72,
                color="#e9e0d0",
                edgecolor="#a38964",
                hatch="//",
            )
            ax.text(
                (stop.start_min + stop.end_min) / 2,
                machines.index(stop.machine_id),
                "检修",
                ha="center",
                va="center",
                fontsize=9,
            )
        for index, machine in enumerate(machines):
            windows = sorted(
                (w.start_min, w.end_min) for w in snapshot.shifts if w.machine_id == machine
            )
            for (_, end), (start, _) in zip(windows, windows[1:], strict=False):
                if start > end:
                    ax.barh(index, start - end, left=end, height=0.7, color="#dce0dc", zorder=0)
        ticks = list(range(0, stop_time + 1, 60))
        ax.set_xticks(
            ticks, [(snapshot.origin + timedelta(minutes=m)).strftime("%H:%M") for m in ticks]
        )
        ax.set_yticks(range(3), ["成缆", "护套挤出", "检验收盘"])
        ax.invert_yaxis()
        ax.set_xlim(0, stop_time)
        ax.grid(axis="x", linestyle=":", color="#b7c4c0")
        ax.tick_params(length=0, pad=6)
        ax.set_axisbelow(True)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.text(
        0.13,
        0.035,
        "灰色为停班时段。阻塞工单单列在工作台，图中仅绘制已通过独立复核的工序。",
        fontsize=10,
    )
    svg = OUTPUT / "schedule-comparison.svg"
    fig.savefig(svg, metadata={"Date": None})
    svg.write_text(
        re.sub(
            r'\bd="([^"]+)"',
            lambda m: 'd="' + " ".join(m[1].split()) + '"',
            svg.read_text(encoding="utf-8"),
        ),
        encoding="utf-8",
    )
    fig.savefig(OUTPUT / "schedule-comparison.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
