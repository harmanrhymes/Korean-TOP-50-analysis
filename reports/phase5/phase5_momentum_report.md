# Phase Five: momentum and sustainability

Code: `src/run_phase5.py`. Numbers: `reports/phase5/phase5_facts.json`; tables and figures beside it.
Groups: first-observed entries (475), short-gap re-entries (≤ 7 days off, 705), long-gap re-entries (> 7 days, 163). Left-censored starts (50) are excluded because their entry was not observed.

## 1. Early windows (3 / 7 / 14 days)
| Window | Group | Events | Window complete | Median popularity gain | Mean rank improvement | Share that improved rank | Median momentum |
|---|---|---|---|---|---|---|---|
| 7 d | First-observed | 475 | 45% | +6 | 4.2 | 44% | 53.9 |
| 7 d | Re-entry, short gap | 705 | 23% | 0 | 2.8 | 43% | 30.6 |
| 7 d | Re-entry, long gap | 163 | 25% | 0 | 2.6 | 37% | 30.6 |

3- and 14-day windows give the same ordering (`window_comparison.csv`).

- **Popularity gain is what separates the groups.** First-observed entries gain a median 6 popularity points in a week; re-entries gain none. Among events with a complete 7-day window, first entries gain a mean 10.0 points vs 0.5 for re-entries. A newly listed track's score ramps up after release, while a returning track's score is already settled.
- **Rank behaviour is similar.** About 4 in 10 events in every group improve their rank at all, and the median event peaks on its entry day.

## 2. Aligned event study — `figures/01_event_study.png`, `02_event_study_survivorship.png`
- First-observed entries: median rank 36 on day 0, 21.5 on day 7, 17 on day 14; median popularity 65 → 77 → 80.
- Re-entries: median rank 48 → 42 → 40; popularity flat at 75–76. On the last day before the previous exit, the median rank was 47.
- **Survivorship caution:** only 202 of 475 first entries and 183 of 868 re-entries are still on the chart on day 7. The later points describe survivors, so the curves rise partly because weak songs drop out. No off-chart values were imputed.

## 3. Sustainability — `figures/03_kaplan_meier.png`, `sustainability_by_group.csv`
| Group | Kaplan–Meier median retention | Still on chart after 7 days | after 30 days | Reached Top 10 | Median post-peak decay (positions/day) | Median rank volatility |
|---|---|---|---|---|---|---|
| First-observed | 5 days | 44% | 23% | 19.6% | 1.13 | 3.56 |
| Re-entry, short gap | 2 days | 21% | 7% | 0.7% | 1.00 | 3.36 |
| Re-entry, long gap | 2 days | 22% | 5% | 1.2% | 0.88 | 3.19 |

Momentum and retention are strongly linked (Spearman 0.73 for first entries, 0.76 for re-entries). Part of that is mechanical: a song that leaves after one day cannot show any gain, which is why window completeness is reported.

## 4. Behaviour segments (recording level) — `segments.csv`, `data/processed/recording_segments.csv`
Thresholds are the upper quartiles of the observed distributions, applied in priority order:
sustained = longest spell ≥ 45 days; recurring = ≥ 4 re-entries; slow-building = an event whose best rank comes ≥ 5 days after entry with ≥ 15 places gained; high-momentum low-retention = best 7-day momentum ≥ 66.1 and longest spell ≤ 7 days; brief = ≤ 7 days on chart.

| Segment | Recordings | Median days on chart | Median re-entries | Median peak rank | Share of all chart days |
|---|---|---|---|---|---|
| Sustained chart performer | 134 | 119.5 | 1 | 9 | 81.8% |
| Recurring chart returner | 36 | 48 | 6 | 24 | 6.4% |
| Slow-building performer | 7 | 29 | 0 | 14 | 0.7% |
| High-momentum, low-retention | 60 | 5 | 0 | 30.5 | 1.2% |
| Brief appearance | 179 | 2 | 0 | 39 | 1.5% |
| Other moderate performer | 109 | 18 | 0 | 22 | 8.5% |

Examples: sustained, "Like Crazy" and four Lim Young Woong songs; recurring, the Jimin "Who" remix family and Mitski "My Love Mine All Mine"; slow-building, tripleS "Girls Never Die" and (G)I-DLE "Wife"; high-momentum low-retention, album-drop versions such as "3D (Instrumental)" and Jin "I will come to you".

## Interpretation
The chart is held by about a quarter of recordings that stay for months. Re-entries are mostly songs hovering at the cut-off; their weak momentum is not evidence of weak fandom, only of how the playlist cut-off works. The "comeback surge" pattern the brief describes is real but rare (e.g., DAY6 "HAPPY"), so it should be treated as a case-study signal, not a typical behaviour.
