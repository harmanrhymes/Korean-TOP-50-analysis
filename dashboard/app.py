"""South Korea Top 50: Comeback Momentum & Re-Entry Analytics.

Run from the project root:   streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data as D  # noqa: E402

st.set_page_config(page_title="K-Chart Momentum Analytics", page_icon="📈", layout="wide")

if D.missing_files():
    st.error("Processed data not found: " + ", ".join(D.missing_files()) +
             ". Place Atlantic_South_Korea.csv in data/raw/ and run the pipeline (see README).")
    st.stop()

V = Path(__file__).resolve().parent / "views"
pages = [
    st.Page(V / "p1_overview.py", title="Executive Overview", icon="🏠", default=True),
    st.Page(V / "p2_reentry.py", title="Chart Re-Entry Analysis", icon="🔁"),
    st.Page(V / "p3_momentum.py", title="Comeback Momentum", icon="🚀"),
    st.Page(V / "p4_content.py", title="Content Attributes", icon="💿"),
    st.Page(V / "p5_fandom.py", title="Fandom Intensity Proxy", icon="💜"),
    st.Page(V / "p6_recommendations.py", title="Business Recommendations", icon="🎯"),
    st.Page(V / "p7_methodology.py", title="Methodology & Data Quality", icon="🧪"),
]
d = D.load_all()
D.sidebar_filters(d)
st.sidebar.markdown("---")
st.sidebar.caption("Data: Atlantic_South_Korea.csv · 18 May 2024 – 27 Nov 2025 · popularity = score from Atlantic API "
                   "(not a stream count). Fandom metrics are behavioural proxies.")
st.navigation(pages).run()
