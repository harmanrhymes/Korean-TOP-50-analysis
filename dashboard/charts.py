"""Reusable Plotly figures (validated palette, light theme)."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BLUE, ORANGE, AQUA, YELLOW, GREY = "#257de0", "#f47230", "#00b894", "#f2a600", "#9a9a9a"
SEQ = [BLUE, ORANGE, AQUA]
GROUP_COLORS = {"first_observed_entry": BLUE, "re_entry": ORANGE, "short_gap": ORANGE, "long_gap": AQUA,
                "single": BLUE, "album": ORANGE, "compilation": AQUA, "Clean": BLUE, "Explicit": ORANGE}
NICE = {"first_observed_entry": "First-observed entry", "re_entry": "Re-entry", "left_censored_start": "Left-censored start",
        "short_gap": "Re-entry, gap ≤ 7 days", "long_gap": "Re-entry, gap > 7 days", "not_reentry": "Entry"}


def style(fig, height=380, legend=True):
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=10, t=50, b=40),
                      font=dict(size=13, color="#191919"), showlegend=legend,
                      legend=dict(orientation="h", yanchor="top", y=-0.15, x=0, title=None),
                      hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e6e6e6")
    return fig


def rank_timeline(daily_one, grid_one, events_one, title):
    full = pd.DataFrame({"date": pd.date_range(grid_one["date"].min(), grid_one["date"].max())})
    full = full.merge(daily_one[["date", "position", "popularity"]], on="date", how="left")
    fig = go.Figure()
    for status, color, name in [("absent", "rgba(154,154,154,0.9)", "Confirmed absence (valid day, not on chart)"),
                                ("unknown", "rgba(244,114,48,0.9)", "Unknown (missing / quarantined day)")]:
        days = grid_one.loc[grid_one["status"] == status, "date"]
        if len(days):
            fig.add_trace(go.Scatter(x=days, y=[50.8] * len(days), mode="markers", name=name,
                                     marker=dict(color=color, size=7, symbol="line-ns-open", line=dict(width=2, color=color)),
                                     hovertemplate="%{x|%d %b %Y}<extra>" + name + "</extra>"))
    fig.add_trace(go.Scatter(x=full["date"], y=full["position"], mode="lines", line=dict(color=BLUE, width=2),
                             name="Rank", connectgaps=False,
                             hovertemplate="%{x|%d %b %Y}<br>Rank %{y}<extra></extra>"))
    re = events_one[events_one["event_type"] == "re_entry"]
    if len(re):
        fig.add_trace(go.Scatter(x=re["first_observed_date"], y=re["entry_rank"], mode="markers", name="Confirmed re-entry",
                                 marker=dict(color=ORANGE, size=9, line=dict(color="white", width=1.5)),
                                 hovertemplate="Re-entry %{x|%d %b %Y}<br>Rank %{y}<extra></extra>"))
    ex = events_one[events_one["censoring_flag"].isin(["none", "left"])]
    if len(ex):
        fig.add_trace(go.Scatter(x=ex["last_observed_date"], y=ex["exit_rank"], mode="markers", name="Last day before confirmed exit",
                                 marker=dict(color="#191919", size=7, symbol="x"),
                                 hovertemplate="Last day %{x|%d %b %Y}<br>Rank %{y}<extra></extra>"))
    fig.update_yaxes(autorange=False, range=[51.5, 0], title="Rank (1 = top)")
    fig.update_xaxes(type="date")
    fig.update_layout(title=title)
    return style(fig, 400)


def spell_chart(events):
    e = events.copy()
    e["end"] = e["last_observed_date"] + pd.Timedelta(days=1)
    e["label"] = e["song"].str.slice(0, 30) + " — " + e["artist"].str.slice(0, 18)
    e["Type"] = e["event_type"].map(NICE)
    fig = px.timeline(e, x_start="first_observed_date", x_end="end", y="label", color="Type",
                      color_discrete_map={NICE["first_observed_entry"]: BLUE, NICE["re_entry"]: ORANGE,
                                          NICE["left_censored_start"]: GREY},
                      hover_data={"spell_number": True, "observed_retention_days": True, "peak_rank": True, "label": False})
    fig.update_yaxes(title=None, autorange="reversed")
    fig.update_layout(title="Chart spells (each bar = one continuous run on the chart)")
    return style(fig, max(300, 28 * e["label"].nunique() + 120))
