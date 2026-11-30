"""Phase Three figures.  python src/figures_phase3.py"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import visualizations as vz  # noqa: E402
from visualizations import plt, BLUE, ORANGE, AQUA, GREY, TEXT, TEXT2  # noqa: E402

PROC, FIG = ROOT / "data" / "processed", ROOT / "reports" / "phase3" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
ev = pd.read_csv(PROC / "chart_events.csv", parse_dates=["first_observed_date", "last_observed_date"])
ev["prev_exit_rank"] = ev.groupby("recording_id")["exit_rank"].shift()
summ = pd.read_csv(PROC / "recording_chart_summary.csv")
daily = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
grid = pd.read_csv(PROC / "presence_grid.csv", parse_dates=["date"])
re = ev[ev.event_type == "re_entry"]

# 1 gap distribution
fig, ax = plt.subplots(figsize=(7.5, 3.6))
bins = [0, 1, 2, 3, 7, 14, 30, 90, 600]
lab = ["1", "2", "3", "4–7", "8–14", "15–30", "31–90", "91+"]
c = pd.cut(re["preceding_gap_calendar_days"], bins=bins, labels=lab).value_counts().reindex(lab)
cols = [BLUE] * 4 + [ORANGE] * 4
ax.bar(lab, c.values, color=cols, width=0.75)
for i, v in enumerate(c.values):
    ax.text(i, v + 4, str(v), ha="center", fontsize=8.5, color=TEXT)
ax.set_xlabel("Calendar days off chart before returning")
ax.set_ylabel("Re-entries")
ax.set_title("81% of re-entries return within a week (blue = short gap, orange = long gap)")
ax.grid(axis="x", visible=False)
vz.save(fig, FIG / "01_reentry_gap_distribution.png")

# 2 entry rank: first-observed vs re-entry
fig, ax = plt.subplots(figsize=(7.5, 3.6))
fe = ev[ev.event_type == "first_observed_entry"]["entry_rank"]
b = np.arange(0.5, 51.5, 5)
ax.hist([fe, re["entry_rank"]], bins=b, color=[BLUE, ORANGE], label=[f"First-observed entries (n={len(fe)})",
        f"Re-entries (n={len(re)})"], density=True, rwidth=0.9)
ax.set_xlabel("Rank on entry day (1 = top)")
ax.set_ylabel("Share of events")
ax.set_title("Re-entries come back near the bottom of the chart")
ax.legend(loc="upper left")
ax.grid(axis="x", visible=False)
vz.save(fig, FIG / "02_entry_rank_first_vs_reentry.png")

# 3 leaderboard: confirmed re-entries (short vs long)
top = summ.sort_values(["confirmed_reentries", "long_gap_reentries"], ascending=False).head(15).iloc[::-1]
lbl = top["song"].str.slice(0, 26) + " — " + top["artist"].str.slice(0, 16)
short = top["confirmed_reentries"] - top["long_gap_reentries"]
fig, ax = plt.subplots(figsize=(7.5, 5))
ax.barh(lbl, short, color=BLUE, height=0.7, label="Short-gap (≤ 7 days)")
ax.barh(lbl, top["long_gap_reentries"], left=short, color=ORANGE, height=0.7, label="Long-gap (> 7 days)")
for y, (t, od) in enumerate(zip(top["confirmed_reentries"], top["observed_days"])):
    ax.text(t + 0.3, y, f"{t}  ({od} days on chart)", va="center", fontsize=8, color=TEXT)
ax.set_xlim(0, top["confirmed_reentries"].max() * 1.35)
ax.set_xlabel("Confirmed re-entries (complete history)")
ax.set_title("Most re-entries by recording")
ax.legend(loc="lower right")
ax.grid(axis="y", visible=False)
vz.save(fig, FIG / "03_reentry_leaderboard.png")

# 4 timelines
picks = [("happy || day6", "DAY6 — HAPPY: long-gap return to No. 4"),
         ("ditto || newjeans", "NewJeans — Ditto: frequent returns"),
         ("our blues, our life || lim young woong", "Lim Young Woong — Our Blues, Our Life: boundary flicker")]
fig, axes = plt.subplots(3, 1, figsize=(9, 7.5), sharex=True)
for ax, (rid, t) in zip(axes, picks):
    vz.rank_timeline(ax, daily[daily.recording_id == rid], grid[grid.recording_id == rid], ev[ev.recording_id == rid], t)
axes[0].plot([], [], color=GREY, alpha=0.4, lw=6, label="Confirmed absence")
axes[0].plot([], [], color=ORANGE, alpha=0.5, lw=6, label="Unknown (missing/quarantined day)")
axes[0].scatter([], [], color=ORANGE, s=22, label="Re-entry")
axes[0].legend(loc="lower left", ncol=3, fontsize=8)
vz.save(fig, FIG / "04_example_timelines.png")

# 5 previous exit rank
fig, ax = plt.subplots(figsize=(7.5, 3.4))
ax.hist(re["prev_exit_rank"], bins=np.arange(0.5, 51.5, 1), color=BLUE)
ax.set_xlabel("Rank on the last day before the song left the chart")
ax.set_ylabel("Re-entries")
ax.set_title("89% of songs that later re-entered had left from ranks 41–50")
ax.grid(axis="x", visible=False)
vz.save(fig, FIG / "05_exit_rank_before_reentry.png")
print("ok")
