"""Phase Four: compute all KPIs.  python src/run_phase4.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import metrics as mx  # noqa: E402

PROC, REP = ROOT / "data" / "processed", ROOT / "reports" / "phase4"


def main():
    REP.mkdir(parents=True, exist_ok=True)
    ev = pd.read_csv(PROC / "chart_events.csv", parse_dates=["first_observed_date", "last_observed_date", "peak_date"])
    daily = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
    cal = pd.read_csv(PROC / "snapshot_calendar.csv", parse_dates=["date"])
    F = {}

    # ---- window metrics + momentum ------------------------------------------------------
    wm = pd.concat([mx.window_metrics(ev, daily, w) for w in mx.WINDOWS], ignore_index=True)
    mom = mx.momentum_scores(wm, ev)
    mom.to_csv(PROC / "event_window_metrics.csv", index=False)
    m7 = mom[mom.window_days == 7].merge(ev[["event_id", "recording_id", "song", "artist", "event_type",
                                              "reentry_gap_class", "album_type_at_entry", "total_tracks_at_entry",
                                              "is_explicit", "duration_minutes_at_entry", "observed_retention_days",
                                              "censoring_flag"]], on=["event_id", "event_type"])
    F["momentum_7d"] = {
        "events_scored": int(m7["momentum_score"].notna().sum()),
        "events_undefined": int(m7["momentum_score"].isna().sum()),
        "score_range": [round(float(m7["momentum_score"].min()), 2), round(float(m7["momentum_score"].max()), 2)],
        "immediate_peak_share": round(float((m7["recovery_speed_category"] == "immediate_peak").mean()), 3),
        "window_complete_share": round(float(m7["window_complete"].mean()), 3),
        "by_event_type": m7.groupby("event_type")["momentum_score"].agg(["count", "mean", "median"]).round(2).to_dict("index"),
        "by_gap_class": m7.groupby("reentry_gap_class")["momentum_score"].agg(["count", "mean", "median"]).round(2).to_dict("index"),
        "component_spearman": m7[["P_pop_gain", "P_rank_improvement", "P_recovery_speed", "P_peak"]].corr("spearman").round(3).to_dict(),
    }
    top_m = m7.nlargest(15, "momentum_score")[["song", "artist", "event_type", "entry_rank", "best_rank_in_window",
                                               "popularity_gain", "rank_recovery_speed", "momentum_score"]]
    top_m.to_csv(REP / "momentum_top15_events_7d.csv", index=False)

    # window sensitivity: correlation of momentum score across windows
    piv = mom.pivot_table(index="event_id", columns="window_days", values="momentum_score")
    F["momentum_window_spearman"] = piv.corr("spearman").round(3).to_dict()
    # weight sensitivity
    variants = ["momentum_equal_weights", "momentum_with_peak", "momentum_no_pop"]
    top20 = set(m7.nlargest(20, "momentum_score")["event_id"])
    F["momentum_weight_sensitivity"] = {
        v: {"spearman_vs_brief": round(float(stats.spearmanr(m7["momentum_score"], m7[v], nan_policy="omit")[0]), 3),
            "top20_overlap": len(top20 & set(m7.nlargest(20, v)["event_id"]))} for v in variants}

    # ---- KPI 4 recovery speed ------------------------------------------------------------
    imp = m7[m7["recovery_speed_category"] == "improved"]
    F["recovery_speed_7d"] = {
        "events_improved": int(len(imp)), "events_immediate_peak": int((m7["recovery_speed_category"] == "immediate_peak").sum()),
        "improved_median": round(float(imp["rank_recovery_speed"].median()), 3),
        "improved_mean": round(float(imp["rank_recovery_speed"].mean()), 3),
        "by_event_type_median_improved": imp.groupby("event_type")["rank_recovery_speed"].median().round(3).to_dict(),
        "share_improved_by_event_type": m7.groupby("event_type")["recovery_speed_category"].apply(
            lambda x: round(float((x == "improved").mean()), 3)).to_dict(),
    }

    # ---- KPI 3 retention + Kaplan-Meier -------------------------------------------------
    sp = ev[ev.event_type.isin(["first_observed_entry", "re_entry"])].copy()
    sp["exit_observed"] = (~sp["censoring_flag"].isin(["right", "both"])).astype(int)
    km = {}
    for grp, g in [("first_observed_entry", sp[sp.event_type == "first_observed_entry"]),
                   ("re_entry", sp[sp.event_type == "re_entry"]),
                   ("re_entry_short_gap", sp[sp.reentry_gap_class == "short_gap"]),
                   ("re_entry_long_gap", sp[sp.reentry_gap_class == "long_gap"])]:
        c = mx.km_curve(g["observed_retention_days"].to_numpy(), g["exit_observed"].to_numpy())
        c.insert(0, "group", grp)
        km[grp] = c
        surv7 = c[c.t <= 7]["survival"].iloc[-1]
        surv30 = c[c.t <= 30]["survival"].iloc[-1]
        F.setdefault("retention_km", {})[grp] = {
            "n": int(len(g)), "right_censored": int((g.exit_observed == 0).sum()),
            "km_median_days": mx.km_median(c), "observed_median_days": float(g["observed_retention_days"].median()),
            "share_surviving_beyond_7_days": round(float(surv7), 3), "share_surviving_beyond_30_days": round(float(surv30), 3)}
    pd.concat(km.values()).to_csv(REP / "kaplan_meier_retention.csv", index=False)

    # ---- KPI 1 re-entry frequency --------------------------------------------------------
    freq = mx.reentry_frequency(ev, cal)
    # ---- KPI 6 fandom proxy --------------------------------------------------------------
    fp = mx.fandom_proxy(freq, m7, ev)
    names = ev.groupby("recording_id")[["song", "artist"]].last()
    fp = fp.merge(names, on="recording_id")
    fp.to_csv(PROC / "recording_kpis.csv", index=False)
    el = fp[fp["eligible"]]
    F["fandom_proxy"] = {
        "eligible_recordings": int(len(el)), "ineligible": int((~fp["eligible"]).sum()),
        "score_range": [round(float(el["fandom_proxy_score"].min()), 2), round(float(el["fandom_proxy_score"].max()), 2)],
        "top10": el.nlargest(10, "fandom_proxy_score")[["song", "artist", "confirmed_reentries", "long_gap_reentries",
                                                         "observed_days", "fandom_proxy_score"]].round(2).to_dict("records"),
        "component_spearman": el[["P_reentry_rate", "P_spike_sharpness", "P_recovery_speed"]].corr("spearman").round(3).to_dict(),
        "spearman_vs_equal": round(float(stats.spearmanr(el["fandom_proxy_score"], el["fandom_proxy_equal"])[0]), 3),
        "spearman_vs_long_gap": round(float(stats.spearmanr(el["fandom_proxy_score"], el["fandom_proxy_long_gap"])[0]), 3),
        "top20_overlap_equal": len(set(el.nlargest(20, "fandom_proxy_score").recording_id) & set(el.nlargest(20, "fandom_proxy_equal").recording_id)),
        "top20_overlap_long_gap": len(set(el.nlargest(20, "fandom_proxy_score").recording_id) & set(el.nlargest(20, "fandom_proxy_long_gap").recording_id)),
        "spearman_with_observed_days": round(float(stats.spearmanr(el["fandom_proxy_score"], el["observed_days"])[0]), 3),
    }
    # threshold sensitivity
    thr = {}
    base_top = set(el.nlargest(20, "fandom_proxy_score").recording_id)
    for md in [3, 14, 30]:
        alt = mx.fandom_proxy(freq, m7, ev, min_days=md)
        alt = alt[alt.eligible]
        thr[md] = {"eligible": int(len(alt)), "top20_overlap_with_7day_rule": len(base_top & set(alt.nlargest(20, "fandom_proxy_score").recording_id))}
    F["fandom_threshold_sensitivity"] = thr
    el.sort_values("fandom_proxy_score", ascending=False).to_csv(REP / "fandom_proxy_recordings.csv", index=False)
    art = (el.groupby("artist").agg(eligible_recordings=("recording_id", "size"),
                                    median_fandom_proxy=("fandom_proxy_score", "median"),
                                    mean_fandom_proxy=("fandom_proxy_score", "mean"),
                                    confirmed_reentries=("confirmed_reentries", "sum"))
              .query("eligible_recordings >= 3").sort_values("median_fandom_proxy", ascending=False).round(2))
    art.to_csv(REP / "fandom_proxy_artists_min3.csv")
    F["fandom_proxy_artists_min3"] = art.head(10).reset_index().to_dict("records")

    # ---- KPI 5 Album Comeback Advantage Index -------------------------------------------
    r7 = m7[(m7.event_type == "re_entry") & m7["momentum_score"].notna()]
    acai = {}
    for label, sub in [("all_reentries", r7), ("long_gap_reentries", r7[r7.reentry_gap_class == "long_gap"])]:
        a, s = sub[sub.album_type_at_entry == "album"], sub[sub.album_type_at_entry == "single"]
        pt, lo, hi = mx.bootstrap_ratio_ci(a, s, "momentum_score", "recording_id")
        acai[label] = {"index": round(pt, 1), "ci95": [round(lo, 1), round(hi, 1)],
                       "n_album_events": int(len(a)), "n_single_events": int(len(s)),
                       "n_album_recordings": int(a.recording_id.nunique()), "n_single_recordings": int(s.recording_id.nunique()),
                       "median_album": round(float(a.momentum_score.median()), 2), "median_single": round(float(s.momentum_score.median()), 2),
                       "mean_album": round(float(a.momentum_score.mean()), 2), "mean_single": round(float(s.momentum_score.mean()), 2)}
    F["album_comeback_advantage_index"] = acai

    # ---- additional KPIs -----------------------------------------------------------------
    ev2 = ev.set_index("event_id")
    ev2["post_peak_decay_per_day"] = mx.post_peak_decay(ev, daily)
    ev2["rank_volatility"] = mx.rank_volatility(ev, daily)
    ev2 = ev2.reset_index()
    ev2.to_csv(PROC / "chart_events_kpis.csv", index=False)
    fe = ev2[ev2.event_type == "first_observed_entry"]
    re = ev2[ev2.event_type == "re_entry"]
    success_threshold = float(fe["peak_rank"].median())
    succ = re[(re.observed_retention_days >= 7) & (re.peak_rank <= success_threshold)]
    turn = pd.read_csv(ROOT / "reports" / "phase2" / "tables" / "daily_turnover.csv")
    dom = daily.groupby("artist").size().sort_values(ascending=False) / len(daily)
    F["additional"] = {
        "chart_turnover_rate_mean": round(float(turn["turnover_rate"].mean()), 4),
        "median_comeback_gap_days": float(re["preceding_gap_calendar_days"].median()),
        "median_long_gap_days": float(re[re.reentry_gap_class == "long_gap"]["preceding_gap_calendar_days"].median()),
        "peak_top10_rate_first_entries": round(float((fe.peak_rank <= 10).mean()), 4),
        "peak_top10_rate_reentries": round(float((re.peak_rank <= 10).mean()), 4),
        "top10_recovery_rate": round(float((re.peak_rank <= 10).mean()), 4),
        "post_peak_decay_median_first": round(float(fe["post_peak_decay_per_day"].median()), 3),
        "post_peak_decay_median_reentry": round(float(re["post_peak_decay_per_day"].median()), 3),
        "rank_volatility_median_first": round(float(fe["rank_volatility"].median()), 3),
        "rank_volatility_median_reentry": round(float(re["rank_volatility"].median()), 3),
        "comeback_success_threshold_peak_rank": success_threshold,
        "comeback_success_rate": round(float(len(succ) / len(re)), 4),
        "comeback_success_n": int(len(succ)),
        "comeback_success_rate_strict_top10": round(float(((re.observed_retention_days >= 7) & (re.peak_rank <= 10)).mean()), 4),
        "comeback_successes": succ[["song", "artist", "first_observed_date", "preceding_gap_calendar_days", "peak_rank",
                                    "observed_retention_days"]].astype(str).to_dict("records"),
        "artist_dominance_top5": dom.head(5).round(4).to_dict(),
    }
    (REP / "phase4_facts.json").write_text(json.dumps(F, indent=2, default=str), encoding="utf-8")
    print(json.dumps(F, indent=2, default=str))


if __name__ == "__main__":
    main()
