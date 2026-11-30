# Quality-Assurance Report and Requirement Traceability Matrix

Project: Comeback Momentum, Chart Re-Entry and Fandom Intensity Analysis of the South Korea Top 50 Playlist
Analyst: Harmandeep Singh. QA run: 29 Nov 2026.

## 1. What was checked and how

| Check | Method | Result |
|---|---|---|
| Unit tests (cleaning, identifiers, events) | `pytest tests/test_data_cleaning.py tests/test_chart_events.py` on synthetic data | 24 pass |
| Dashboard smoke tests | Streamlit AppTest: every page renders, empty filter shows empty state, filters never change event counts | 9 pass |
| Output QA tests | `tests/test_qa.py` on the generated outputs | 7 pass |
| Full suite | `python -m pytest -q` | **40 passed** |
| Reproducibility | Copied `src/`, raw CSV and tests to an empty folder, ran `python src/run_all.py` (3 min 35 s) | Exit 0; all six `phaseN_facts.json` files byte-identical to the reported ones |
| Dashboard rendering | Playwright screenshots of all 7 pages | 0 exceptions (see `screenshots/`) |
| Raw data untouched | SHA-256 of `data/raw/Atlantic_South_Korea.csv` | `3d131d56…cf69fc4`, unchanged since Phase 1 |

## 2. Brief section 17 checks

| Required check | Evidence | Status |
|---|---|---|
| Ranks are valid (1–50) | `test_ranks_valid_and_snapshots_complete` | Pass |
| Each valid snapshot has 50 rows, 50 unique positions, 50 unique recordings | same test | Pass (554 valid days) |
| Quarantined and missing dates excluded from the primary table | `test_quarantined_and_missing_dates_absent_from_primary` | Pass (5 non-valid days: 4 missing, 1 quarantined) |
| No false re-entries (each has a confirmed absent day) | `test_every_reentry_has_a_confirmed_absence`, an independent recount over the calendar | Pass (868 of 868) |
| Spells reconstruct the daily table | `test_spells_reconstruct_daily_rows` | Pass (sum of spell days = 27,700 rows) |
| Composite scores within 0–100 | `test_composite_scores_in_range_and_undefined_not_zero` | Pass |
| Undefined values not stored as zero | same test, plus `test_immediate_peak_speed_is_missing_not_zero` | Pass (missing components give missing score; ineligible recordings have no fandom score; immediate-peak speed is missing) |
| Zero popularity not treated as a real score | Phase 1 tests (`flag_popularity`) | Pass (95 zeros → missing, never imputed) |
| Date filters cannot create or remove re-entries | dashboard filter-invariance test | Pass |
| Reported numbers match the outputs | `test_reported_numbers_match_outputs` checks the paper text against the fact files | Pass |
| Wording rules (popularity ≠ streams, re-entry ≠ official comeback, fandom is a proxy, no "all K-pop") | Manual read of paper, summary, dashboard captions | Pass, with caveats stated in each document |

## 3. Known limitations (not defects)

1. The dataset is one playlist from one source; popularity is a 0–100 score from the Atlantic API whose formula is not documented here.
2. Chart presence before 18 May 2024 (the first date) is unknown, so 50 spells are left-censored.
3. "Fandom intensity" is a behavioural proxy built from chart patterns, not a measure of fans.
4. Two statistical findings (H3, H5) are significant only in some sensitivity scenarios and are labelled fragile.
5. The IFPI and popularity-documentation references could not be verified and are marked as gaps in the paper, not cited as facts.
6. Dataset redistribution rights are unconfirmed, so the raw CSV is excluded from the repository (`.gitignore`).

## 4. Requirement traceability matrix

| # | Requirement (master prompt / Unified Mentor brief) | Where it is met | Verified by | Status |
|---|---|---|---|---|
| R1 | Validate schema, types, dates, duplicates, ranks | `src/data_cleaning.py`, `reports/phase1/data_quality_report.md` | unit tests, QA tests | Done |
| R2 | Do not modify raw data; keep an audit trail | raw hash; `reports/phase1/cleaning_log.csv` | hash check | Done |
| R3 | Handle the conflicting 1 Mar 2025 snapshot | quarantine + block A/B scenario files | Phase 3 and 6 sensitivity | Done |
| R4 | Stable song and recording identifiers | `song_id` (537), `recording_id` (525); `identifier_merges.csv`, `recording_links.csv` | unit tests | Done |
| R5 | Data dictionary | `reports/phase1/data_dictionary.md` | review | Done |
| R6 | EDA: distributions, concentration, turnover, content attributes | `src/eda.py`, `reports/phase2/` (11 figures, 8 tables) | facts JSON | Done |
| R7 | Detect entries, exits, re-entries with censoring and uncertainty | `src/chart_events.py`, `data/processed/chart_events.csv` | 11 tests + QA recount | Done |
| R8 | Show the naive-method error | naive vs confirmed (1,102 vs 868) in Phase 3 report | facts JSON | Done |
| R9 | Re-entry frequency KPI | `metrics.reentry_frequency`, `kpi_dictionary.md` | review | Done |
| R10 | Comeback momentum score | `metrics.momentum_scores`, 3/7/14-day windows, weight variants | range test, sensitivity | Done |
| R11 | Chart retention / sustainability (Kaplan–Meier) | `metrics.km_curve`, `reports/phase4/kaplan_meier_retention.csv`, Phase 5 | log-rank test | Done |
| R12 | Album comeback advantage index | ACAI 103.7 [98.1, 109.4] with bootstrap CI | facts JSON + QA test | Done |
| R13 | Fandom intensity proxy | `metrics.fandom_proxy`, eligibility rules, variants | range/eligibility test | Done |
| R14 | Post-peak decay and rank volatility | `metrics.post_peak_decay`, `metrics.rank_volatility` | review | Done |
| R15 | Event study and segments | `src/run_phase5.py`, `recording_segments.csv` | facts JSON | Done |
| R16 | Hypothesis tests with effect sizes and multiple-testing correction | `src/statistics_tests.py`, `src/run_phase6.py`, Holm | facts JSON | Done |
| R17 | Regression with clustered errors; sensitivity scenarios | `regression_summary.txt`, `sensitivity_hypotheses.csv` (7 scenarios) | rebuild identical | Done |
| R18 | Separate descriptive, correlational, causal claims | paper sections on limitations and claims; dashboard captions | manual read | Done |
| R19 | Streamlit dashboard (Unified Mentor modules: overview, re-entry, momentum, retention, album vs single, fandom, methodology) | `dashboard/` (7 pages) | 9 AppTest tests, screenshots | Done |
| R20 | Dashboard filters (dates, songs, artists, re-entries, album type, explicit), downloads, empty states | `dashboard/data.py` | empty-filter and invariance tests | Done |
| R21 | Research paper, APA 7, verified references only | `reports/final/research_paper.md` | DOIs checked; unverifiable items flagged | Done |
| R22 | Government executive summary | `reports/final/executive_summary_government.md` | review | Done |
| R23 | GitHub-ready repo: README, requirements, .gitignore, one-command run | `README.md`, `requirements.txt`, `.gitignore`, `src/run_all.py` | clean rebuild | Done locally; **push waits for your approval and a repo** |
| R24 | QA and traceability | this report, `tests/test_qa.py` | 40 tests pass | Done |
| R25 | Interview preparation | delivered separately, not kept in the repository | review | Done |
| R26 | Comprehension questions per phase | five per phase, delivered with the interview preparation notes (not in the repository) | review | Done |
