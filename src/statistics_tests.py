"""Statistical helpers (Phase Six). Named statistics_tests to avoid shadowing Python's stdlib `statistics`."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def mann_whitney(a, b):
    a, b = pd.Series(a).dropna(), pd.Series(b).dropna()
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    rbc = 1 - 2 * u / (len(a) * len(b))  # rank-biserial; >0 means b tends to be larger
    return {"n_a": int(len(a)), "n_b": int(len(b)), "median_a": float(a.median()), "median_b": float(b.median()),
            "mean_a": round(float(a.mean()), 3), "mean_b": round(float(b.mean()), 3),
            "U": float(u), "p_value": float(p), "rank_biserial_b_gt_a": round(float(rbc), 3)}


def welch(a, b):
    a, b = pd.Series(a).dropna(), pd.Series(b).dropna()
    t, p = stats.ttest_ind(a, b, equal_var=False)
    sd = np.sqrt((a.var() + b.var()) / 2)
    return {"t": round(float(t), 3), "p_value": float(p), "cohens_d_a_minus_b": round(float((a.mean() - b.mean()) / sd), 3)}


def bootstrap_diff_median(a, b, n_boot=4000, seed=1):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(pd.Series(a).dropna()), np.asarray(pd.Series(b).dropna())
    d = [np.median(rng.choice(a, len(a))) - np.median(rng.choice(b, len(b))) for _ in range(n_boot)]
    return [round(float(x), 3) for x in np.percentile(d, [2.5, 97.5])]


def spearman(x, y):
    m = pd.concat([pd.Series(x).reset_index(drop=True), pd.Series(y).reset_index(drop=True)], axis=1).dropna()
    r, p = stats.spearmanr(m.iloc[:, 0], m.iloc[:, 1])
    return {"rho": round(float(r), 3), "p_value": float(p), "n": int(len(m))}


def bootstrap_spearman_ci(x, y, cluster=None, n_boot=2000, seed=2):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"x": np.asarray(x), "y": np.asarray(y), "c": np.asarray(cluster) if cluster is not None else np.arange(len(x))}).dropna()
    groups = [g for _, g in df.groupby("c")]
    out = []
    for _ in range(n_boot):
        s = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        out.append(stats.spearmanr(s.x, s.y)[0])
    return [round(float(v), 3) for v in np.nanpercentile(out, [2.5, 97.5])]


def logrank(t1, e1, t2, e2):
    """Two-group log-rank test (chi-square, 1 df)."""
    t = np.concatenate([t1, t2]); e = np.concatenate([e1, e2]); g = np.concatenate([np.zeros(len(t1)), np.ones(len(t2))])
    times = np.unique(t[e == 1])
    o_minus_e, var = 0.0, 0.0
    for u in times:
        at = t >= u
        n, n1 = at.sum(), (at & (g == 0)).sum()
        d = ((t == u) & (e == 1)).sum()
        d1 = ((t == u) & (e == 1) & (g == 0)).sum()
        if n > 1:
            o_minus_e += d1 - d * n1 / n
            var += d * (n1 / n) * (1 - n1 / n) * (n - d) / (n - 1)
    chi2 = o_minus_e ** 2 / var
    return {"chi2": round(float(chi2), 3), "p_value": float(stats.chi2.sf(chi2, 1))}


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out
