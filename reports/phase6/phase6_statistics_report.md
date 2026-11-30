# Phase Six: statistical analysis

Code: `src/run_phase6.py`, helpers in `src/statistics_tests.py`. Numbers: `reports/phase6/phase6_facts.json`.

**Design choices.** Events of the same recording are not independent, so the tests use one value per recording (its mean or median). Correlations carry 95% CIs from a bootstrap that resamples artists. Regressions use events with standard errors clustered by artist (183 clusters). α = 0.05; Holm correction across the six hypothesis families. Tests are non-parametric because momentum has a floor at 30.6 and retention is heavily skewed; Welch's t is shown for H1 only as a check.

## Hypotheses and results (7-day momentum, brief weights)
| # | Null hypothesis | Test | Result | Holm p | Verdict |
|---|---|---|---|---|---|
| H1 | Re-entry momentum is the same for album tracks and singles | Mann–Whitney on 85 album vs 143 single recordings; bootstrap CI | medians 46.3 vs 43.6; rank-biserial 0.09; CI for difference −2.0 to +7.6 | 0.36 | Not rejected. ACAI = 103.7 (95% CI 98.1–109.4) |
| H2 | Retention is the same after first-observed entries and re-entries | Log-rank on spells; Wilcoxon paired within 188 recordings | KM medians 5 vs 2 days; paired medians 10.5 vs 2 days; first spell longer for 68% of recordings | < 0.001 | Rejected, but see regression |
| H3 | Album size is unrelated to momentum | Spearman, 501 recordings, artist-cluster CI | ρ = −0.13 (CI −0.24 to −0.00) | 0.016 | Rejected, weak and fragile |
| H4 | Duration is unrelated to momentum | Spearman | ρ = −0.08 (CI −0.17 to 0.01) | 0.13 | Not rejected |
| H5 | Explicit and clean recordings have the same momentum | Mann–Whitney, 416 clean vs 85 explicit | medians 51.9 vs 49.5; rank-biserial −0.17 | 0.047 | Rejected at the margin, fragile |
| H6 | Re-entry frequency is unrelated to recovery speed | Spearman, 226 recordings with ≥ 1 re-entry | ρ = −0.31 (CI −0.42 to −0.17) | < 0.001 | Rejected: frequent returners recover more slowly |

## Regression checks (event level, artist-clustered SEs)
**Momentum (n = 1,329, R² = 0.13):** re-entry −12.7 points (95% CI −16.2 to −9.3); explicit −5.9 (−10.7 to −1.1); entry rank −0.19 per position; album, log(tracks) and duration all non-significant.

**Log retention (R² = 0.28):** once entry rank is controlled, being a re-entry has **no** detectable effect (−0.06, p = 0.58). Each position lower at entry cuts expected retention by about 6% (−0.065 log points). Explicit is associated with about 45% shorter spells (−0.60 log points, p = 0.002).

So re-entries stay shorter mainly *because they come back lower in the chart*, not because a return is intrinsically weaker.

**Fairer momentum comparison:** among events with a complete 7-day window, first entries still score higher (recording medians 77.1 vs 64.5, p < 0.001). That gap comes from popularity gain (mean 10.0 vs 0.5 points), not from rank.

## Sensitivity — `sensitivity_hypotheses.csv`
| Scenario | H1 p | H2 | H3 ρ (p) | H4 ρ (p) | H5 effect (p) | H6 ρ |
|---|---|---|---|---|---|---|
| Primary | 0.36 | p < 0.001 | −0.13 (0.004) | −0.08 (0.07) | −0.17 (0.016) | −0.31 |
| 3-day window | 0.51 | p < 0.001 | −0.07 (0.11) | −0.10 (0.03) | −0.15 (0.03) | −0.28 |
| 14-day window | 0.23 | p < 0.001 | −0.14 (0.002) | −0.08 (0.08) | −0.18 (0.008) | −0.30 |
| Equal weights | 0.38 | p < 0.001 | −0.13 (0.005) | −0.09 (0.05) | −0.20 (0.003) | −0.31 |
| Peak-inclusive weights | 0.30 | p < 0.001 | −0.12 (0.01) | −0.09 (0.04) | −0.05 (0.49) | −0.31 |
| Zero popularity kept as 0 | 0.36 | p < 0.001 | −0.11 (0.02) | −0.06 (0.17) | −0.12 (0.07) | −0.31 |
| 1 Mar = block A | 0.42 | p < 0.001 | −0.13 (0.004) | −0.08 (0.06) | −0.16 (0.017) | −0.31 |
| 1 Mar = block B | 0.46 | p < 0.001 | −0.13 (0.004) | −0.09 (0.06) | −0.17 (0.016) | −0.30 |
(Unadjusted p-values in this table.)

**Robust:** H1 (no single/album difference), H2 (shorter retention after re-entry), H6 (frequent returners recover slowly). **Fragile:** H3 (loses significance with a 3-day window), H4 (p swings either side of 0.05), H5 (disappears with peak-inclusive weights or when zeros are kept).

## What can be claimed
- Associations only. Nothing here shows that releasing a single, an album or explicit content *causes* a chart outcome.
- The explicit effect is entangled with genre and artist (mostly hip-hop album drops); with 85 explicit recordings and fragile results, it should be presented as a hypothesis.
- Practical significance: the H1 difference (about 2–3 points on a 0–100 scale) is too small to guide release strategy even if it were real.
