"""Phase Five: momentum and sustainability analysis.  python src/run_phase5.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import visualizations as vz  # noqa: E402
from visualizations import plt, BLUE, ORANGE, AQUA, GREY, TEXT  # noqa: E402

PROC, REP = ROOT / "data" / "processed", ROOT / "reports" / "phase5"
FIG = REP / "figures"


def aligned_paths(ev, daily, max_off=14):
    """Rank and popularity at day offsets 0..max_off after each entry, observed days only (no imputation)."""
    by = {k: g.set_index("date") for k, g in daily.groupby("recording_id")}
    rows = []
    for e in ev.itertuples(index=False):
        g = by[e.recording_id]
        fo, lo = e.first_observed_date, e.last_observed_date
        for k in range(max_off + 1):
            d = fo + pd.Timedelta(days=k)
            if d > lo:
                break
            if d in g.index:
                r = g.loc[d]
                rows.append((e.event_id, e.event_type, k, r["position"], r["popularity_for_analysis"]))
    return pd.DataFrame(rows, columns=["event_id", "event_type", "offset", "rank", "popularity"])


def pre_exit_paths(ev, daily, k=7):
    """For re-entries: the previous spell's last k observed days, offset -k..-1 relative to its exit."""
    by = {kk: g.sort_values("date") for kk, g in daily.groupby("recording_id")}
    prev = ev.groupby("recording_id").shift()
    rows = []
    for e, p in zip(ev.itertuples(index=False), prev.itertuples(index=False)):
        if e.event_type != "re_entry":
            continue
        g = by[e.recording_id]
        s = g[(g["date"] <= p.last_observed_date) & (g["date"] >= p.first_observed_date)].tail(k)
        for i, r in enumerate(s.itertuples(index=False)):
            rows.append((e.event_id, i - len(s), r.position, r.popularity_for_analysis))
    return pd.DataFrame(rows, columns=["event_id", "offset", "rank", "popularity"])


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    ev = pd.read_csv(PROC / "chart_events_kpis.csv", parse_dates=["first_observed_date", "last_observed_date", "peak_date"])
    daily = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
    wm = pd.read_csv(PROC / "event_window_metrics.csv")
    F = {}
    E = ev[ev.event_type.isin(["first_observed_entry", "re_entry"])]

    # --- windows comparison table
    t = wm.merge(E[["event_id", "reentry_gap_class"]], on="event_id")
    t["group"] = np.where(t.event_type == "first_observed_entry", "first_observed_entry", "re_entry_" + t.reentry_gap_class)
    agg = t.groupby(["window_days", "group"]).agg(
        events=("event_id", "size"),
        window_complete_share=("window_complete", "mean"),
        median_popularity_gain=("popularity_gain", "median"),
        mean_popularity_gain=("popularity_gain", "mean"),
        median_rank_improvement=("rank_improvement", "median"),
        mean_rank_improvement=("rank_improvement", "mean"),
        share_improved=("recovery_speed_category", lambda x: (x == "improved").mean()),
        median_days_to_best=("days_to_best_rank", "median"),
        median_momentum=("momentum_score", "median"),
        mean_momentum=("momentum_score", "mean"),
    ).round(3)
    agg.to_csv(REP / "window_comparison.csv")
    F["window_comparison"] = {f"{w}d|{g}": r for (w, g), r in agg.round(2).to_dict("index").items()}

    # --- sustainability by group
    E2 = E.copy()
    E2["group"] = np.where(E2.event_type == "first_observed_entry", "first_observed_entry", "re_entry_" + E2.reentry_gap_class)
    E2["reached_top10"] = E2.peak_rank <= 10
    E2["days_to_peak"] = E2["days_to_peak_observed"]
    sus = E2.groupby("group").agg(events=("event_id", "size"), median_retention=("observed_retention_days", "median"),
                                  mean_retention=("observed_retention_days", "mean"),
                                  median_days_to_peak=("days_to_peak", "median"),
                                  top10_rate=("reached_top10", "mean"),
                                  median_post_peak_decay=("post_peak_decay_per_day", "median"),
                                  median_volatility=("rank_volatility", "median")).round(3)
    sus.to_csv(REP / "sustainability_by_group.csv")
    F["sustainability"] = sus.to_dict("index")

    # --- aligned event study figure
    ap = aligned_paths(E, daily)
    ap.to_csv(REP / "aligned_paths.csv", index=False)
    pre = pre_exit_paths(ev, daily)
    es = ap.groupby(["event_type", "offset"]).agg(n=("event_id", "nunique"), median_rank=("rank", "median"),
                                                   mean_rank=("rank", "mean"), median_pop=("popularity", "median"),
                                                   mean_pop=("popularity", "mean")).reset_index()
    es.to_csv(REP / "event_study_summary.csv", index=False)
    pr = pre.groupby("offset").agg(n=("event_id", "nunique"), median_rank=("rank", "median"),
                                   median_pop=("popularity", "median")).reset_index()
    pr.to_csv(REP / "pre_exit_summary.csv", index=False)
    F["event_study"] = {
        "first_entry_day0_n": int(es[(es.event_type == "first_observed_entry") & (es.offset == 0)]["n"].iloc[0]),
        "first_entry_day7_n": int(es[(es.event_type == "first_observed_entry") & (es.offset == 7)]["n"].iloc[0]),
        "reentry_day0_n": int(es[(es.event_type == "re_entry") & (es.offset == 0)]["n"].iloc[0]),
        "reentry_day7_n": int(es[(es.event_type == "re_entry") & (es.offset == 7)]["n"].iloc[0]),
        "first_entry_median_rank_d0_d7_d14": es[es.event_type == "first_observed_entry"].set_index("offset").loc[[0, 7, 14], "median_rank"].tolist(),
        "reentry_median_rank_d0_d7_d14": es[es.event_type == "re_entry"].set_index("offset").loc[[0, 7, 14], "median_rank"].tolist(),
        "first_entry_median_pop_d0_d7_d14": es[es.event_type == "first_observed_entry"].set_index("offset").loc[[0, 7, 14], "median_pop"].tolist(),
        "reentry_median_pop_d0_d7_d14": es[es.event_type == "re_entry"].set_index("offset").loc[[0, 7, 14], "median_pop"].tolist(),
        "pre_exit_median_rank_last_day": float(pr[pr.offset == -1]["median_rank"].iloc[0]),
    }
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for et, c, lab in [("first_observed_entry", BLUE, "First-observed entries"), ("re_entry", ORANGE, "Re-entries")]:
        s = es[es.event_type == et]
        axes[0].plot(s.offset, s.median_rank, color=c, lw=2, label=lab)
        axes[1].plot(s.offset, s.median_pop, color=c, lw=2, label=lab)
    axes[0].plot(pr.offset, pr.median_rank, color=ORANGE, lw=2, ls="--", label="Before the previous exit (re-entries)")
    axes[1].plot(pr.offset, pr.median_pop, color=ORANGE, lw=2, ls="--")
    axes[0].set_ylim(51, 0)
    axes[0].set_ylabel("Median rank (1 = top)")
    axes[1].set_ylabel("Median popularity")
    for ax in axes:
        ax.set_xlabel("Days relative to entry (pre-exit days to the left of 0)")
        ax.axvline(0, color=GREY, lw=1)
    axes[0].set_title("Rank among songs still on chart")
    axes[1].set_title("Popularity among songs still on chart")
    axes[0].legend(loc="lower right", fontsize=8)
    fig.suptitle("Aligned event study: only observed chart days; the number of songs still on chart shrinks each day", fontsize=10, y=1.02)
    vz.save(fig, FIG / "01_event_study.png")
    fig, ax = plt.subplots(figsize=(7.5, 3))
    for et, c, lab in [("first_observed_entry", BLUE, "First-observed entries"), ("re_entry", ORANGE, "Re-entries")]:
        s = es[es.event_type == et]
        ax.plot(s.offset, 100 * s.n / s.n.iloc[0], color=c, lw=2, label=lab)
    ax.set_ylabel("% of events still on chart")
    ax.set_xlabel("Days after entry")
    ax.set_title("Survivorship behind the event study")
    ax.legend()
    vz.save(fig, FIG / "02_event_study_survivorship.png")

    # --- Kaplan-Meier figure
    km = pd.read_csv(ROOT / "reports" / "phase4" / "kaplan_meier_retention.csv")
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    for grp, c, lab in [("first_observed_entry", BLUE, "First-observed entries"), ("re_entry_short_gap", ORANGE, "Re-entries, gap ≤ 7 days"),
                        ("re_entry_long_gap", AQUA, "Re-entries, gap > 7 days")]:
        s = km[km.group == grp]
        ax.step(s.t, s.survival, where="post", color=c, lw=2, label=lab)
    ax.set_xscale("symlog", linthresh=10)
    ax.set_xlabel("Days on chart after entry (log scale past 10)")
    ax.set_ylabel("Share still on chart (Kaplan–Meier)")
    ax.set_title("Re-entries drop off faster than first-observed entries")
    ax.legend()
    vz.save(fig, FIG / "03_kaplan_meier.png")

    # --- momentum vs retention scatter
    m7 = wm[wm.window_days == 7].merge(E[["event_id", "observed_retention_days"]], on="event_id")
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for et, c, lab in [("re_entry", ORANGE, "Re-entries"), ("first_observed_entry", BLUE, "First-observed entries")]:
        s = m7[m7.event_type == et]
        ax.scatter(s.momentum_score, s.observed_retention_days, s=12, alpha=0.45, color=c, lw=0, label=lab)
    ax.set_yscale("log")
    ax.set_xlabel("Momentum Spike Score (7-day)")
    ax.set_ylabel("Retention, observed days (log)")
    ax.set_title("Momentum vs retention, one dot per event")
    ax.legend()
    vz.save(fig, FIG / "04_momentum_vs_retention.png")
    from scipy import stats
    F["momentum_vs_retention_spearman"] = {
        et: round(float(stats.spearmanr(s.momentum_score, s.observed_retention_days, nan_policy="omit")[0]), 3)
        for et, s in m7.groupby("event_type")}

    # --- segments (recording level). Thresholds = upper quartiles of the observed distributions.
    rk = pd.read_csv(PROC / "recording_kpis.csv")
    summ = pd.read_csv(PROC / "recording_chart_summary.csv")
    mm = m7.merge(E[["event_id", "recording_id"]], on="event_id").groupby("recording_id").agg(
        max_momentum=("momentum_score", "max"),
        slow_build=("days_to_best_rank", lambda x: int((x >= 7).any())))
    imp = m7.merge(E[["event_id", "recording_id"]], on="event_id")
    slow = imp[(imp.days_to_best_rank >= 5) & (imp.rank_improvement >= 15)].recording_id.unique()
    S = summ.merge(mm, on="recording_id", how="left").merge(rk[["recording_id", "long_gap_reentries"]], on="recording_id", how="left", suffixes=("", "_k"))
    th = {"sustained_longest_spell_days": float(S.longest_spell_days.quantile(0.75)),
          "recurring_min_reentries": float(S.loc[S.confirmed_reentries > 0, "confirmed_reentries"].quantile(0.75)),
          "high_momentum": float(m7.momentum_score.quantile(0.75)),
          "short_lived_max_days": 7}
    th = {k: (round(v) if k != "high_momentum" else round(v, 1)) for k, v in th.items()}
    def seg(r):
        if r.longest_spell_days >= th["sustained_longest_spell_days"]:
            return "Sustained chart performer"
        if r.confirmed_reentries >= th["recurring_min_reentries"]:
            return "Recurring chart returner"
        if r.recording_id in set(slow):
            return "Slow-building performer"
        if r.max_momentum >= th["high_momentum"] and r.longest_spell_days <= th["short_lived_max_days"]:
            return "High-momentum, low-retention"
        if r.observed_days <= th["short_lived_max_days"]:
            return "Brief appearance"
        return "Other moderate performer"
    S["segment"] = S.apply(seg, axis=1)
    S.to_csv(PROC / "recording_segments.csv", index=False)
    segt = S.groupby("segment").agg(recordings=("recording_id", "size"), median_observed_days=("observed_days", "median"),
                                    median_reentries=("confirmed_reentries", "median"), median_peak_rank=("peak_rank", "median"),
                                    share_of_chart_days=("observed_days", lambda x: x.sum() / S.observed_days.sum())).round(3)
    segt.to_csv(REP / "segments.csv")
    F["segment_thresholds"] = th
    F["segments"] = segt.to_dict("index")
    F["segment_examples"] = {s: g.nlargest(5, "observed_days")[["song", "artist"]].to_dict("records") for s, g in S.groupby("segment")}
    (REP / "phase5_facts.json").write_text(json.dumps(F, indent=2, default=str), encoding="utf-8")
    print(json.dumps(F, indent=2, default=str))


if __name__ == "__main__":
    main()
