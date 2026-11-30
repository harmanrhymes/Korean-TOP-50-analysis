"""Data access, shared filters and formatting for the dashboard.

All chart events were computed on the complete validated timeline (src/chart_events.py). Filters here
only SELECT events or recordings; they never recompute spells, so a date filter cannot create or
remove a re-entry.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
REP = ROOT / "reports"

REQUIRED = ["chart_daily_clean.csv", "chart_events_kpis.csv", "event_window_metrics.csv", "recording_kpis.csv",
            "recording_segments.csv", "presence_grid.csv", "snapshot_calendar.csv", "recording_dimension.csv"]


def missing_files() -> list[str]:
    return [f for f in REQUIRED if not (PROC / f).exists()]


@st.cache_data(show_spinner="Loading validated tables...")
def load_all() -> dict:
    d = {}
    d["daily"] = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
    d["events"] = pd.read_csv(PROC / "chart_events_kpis.csv", parse_dates=["first_observed_date", "last_observed_date", "peak_date"])
    d["windows"] = pd.read_csv(PROC / "event_window_metrics.csv")
    d["rec_kpis"] = pd.read_csv(PROC / "recording_kpis.csv")
    d["segments"] = pd.read_csv(PROC / "recording_segments.csv")
    d["grid"] = pd.read_csv(PROC / "presence_grid.csv", parse_dates=["date"])
    d["calendar"] = pd.read_csv(PROC / "snapshot_calendar.csv", parse_dates=["date"])
    dim = pd.read_csv(PROC / "recording_dimension.csv")
    d["dim"] = dim
    # one row per recording with display names and complete-history attributes
    rec = dim[["recording_id", "song_display", "artist_display", "canonical_album_type", "canonical_is_explicit",
               "canonical_total_tracks", "canonical_duration_minutes", "observed_days"]].merge(
        d["segments"][["recording_id", "confirmed_reentries", "long_gap_reentries", "total_spells", "peak_rank",
                       "average_rank", "segment"]], on="recording_id", how="left")
    rec["label"] = rec["song_display"] + " — " + rec["artist_display"]
    d["rec"] = rec
    return d


@st.cache_data
def load_json(rel: str) -> dict:
    p = REP / rel
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


@st.cache_data
def load_text(rel: str) -> str:
    p = REP / rel
    return p.read_text(encoding="utf-8") if p.exists() else f"_{rel} not found — run the pipeline first._"


@st.cache_data
def load_csv(rel: str) -> pd.DataFrame:
    p = REP / rel
    return pd.read_csv(p) if p.exists() else pd.DataFrame()


# --------------------------------------------------------------------------------------------
DEFAULTS = {"f_dates": None, "f_songs": [], "f_artists": [], "f_reentries": None, "f_album": [], "f_explicit": "All"}


def init_filters(d):
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    if st.session_state["f_dates"] is None:
        st.session_state["f_dates"] = (d["daily"]["date"].min().date(), d["daily"]["date"].max().date())
    if st.session_state["f_reentries"] is None:
        st.session_state["f_reentries"] = (0, int(d["rec"]["confirmed_reentries"].max()))


def reset_filters(d):
    for k in DEFAULTS:
        st.session_state.pop(k, None)
    init_filters(d)


def sidebar_filters(d):
    init_filters(d)
    sb = st.sidebar
    sb.header("Filters")
    lo, hi = d["daily"]["date"].min().date(), d["daily"]["date"].max().date()
    sb.date_input("Date range (event start / chart day)", min_value=lo, max_value=hi, key="f_dates")
    sb.multiselect("Songs", sorted(d["rec"]["label"].unique()), key="f_songs", placeholder="Search songs")
    sb.multiselect("Artists", sorted(d["rec"]["artist_display"].unique()), key="f_artists", placeholder="Search artists")
    mx = int(d["rec"]["confirmed_reentries"].max())
    sb.slider("Confirmed re-entries (complete history)", 0, mx, key="f_reentries")
    sb.multiselect("Album type", ["single", "album", "compilation"], key="f_album", placeholder="All types")
    sb.radio("Explicit content", ["All", "Clean only", "Explicit only"], key="f_explicit", horizontal=True)
    sb.button("Reset filters", on_click=reset_filters, args=(d,), width="stretch")
    sb.caption("Re-entries are always computed on the full validated history; filters only choose which "
               "songs and events are shown.")


def selected_recordings(d) -> pd.DataFrame:
    r = d["rec"]
    s = st.session_state
    m = r["confirmed_reentries"].between(*s["f_reentries"])
    if s["f_songs"]:
        m &= r["label"].isin(s["f_songs"])
    if s["f_artists"]:
        m &= r["artist_display"].isin(s["f_artists"])
    if s["f_album"]:
        m &= r["canonical_album_type"].isin(s["f_album"])
    if s["f_explicit"] == "Clean only":
        m &= r["canonical_is_explicit"] == False  # noqa: E712
    elif s["f_explicit"] == "Explicit only":
        m &= r["canonical_is_explicit"] == True  # noqa: E712
    return r[m]


def date_bounds():
    v = st.session_state["f_dates"]
    if isinstance(v, (tuple, list)) and len(v) == 2:
        return pd.Timestamp(v[0]), pd.Timestamp(v[1])
    if isinstance(v, (tuple, list)) and len(v) == 1:
        return pd.Timestamp(v[0]), pd.Timestamp(v[0])
    return pd.Timestamp(v), pd.Timestamp(v)


def filtered_events(d) -> pd.DataFrame:
    ids = set(selected_recordings(d)["recording_id"])
    lo, hi = date_bounds()
    e = d["events"]
    m = e["recording_id"].isin(ids) & e["first_observed_date"].between(lo, hi)
    if st.session_state["f_album"]:
        m &= e["album_type_at_entry"].isin(st.session_state["f_album"])
    return e[m]


def filtered_daily(d) -> pd.DataFrame:
    ids = set(selected_recordings(d)["recording_id"])
    lo, hi = date_bounds()
    x = d["daily"]
    return x[x["recording_id"].isin(ids) & x["date"].between(lo, hi)]


def empty_state(msg="No data matches the current filters. Widen the date range or clear some filters."):
    st.info(msg)


def download(df: pd.DataFrame, name: str, label="Download filtered results (CSV)"):
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=name, mime="text/csv")


def scope_note(kind: str):
    """kind: 'period' or 'history'."""
    if kind == "period":
        st.caption("📅 Selected period: events whose first observed day falls inside the chosen dates.")
    else:
        st.caption("🗂️ Complete history: values from the whole 18 May 2024 – 27 Nov 2025 window, not the date filter.")
