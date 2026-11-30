"""
Phase Four: KPI computation. Definitions are in reports/phase4/kpi_dictionary.md.

Conventions
- Day 0 is the event (entry) date. A W-day window covers calendar days 0..W-1, restricted to the
  same spell. Off-chart days are never imputed (no rank 51, no popularity 0).
- Composite scores use percentile ranks (0-100, ties averaged) computed among eligible events, so
  one extreme value cannot compress everyone else, and every component shares one scale.
- Undefined values stay missing (NaN), never 0, except where a documented scoring rule says
  otherwise (an immediate peak scores 0 on recovery speed because no improvement occurred).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOWS = (3, 7, 14)
MOMENTUM_WEIGHTS = {"pop_gain": 0.40, "rank_improvement": 0.35, "recovery_speed": 0.25}
FANDOM_WEIGHTS = {"reentry_rate": 0.40, "spike_sharpness": 0.35, "recovery_speed": 0.25}
MOMENTUM_EVENT_TYPES = ("first_observed_entry", "re_entry")  # left-censored starts have no observed entry


def pct(s: pd.Series) -> pd.Series:
    """Percentile rank 0-100 with ties averaged; NaN stays NaN."""
    return s.rank(pct=True, method="average") * 100


def window_metrics(events: pd.DataFrame, daily: pd.DataFrame, window: int, id_col: str = "recording_id") -> pd.DataFrame:
    """Per-event metrics over the first `window` calendar days of the spell."""
    by_id = {k: g.sort_values("date") for k, g in daily.groupby(id_col)}
    rows = []
    for e in events.itertuples(index=False):
        g = by_id[getattr(e, id_col)]
        fo, lo = pd.Timestamp(e.first_observed_date), pd.Timestamp(e.last_observed_date)
        wend = fo + pd.Timedelta(days=window - 1)
        w = g[(g["date"] >= fo) & (g["date"] <= min(wend, lo))]
        off = (w["date"] - fo).dt.days.to_numpy()
        ranks = w["position"].to_numpy()
        pops = w["popularity_for_analysis"].to_numpy(dtype=float)
        best = ranks.min()
        days_to_best = int(off[np.argmin(ranks)])  # first day reaching the best rank
        improvement = int(ranks[0] - best)
        if days_to_best > 0:
            speed, speed_cat = improvement / days_to_best, "improved"
        else:
            speed, speed_cat = np.nan, "immediate_peak"
        valid_pop = ~np.isnan(pops)
        if valid_pop.any():
            i0 = int(np.argmax(valid_pop))
            p0, d0 = pops[i0], off[i0]
            rest = np.where(valid_pop, pops, -np.inf)
            ipk = int(np.argmax(rest))
            gain = float(pops[ipk] - p0)
            dpk = int(off[ipk] - d0)
            sharp = gain / dpk if dpk > 0 else (0.0 if gain == 0 else np.nan)
        else:
            p0 = gain = sharp = np.nan
        rows.append({
            "event_id": e.event_id, "window_days": window,
            "window_observed_days": int(len(w)),
            "window_complete": bool(lo >= wend),
            "entry_rank": int(ranks[0]), "best_rank_in_window": int(best),
            "days_to_best_rank": days_to_best,
            "rank_improvement": improvement,
            "rank_recovery_speed": speed, "recovery_speed_category": speed_cat,
            "entry_popularity_used": p0, "popularity_gain": gain, "popularity_spike_sharpness": sharp,
            "final_rank_in_window": int(ranks[-1]),
        })
    return pd.DataFrame(rows)


def momentum_scores(wm: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Momentum Spike Score (brief weights) plus sensitivity variants, per window."""
    df = wm.merge(events[["event_id", "event_type"]], on="event_id")
    df = df[df["event_type"].isin(MOMENTUM_EVENT_TYPES)].copy()
    out = []
    for w, g in df.groupby("window_days"):
        g = g.copy()
        g["speed_for_score"] = g["rank_recovery_speed"].fillna(0.0)  # immediate peak = no improvement
        g["P_pop_gain"] = pct(g["popularity_gain"])
        g["P_rank_improvement"] = pct(g["rank_improvement"])
        g["P_recovery_speed"] = pct(g["speed_for_score"])
        g["P_peak"] = pct(51 - g["best_rank_in_window"])
        comp = g[["P_pop_gain", "P_rank_improvement", "P_recovery_speed"]]
        g["momentum_score"] = (0.40 * g["P_pop_gain"] + 0.35 * g["P_rank_improvement"] + 0.25 * g["P_recovery_speed"])
        g.loc[comp.isna().any(axis=1), "momentum_score"] = np.nan  # undefined if a component is undefined
        g["momentum_equal_weights"] = comp.mean(axis=1, skipna=False)
        g["momentum_with_peak"] = (0.30 * g["P_pop_gain"] + 0.25 * g["P_rank_improvement"]
                                   + 0.20 * g["P_recovery_speed"] + 0.25 * g["P_peak"])
        g["momentum_no_pop"] = (0.35 * g["P_rank_improvement"] + 0.25 * g["P_recovery_speed"]) / 0.60
        out.append(g)
    return pd.concat(out, ignore_index=True)


