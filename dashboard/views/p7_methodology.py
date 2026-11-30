import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data as D  # noqa: E402

d = D.load_all()
st.title("Methodology & Data Quality")
t = st.tabs(["Data quality", "Cleaning log", "Data dictionary", "KPI formulas", "Re-entry method", "Statistics", "Sensitivity"])
with t[0]:
    cal = d["calendar"]
    c = st.columns(4)
    c[0].metric("Raw records", "27,800"); c[1].metric("Analysis records", f"{len(d['daily']):,}")
    c[2].metric("Valid snapshot days", int((cal.snapshot_status == "valid").sum())); c[3].metric("Recordings", d["daily"]["recording_id"].nunique())
    st.markdown("**Non-valid calendar days** (never counted as chart exits):")
    st.dataframe(cal[cal.snapshot_status != "valid"][["date", "records_in_raw", "snapshot_status"]], hide_index=True)
    st.markdown(D.load_text("phase1/data_quality_report.md"))
with t[1]:
    st.dataframe(D.load_csv("phase1/cleaning_log.csv"), hide_index=True, width="stretch")
    st.markdown("**1 March 2025 block comparison**")
    st.dataframe(D.load_csv("phase1/ambiguous_snapshot_block_comparison.csv"), hide_index=True)
    st.markdown("**Recordings linked across artist-credit changes**")
    st.dataframe(D.load_csv("phase1/recording_links.csv"), hide_index=True, width="stretch")
with t[2]:
    st.markdown(D.load_text("phase1/data_dictionary.md"))
with t[3]:
    st.markdown(D.load_text("phase4/kpi_dictionary.md"))
with t[4]:
    st.markdown(D.load_text("phase3/phase3_reentry_report.md"))
with t[5]:
    st.markdown(D.load_text("phase6/phase6_statistics_report.md"))
with t[6]:
    st.markdown("**Re-entry counts under alternative cleaning choices**")
    st.dataframe(D.load_csv("phase3/sensitivity_reentry_counts.csv"), hide_index=True, width="stretch")
    st.markdown("**Hypothesis results under alternative windows, weights and cleaning choices**")
    st.dataframe(D.load_csv("phase6/sensitivity_hypotheses.csv"), hide_index=True, width="stretch")
