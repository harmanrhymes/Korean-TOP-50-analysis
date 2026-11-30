"""
Phase Three: chart entry, exit and re-entry detection.

Definitions (fixed before looking at results):
- Calendar day status for a song:
    present          the song is on a valid snapshot that day
    absent           the day is a valid snapshot and the song is not on it (CONFIRMED absence)
    unknown          the day has no snapshot, or the snapshot is quarantined/ambiguous
- Chart spell: a run of present days with no confirmed absence in between. Unknown days inside a
  run do NOT break it; they set `contains_unknown_days`.
- Confirmed re-entry: the first day of spell k >= 2, i.e. a return after at least one valid
  snapshot confirmed the song was absent.
- Censoring: a spell starting on the first calendar day is left-censored (it may have begun
  earlier); a spell still present on the last calendar day is right-censored (it may continue).
- Uncertainty: if the day just before an entry (or just after an exit) is unknown, the exact
  entry (or exit) date is uncertain; the observed date is the latest/earliest possible bound.

Events are always built on the complete timeline. Dashboard filters are applied afterwards,
so a date filter can never create or remove a re-entry.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

VALID = "valid"


def calendar_from_daily(daily: pd.DataFrame, start=None, end=None, unknown_dates=()) -> pd.DataFrame:
    """Calendar with status valid/unknown. A date is valid iff it has exactly 50 rows and is not
    listed in unknown_dates."""
    start = start or daily["date"].min()
    end = end or daily["date"].max()
    cal = pd.DataFrame({"date": pd.date_range(start, end, freq="D")})
    n = daily.groupby("date").size()
    cal["records"] = cal["date"].map(n).fillna(0).astype(int)
    unk = set(pd.to_datetime(list(unknown_dates)))
    cal["snapshot_status"] = np.where((cal["records"] == 50) & ~cal["date"].isin(unk), VALID, "unknown")
    return cal


def presence_grid(daily: pd.DataFrame, calendar: pd.DataFrame, id_col: str = "recording_id") -> pd.DataFrame:
    """Long table: one row per id per calendar day from the id's first to last observed day,
    with status present / absent / unknown. (Days outside that range are not needed for events.)"""
    valid = calendar.set_index("date")["snapshot_status"].eq(VALID)
    days = calendar["date"].to_numpy()
    present = daily.groupby(id_col)["date"].apply(lambda s: set(s))
    rows = []
    for sid, pdates in present.items():
        lo, hi = min(pdates), max(pdates)
        for d in days[(days >= np.datetime64(lo)) & (days <= np.datetime64(hi))]:
            d = pd.Timestamp(d)
            status = "present" if d in pdates else ("absent" if valid.get(d, False) else "unknown")
            rows.append((sid, d, status))
    return pd.DataFrame(rows, columns=[id_col, "date", "status"])


def detect_spells(daily: pd.DataFrame, calendar: pd.DataFrame, id_col: str = "recording_id") -> pd.DataFrame:
    """One row per chart spell with event attributes."""
    cal = calendar.sort_values("date").reset_index(drop=True)
    status_by_date = dict(zip(cal["date"], cal["snapshot_status"]))
    first_day, last_day = cal["date"].min(), cal["date"].max()
    is_valid = lambda d: status_by_date.get(d) == VALID  # noqa: E731

    d = daily.sort_values([id_col, "date", "position"])
    out = []
    for sid, g in d.groupby(id_col, sort=True):
        g = g.drop_duplicates("date").reset_index(drop=True)
        dates = list(g["date"])
        # assign spell numbers
        spell = [1]
        unknown_inside = [False]
        for i in range(1, len(dates)):
            between = pd.date_range(dates[i - 1] + pd.Timedelta(days=1), dates[i] - pd.Timedelta(days=1), freq="D")
            confirmed_absent = any(is_valid(x) for x in between)
            spell.append(spell[-1] + 1 if confirmed_absent else spell[-1])
            unknown_inside.append((not confirmed_absent) and len(between) > 0)
        g["spell_number"] = spell
        g["_unknown_gap_before"] = unknown_inside

        prev_last = None
        for k, s in g.groupby("spell_number"):
            fo, lo = s["date"].min(), s["date"].max()
            e = s.iloc[0]
            pk = s.loc[s["position"].idxmin()]  # best rank; earliest date on ties (sorted by date)
            pop = s["popularity_for_analysis"]
            entry_pop_first_avail = pop.dropna().iloc[0] if pop.notna().any() else np.nan
            day_before, day_after = fo - pd.Timedelta(days=1), lo + pd.Timedelta(days=1)
            left = fo == first_day
            right = lo == last_day
            flags = []
            if not left and not is_valid(day_before):
                flags.append("entry_date_uncertain")
            if not right and not is_valid(day_after):
                flags.append("exit_date_uncertain")
            if s["_unknown_gap_before"].iloc[1:].any():
                flags.append("contains_unknown_days")
            if prev_last is not None:
                gap = pd.date_range(prev_last + pd.Timedelta(days=1), fo - pd.Timedelta(days=1), freq="D")
                absence_days = int(sum(is_valid(x) for x in gap))
                gap_calendar = len(gap)
                if absence_days < len(gap):
                    flags.append("gap_contains_unknown_days")
            else:
                absence_days, gap_calendar = np.nan, np.nan
            if k == 1:
                etype = "left_censored_start" if left else "first_observed_entry"
            else:
                etype = "re_entry"
            out.append({
                id_col: sid,
                "song": e["song"], "artist": e["artist"],
                "event_type": etype,
                "spell_number": int(k),
                "first_observed_date": fo, "last_observed_date": lo,
                "entry_rank": int(e["position"]),
                "entry_popularity": e["popularity_for_analysis"],
                "entry_popularity_first_available": entry_pop_first_avail,
                "peak_rank": int(pk["position"]), "peak_date": pk["date"],
                "days_to_peak_observed": int(s["date"].lt(pk["date"]).sum()),
                "peak_popularity": pop.max(),
                "exit_rank": int(s.iloc[-1]["position"]),
                "observed_retention_days": int(len(s)),
                "calendar_span_days": int((lo - fo).days + 1),
                "preceding_absence_days": absence_days,
                "preceding_gap_calendar_days": gap_calendar,
                "censoring_flag": "both" if (left and right) else "left" if left else "right" if right else "none",
                "uncertainty_flag": ";".join(flags) if flags else "none",
                "album_type_at_entry": e.get("album_type"),
                "total_tracks_at_entry": e.get("total_tracks"),
                "is_explicit": e.get("is_explicit"),
                "duration_minutes_at_entry": e.get("duration_minutes"),
            })
            prev_last = lo
    ev = pd.DataFrame(out)
    ev = ev.sort_values([id_col, "spell_number"]).reset_index(drop=True)
    ev.insert(0, "event_id", [f"E{i:05d}" for i in range(1, len(ev) + 1)])
    return ev


def song_summary(events: pd.DataFrame, daily: pd.DataFrame, id_col: str = "recording_id") -> pd.DataFrame:
    g = events.groupby(id_col)
    gaps = events[events["spell_number"] > 1].groupby(id_col)["preceding_gap_calendar_days"]
    dg = daily.groupby(id_col)
    s = pd.DataFrame({
        "song": g["song"].last(), "artist": g["artist"].last(),
        "first_observed_date": g["first_observed_date"].min(),
        "last_observed_date": g["last_observed_date"].max(),
        "total_spells": g.size(),
        "confirmed_reentries": g["event_type"].apply(lambda x: int((x == "re_entry").sum())),
        "observed_days": g["observed_retention_days"].sum(),
        "longest_spell_days": g["observed_retention_days"].max(),
        "confirmed_absence_days": g["preceding_absence_days"].sum(min_count=1).fillna(0).astype(int),
        "mean_gap_calendar_days": gaps.mean(),
        "median_gap_calendar_days": gaps.median(),
        "peak_rank": g["peak_rank"].min(),
        "average_rank": dg["position"].mean(),
        "average_popularity": dg["popularity_for_analysis"].mean(),
        "max_popularity": dg["popularity_for_analysis"].max(),
        "left_censored": g["censoring_flag"].apply(lambda x: x.isin(["left", "both"]).any()),
        "right_censored": g["censoring_flag"].apply(lambda x: x.isin(["right", "both"]).any()),
        "any_uncertainty": g["uncertainty_flag"].apply(lambda x: (x != "none").any()),
    }).reset_index()
    return s.sort_values(["confirmed_reentries", "observed_days"], ascending=False).reset_index(drop=True)


def naive_spells(daily: pd.DataFrame, id_col: str = "recording_id") -> pd.DataFrame:
    """The WRONG approach, for comparison only: any calendar gap counts as an exit."""
    d = daily.sort_values([id_col, "date"]).drop_duplicates([id_col, "date"])
    gap = d.groupby(id_col)["date"].diff().dt.days.fillna(1)
    d = d.assign(spell_number=(gap > 1).groupby(d[id_col]).cumsum() + 1)
    return d.groupby(id_col)["spell_number"].max().rename("naive_spells").reset_index()


SHORT_GAP_MAX_DAYS = 7  # a return within a week of leaving is a "short-gap" re-entry


def annotate_events(ev: pd.DataFrame, id_col: str = "recording_id",
                    short_gap_max: int = SHORT_GAP_MAX_DAYS) -> pd.DataFrame:
    """Add descriptive classes to re-entries. Thresholds are fixed, documented choices:
    - reentry_gap_class: short_gap (gap 1..short_gap_max calendar days) or long_gap (> short_gap_max)
    - boundary_flicker: short-gap return where both the previous exit and the re-entry are at rank 41-50,
      i.e. a song oscillating around the chart cut-off rather than a renewed surge
    - suspected_listing_dropout: a song leaves from the top 20 and returns to the top 20 within 3 days;
      implausible as real demand and more likely a listing/data artefact (kept, but flagged)
    """
    ev = ev.sort_values([id_col, "spell_number"]).copy()
    ev["prev_exit_rank"] = ev.groupby(id_col)["exit_rank"].shift()
    is_re = ev["event_type"] == "re_entry"
    gap = ev["preceding_gap_calendar_days"]
    ev["reentry_gap_class"] = np.where(~is_re, "not_reentry", np.where(gap <= short_gap_max, "short_gap", "long_gap"))
    ev["boundary_flicker"] = is_re & (gap <= short_gap_max) & (ev["entry_rank"] >= 41) & (ev["prev_exit_rank"] >= 41)
    ev["suspected_listing_dropout"] = is_re & (gap <= 3) & (ev["entry_rank"] <= 20) & (ev["prev_exit_rank"] <= 20)
    return ev
