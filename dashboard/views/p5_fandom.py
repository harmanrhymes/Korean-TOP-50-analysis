import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import charts as C  # noqa: E402
import data as D  # noqa: E402

d = D.load_all()
st.title("Fandom Intensity Proxy")
st.warning("This is a **behavioural proxy** built from chart patterns. It does not observe fans, fan actions, streams or "
           "social activity, and it has not been validated against any such data.")
st.write("Score = 0.40 × P(re-entries per 30 valid days) + 0.35 × P(median popularity spike sharpness) + "
         "0.25 × P(median rank recovery speed). Only songs with ≥ 7 chart days and ≥ 1 confirmed exit are ranked.")
D.scope_note("history")
k = d["rec_kpis"][d["rec_kpis"]["eligible"] == True]  # noqa: E712
ids = set(D.selected_recordings(d)["recording_id"])
k = k[k["recording_id"].isin(ids)].merge(d["segments"][["recording_id", "segment", "longest_spell_days"]], on="recording_id", how="left")
if k.empty:
    D.empty_state("No eligible songs in this selection."); st.stop()
variant = st.radio("Score variant", ["fandom_proxy_score", "fandom_proxy_equal", "fandom_proxy_long_gap"], horizontal=True,
                   format_func={"fandom_proxy_score": "Brief weights", "fandom_proxy_equal": "Equal weights",
                                "fandom_proxy_long_gap": "Long-gap re-entries only"}.get)

c1, c2 = st.columns([3, 2])
with c1:
    st.subheader("Song leaderboard")
    st.dataframe(k.nlargest(25, variant)[["song", "artist", "confirmed_reentries", "long_gap_reentries", "observed_days", variant]],
                 hide_index=True, width="stretch",
                 column_config={variant: st.column_config.ProgressColumn("Proxy score", min_value=0, max_value=100, format="%.1f")})
with c2:
    st.subheader("Artist leaderboard")
    min_n = st.slider("Minimum eligible songs per artist", 1, 10, 3)
    a = (k.groupby("artist").agg(songs=("recording_id", "size"), median_score=(variant, "median"))
         .query("songs >= @min_n").sort_values("median_score", ascending=False).round(1).reset_index())
    st.dataframe(a.head(20), hide_index=True, width="stretch")

st.subheader("Score components for the top 15")
top = k.nlargest(15, variant).iloc[::-1].copy()
top["label"] = top["song"].str.slice(0, 26) + " — " + top["artist"].str.slice(0, 14)
comp = top.melt(id_vars="label", value_vars=["P_reentry_rate", "P_spike_sharpness", "P_recovery_speed"], var_name="Component", value_name="weighted")
wts = {"P_reentry_rate": 0.40, "P_spike_sharpness": 0.35, "P_recovery_speed": 0.25}
comp["weighted"] = comp.apply(lambda r: r["weighted"] * wts[r["Component"]], axis=1)
comp["Component"] = comp["Component"].map({"P_reentry_rate": "Re-entry rate (×0.40)", "P_spike_sharpness": "Spike sharpness (×0.35)",
                                           "P_recovery_speed": "Recovery speed (×0.25)"})
fig = px.bar(comp, y="label", x="weighted", color="Component", orientation="h", color_discrete_sequence=C.SEQ,
             labels={"weighted": "Weighted points (brief weights)", "label": ""})
st.plotly_chart(C.style(fig, 520), width="stretch")

c3, c4 = st.columns(2)
with c3:
    fig = px.scatter(k, x=variant, y="longest_spell_days", log_y=True, color_discrete_sequence=[C.BLUE], opacity=0.55,
                     hover_data=["song", "artist"], labels={variant: "Proxy score", "longest_spell_days": "Longest spell, days (log)"})
    fig.update_layout(title="Proxy vs chart retention")
    st.plotly_chart(C.style(fig, 400, legend=False), width="stretch")
with c4:
    fig = px.scatter(k, x="P_reentry_rate", y="P_spike_sharpness", color="segment", opacity=0.7, hover_data=["song", "artist"],
                     color_discrete_sequence=[C.BLUE, C.ORANGE, C.AQUA, C.YELLOW, "#ee7fac", "#6a4ce2"],
                     labels={"P_reentry_rate": "Recurrence (re-entry rate percentile)", "P_spike_sharpness": "Surge (spike sharpness percentile)"})
    fig.update_layout(title="Recurrence vs surge: two different behaviours")
    st.plotly_chart(C.style(fig, 400), width="stretch")

f4 = D.load_json("phase4/phase4_facts.json")
if f4:
    fp = f4["fandom_proxy"]
    st.subheader("Methodology and limitations")
    st.markdown(f"""
- Recurrence and surge pull in opposite directions: their percentiles correlate at **{fp['component_spearman']['P_reentry_rate']['P_spike_sharpness']}** (Spearman). Songs that keep returning have flat popularity; sharp spikes belong to new releases. One composite averages two different behaviours, so read the scatter above, not just the rank.
- Stability: equal weights keep {fp['top20_overlap_equal']} of the top 20; counting only long-gap re-entries keeps {fp['top20_overlap_long_gap']}.
- {fp['eligible_recordings']} songs are eligible; {fp['ineligible']} are excluded by the minimum-exposure rule.
- Most re-entries are flicker around rank 50, which the re-entry rate cannot distinguish from genuine fan-driven returns.
""")
D.download(k, "fandom_proxy_filtered.csv")
