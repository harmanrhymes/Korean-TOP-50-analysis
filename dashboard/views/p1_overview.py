import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data as D  # noqa: E402

d = D.load_all()
st.title("Executive Overview")
st.write("Chart re-entries, comeback momentum and fandom-proxy signals on the South Korea Top 50 playlist.")

rec = D.selected_recordings(d)
ev = D.filtered_events(d)
dl = D.filtered_daily(d)
if rec.empty or dl.empty:
    D.empty_state()
    st.stop()

w7 = d["windows"][d["windows"]["window_days"] == 7]
w = w7[w7["event_id"].isin(ev["event_id"])]
re = ev[ev["event_type"] == "re_entry"]
D.scope_note("period")
c = st.columns(6)
c[0].metric("Unique songs on chart", f"{dl['recording_id'].nunique():,}")
c[1].metric("Unique artist credits", f"{dl['artist'].nunique():,}")
c[2].metric("Confirmed re-entries", f"{len(re):,}", help="Returns after at least one valid snapshot without the song.")
c[3].metric("Avg momentum (7-day)", f"{w['momentum_score'].mean():.1f}" if w["momentum_score"].notna().any() else "—",
            help="Momentum Spike Score, 0–100 percentile composite.")
c[4].metric("Median post-comeback retention", f"{re['observed_retention_days'].median():.0f} days" if len(re) else "—")
imp = w[w["recovery_speed_category"] == "improved"]
c[5].metric("Avg rank recovery speed", f"{imp['rank_recovery_speed'].mean():.2f} pos/day" if len(imp) else "—",
            help="Only events that improved; events peaking on entry day are excluded.")

st.subheader("Data quality")
cal = d["calendar"]
q = st.columns(4)
q[0].metric("Valid snapshot days", f"{(cal['snapshot_status'] == 'valid').sum()} / {len(cal)}")
q[1].metric("Missing calendar days", int((cal["snapshot_status"] == "missing").sum()))
q[2].metric("Quarantined days", int((cal["snapshot_status"] == "ambiguous").sum()), help="1 Mar 2025: two conflicting charts.")
q[3].metric("Events with an uncertainty flag", f"{(ev['uncertainty_flag'] != 'none').sum():,}")
D.scope_note("history")

st.subheader("Key findings (complete history)")
f3, f4, f6 = D.load_json("phase3/phase3_facts.json"), D.load_json("phase4/phase4_facts.json"), D.load_json("phase6/phase6_facts.json")
if f3 and f4 and f6:
    acai = f4["album_comeback_advantage_index"]["all_reentries"]
    km = f4["retention_km"]
    st.markdown(f"""
- **Most re-entries are cut-off flicker, not comebacks.** {f3['boundary_flicker_reentries']} of {f3['gap_1_day'] + f3['gap_2_to_7'] + f3['gap_8_to_30'] + f3['gap_over_30']} re-entries return within a week at ranks 41–50; the median gap is {f3['gap_calendar_days_reentries']['50%']:.0f} days.
- **Re-entries rarely surge:** {100*f3['share_reentries_peak_top10']:.1f}% reach the Top 10, vs {100*f3['first_entries_peak_top10']:.1f}% of first-observed entries.
- **Retention is shorter after a return** (Kaplan–Meier median {km['re_entry']['km_median_days']:.0f} vs {km['first_observed_entry']['km_median_days']:.0f} days), but the gap disappears once entry rank is controlled.
- **Singles and album tracks come back equally strongly:** Album Comeback Advantage Index {acai['index']} (95% CI {acai['ci95'][0]}–{acai['ci95'][1]}).
- **Long-gap comebacks are rare but real**, e.g. DAY6 "HAPPY" returned after 160 days and reached No. 4.
""")
else:
    st.warning("Run src/run_phase3.py, run_phase4.py and run_phase6.py to populate findings.")

st.subheader("Songs on chart per day (selected filters)")
per = dl.groupby("date")["recording_id"].nunique().reset_index(name="songs")
import plotly.express as px  # noqa: E402
import charts as C  # noqa: E402
fig = px.bar(per, x="date", y="songs", color_discrete_sequence=[C.BLUE], labels={"songs": "Songs on chart", "date": ""})
st.plotly_chart(C.style(fig, 280, legend=False), width="stretch")
D.download(rec, "selected_recordings.csv")
