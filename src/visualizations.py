"""Reusable static (matplotlib) figures for the reports. The dashboard uses Plotly equivalents."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

# Validated reference palette (light mode), fixed categorical order.
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#9a9a9a"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 160, "font.size": 10, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.axisbelow": True, "legend.frameon": False,
})


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def rank_timeline(ax, daily_one: pd.DataFrame, grid_one: pd.DataFrame, events_one: pd.DataFrame, title: str):
    """Rank path of one recording; rank axis reversed (1 at top); confirmed absences shaded grey,
    unknown days hatched orange; re-entries marked."""
    d = daily_one.sort_values("date")
    full = pd.DataFrame({"date": pd.date_range(grid_one["date"].min(), grid_one["date"].max())})
    full = full.merge(d[["date", "position"]], on="date", how="left")
    ax.plot(full["date"], full["position"], color=BLUE, lw=1.6)
    for _, r in grid_one[grid_one["status"] == "absent"].iterrows():
        ax.axvspan(r["date"], r["date"] + pd.Timedelta(days=1), color=GREY, alpha=0.25, lw=0)
    for _, r in grid_one[grid_one["status"] == "unknown"].iterrows():
        ax.axvspan(r["date"], r["date"] + pd.Timedelta(days=1), color=ORANGE, alpha=0.35, lw=0)
    re = events_one[events_one["event_type"] == "re_entry"]
    ax.scatter(pd.to_datetime(re["first_observed_date"]), re["entry_rank"], s=22, color=ORANGE, zorder=3,
               edgecolor="white", lw=1)
    ax.set_ylim(51, 0)
    ax.set_ylabel("Rank (1 = top)")
    ax.set_title(title, loc="left")
