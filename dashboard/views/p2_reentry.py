import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import charts as C  # noqa: E402
import data as D  # noqa: E402

d = D.load_all()
st.title("Chart Re-Entry Analysis")
st.write("A re-entry counts only after a **valid** snapshot confirms the song was absent. Missing or quarantined days are shown separately and never count as exits.")
rec = D.selected_recordings(d)
ev = D.filtered_events(d)
if rec.empty:
    D.empty_state(); st.stop()

st.subheader("Song timeline")
opts = rec.sort_values(["confirmed_reentries", "observed_days"], ascending=False)
default = opts["label"].iloc[0]
choice = st.selectbox("Choose a song (search by typing)", opts["label"], index=0)
rid = opts.loc[opts["label"] == choice, "recording_id"].iloc[0]
one_d = d["daily"][d["daily"]["recording_id"] == rid]
one_g = d["grid"][d["grid"]["recording_id"] == rid]
one_e = d["events"][d["events"]["recording_id"] == rid]
st.plotly_chart(C.rank_timeline(one_d, one_g, one_e, f"{choice}: rank path (complete history)"), width="stretch")
cols = ["spell_number", "event_type", "first_observed_date", "last_observed_date", "entry_rank", "peak_rank",
        "observed_retention_days", "preceding_gap_calendar_days", "reentry_gap_class", "censoring_flag", "uncertainty_flag"]
st.dataframe(one_e[cols], hide_index=True, width="stretch")

if ev.empty:
    D.empty_state("No events start inside the selected date range."); st.stop()

D.scope_note("period")
c1, c2 = st.columns(2)
with c1:
    re = ev[ev["event_type"] == "re_entry"]
    lb = (re.groupby(["recording_id", "song", "artist", "reentry_gap_class"]).size().unstack(fill_value=0).reset_index())
    for k in ["short_gap", "long_gap"]:
        lb[k] = lb.get(k, 0)
    lb["total"] = lb["short_gap"] + lb["long_gap"]
    lb = lb.nlargest(15, "total").iloc[::-1]
    if lb.empty:
        D.empty_state("No re-entries in this selection.")
    else:
        lb["label"] = lb["song"].str.slice(0, 26) + " — " + lb["artist"].str.slice(0, 14)
        long = lb.melt(id_vars="label", value_vars=["short_gap", "long_gap"], var_name="Gap", value_name="Re-entries")
        long["Gap"] = long["Gap"].map(C.NICE)
        fig = px.bar(long, y="label", x="Re-entries", color="Gap", orientation="h",
                     color_discrete_map={C.NICE["short_gap"]: C.ORANGE, C.NICE["long_gap"]: C.AQUA})
        fig.update_layout(title="Re-entry leaderboard (selected period)", yaxis_title=None)
        st.plotly_chart(C.style(fig, 520), width="stretch")
with c2:
    if len(re):
        bins = [0, 1, 2, 3, 7, 14, 30, 90, 1000]
        labels = ["1", "2", "3", "4–7", "8–14", "15–30", "31–90", "91+"]
        g = pd.cut(re["preceding_gap_calendar_days"], bins=bins, labels=labels).value_counts().reindex(labels).reset_index()
        g.columns = ["Days off chart", "Re-entries"]
        fig = px.bar(g, x="Days off chart", y="Re-entries", color_discrete_sequence=[C.BLUE])
        fig.update_layout(title="Re-entry gap distribution")
        st.plotly_chart(C.style(fig, 520, legend=False), width="stretch")

st.subheader("Chart spells")
top_ids = rec.nlargest(12, "confirmed_reentries")["recording_id"] if not st.session_state["f_songs"] else rec["recording_id"]
sp = ev[ev["recording_id"].isin(top_ids)]
if sp.empty:
    D.empty_state()
else:
    st.plotly_chart(C.spell_chart(sp), width="stretch")

st.subheader("Artist comparison")
art = (ev.groupby("artist").agg(recordings=("recording_id", "nunique"), re_entries=("event_type", lambda x: int((x == "re_entry").sum())),
                                long_gap=("reentry_gap_class", lambda x: int((x == "long_gap").sum())),
                                chart_days=("observed_retention_days", "sum"))
       .assign(re_entries_per_30_days=lambda x: (30 * x.re_entries / x.chart_days).round(2))
       .sort_values("re_entries", ascending=False).reset_index())
st.dataframe(art.head(30), hide_index=True, width="stretch")
D.download(ev, "reentry_events_filtered.csv")
