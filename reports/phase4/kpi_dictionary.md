# KPI dictionary

Implementation: `src/metrics.py`; computed by `src/run_phase4.py`. Results: `reports/phase4/phase4_facts.json`.
Shared conventions: day 0 = event date; a W-day window = calendar days 0..W-1 within the same spell (default W = 7; 3 and 14 tested); no rank or popularity is imputed for off-chart days; `P(x)` = percentile rank of x among eligible events or recordings, 0–100, ties averaged; undefined values stay missing.

---

## KPI 1 — Re-Entry Frequency
| Field | Value |
|---|---|
| Business purpose | Which recordings keep coming back to the chart (brief: "fandom reactivation indicator") |
| Definition | Confirmed returns after at least one valid snapshot without the recording |
| Formulas | `confirmed_reentries` = spells − 1; `reentries_per_30_valid_days` = 30 × re-entries / valid snapshot days from first observation to 27 Nov 2025; `return_rate` = re-entries / confirmed exits; `long_gap_reentries` = re-entries after > 7 calendar days off |
| Unit / level | count; rate per 30 days; proportion — recording level (also artist level) |
| Inputs | chart_events.csv, snapshot_calendar.csv |
| Valid range | ≥ 0; return_rate 0–1 (missing if the recording never exited) |
| Interpretation | Higher = more recurrent. Opportunity-adjusted rate prevents songs first seen early from winning by having more time |
| Assumptions | A confirmed absence needs a valid snapshot; unknown days never count |
| Limitations | 67% of re-entries are boundary flicker at ranks 41–50, so a high count often means "hovering at the cut-off", not reactivation. Always show the short/long-gap split |
| Code | `metrics.reentry_frequency` |

## KPI 2 — Momentum Spike Score
| Field | Value |
|---|---|
| Business purpose | How strongly a recording surges right after it enters or re-enters |
| Definition | Weighted percentile composite of popularity gain, rank improvement and recovery speed in the first 7 days |
| Formula | `0.40 × P(popularity_gain) + 0.35 × P(rank_improvement) + 0.25 × P(recovery_speed)` |
| Components | popularity_gain = max popularity in window − first available popularity; rank_improvement = entry rank − best rank in window; recovery_speed = KPI 4 (0 for an immediate peak) |
| Unit / level | 0–100 score — event level (first-observed entries and re-entries; left-censored starts excluded) |
| Valid range | observed 30.6–99.5; 30.6 is the floor that every event with no gain and no improvement receives |
| Interpretation | Relative: 80 means the event beat about 80% of events on its weighted components |
| Assumptions | Weights are the brief's, treated as an analytical assumption. Percentiles chosen over min–max for robustness |
| Limitations | (1) Rank improvement and recovery speed are almost the same signal (Spearman 0.976), so rank is effectively weighted 60%. (2) 57.6% of events peak on day 0 and pile up at the floor. (3) Ceiling effect: a No. 1 debut scores 0 on rank improvement. A peak-inclusive variant is reported |
| Sensitivity | Equal weights ρ = 0.997 (top-20 overlap 19/20); with peak ρ = 0.936 (17/20); without popularity ρ = 0.896 (10/20). 3- vs 7- vs 14-day windows ρ ≥ 0.915 |
| Code | `metrics.window_metrics`, `metrics.momentum_scores` |

## KPI 3 — Post-Comeback Retention Days
| Field | Value |
|---|---|
| Business purpose | How long a comeback lasts |
| Definition | Valid days on chart from a re-entry until the next confirmed exit; calendar span reported separately |
| Formula | `observed_retention_days` = present days in the spell; `calendar_span_days` = last − first + 1 |
| Unit / level | days — event level |
| Interpretation | Longer = more sustained |
| Assumptions | Right-censored spells (still charting on 27 Nov 2025) are not completed; handled with Kaplan–Meier |
| Limitations | Retention below the Top 50 is invisible; a song that drops to No. 51 counts as gone |
| Code | `metrics.km_curve`, `metrics.km_median` |

## KPI 4 — Rank Recovery Speed
| Field | Value |
|---|---|
| Business purpose | How fast a recording climbs after entering (brief: "engagement efficiency") |
| Formula | `(entry rank − best rank in window) / days to best rank` |
| Unit / level | positions per day — event level |
| Valid range | > 0 when improved; undefined (category `immediate_peak`) when the best rank is on day 0 |
| Interpretation | Higher = faster climb |
| Assumptions | Days counted as calendar days; for composites an immediate peak scores 0 (no improvement happened) |
| Limitations | Bounded by entry rank: a song entering at No. 48 has 47 places to gain, one entering at No. 3 has 2 |
| Code | `metrics.window_metrics` |

## KPI 5 — Album Comeback Advantage Index
| Field | Value |
|---|---|
| Business purpose | Do album tracks or singles come back more strongly? |
| Formula | `100 × mean momentum of album-track re-entries / mean momentum of single re-entries` |
| Level | re-entry events, grouped by album type *at the event's start* |
| Uncertainty | 95% CI from a cluster bootstrap that resamples recordings (4,000 draws), with n and medians reported |
| Interpretation | > 100 album tracks stronger; < 100 singles stronger; CI covering 100 = no detectable difference |
| Limitations | Undefined if no single re-entries; confounded by artist and release strategy |
| Code | `metrics.bootstrap_ratio_ci` |

## KPI 6 — Fandom Intensity Proxy Score
| Field | Value |
|---|---|
| Business purpose | Flag recordings whose chart pattern is consistent with concentrated, recurring demand |
| Formula | `0.40 × P(reentries_per_30_valid_days) + 0.35 × P(median spike sharpness) + 0.25 × P(median recovery speed)` |
| Components | spike sharpness = popularity gain / days to popularity peak, per event, median per recording |
| Eligibility | ≥ 7 observed days and ≥ 1 confirmed exit (272 of 525 recordings); thresholds 3, 14, 30 tested |
| Level | recording; artist = median over ≥ 3 eligible recordings |
| Interpretation | A behavioural proxy only. It does not measure fans, fan actions or streaming |
| Key limitation (found in Phase 4) | Re-entry rate and spike sharpness are strongly *negatively* related (Spearman −0.73): recordings that keep returning have flat popularity, while sharp spikes belong to new releases with few returns. The composite therefore averages two opposing patterns, and its top 10 is dominated by new releases with one re-entry. It is unstable: the long-gap variant shares only 4 of the top 20. Recommendation: report the components as two dimensions (recurrence and surge) rather than one score |
| Code | `metrics.fandom_proxy` |

## Additional KPIs
| KPI | Definition | Code |
|---|---|---|
| Chart turnover rate | songs entering vs the previous valid day / 50 (consecutive valid days only) | `eda.daily_turnover` |
| Median comeback gap | median calendar days off chart before a re-entry | `run_phase4` |
| Peak rank achievement (Top 10 rate) | share of spells whose peak is ≤ 10 | `run_phase4` |
| Post-peak rank decay | (exit rank − peak rank) / observed days from peak to exit | `metrics.post_peak_decay` |
| Rank volatility | SD of day-to-day rank change on consecutive days within a spell | `metrics.rank_volatility` |
| Top 10 recovery rate | share of re-entries whose spell reaches the Top 10 | `run_phase4` |
| Comeback success rate | re-entries lasting ≥ 7 days **and** peaking at or above the median peak of first-observed entries (No. 28); strict variant: Top 10 | `run_phase4` |
| Artist chart dominance | artist share of all chart positions | `run_phase4` |
