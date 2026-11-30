# Comeback Momentum, Chart Re-Entry & Fandom Intensity: South Korea Top 50

An end-to-end analytics project for **Atlantic Recording Corporation** (Unified Mentor), by **Harmandeep Singh**.
It detects chart exits and re-entries on a daily South Korea Top 50 playlist, measures comeback momentum and
retention, tests content-attribute effects, builds a fandom-intensity proxy, and serves everything in a 7-page
Streamlit dashboard.

## Business problem
Atlantic has daily Top 50 data but no view of which songs re-enter the chart, how strong comebacks are compared with
first entries, how long they last, whether singles or album tracks come back more strongly, and how explicit content
behaves.

## Key findings (all from executed code)
- **868 confirmed re-entries** across 226 of 525 recordings. **Two-thirds are boundary flicker** (back within a week at ranks 41–50); the median gap is 2 days.
- Only **0.8%** of re-entry spells reach the Top 10, against **19.6%** of first-observed entries.
- Retention is shorter after a re-entry (Kaplan–Meier median **2 vs 5 days**), but the difference disappears once entry rank is controlled.
- **No single-vs-album difference** in comeback momentum: Album Comeback Advantage Index **103.7** (95% CI 98.1–109.4).
- The fandom proxy's two main components are **negatively related** (ρ = −0.73). Recurrence and surge are different behaviours.
- A naive "every gap is an exit" method would invent **234 false re-entries (+27%)**.

## Methodology at a glance
1. **Validation and cleaning:** explicit DD-MM-YYYY parsing; 1 March 2025 (two conflicting charts) quarantined; a calendar with valid / missing / unknown days; Unicode-normalised IDs; a `recording_id` that links artist-credit changes; zero popularity treated as missing, never imputed.
2. **Re-entry detection:** an exit is confirmed only by a valid snapshot; censoring and uncertainty flags; 11 synthetic test cases.
3. **KPIs:** percentile-normalised composites with 3 / 7 / 14-day windows and weight variants (`reports/phase4/kpi_dictionary.md`).
4. **Statistics:** recording-level tests, artist-clustered bootstrap and regressions, Kaplan–Meier, log-rank, Holm correction, 7 sensitivity scenarios.

## Repository structure
```text
data/raw/            <- put Atlantic_South_Korea.csv here (not distributed)
data/processed/      <- generated tables (the 8 the dashboard reads are committed; rebuild all with run_all.py)
src/                 <- data_cleaning, chart_events, metrics, statistics_tests, visualizations, eda, run_phase1..6
dashboard/           <- app.py, data.py, charts.py, views/ (7 pages)
tests/               <- 40 tests: unit, synthetic, output QA and dashboard smoke tests
reports/phase1..6/   <- phase reports, figures, tables, facts JSON
reports/final/       <- research paper, government executive summary, QA report
screenshots/         <- dashboard screenshots
```

## Tech stack
Python 3.11+ (tested on 3.13), pandas, NumPy, SciPy, statsmodels, Matplotlib, Plotly, Streamlit, pytest.

## Setup (Windows PowerShell)
```powershell
git clone <your-repo-url>
cd south-korea-music-analytics
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
# copy Atlantic_South_Korea.csv into data\raw\
python src\run_all.py          # runs phases 1-6 (about 3 minutes)
python -m pytest -q
streamlit run dashboard\app.py
```
On macOS or Linux, use `python3 -m venv .venv`, `source .venv/bin/activate`, and forward slashes.

## Dashboard
Pages: Executive Overview · Chart Re-Entry Analysis · Comeback Momentum · Content Attributes · Fandom Intensity Proxy ·
Business Recommendations · Methodology & Data Quality.
Filters: date range, searchable song and artist, re-entry count, album type, explicit content, reset, and CSV download.
Chart events are computed once on the full validated history, so filters never create or remove re-entries.

![Overview](screenshots/01_p1_overview.png)
![Re-entry](screenshots/02_p2_reentry.png)

**Deploy:** push to GitHub (without the raw CSV), then on Streamlit Community Cloud choose the repository and set
`dashboard/app.py` as the entry point. Because the raw data is not public, either commit only the processed tables
(if their distribution is permitted) or add a private data source.

## Data licence
The brief does not grant redistribution rights. `data/raw/*.csv` is git-ignored; the processed tables the dashboard needs are published with the owner's approval. Confirm rights with Atlantic and Unified Mentor
before publishing any raw or processed data.

## Limitations
One playlist; no track ID; undocumented popularity score (described in the brief as "popularity score from Atlantic API");
no genre field; nothing observed below rank 50; no release or promotion dates; associational results only.

## Future improvements
Link to release and promotion calendars; add stream counts and deeper ranks; validate the fandom proxy against fan-activity
data; Cox survival models; DuckDB SQL layer; scheduled data refresh.
