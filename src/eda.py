"""
Phase Two: exploratory data analysis.   Run from the project root:  python src/eda.py

Reads the Phase One outputs (data/processed) and writes figures to reports/phase2/figures,
tables to reports/phase2/tables, and every quoted number to reports/phase2/phase2_facts.json.

Levels of analysis are kept separate and named in every output:
  record  - one row per song per valid date (27,700 rows); long-charting songs weigh more
  song    - one row per recording_id (525 rows); every recording counts once. recording_id merges
            artist-credit changes of the same recording (see Phase One recording_links.csv)
  artist  - one row per normalised artist field value
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "phase2"
FIG = OUT / "figures"
TAB = OUT / "tables"

# Validated reference palette (dataviz skill, light mode): fixed categorical order.
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#9a9a9a"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 160, "font.size": 10, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.axisbelow": True, "legend.frameon": False,
})


def load():
    daily = pd.read_csv(PROC / "chart_daily_clean.csv", parse_dates=["date"])
    songs = pd.read_csv(PROC / "recording_dimension.csv", parse_dates=["first_observed_date", "last_observed_date"])
    cal = pd.read_csv(PROC / "snapshot_calendar.csv", parse_dates=["date"])
    return daily, songs, cal


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def song_level(daily: pd.DataFrame, songs: pd.DataFrame) -> pd.DataFrame:
    g = daily.groupby("recording_id")
    s = pd.DataFrame({
        "observed_days": g["date"].nunique(),
        "peak_rank": g["position"].min(),
        "mean_rank": g["position"].mean(),
        "median_popularity": g["popularity_for_analysis"].median(),
        "max_popularity": g["popularity_for_analysis"].max(),
        "days_at_1": g["position"].apply(lambda x: int((x == 1).sum())),
        "days_top5": g["position"].apply(lambda x: int((x <= 5).sum())),
        "days_top10": g["position"].apply(lambda x: int((x <= 10).sum())),
        "days_top20": g["position"].apply(lambda x: int((x <= 20).sum())),
    }).reset_index()
    keep = ["recording_id", "song_display", "artist_display", "canonical_album_type", "canonical_is_explicit",
            "canonical_duration_minutes", "canonical_total_tracks", "version_tags", "first_observed_date",
            "last_observed_date"]
    return s.merge(songs[keep], on="recording_id", how="left")


def daily_turnover(daily: pd.DataFrame, cal: pd.DataFrame) -> pd.DataFrame:
    """Songs entering vs the previous calendar day. Only defined when BOTH days are valid snapshots,
    so missing / ambiguous dates never create artificial turnover."""
    valid = set(cal.loc[cal["snapshot_status"] == "valid", "date"])
    sets = daily.groupby("date")["recording_id"].apply(set)
    rows = []
    for d in sorted(sets.index):
        prev = d - pd.Timedelta(days=1)
        if prev in valid and d in valid:
            new = len(sets[d] - sets[prev])
            rows.append({"date": d, "songs_entering": new, "songs_leaving": len(sets[prev] - sets[d]),
                         "turnover_rate": new / 50})
    return pd.DataFrame(rows)


def spearman(x, y):
    m = pd.concat([x, y], axis=1).dropna()
    r, p = stats.spearmanr(m.iloc[:, 0], m.iloc[:, 1])
    return {"rho": round(float(r), 3), "p_value": float(f"{p:.3g}"), "n": int(len(m))}


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    daily, songs, cal = load()
    S = song_level(daily, songs)
    facts = {}

    # ---------------- Overview ------------------------------------------------------------
    artists = daily.groupby("artist_key").agg(chart_days=("date", "size"), songs=("song_id", "nunique"),
                                              display=("artist", "last")).sort_values("chart_days", ascending=False)
    facts["overview"] = {
        "valid_dates": int(daily["date"].nunique()), "records": len(daily),
        "unique_song_ids": int(daily["song_id"].nunique()),
        "unique_recordings": int(daily["recording_id"].nunique()),
        "unique_artist_field_values": int(daily["artist_key"].nunique()),
        "calendar_coverage_pct": round(100 * (cal["snapshot_status"] == "valid").mean(), 2),
        "observed_days_per_song": S["observed_days"].describe().round(2).to_dict(),
        "songs_1_day": int((S["observed_days"] == 1).sum()),
        "songs_under_7_days": int((S["observed_days"] < 7).sum()),
        "songs_30_plus_days": int((S["observed_days"] >= 30).sum()),
        "songs_ever_number_1": int((S["days_at_1"] > 0).sum()),
        "songs_ever_top10": int((S["days_top10"] > 0).sum()),
        "songs_present_whole_window": int((S["observed_days"] == daily["date"].nunique()).sum()),
    }
    top_art = artists.head(15).copy()
    top_art["share_of_chart_days_pct"] = (100 * top_art["chart_days"] / len(daily)).round(2)
    top_art.to_csv(TAB / "top_artists_by_chart_days.csv")
    facts["artist_concentration"] = {
        "top1_share_pct": round(100 * artists["chart_days"].iloc[0] / len(daily), 2),
        "top5_share_pct": round(100 * artists["chart_days"].head(5).sum() / len(daily), 2),
        "top10_share_pct": round(100 * artists["chart_days"].head(10).sum() / len(daily), 2),
        "top_artist": artists["display"].iloc[0],
        "artists_with_1_song": int((artists["songs"] == 1).sum()),
    }

    # Fig 1: tenure distribution (song level)
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    bins = [1, 2, 4, 8, 15, 31, 61, 121, 241, 600]
    labels = ["1", "2–3", "4–7", "8–14", "15–30", "31–60", "61–120", "121–240", "241+"]
    cnt = pd.cut(S["observed_days"], bins=bins, right=False, labels=labels).value_counts().reindex(labels)
    ax.bar(labels, cnt.values, color=BLUE, width=0.75)
    for i, v in enumerate(cnt.values):
        ax.text(i, v + 2, str(v), ha="center", va="bottom", fontsize=8.5, color=TEXT)
    ax.set_xlabel("Valid days on chart (song level)")
    ax.set_ylabel("Number of songs")
    ax.set_title("Most songs chart briefly; a few stay for months")
    ax.grid(axis="x", visible=False)
    save(fig, "01_song_tenure_distribution")

    # Fig 2: longest tenure top 15
    top_t = S.sort_values(["observed_days", "peak_rank"], ascending=[False, True]).head(15)
    top_t[["song_display", "artist_display", "observed_days", "peak_rank", "mean_rank", "days_at_1",
           "first_observed_date", "last_observed_date"]].to_csv(TAB / "longest_tenure_songs.csv", index=False)
    fig, ax = plt.subplots(figsize=(7.5, 5))
    lab = (top_t["song_display"].str.slice(0, 32) + " — " + top_t["artist_display"].str.slice(0, 18)).iloc[::-1]
    ax.barh(lab, top_t["observed_days"].iloc[::-1], color=BLUE, height=0.7)
    ax.axvline(daily["date"].nunique(), color=GREY, lw=1, ls="--")
    ax.text(daily["date"].nunique(), -0.9, " all 554 valid days", color=TEXT2, fontsize=8, va="top", ha="right")
    ax.set_xlabel("Valid days on chart")
    ax.set_title("Longest observed chart tenure (top 15 songs)")
    ax.grid(axis="y", visible=False)
    save(fig, "02_longest_tenure_songs")

    # Fig 3: artist share
    fig, ax = plt.subplots(figsize=(7.5, 4.8))
    a = top_art.iloc[::-1]
    ax.barh(a["display"].str.slice(0, 28), a["share_of_chart_days_pct"], color=BLUE, height=0.7)
    for y, (v, n) in enumerate(zip(a["share_of_chart_days_pct"], a["songs"])):
        ax.text(v + 0.15, y, f"{v:.1f}%  ({n} songs)", va="center", fontsize=8, color=TEXT)
    ax.set_xlabel("Share of all chart positions, % (record level)")
    ax.set_title("Top 15 artist fields by share of chart positions")
    ax.set_xlim(0, a["share_of_chart_days_pct"].max() * 1.3)
    ax.grid(axis="y", visible=False)
    save(fig, "03_artist_share")

    # Top positions table
    tp = S.sort_values(["days_at_1", "days_top5"], ascending=False)
    tp[["song_display", "artist_display", "days_at_1", "days_top5", "days_top10", "days_top20",
        "observed_days"]].head(20).to_csv(TAB / "top_position_appearances.csv", index=False)
    facts["number_one"] = {
        "distinct_number_one_songs": int((S["days_at_1"] > 0).sum()),
        "top_number_one": tp[["song_display", "artist_display", "days_at_1"]].head(5).to_dict("records"),
    }

    # ---------------- Popularity ----------------------------------------------------------
    pop_rec = daily["popularity_for_analysis"].dropna()
    facts["popularity"] = {
        "record_level": pop_rec.describe().round(2).to_dict(),
        "song_level_median_of_song_medians": round(float(S["median_popularity"].median()), 2),
        "song_level": S["median_popularity"].describe().round(2).to_dict(),
    }
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharex=True)
    axes[0].hist(pop_rec, bins=range(0, 102, 3), color=BLUE)
    axes[0].set_title("Record level (each chart day)")
    axes[0].set_ylabel("Count")
    axes[1].hist(S["median_popularity"].dropna(), bins=range(0, 102, 3), color=AQUA)
    axes[1].set_title("Song level (each song once, its median)")
    for ax in axes:
        ax.set_xlabel("Popularity score (Atlantic API, 0–100)")
        ax.grid(axis="x", visible=False)
    fig.suptitle("Popularity looks higher at record level because long-charting songs are counted many times",
                 fontsize=10, color=TEXT, y=1.02)
    save(fig, "04_popularity_distribution")

    # Rank vs popularity: per-position median and IQR (record level)
    byp = daily.groupby("position")["popularity_for_analysis"].quantile([0.25, 0.5, 0.75]).unstack()
    facts["rank_vs_popularity"] = {
        "record_level_spearman": spearman(daily["position"], daily["popularity_for_analysis"]),
        "song_level_spearman_mean_rank_vs_median_pop": spearman(S["mean_rank"], S["median_popularity"]),
        "mean_within_date_spearman": round(float(daily.groupby("date").apply(
            lambda d: stats.spearmanr(d["position"], d["popularity_for_analysis"], nan_policy="omit")[0]).mean()), 3),
        "median_popularity_rank1": float(byp.loc[1, 0.5]),
        "median_popularity_rank50": float(byp.loc[50, 0.5]),
    }
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.fill_between(byp.index, byp[0.25], byp[0.75], color=BLUE, alpha=0.18, lw=0, label="Middle 50% of days")
    ax.plot(byp.index, byp[0.5], color=BLUE, lw=2, label="Median")
    ax.set_xlabel("Chart position (1 = best)")
    ax.set_ylabel("Popularity score")
    ax.set_xlim(1, 50)
    ax.set_title("Better chart positions carry higher popularity, with wide overlap")
    ax.legend(loc="lower left")
    save(fig, "05_popularity_by_position")

    # ---------------- Turnover & time trends ----------------------------------------------
    turn = daily_turnover(daily, cal)
    turn.to_csv(TAB / "daily_turnover.csv", index=False)
    facts["turnover"] = {
        "days_measured": len(turn), "mean_entering_per_day": round(float(turn["songs_entering"].mean()), 2),
        "median_entering_per_day": float(turn["songs_entering"].median()),
        "max_entering": int(turn["songs_entering"].max()),
        "max_entering_date": str(turn.loc[turn["songs_entering"].idxmax(), "date"].date()),
        "days_with_zero_entries": int((turn["songs_entering"] == 0).sum()),
        "top_turnover_days": turn.nlargest(5, "songs_entering")[["date", "songs_entering"]].astype(str).to_dict("records"),
    }
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.bar(turn["date"], turn["songs_entering"], width=1.0, color=BLUE, alpha=0.45, label="Daily")
    roll = turn.set_index("date")["songs_entering"].rolling("28D").mean()
    ax.plot(roll.index, roll.values, color=TEXT, lw=1.6, label="28-day average")
    for d in cal.loc[cal["snapshot_status"] != "valid", "date"]:
        ax.axvline(d, color=ORANGE, lw=0.8, alpha=0.8)
    ax.plot([], [], color=ORANGE, lw=0.8, label="Missing or quarantined date")
    ax.set_ylabel("Songs entering vs previous day")
    ax.set_title("Daily chart turnover (only between two consecutive valid snapshots)")
    ax.legend(loc="upper left", ncol=3)
    ax.grid(axis="x", visible=False)
    save(fig, "06_daily_turnover")

    m = daily.assign(month=daily["date"].dt.to_period("M"))
    monthly = m.groupby("month").agg(valid_days=("date", "nunique"), unique_songs=("recording_id", "nunique"),
                                     unique_artists=("artist_key", "nunique"),
                                     mean_popularity=("popularity_for_analysis", "mean"),
                                     explicit_share=("is_explicit", "mean"),
                                     single_share=("album_type", lambda x: (x == "single").mean()))
    monthly = monthly.round(3)
    monthly.to_csv(TAB / "monthly_trends.csv")
    q = daily.assign(quarter=daily["date"].dt.to_period("Q")).groupby("quarter").agg(
        valid_days=("date", "nunique"), unique_songs=("recording_id", "nunique"),
        mean_popularity=("popularity_for_analysis", "mean")).round(2)
    q.to_csv(TAB / "quarterly_trends.csv")
    new_by_month = S.assign(month=S["first_observed_date"].dt.to_period("M")).groupby("month").size()
    monthly["songs_first_observed"] = new_by_month
    fig, ax = plt.subplots(figsize=(9, 3.6))
    x = monthly.index.to_timestamp()
    ax.bar(x, monthly["unique_songs"], width=20, color=BLUE, label="Distinct songs on chart")
    ax.bar(x, monthly["songs_first_observed"].fillna(0), width=10, color=ORANGE, label="Songs first observed that month")
    ax.set_ylabel("Songs")
    ax.set_title("Distinct songs per month (May 2024 and Nov 2025 are partial months)")
    ax.legend(loc="upper left")
    ax.grid(axis="x", visible=False)
    save(fig, "07_monthly_songs")
    facts["monthly"] = {"min_unique_songs": int(monthly["unique_songs"].min()),
                        "max_unique_songs": int(monthly["unique_songs"].max()),
                        "max_month": str(monthly["unique_songs"].idxmax()),
                        "first_month_new_songs_note": "May 2024 counts every song present at the start as first observed (left censoring)"}

    # ---------------- Content attributes --------------------------------------------------
    def shares(col_rec, col_song):
        return {"record_level_pct": (100 * daily[col_rec].value_counts(normalize=True)).round(2).to_dict(),
                "song_level_pct": (100 * S[col_song].value_counts(normalize=True)).round(2).to_dict(),
                "song_level_n": {str(k): int(v) for k, v in S[col_song].value_counts().items()}}
    facts["album_type"] = shares("album_type", "canonical_album_type")
    facts["explicit"] = {k: {str(kk): vv for kk, vv in v.items()} for k, v in shares("is_explicit", "canonical_is_explicit").items()}
    facts["duration_song_level_min"] = S["canonical_duration_minutes"].describe().round(3).to_dict()
    facts["total_tracks_song_level"] = S["canonical_total_tracks"].describe().round(2).to_dict()

    # Fig 8: record vs song share for album type and explicit
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
    for ax, (title, rec, sng, order) in zip(axes, [
        ("Album type", daily["album_type"], S["canonical_album_type"], ["single", "album", "compilation"]),
        ("Explicit flag", daily["is_explicit"].map({True: "explicit", False: "clean"}),
         S["canonical_is_explicit"].map({True: "explicit", False: "clean"}), ["clean", "explicit"])]):
        r = 100 * rec.value_counts(normalize=True).reindex(order).fillna(0)
        s_ = 100 * sng.value_counts(normalize=True).reindex(order).fillna(0)
        xx = np.arange(len(order))
        ax.bar(xx - 0.2, r.values, 0.38, color=BLUE, label="Record level (chart days)")
        ax.bar(xx + 0.2, s_.values, 0.38, color=AQUA, label="Song level (each song once)")
        for i in range(len(order)):
            ax.text(xx[i] - 0.2, r.values[i] + 1, f"{r.values[i]:.0f}%", ha="center", fontsize=8)
            ax.text(xx[i] + 0.2, s_.values[i] + 1, f"{s_.values[i]:.0f}%", ha="center", fontsize=8)
        ax.set_xticks(xx, order)
        ax.set_ylim(0, 105)
        ax.set_ylabel("% of total")
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
    axes[0].legend(loc="upper right", fontsize=8)
    save(fig, "08_content_shares")

    # Fig 9: duration & album size distributions (song level)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    axes[0].hist(S["canonical_duration_minutes"], bins=np.arange(0.5, 9.6, 0.25), color=BLUE)
    axes[0].axvline(S["canonical_duration_minutes"].median(), color=TEXT, lw=1.2, ls="--")
    axes[0].set_xlabel("Duration, minutes (song level)")
    axes[0].set_ylabel("Songs")
    axes[0].set_title(f"Duration: median {S['canonical_duration_minutes'].median():.2f} min")
    tt = S["canonical_total_tracks"].value_counts().sort_index()
    axes[1].bar(tt.index, tt.values, color=BLUE, width=0.8)
    axes[1].set_xlabel("Tracks on release (song level)")
    axes[1].set_title("Album size: many 1–2 track singles, a cluster near 6–14")
    for ax in axes:
        ax.grid(axis="x", visible=False)
    save(fig, "09_duration_album_size")

    # Fig 10: popularity by album type & explicit (song level), with n
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, (col, groups, names) in zip(axes, [
        ("canonical_album_type", ["single", "album"], ["single", "album"]),
        ("canonical_is_explicit", [False, True], ["clean", "explicit"])]):
        data = [S.loc[S[col] == g, "median_popularity"].dropna() for g in groups]
        bp = ax.boxplot(data, widths=0.5, patch_artist=True, showfliers=True,
                        medianprops={"color": TEXT, "lw": 1.6}, flierprops={"markersize": 3, "markerfacecolor": GREY,
                                                                              "markeredgecolor": GREY})
        for patch, c in zip(bp["boxes"], [BLUE, ORANGE]):
            patch.set_facecolor(c); patch.set_alpha(0.55); patch.set_edgecolor(c)
        ax.set_xticks([1, 2], [f"{n}\n(n={len(d)})" for n, d in zip(names, data)])
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Song median popularity")
    axes[0].set_title("By album type")
    axes[1].set_title("By explicit flag")
    save(fig, "10_popularity_by_type_explicit")

    def group_stats(col, groups):
        out = {}
        for g in groups:
            v = S.loc[S[col] == g]
            out[str(g)] = {"n_songs": len(v), "median_popularity": round(float(v["median_popularity"].median()), 1),
                           "median_observed_days": float(v["observed_days"].median()),
                           "median_peak_rank": float(v["peak_rank"].median())}
        return out
    facts["by_album_type_song_level"] = group_stats("canonical_album_type", ["single", "album"])
    facts["by_explicit_song_level"] = group_stats("canonical_is_explicit", [False, True])
    exp_art = S[S["canonical_is_explicit"] == True]["artist_display"].value_counts().head(8)  # noqa: E712
    facts["explicit_top_artists"] = exp_art.to_dict()

    # Fig 11: duration & album size vs popularity (song level)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    axes[0].scatter(S["canonical_duration_minutes"], S["median_popularity"], s=14, color=BLUE, alpha=0.55, lw=0)
    axes[0].set_xlabel("Duration, minutes")
    axes[0].set_ylabel("Song median popularity")
    axes[1].scatter(S["canonical_total_tracks"] + np.random.default_rng(0).uniform(-0.25, 0.25, len(S)),
                    S["median_popularity"], s=14, color=BLUE, alpha=0.55, lw=0)
    axes[1].set_xlabel("Tracks on release (jittered)")
    r1 = spearman(S["canonical_duration_minutes"], S["median_popularity"])
    r2 = spearman(S["canonical_total_tracks"], S["median_popularity"])
    axes[0].set_title(f"Duration vs popularity: Spearman ρ = {r1['rho']}")
    axes[1].set_title(f"Album size vs popularity: Spearman ρ = {r2['rho']}")
    save(fig, "11_duration_size_vs_popularity")
    facts["song_level_correlations"] = {
        "duration_vs_median_popularity": r1, "total_tracks_vs_median_popularity": r2,
        "duration_vs_observed_days": spearman(S["canonical_duration_minutes"], S["observed_days"]),
        "total_tracks_vs_observed_days": spearman(S["canonical_total_tracks"], S["observed_days"]),
        "duration_vs_peak_rank": spearman(S["canonical_duration_minutes"], S["peak_rank"]),
    }

    S.to_csv(TAB / "song_level_profile.csv", index=False)
    (OUT / "phase2_facts.json").write_text(json.dumps(facts, indent=2, default=str), encoding="utf-8")
    print(json.dumps(facts, indent=2, default=str))


if __name__ == "__main__":
    main()
