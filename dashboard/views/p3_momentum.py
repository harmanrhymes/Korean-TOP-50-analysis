import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import charts as C  # noqa: E402
import data as D  # noqa: E402

d = D.load_all()
st.title("Comeback Momentum")
st.write("Momentum Spike Score = 0.40 × P(popularity gain) + 0.35 × P(rank improvement) + 0.25 × P(recovery speed), "
         "where P is the percentile (0–100) among all entries. Weights are an analytical assumption, tested in the methodology page.")
win = st.radio("Post-entry window", [3, 7, 14], index=1, horizontal=True, format_func=lambda x: f"{x} days")
ev = D.filtered_events(d)
ev = ev[ev["event_type"].isin(["first_observed_entry", "re_entry"])]
if ev.empty:
    D.empty_state(); st.stop()
w = d["windows"][(d["windows"]["window_days"] == win) & d["windows"]["event_id"].isin(ev["event_id"])]
m = w.merge(ev[["event_id", "recording_id", "song", "artist", "reentry_gap_class", "first_observed_date",
                "observed_retention_days", "peak_rank"]], on="event_id")
m["Group"] = m["event_type"].map(C.NICE)
D.scope_note("period")

c = st.columns(4)
for i, (et, lab) in enumerate([("first_observed_entry", "First-observed entries"), ("re_entry", "Re-entries")]):
    s = m[m["event_type"] == et]
    c[2 * i].metric(f"{lab}: events", f"{len(s):,}")
    c[2 * i + 1].metric(f"{lab}: median momentum", f"{s['momentum_score'].median():.1f}" if len(s) else "—")

st.subheader("Momentum leaderboard")
lb = m.nlargest(20, "momentum_score")[["song", "artist", "Group", "first_observed_date", "entry_rank", "best_rank_in_window",
                                       "popularity_gain", "rank_recovery_speed", "momentum_score", "window_complete"]]
st.dataframe(lb, hide_index=True, width="stretch",
             column_config={"momentum_score": st.column_config.ProgressColumn("Momentum", min_value=0, max_value=100, format="%.1f")})

c1, c2 = st.columns(2)
with c1:
    fig = px.box(m, x="Group", y="momentum_score", color="Group", points=False,
                 color_discrete_map={C.NICE["first_observed_entry"]: C.BLUE, C.NICE["re_entry"]: C.ORANGE},
                 labels={"momentum_score": "Momentum Spike Score", "Group": ""})
    fig.update_layout(title="First-observed entry vs re-entry")
    st.plotly_chart(C.style(fig, 400, legend=False), width="stretch")
    st.caption(" · ".join(f"{g}: n = {n}" for g, n in m["Group"].value_counts().items()))
with c2:
    fig = px.scatter(m, x="entry_rank", y="best_rank_in_window", color="Group", opacity=0.5,
                     color_discrete_map={C.NICE["first_observed_entry"]: C.BLUE, C.NICE["re_entry"]: C.ORANGE},
                     hover_data=["song", "artist"], labels={"entry_rank": "Rank on entry day", "best_rank_in_window": f"Best rank in {win} days"})
    fig.update_yaxes(range=[51, 0]); fig.update_xaxes(range=[51, 0])
    fig.update_layout(title="Rank recovery: points above the diagonal climbed")
    fig.add_shape(type="line", x0=51, y0=51, x1=0, y1=0, line=dict(color=C.GREY, dash="dot"))
    st.plotly_chart(C.style(fig, 400), width="stretch")

c3, c4 = st.columns(2)
with c3:
    fig = px.scatter(m, x="momentum_score", y="observed_retention_days", color="Group", opacity=0.5, log_y=True,
                     color_discrete_map={C.NICE["first_observed_entry"]: C.BLUE, C.NICE["re_entry"]: C.ORANGE},
                     hover_data=["song", "artist"], labels={"momentum_score": "Momentum", "observed_retention_days": "Retention days (log)"})
    fig.update_layout(title="Momentum vs retention")
    st.plotly_chart(C.style(fig, 400), width="stretch")
with c4:
    fig = px.histogram(m, x="peak_rank", color="Group", barmode="overlay", nbins=25, histnorm="percent",
                       color_discrete_map={C.NICE["first_observed_entry"]: C.BLUE, C.NICE["re_entry"]: C.ORANGE},
                       labels={"peak_rank": "Peak rank of the spell (1 = top)"})
    fig.update_xaxes(autorange="reversed")
    fig.update_layout(title="Peak rank reached", yaxis_title="% of events")
    st.plotly_chart(C.style(fig, 400), width="stretch")

st.subheader("Popularity spike for one song")
labels = (m["song"] + " — " + m["artist"]).drop_duplicates().tolist()
if labels:
    pick = st.selectbox("Song", labels)
    rid = m.loc[(m["song"] + " — " + m["artist"]) == pick, "recording_id"].iloc[0]
    one = d["daily"][d["daily"]["recording_id"] == rid]
    fig = px.line(one, x="date", y="popularity_for_analysis", markers=True, color_discrete_sequence=[C.BLUE],
                  labels={"popularity_for_analysis": "Popularity (Atlantic API)", "date": ""})
    for e in d["events"][d["events"]["recording_id"] == rid].itertuples():
        fig.add_vline(x=e.first_observed_date, line_color=C.ORANGE if e.event_type == "re_entry" else C.GREY, line_dash="dot")
    fig.update_layout(title="Popularity on chart days (dotted lines = entries; gaps = off chart, not imputed)")
    st.plotly_chart(C.style(fig, 340, legend=False), width="stretch")
D.download(m, f"momentum_{win}d_filtered.csv")