def km_curve(durations: np.ndarray, observed: np.ndarray) -> pd.DataFrame:
    """Kaplan-Meier survival estimate. durations: observed days; observed=1 if the exit was seen,
    0 if right-censored."""
    d = pd.DataFrame({"t": durations, "e": observed}).sort_values("t")
    times = np.sort(d.loc[d["e"] == 1, "t"].unique())
    s, rows, n = 1.0, [{"t": 0, "at_risk": len(d), "exits": 0, "survival": 1.0}], len(d)
    for t in times:
        at_risk = int((d["t"] >= t).sum())
        exits = int(((d["t"] == t) & (d["e"] == 1)).sum())
        s *= 1 - exits / at_risk
        rows.append({"t": int(t), "at_risk": at_risk, "exits": exits, "survival": s})
    return pd.DataFrame(rows)


def km_median(curve: pd.DataFrame) -> float:
    below = curve[curve["survival"] <= 0.5]
    return float(below["t"].iloc[0]) if len(below) else np.nan


def reentry_frequency(events: pd.DataFrame, calendar: pd.DataFrame, id_col: str = "recording_id") -> pd.DataFrame:
    """KPI 1 per recording: count, rate per 30 valid days since first observation, return rate."""
    valid_dates = np.sort(calendar.loc[calendar["snapshot_status"] == "valid", "date"].to_numpy())
    g = events.groupby(id_col)
    out = pd.DataFrame({
        "first_observed_date": g["first_observed_date"].min(),
        "confirmed_reentries": g["event_type"].apply(lambda x: int((x == "re_entry").sum())),
        "long_gap_reentries": g["reentry_gap_class"].apply(lambda x: int((x == "long_gap").sum())),
        "confirmed_exits": g["censoring_flag"].apply(lambda x: int((~x.isin(["right", "both"])).sum())),
        "observed_days": g["observed_retention_days"].sum(),
    })
    fod = pd.to_datetime(out["first_observed_date"]).to_numpy()
    out["valid_days_since_first_obs"] = len(valid_dates) - np.searchsorted(valid_dates, fod)
    out["reentries_per_30_valid_days"] = 30 * out["confirmed_reentries"] / out["valid_days_since_first_obs"]
    out["reentries_per_30_observed_days"] = 30 * out["confirmed_reentries"] / out["observed_days"]
    out["return_rate"] = (out["confirmed_reentries"] / out["confirmed_exits"]).where(out["confirmed_exits"] > 0)
    return out.reset_index()


