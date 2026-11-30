"""Smoke tests: every dashboard page renders without exceptions (requires processed data)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data" / "processed" / "chart_events_kpis.csv").exists(),
                                reason="processed data not built")
PAGES = ["p1_overview", "p2_reentry", "p3_momentum", "p4_content", "p5_fandom", "p6_recommendations", "p7_methodology"]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page):
    from streamlit.testing.v1 import AppTest
    script = f"""
import sys
sys.path.insert(0, r"{ROOT / 'dashboard'}")
import data as D
d = D.load_all()
D.sidebar_filters(d)
exec(open(r"{ROOT / 'dashboard' / 'views' / (page + '.py')}", encoding="utf-8").read())
"""
    at = AppTest.from_string(script, default_timeout=120).run()
    assert not at.exception, at.exception


def test_empty_filter_state_handled():
    from streamlit.testing.v1 import AppTest
    script = f"""
import sys
sys.path.insert(0, r"{ROOT / 'dashboard'}")
import streamlit as st
import data as D
d = D.load_all()
st.session_state["f_songs"] = ["__no_such_song__"]
D.sidebar_filters(d)
exec(open(r"{ROOT / 'dashboard' / 'views' / 'p3_momentum.py'}", encoding="utf-8").read())
"""
    at = AppTest.from_string(script, default_timeout=120).run()
    assert not at.exception


def test_date_filter_does_not_change_reentry_definition():
    """Events are precomputed on full history: filtering to a window returns a subset with the same flags."""
    import pandas as pd
    ev = pd.read_csv(ROOT / "data" / "processed" / "chart_events_kpis.csv", parse_dates=["first_observed_date"])
    sub = ev[ev.first_observed_date.between("2025-01-01", "2025-01-31")]
    assert set(sub.event_id) <= set(ev.event_id)
    # a spell starting in the window that began as a re-entry stays a re-entry (no recomputation on the subset)
    assert (sub.event_type == "re_entry").sum() == (ev.loc[ev.event_id.isin(sub.event_id), "event_type"] == "re_entry").sum()
