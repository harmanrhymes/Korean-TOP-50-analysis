import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import charts as C  # noqa: E402
import data as D  # noqa: E402

d = D.load_all()
st.title("Content Attribute Analysis")
st.write("Each song counts once here (song-level medians), so long-charting songs do not dominate. Album type is the "
         "value at each event's start for event comparisons, and the most common value for song comparisons.")
rec = D.selected_recordings(d)
ev = D.filtered_events(d)
if rec.empty or ev.empty:
    D.empty_state(); st.stop()
w7 = d["windows"][d["windows"]["window_days"] == 7]
m = w7.merge(ev[["event_id", "recording_id", "album_type_at_entry", "is_explicit", "total_tracks_at_entry",
                 "duration_minutes_at_entry", "observed_retention_days"]], on="event_id")
song = m.groupby("recording_id").agg(momentum=("momentum_score", "mean"), retention=("observed_retention_days", "median"),
                                     album_type=("album_type_at_entry", lambda x: x.mode().iloc[0]),
                                     explicit=("is_explicit", "first"), tracks=("total_tracks_at_entry", "median"),
                                     duration=("duration_minutes_at_entry", "median")).reset_index()
song["Explicit"] = song["explicit"].map({True: "Explicit", False: "Clean"})
song = song.merge(d["rec"][["recording_id", "label"]], on="recording_id")
D.scope_note("period")

def box(df, x, title, cmap):
    n = df[x].value_counts()
    df = df.assign(group=df[x].map(lambda v: f"{v} (n={n[v]})"))
    fig = px.box(df, x="group", y="momentum", color=x, color_discrete_map=cmap, points="outliers",
                 labels={"momentum": "Mean 7-day momentum per song", "group": ""}, hover_data=["label"])
    fig.update_layout(title=title)
    return C.style(fig, 380, legend=False)

c1, c2 = st.columns(2)
c1.plotly_chart(box(song[song["album_type"] != "compilation"], "album_type", "Singles vs album tracks", C.GROUP_COLORS), width="stretch")
c2.plotly_chart(box(song, "Explicit", "Clean vs explicit", C.GROUP_COLORS), width="stretch")

c3, c4 = st.columns(2)
fig = px.scatter(song, x="tracks", y="momentum", opacity=0.55, color_discrete_sequence=[C.BLUE], hover_data=["label"],
                 labels={"tracks": "Tracks on release", "momentum": "Mean momentum"})
fig.update_layout(title="Album size vs momentum")
c3.plotly_chart(C.style(fig, 360, legend=False), width="stretch")
fig = px.scatter(song, x="duration", y="momentum", opacity=0.55, color_discrete_sequence=[C.BLUE], hover_data=["label"],
                 labels={"duration": "Duration (minutes)", "momentum": "Mean momentum"})
fig.update_layout(title="Duration vs momentum")
c4.plotly_chart(C.style(fig, 360, legend=False), width="stretch")

st.subheader("Group sizes in this selection")
st.dataframe(pd.concat([song.groupby("album_type").agg(songs=("recording_id", "size"), median_momentum=("momentum", "median"),
                                                        median_retention=("retention", "median")).rename_axis("group"),
                        song.groupby("Explicit").agg(songs=("recording_id", "size"), median_momentum=("momentum", "median"),
                                                     median_retention=("retention", "median")).rename_axis("group")]).round(2),
             width="stretch")

st.subheader("Statistical findings (complete history, not filtered)")
f6 = D.load_json("phase6/phase6_facts.json")
if f6:
    h = f6["holm_adjusted_p"]
    rows = [
        ("H1 Singles vs album tracks (re-entry momentum)", f"medians {f6['H1_single_vs_album_reentry_momentum']['median_a']:.1f} (album) vs {f6['H1_single_vs_album_reentry_momentum']['median_b']:.1f} (single)", h["H1"]),
        ("H2 Retention: first-observed vs re-entry", f"paired medians {f6['H2_retention_first_vs_reentry']['paired_median_first']} vs {f6['H2_retention_first_vs_reentry']['paired_median_reentry']} days", h["H2"]),
        ("H3 Album size vs momentum", f"Spearman ρ = {f6['H3_album_size_vs_momentum']['rho']}", h["H3"]),
        ("H4 Duration vs momentum", f"Spearman ρ = {f6['H4_duration_vs_momentum']['rho']}", h["H4"]),
        ("H5 Explicit vs clean momentum", f"rank-biserial = {f6['H5_explicit_vs_clean_momentum']['rank_biserial_b_gt_a']}", h["H5"]),
        ("H6 Re-entry frequency vs recovery speed", f"Spearman ρ = {f6['H6_reentry_frequency_vs_recovery_speed']['rho']}", h["H6"]),
    ]
    t = pd.DataFrame(rows, columns=["Hypothesis", "Effect", "Holm-adjusted p"])
    t["Verdict"] = t["Holm-adjusted p"].map(lambda p: "Difference detected" if p < 0.05 else "No detectable difference")
    st.dataframe(t, hide_index=True, width="stretch", column_config={"Holm-adjusted p": st.column_config.NumberColumn(format="%.4f")})
    st.caption("Tests use one value per song to respect repeated observations. H3 and H5 are fragile in sensitivity analysis. "
               "All results are associations, not causal effects.")
D.download(song, "content_attributes_song_level.csv")