def fandom_proxy(freq: pd.DataFrame, mom7: pd.DataFrame, events: pd.DataFrame, min_days: int = 7,
                 min_exits: int = 1, id_col: str = "recording_id") -> pd.DataFrame:
    """KPI 6 per recording. Components are recording-level medians over its observed entry events.
    Eligibility: at least `min_days` observed chart days and `min_exits` confirmed exits
    (a song that never left cannot show re-entry behaviour)."""
    ev = mom7 if id_col in mom7.columns else mom7.merge(events[["event_id", id_col]], on="event_id")
    comp = ev.groupby(id_col).agg(
        median_spike_sharpness=("popularity_spike_sharpness", "median"),
        median_recovery_speed=("speed_for_score", "median"),
        median_momentum_7d=("momentum_score", "median"),
        entry_events=("event_id", "size"))
    f = freq.merge(comp, on=id_col, how="left")
    f["eligible"] = (f["observed_days"] >= min_days) & (f["confirmed_exits"] >= min_exits) & f["entry_events"].notna()
    e = f[f["eligible"]].copy()
    e["P_reentry_rate"] = pct(e["reentries_per_30_valid_days"])
    e["P_spike_sharpness"] = pct(e["median_spike_sharpness"])
    e["P_recovery_speed"] = pct(e["median_recovery_speed"])
    e["fandom_proxy_score"] = 0.40 * e["P_reentry_rate"] + 0.35 * e["P_spike_sharpness"] + 0.25 * e["P_recovery_speed"]
    e["fandom_proxy_equal"] = e[["P_reentry_rate", "P_spike_sharpness", "P_recovery_speed"]].mean(axis=1)
    e["P_long_gap_rate"] = pct(30 * e["long_gap_reentries"] / e["valid_days_since_first_obs"])
    e["fandom_proxy_long_gap"] = 0.40 * e["P_long_gap_rate"] + 0.35 * e["P_spike_sharpness"] + 0.25 * e["P_recovery_speed"]
    return f.merge(e[[id_col, "P_reentry_rate", "P_spike_sharpness", "P_recovery_speed", "fandom_proxy_score",
                      "fandom_proxy_equal", "P_long_gap_rate", "fandom_proxy_long_gap"]], on=id_col, how="left")


def bootstrap_ratio_ci(a: pd.DataFrame, b: pd.DataFrame, value: str, cluster: str, n_boot: int = 4000,
                       seed: int = 42) -> tuple[float, float, float]:
    """100 * mean(a) / mean(b) with a cluster bootstrap (resampling recordings, not events)."""
    rng = np.random.default_rng(seed)
    ga = a.groupby(cluster)[value].agg(["sum", "count"])
    gb = b.groupby(cluster)[value].agg(["sum", "count"])
    point = 100 * (ga["sum"].sum() / ga["count"].sum()) / (gb["sum"].sum() / gb["count"].sum())
    stats = []
    for _ in range(n_boot):
        sa = ga.iloc[rng.integers(0, len(ga), len(ga))]
        sb = gb.iloc[rng.integers(0, len(gb), len(gb))]
        mb = sb["sum"].sum() / sb["count"].sum()
        if mb > 0:
            stats.append(100 * (sa["sum"].sum() / sa["count"].sum()) / mb)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return float(point), float(lo), float(hi)


def post_peak_decay(events: pd.DataFrame, daily: pd.DataFrame, id_col: str = "recording_id") -> pd.Series:
    """Positions lost per observed day from the peak to the end of the spell (NaN if the spell ends at its peak)."""
    by_id = {k: g.sort_values("date") for k, g in daily.groupby(id_col)}
    vals = {}
    for e in events.itertuples(index=False):
        g = by_id[getattr(e, id_col)]
        s = g[(g["date"] >= pd.Timestamp(e.peak_date)) & (g["date"] <= pd.Timestamp(e.last_observed_date))]
        n = len(s) - 1
        vals[e.event_id] = (s["position"].iloc[-1] - e.peak_rank) / n if n > 0 else np.nan
    return pd.Series(vals, name="post_peak_decay_per_day")


def rank_volatility(events: pd.DataFrame, daily: pd.DataFrame, id_col: str = "recording_id") -> pd.Series:
    """Standard deviation of day-to-day rank change within a spell, using only consecutive calendar days."""
    by_id = {k: g.sort_values("date") for k, g in daily.groupby(id_col)}
    vals = {}
    for e in events.itertuples(index=False):
        g = by_id[getattr(e, id_col)]
        s = g[(g["date"] >= pd.Timestamp(e.first_observed_date)) & (g["date"] <= pd.Timestamp(e.last_observed_date))]
        consec = s["date"].diff().dt.days.eq(1)
        ch = s["position"].diff()[consec]
        vals[e.event_id] = float(ch.std()) if len(ch) >= 2 else np.nan
    return pd.Series(vals, name="rank_volatility")
