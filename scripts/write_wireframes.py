"""Draw dashboard wireframes and a star-schema diagram for the README."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images"

NAVY = "#1F4E79"
TEAL = "#2E75B6"
SLATE = "#5B6770"
PALE = "#F4F7FA"
CARD = "#E8F0F7"
LINE = "#C5D0DA"


def box(ax, x, y, w, h, title, subtitle="", fill=CARD):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.02",
        linewidth=1.0,
        edgecolor=NAVY,
        facecolor=fill,
    )
    ax.add_patch(patch)
    ax.text(x + 0.015, y + h - 0.035, title, fontsize=9, color=NAVY, fontweight="bold", va="top")
    if subtitle:
        ax.text(x + 0.015, y + h - 0.07, subtitle, fontsize=7.5, color=SLATE, va="top")


def page_canvas(title: str):
    fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=120)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.add_patch(Rectangle((0, 0.93), 1, 0.07, facecolor=NAVY, edgecolor=NAVY))
    ax.text(0.02, 0.965, "Field service operations", color="white", fontsize=13, fontweight="bold", va="center")
    ax.text(0.98, 0.965, title, color="white", fontsize=11, va="center", ha="right")
    return fig, ax


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(pad=0.2)
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def overview() -> None:
    fig, ax = page_canvas("Overview")
    box(ax, 0.02, 0.80, 0.18, 0.10, "Month", "slicer", PALE)
    box(ax, 0.21, 0.80, 0.18, 0.10, "Region", "slicer", PALE)
    box(ax, 0.40, 0.80, 0.18, 0.10, "Category", "slicer", PALE)
    box(ax, 0.60, 0.80, 0.09, 0.10, "Jobs", "Job Count")
    box(ax, 0.70, 0.80, 0.09, 0.10, "Backlog", "Open Jobs")
    box(ax, 0.80, 0.80, 0.09, 0.10, "SLA %", "SLA Met %")
    box(ax, 0.90, 0.80, 0.08, 0.10, "Hours", "Avg turnaround")
    box(ax, 0.02, 0.42, 0.58, 0.35, "Jobs opened by month", "line chart  ·  DimDate[month_year] × Jobs Opened")
    box(ax, 0.62, 0.42, 0.36, 0.35, "SLA Met % by region", "bar chart")
    box(ax, 0.02, 0.04, 0.48, 0.35, "Jobs by category", "column chart")
    box(ax, 0.52, 0.04, 0.46, 0.35, "Region summary", "table: jobs, backlog, SLA %, turnaround")
    save(fig, "overview-wireframe.png")


def backlog() -> None:
    fig, ax = page_canvas("Backlog")
    box(ax, 0.02, 0.80, 0.20, 0.10, "Region", "slicer", PALE)
    box(ax, 0.23, 0.80, 0.20, 0.10, "Priority", "slicer", PALE)
    box(ax, 0.45, 0.80, 0.13, 0.10, "Backlog", "open jobs")
    box(ax, 0.59, 0.80, 0.13, 0.10, "Avg age", "days")
    box(ax, 0.73, 0.80, 0.12, 0.10, "Over 7 days", "aged backlog")
    box(ax, 0.86, 0.80, 0.12, 0.10, "Critical", "open P1")
    box(ax, 0.02, 0.42, 0.48, 0.35, "Backlog by region", "bar chart")
    box(ax, 0.52, 0.42, 0.46, 0.35, "Open jobs by status", "column chart")
    box(ax, 0.02, 0.04, 0.96, 0.35, "Backlog detail", "table: region, category, priority, backlog, average age")
    save(fig, "backlog-wireframe.png")


def sla() -> None:
    fig, ax = page_canvas("SLA and turnaround")
    box(ax, 0.02, 0.80, 0.20, 0.10, "Month", "slicer", PALE)
    box(ax, 0.23, 0.80, 0.20, 0.10, "Priority", "slicer", PALE)
    box(ax, 0.45, 0.80, 0.17, 0.10, "SLA Met %", "card")
    box(ax, 0.63, 0.80, 0.17, 0.10, "Missed SLA", "card")
    box(ax, 0.81, 0.80, 0.17, 0.10, "Median hours", "card")
    box(ax, 0.02, 0.42, 0.58, 0.35, "SLA Met % by month", "line chart")
    box(ax, 0.62, 0.42, 0.36, 0.35, "Turnaround by category", "bar chart")
    box(ax, 0.02, 0.04, 0.96, 0.35, "SLA detail", "table: priority, category, closed jobs, SLA %, turnaround")
    save(fig, "sla-wireframe.png")


def star_schema() -> None:
    fig, ax = plt.subplots(figsize=(11.5, 6.8), dpi=120)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    ax.set_title("Star schema for the field-service job model", color=NAVY, fontsize=13, pad=8)

    def node(x, y, w, h, title, lines, fill):
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                w,
                h,
                boxstyle="round,pad=0.01,rounding_size=0.015",
                linewidth=1.1,
                edgecolor=NAVY,
                facecolor=fill,
            )
        )
        ax.text(x + w / 2, y + h - 0.035, title, ha="center", va="top", fontsize=9, color=NAVY, fontweight="bold")
        ax.text(x + 0.015, y + h - 0.07, "\n".join(lines), ha="left", va="top", fontsize=7.4, color=SLATE)

    node(0.36, 0.32, 0.28, 0.36, "FactJob", ["job_id", "opened_date", "closed_date", "sla_hours", "turnaround_hours", "sla_met", "age_days"], CARD)
    node(0.04, 0.70, 0.24, 0.22, "DimDate", ["date", "month_year", "quarter", "year"], PALE)
    node(0.72, 0.70, 0.24, 0.22, "DimRegion", ["region", "sort_order"], PALE)
    node(0.04, 0.38, 0.24, 0.22, "DimCategory", ["category", "sort_order"], PALE)
    node(0.72, 0.38, 0.24, 0.22, "DimPriority", ["priority", "sort_order"], PALE)
    node(0.04, 0.06, 0.24, 0.22, "DimStatus", ["status", "sort_order"], PALE)
    node(0.72, 0.06, 0.24, 0.22, "DimTechnician", ["technician"], PALE)

    arrows = [
        ((0.50, 0.68), (0.28, 0.78)),
        ((0.64, 0.58), (0.72, 0.78)),
        ((0.36, 0.52), (0.28, 0.50)),
        ((0.64, 0.50), (0.72, 0.50)),
        ((0.40, 0.32), (0.28, 0.22)),
        ((0.60, 0.32), (0.72, 0.22)),
    ]
    for start, end in arrows:
        ax.annotate("", xy=end, xytext=start, arrowprops=dict(arrowstyle="-", color=TEAL, lw=1.2))

    ax.text(
        0.50,
        0.02,
        "DimDate is active on opened_date. The closed_date relationship is inactive and is used by Jobs Closed.",
        ha="center",
        fontsize=8,
        color=SLATE,
    )
    save(fig, "star-schema.png")


def main() -> None:
    overview()
    backlog()
    sla()
    star_schema()
    print(f"Wrote wireframes to {OUT}")


if __name__ == "__main__":
    main()
