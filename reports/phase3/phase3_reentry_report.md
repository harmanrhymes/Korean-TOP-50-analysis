# Phase Three: chart entry, exit and re-entry detection

Code: `src/chart_events.py` (algorithm), `src/run_phase3.py` (pipeline + sensitivity), `src/figures_phase3.py`.
Tests: `tests/test_chart_events.py` (11 synthetic cases). Numbers: `reports/phase3/phase3_facts.json`.

## Algorithm
1. Every recording gets a status for every calendar day between its first and last appearance:
   **present**, **absent** (a valid snapshot without it, i.e. a confirmed absence) or **unknown** (missing or quarantined day).
2. A **chart spell** is a run of present days with no confirmed absence in between. Unknown days inside a run do not break it.
3. A **confirmed re-entry** is the first day of spell 2, 3, ... (a return after at least one confirmed absence).
4. **Censoring:** spells that start on 18 May 2024 are left-censored (`left_censored_start`); spells still running on 27 Nov 2025 are right-censored.
5. **Uncertainty flags:** `entry_date_uncertain` / `exit_date_uncertain` when the neighbouring day is unknown; `contains_unknown_days` and `gap_contains_unknown_days` when unknown days fall inside a spell or a gap.
6. Events are built once on the full timeline. Dashboard filters only select from them, so filters cannot create or remove re-entries.

Synthetic tests cover continuous presence, confirmed exit and return, multiple re-entries, a missing day inside a run (no exit), a missing day followed by absence (exit with uncertain date), a return right after a missing day, unknown-only gaps, left/right/both censoring, peak detection, and the naive method's over-count.

## Outputs
| File | Content |
|---|---|
| `data/processed/chart_events.csv` | 1,393 spells/events with every field the brief requires plus classes and flags |
| `data/processed/recording_chart_summary.csv` | One row per recording: spells, re-entries, days, gaps, peak, averages, censoring |
| `data/processed/presence_grid.csv` | 36,008 recording-days: 27,700 present, 7,998 confirmed absent, 310 unknown |
| `reports/phase3/sensitivity_reentry_counts.csv` | Re-entry totals under six scenarios |
| `reports/phase3/reentry_leaderboard_*.csv` | Recording and artist leaderboards |

## Verified findings
- **868 confirmed re-entries** across **226 of 525 recordings**; 299 recordings never re-enter. Events: 50 left-censored starts, 475 first-observed entries, 868 re-entries; 50 spells are right-censored; 177 events carry an uncertainty flag.
- **Most re-entries are flicker at the chart cut-off, not comebacks.** Median gap is 2 days; 320 re-entries (37%) follow a single day off. 89% of re-entering songs had left from ranks 41–50, and the median re-entry is at rank 48. 584 re-entries (67%) are *boundary flicker* (short gap, exit and return both at 41–50).
- **Re-entries rarely surge.** Only 0.8% of re-entry spells reach the Top 10 (3.9% the Top 20), against 19.6% of first-observed entries. Median retention is 2 days after a re-entry vs 5 after a first-observed entry.
- **Long-gap returns (> 7 days, n = 163) contain the real comeback stories:** DAY6 "HAPPY" returned after 160 days at No. 42 and climbed to No. 4 for 91 days; Agust D "People Pt.2" (24-day gap, peak 14, 126 days); Taylor Swift "Cruel Summer" (63-day gap, 115 days); DAY6 "Welcome to the Show" (140-day gap, 74 days). Seasonal returns are visible too (Mariah Carey, Wham!, Sia, Jimin "Christmas Love" in December 2024).
- **Leaders:** by total re-entries, Lim Young Woong "Our Blues, Our Life" (28), NewJeans "Ditto" (26), Lim Young Woong "A bientot" (22). By long-gap re-entries, NewJeans "Ditto", "Hype Boy" and "OMG" (6 each). By artist, Lim Young Woong (159), Jimin (120), NewJeans (113); per 30 days on chart, DAY6 is highest among large catalogues (2.41).
- **Three suspected listing dropouts** are flagged and kept: V "Slow Dancing" (No. 5 → gone 2 days → No. 6), Jung Kook "Standing Next to You" (No. 8 → No. 8), JENNIE "You & Me (Coachella ver.)" (No. 4 → No. 16). A Top-10 song vanishing for a day is more likely a listing artefact than real demand.

## Sensitivity
| Scenario | Spells | Re-entries | Recordings with a re-entry |
|---|---|---|---|
| Primary (recording_id, 1 Mar quarantined) | 1,393 | 868 | 226 |
| Strict song_id | 1,411 | 874 | 230 |
| 1 Mar = block A | 1,397 | 872 | 227 |
| 1 Mar = block B | 1,400 | 875 | 228 |
| Jealousyvalhalla split | 1,394 | 868 | 226 |
| Naive: every calendar gap is an exit (wrong) | 1,627 | 1,102 | 258 |

The defensible choices move the total by at most 7 (0.8%). The naive method adds 234 false re-entries (+27%), which is why missing days must never count as exits. Using block B changes re-entry counts for 7 recordings, all by +1.

## Implications for Phase Four onward
1. Report re-entry counts **and** split them into short-gap and long-gap, so boundary flicker is not sold as "fandom reactivation".
2. Rank-improvement KPIs will be dominated by songs entering at 45–50. Percentile normalisation and the peak-rank variant are needed.
3. Retention is short and right-skewed; medians and Kaplan–Meier are more honest than means.
