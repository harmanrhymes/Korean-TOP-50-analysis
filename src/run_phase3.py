"""Phase Three: build chart spells / events on the full validated timeline, plus sensitivity runs.
Run from the project root:  python src/run_phase3.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import chart_events as ce  # noqa: E402

PROC = ROOT / "data" / "processed"
REP = ROOT / "reports" / "phase3"
QUARANTINED = ["2025-03-01"]


def load(name):
    return pd.read_csv(PROC / name, parse_dates=["date"])


def run(daily, unknown_dates, id_col="recording_id"):
    cal = ce.calendar_from_daily(daily, start=pd.Timestamp("2024-05-18"), end=pd.Timestamp("2025-11-27"),
                                 unknown_dates=unknown_dates)
    ev = ce.detect_spells(daily, cal, id_col=id_col)
    return cal, ev


def headline(ev, id_col="recording_id"):
    re = ev[ev["event_type"] == "re_entry"]
    return {
        "ids": int(ev[id_col].nunique()),
        "spells": int(len(ev)),
        "confirmed_reentries": int(len(re)),
        "ids_with_reentry": int(re[id_col].nunique()),
        "reentries_with_uncertainty": int((re["uncertainty_flag"] != "none").sum()),
        "one_day_gap_reentries": int((re["preceding_gap_calendar_days"] == 1).sum()),
    }


def main():
    REP.mkdir(parents=True, exist_ok=True)
    daily = load("chart_daily_clean.csv")
    cal, ev = run(daily, QUARANTINED)
    ev = ce.annotate_events(ev)
    summ = ce.song_summary(ev, daily)
    lg = ev[ev["reentry_gap_class"] == "long_gap"].groupby("recording_id").size()
    summ["long_gap_reentries"] = summ["recording_id"].map(lg).fillna(0).astype(int)
    grid = ce.presence_grid(daily, cal)

    ev.to_csv(PROC / "chart_events.csv", index=False)
    summ.to_csv(PROC / "recording_chart_summary.csv", index=False)
    grid.to_csv(PROC / "presence_grid.csv", index=False)

    # ---------- sensitivity scenarios ----------------------------------------------------
    scen = {}
    scen["primary (recording_id, 1 Mar quarantined)"] = headline(ev)
    _, ev_sid = run(daily, QUARANTINED, id_col="song_id")
    scen["strict song_id instead of recording_id"] = headline(ev_sid, "song_id")
    for blk in ["A", "B"]:
        d = load(f"chart_daily_scenario_march1_block{blk}.csv")
        _, e = run(d, [])
        scen[f"1 Mar uses block {blk}"] = headline(e)
    dj = daily.copy()
    m = dj["song"] == "JEALOUSYVALHALLA"
    dj.loc[m, "recording_id"] = dj.loc[m, "recording_id"] + " [album version]"
    _, e = run(dj, QUARANTINED)
    scen["Jealousyvalhalla split into two"] = headline(e)
    naive = ce.naive_spells(daily)
    scen["naive: every calendar gap is an exit (wrong)"] = {
        "spells": int(naive["naive_spells"].sum()),
        "confirmed_reentries": int((naive["naive_spells"] - 1).sum()),
        "ids_with_reentry": int((naive["naive_spells"] > 1).sum()),
    }
    sens = pd.DataFrame(scen).T
    sens.index.name = "scenario"
    sens.to_csv(REP / "sensitivity_reentry_counts.csv")

    # Which recordings change re-entry count under block B vs primary?
    dB = load("chart_daily_scenario_march1_blockB.csv")
    _, eB = run(dB, [])
    cA = ev[ev.event_type == "re_entry"].groupby("recording_id").size()
    cB = eB[eB.event_type == "re_entry"].groupby("recording_id").size()
    diff = pd.concat([cA.rename("primary"), cB.rename("block_B")], axis=1).fillna(0).astype(int)
    diff[diff["primary"] != diff["block_B"]].to_csv(REP / "march1_blockB_changes.csv")
    sid = ev_sid[ev_sid.event_type == "re_entry"].groupby("song_id").size().sum()

    # ---------- descriptive outputs ------------------------------------------------------
    re = ev[ev["event_type"] == "re_entry"]
    lead = summ[summ["confirmed_reentries"] > 0].head(25)
    lead.to_csv(REP / "reentry_leaderboard_recordings.csv", index=False)
    art = (summ.assign(artist_key=summ["artist"].str.casefold())
               .groupby("artist").agg(recordings=("recording_id", "size"),
                                      recordings_with_reentry=("confirmed_reentries", lambda x: int((x > 0).sum())),
                                      confirmed_reentries=("confirmed_reentries", "sum"),
                                      observed_days=("observed_days", "sum"))
               .sort_values("confirmed_reentries", ascending=False))
    art["reentries_per_30_observed_days"] = (30 * art["confirmed_reentries"] / art["observed_days"]).round(3)
    art.head(25).to_csv(REP / "reentry_leaderboard_artists.csv")

    facts = {
        "events_total": int(len(ev)),
        "event_types": ev["event_type"].value_counts().to_dict(),
        "censoring": ev["censoring_flag"].value_counts().to_dict(),
        "uncertainty_any": int((ev["uncertainty_flag"] != "none").sum()),
        "uncertainty_flags": ev["uncertainty_flag"].str.split(";").explode().value_counts().to_dict(),
        "recordings": int(summ.shape[0]),
        "recordings_with_reentry": int((summ["confirmed_reentries"] > 0).sum()),
        "reentry_count_distribution": summ["confirmed_reentries"].value_counts().sort_index().to_dict(),
        "max_reentries": lead[["song", "artist", "confirmed_reentries", "observed_days"]].head(10).to_dict("records"),
        "gap_calendar_days_reentries": re["preceding_gap_calendar_days"].describe().round(2).to_dict(),
        "gap_1_day": int((re["preceding_gap_calendar_days"] == 1).sum()),
        "gap_2_to_7": int(re["preceding_gap_calendar_days"].between(2, 7).sum()),
        "gap_8_to_30": int(re["preceding_gap_calendar_days"].between(8, 30).sum()),
        "gap_over_30": int((re["preceding_gap_calendar_days"] > 30).sum()),
        "reentry_retention_days": re["observed_retention_days"].describe().round(2).to_dict(),
        "first_entry_retention_days": ev[ev.event_type == "first_observed_entry"]["observed_retention_days"].describe().round(2).to_dict(),
        "reentry_gap_class": re["reentry_gap_class"].value_counts().to_dict(),
        "boundary_flicker_reentries": int(re["boundary_flicker"].sum()),
        "suspected_listing_dropouts": re.loc[re["suspected_listing_dropout"], ["song", "artist", "first_observed_date",
                                             "prev_exit_rank", "entry_rank"]].astype(str).to_dict("records"),
        "prev_exit_rank_median": float(re["prev_exit_rank"].median()),
        "share_prev_exit_rank_41_50": round(float((re["prev_exit_rank"] >= 41).mean()), 3),
        "share_reentries_peak_top10": round(float((re["peak_rank"] <= 10).mean()), 4),
        "share_reentries_peak_top20": round(float((re["peak_rank"] <= 20).mean()), 4),
        "first_entries_peak_top10": round(float((ev[ev.event_type == "first_observed_entry"]["peak_rank"] <= 10).mean()), 4),
        "long_gap_top": re[re["reentry_gap_class"] == "long_gap"].nsmallest(10, "peak_rank")[
            ["song", "artist", "first_observed_date", "preceding_gap_calendar_days", "entry_rank", "peak_rank",
             "observed_retention_days"]].astype(str).to_dict("records"),
        "long_gap_leaders": summ.nlargest(10, "long_gap_reentries")[["song", "artist", "long_gap_reentries",
                                                                     "confirmed_reentries"]].to_dict("records"),
        "reentry_entry_rank_median": float(re["entry_rank"].median()),
        "first_entry_rank_median": float(ev[ev.event_type == "first_observed_entry"]["entry_rank"].median()),
        "presence_grid_status": grid["status"].value_counts().to_dict(),
        "sensitivity": scen,
        "strict_song_id_reentries": int(sid),
        "march1_blockB_changed_recordings": diff[diff["primary"] != diff["block_B"]].reset_index().to_dict("records"),
        "top_artists_by_reentries": art.head(10).reset_index()[["artist", "recordings", "confirmed_reentries",
                                                                 "reentries_per_30_observed_days"]].to_dict("records"),
    }
    (REP / "phase3_facts.json").write_text(json.dumps(facts, indent=2, default=str), encoding="utf-8")
    print(json.dumps(facts, indent=2, default=str))


if __name__ == "__main__":
    main()
