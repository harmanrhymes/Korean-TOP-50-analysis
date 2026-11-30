"""Phase Six: hypothesis tests with repeated-measures handling, plus sensitivity.  python src/run_phase6.py

Unit of analysis: to avoid treating repeated events of one recording as independent, most tests use
recording-level aggregates (one value per recording). Regressions use event-level data with
standard errors clustered by artist. Significance level 0.05, Holm-adjusted across the six families.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import chart_events as ce  # noqa: E402
import metrics as mx  # noqa: E402
import statistics_tests as st  # noqa: E402

PROC, REP = ROOT / "data" / "processed", ROOT / "reports" / "phase6"


def build_m7(daily, unknown, window=7, zero_as_observed=False, weights="brief"):
    d = daily.copy()
    if zero_as_observed:
        d["popularity_for_analysis"] = d["popularity"].astype(float)
    cal = ce.calendar_from_daily(d, pd.Timestamp("2024-05-18"), pd.Timestamp("2025-11-27"), unknown)
    ev = ce.annotate_events(ce.detect_spells(d, cal))
    mom = mx.momentum_scores(mx.window_metrics(ev, d, window), ev)
    if weights == "equal":
        mom["momentum_score"] = mom["momentum_equal_weights"]
    elif weights == "with_peak":
        mom["momentum_score"] = mom["momentum_with_peak"]
    m = mom.merge(ev.drop(columns=["entry_rank", "event_type"]), on="event_id")
    m["artist_key"] = m["artist"].str.casefold()
    return ev, m


def core_tests(m, ev):
    """Return dict of the six hypothesis results on a given momentum table."""
    R = {}
    re = m[m.event_type == "re_entry"]
    # H1: singles vs album tracks, re-entry momentum (recording-level mean, album type at event start)
    rec = re.groupby(["recording_id", "album_type_at_entry"])["momentum_score"].mean().reset_index()
    a, s = rec[rec.album_type_at_entry == "album"].momentum_score, rec[rec.album_type_at_entry == "single"].momentum_score
    R["H1_single_vs_album_reentry_momentum"] = {**st.mann_whitney(a, s), **st.welch(a, s),
                                                "ci95_median_diff_album_minus_single": st.bootstrap_diff_median(a, s)}
    # H2: retention first-observed vs re-entry. (a) log-rank on spells, (b) paired within recording
    sp = ev[ev.event_type.isin(["first_observed_entry", "re_entry"])].copy()
    sp["e"] = (~sp.censoring_flag.isin(["right", "both"])).astype(int)
    f, r = sp[sp.event_type == "first_observed_entry"], sp[sp.event_type == "re_entry"]
    lr = st.logrank(f.observed_retention_days.to_numpy(), f.e.to_numpy(), r.observed_retention_days.to_numpy(), r.e.to_numpy())
    both = sp.groupby(["recording_id", "event_type"]).observed_retention_days.median().unstack().dropna()
    w = stats.wilcoxon(both["first_observed_entry"], both["re_entry"])
    R["H2_retention_first_vs_reentry"] = {
        "logrank": lr, "paired_recordings": int(len(both)),
        "paired_median_first": float(both["first_observed_entry"].median()), "paired_median_reentry": float(both["re_entry"].median()),
        "share_recordings_first_longer": round(float((both["first_observed_entry"] > both["re_entry"]).mean()), 3),
        "wilcoxon_p": float(w.pvalue)}
    # H3/H4: album size and duration vs momentum (recording-level mean over all entry events)
    allm = m.groupby("recording_id").agg(mom=("momentum_score", "mean"), tracks=("total_tracks_at_entry", "median"),
                                          dur=("duration_minutes_at_entry", "median"), artist=("artist_key", "first"),
                                          explicit=("is_explicit", "first"))
    R["H3_album_size_vs_momentum"] = {**st.spearman(allm.tracks, allm.mom),
                                     "ci95_cluster_artist": st.bootstrap_spearman_ci(allm.tracks, allm.mom, allm.artist)}
    R["H4_duration_vs_momentum"] = {**st.spearman(allm.dur, allm.mom),
                                   "ci95_cluster_artist": st.bootstrap_spearman_ci(allm.dur, allm.mom, allm.artist)}
    # H5: explicit vs clean (recording-level mean momentum)
    R["H5_explicit_vs_clean_momentum"] = {**st.mann_whitney(allm[allm.explicit == False].mom, allm[allm.explicit == True].mom),  # noqa: E712
                                         "ci95_median_diff_clean_minus_explicit": st.bootstrap_diff_median(
                                             allm[allm.explicit == False].mom, allm[allm.explicit == True].mom)}  # noqa: E712
    # H6: re-entry frequency vs recovery speed (recordings with >= 1 re-entry)
    g = m.groupby("recording_id").agg(n_re=("event_type", lambda x: (x == "re_entry").sum()),
                                      speed=("speed_for_score", "median"), artist=("artist_key", "first"))
    g = g[g.n_re > 0]
    R["H6_reentry_frequency_vs_recovery_speed"] = {**st.spearman(g.n_re, g.speed),
                                                  "ci95_cluster_artist": st.bootstrap_spearman_ci(g.n_re, g.speed, g.artist)}
    return R


def main():
    REP.mkdir(parents=True, exist_ok=True)
    daily = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
    ev, m = build_m7(daily, ["2025-03-01"])
    R = core_tests(m, ev)
    pv = {"H1": R["H1_single_vs_album_reentry_momentum"]["p_value"], "H2": R["H2_retention_first_vs_reentry"]["logrank"]["p_value"],
          "H3": R["H3_album_size_vs_momentum"]["p_value"], "H4": R["H4_duration_vs_momentum"]["p_value"],
          "H5": R["H5_explicit_vs_clean_momentum"]["p_value"], "H6": R["H6_reentry_frequency_vs_recovery_speed"]["p_value"]}
    R["holm_adjusted_p"] = st.holm(pv)

    # Fairer first-entry vs re-entry momentum: only events whose 7-day window is complete
    c = m[m.window_complete]
    R["momentum_first_vs_reentry_complete_windows"] = st.mann_whitney(
        c[c.event_type == "first_observed_entry"].groupby("recording_id").momentum_score.mean(),
        c[c.event_type == "re_entry"].groupby("recording_id").momentum_score.mean())
    R["popularity_gain_first_vs_reentry_complete_windows"] = st.mann_whitney(
        c[c.event_type == "first_observed_entry"].groupby("recording_id").popularity_gain.mean(),
        c[c.event_type == "re_entry"].groupby("recording_id").popularity_gain.mean())

    # Regression: event-level momentum on attributes, artist-clustered SEs
    reg = m.dropna(subset=["momentum_score", "album_type_at_entry", "total_tracks_at_entry", "duration_minutes_at_entry"]).copy()
    reg = reg[reg.album_type_at_entry.isin(["single", "album"])]
    reg["is_reentry"] = (reg.event_type == "re_entry").astype(int)
    reg["album"] = (reg.album_type_at_entry == "album").astype(int)
    reg["explicit"] = reg.is_explicit.astype(int)
    reg["log_tracks"] = np.log(reg.total_tracks_at_entry)
    fit = smf.ols("momentum_score ~ is_reentry + album + log_tracks + duration_minutes_at_entry + explicit + entry_rank",
                  data=reg).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(reg.artist_key)[0]})
    coef = pd.DataFrame({"coef": fit.params, "se_cluster_artist": fit.bse, "p_value": fit.pvalues,
                         "ci_low": fit.conf_int()[0], "ci_high": fit.conf_int()[1]}).round(4)
    coef.to_csv(REP / "regression_momentum_7d.csv")
    R["regression"] = {"n_events": int(fit.nobs), "n_artist_clusters": int(reg.artist_key.nunique()),
                       "r_squared": round(float(fit.rsquared), 3), "coefficients": coef.to_dict("index")}
    (REP / "regression_summary.txt").write_text(str(fit.summary()), encoding="utf-8")

    # Retention regression (log days), artist-clustered
    reg["log_retention"] = np.log(reg.observed_retention_days)
    fit2 = smf.ols("log_retention ~ is_reentry + album + log_tracks + duration_minutes_at_entry + explicit + entry_rank",
                   data=reg).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(reg.artist_key)[0]})
    R["regression_log_retention"] = {"r_squared": round(float(fit2.rsquared), 3),
                                     "coefficients": pd.DataFrame({"coef": fit2.params, "p_value": fit2.pvalues}).round(4).to_dict("index")}

    # ---- sensitivity: do conclusions change? -------------------------------------------
    scen = {}
    for label, kw in [("window_3d", {"window": 3}), ("window_14d", {"window": 14}), ("equal_weights", {"weights": "equal"}),
                      ("peak_inclusive_weights", {"weights": "with_peak"}), ("zeros_kept_as_observed", {"zero_as_observed": True})]:
        e2, m2 = build_m7(daily, ["2025-03-01"], **kw)
        scen[label] = core_tests(m2, e2)
    for blk in ["A", "B"]:
        d = pd.read_csv(PROC / f"chart_daily_scenario_march1_block{blk}.csv", parse_dates=["date"])
        e2, m2 = build_m7(d, [])
        scen[f"march1_block_{blk}"] = core_tests(m2, e2)
    rows = []
    for label, res in [("primary", R)] + list(scen.items()):
        rows.append({
            "scenario": label,
            "H1_album_minus_single_median": round(res["H1_single_vs_album_reentry_momentum"]["median_a"] - res["H1_single_vs_album_reentry_momentum"]["median_b"], 2),
            "H1_p": res["H1_single_vs_album_reentry_momentum"]["p_value"],
            "H2_logrank_p": res["H2_retention_first_vs_reentry"]["logrank"]["p_value"],
            "H3_rho": res["H3_album_size_vs_momentum"]["rho"], "H3_p": res["H3_album_size_vs_momentum"]["p_value"],
            "H4_rho": res["H4_duration_vs_momentum"]["rho"], "H4_p": res["H4_duration_vs_momentum"]["p_value"],
            "H5_rank_biserial": res["H5_explicit_vs_clean_momentum"]["rank_biserial_b_gt_a"], "H5_p": res["H5_explicit_vs_clean_momentum"]["p_value"],
            "H6_rho": res["H6_reentry_frequency_vs_recovery_speed"]["rho"], "H6_p": res["H6_reentry_frequency_vs_recovery_speed"]["p_value"],
        })
    sens = pd.DataFrame(rows)
    sens.to_csv(REP / "sensitivity_hypotheses.csv", index=False)
    R["sensitivity_table"] = sens.round(4).to_dict("records")
    (REP / "phase6_facts.json").write_text(json.dumps(R, indent=2, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in R.items() if k != "sensitivity_table"}, indent=2, default=str))
    print(sens.round(4).to_string())


if __name__ == "__main__":
    main()
