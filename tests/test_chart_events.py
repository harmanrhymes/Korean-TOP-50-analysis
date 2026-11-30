"""Synthetic validation of the re-entry algorithm (brief section 9).
Day numbers are offsets from 2025-01-01. Run: python -m pytest -q
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import chart_events as ce  # noqa: E402

D0 = pd.Timestamp("2025-01-01")


def cal(n_days, unknown=()):
    return pd.DataFrame({"date": [D0 + pd.Timedelta(days=i) for i in range(n_days)],
                         "snapshot_status": ["unknown" if i in unknown else "valid" for i in range(n_days)]})


def daily(present_days, ranks=None, rid="song"):
    ranks = ranks or [20] * len(present_days)
    return pd.DataFrame({"recording_id": rid, "song": rid, "artist": "a",
                         "date": [D0 + pd.Timedelta(days=i) for i in present_days],
                         "position": ranks, "popularity_for_analysis": [70.0] * len(present_days),
                         "album_type": "single", "total_tracks": 1, "is_explicit": False,
                         "duration_minutes": 3.0})


def test_continuous_presence_is_one_spell():
    ev = ce.detect_spells(daily([2, 3, 4, 5]), cal(10))
    assert len(ev) == 1 and ev.loc[0, "event_type"] == "first_observed_entry"
    assert ev.loc[0, "observed_retention_days"] == 4 and ev.loc[0, "censoring_flag"] == "none"


def test_confirmed_exit_then_reentry():
    ev = ce.detect_spells(daily([2, 3, 6, 7]), cal(10))
    assert list(ev["event_type"]) == ["first_observed_entry", "re_entry"]
    assert ev.loc[1, "preceding_absence_days"] == 2 and ev.loc[1, "preceding_gap_calendar_days"] == 2


def test_multiple_reentries():
    ev = ce.detect_spells(daily([1, 3, 5, 6, 9]), cal(12))
    assert (ev["event_type"] == "re_entry").sum() == 3


def test_missing_date_inside_run_is_not_an_exit():
    ev = ce.detect_spells(daily([2, 3, 5, 6]), cal(10, unknown={4}))
    assert len(ev) == 1
    assert "contains_unknown_days" in ev.loc[0, "uncertainty_flag"]
    assert ev.loc[0, "observed_retention_days"] == 4 and ev.loc[0, "calendar_span_days"] == 5


def test_missing_then_absent_is_exit_with_uncertain_date():
    ev = ce.detect_spells(daily([2, 3, 7]), cal(10, unknown={4}))
    assert list(ev["event_type"]) == ["first_observed_entry", "re_entry"]
    assert "exit_date_uncertain" in ev.loc[0, "uncertainty_flag"]
    assert ev.loc[1, "preceding_absence_days"] == 2           # days 5 and 6; day 4 is unknown
    assert "gap_contains_unknown_days" in ev.loc[1, "uncertainty_flag"]


def test_return_right_after_missing_day_has_uncertain_entry_date():
    ev = ce.detect_spells(daily([2, 6]), cal(10, unknown={5}))
    assert "entry_date_uncertain" in ev.loc[1, "uncertainty_flag"]


def test_boundary_censoring():
    ev = ce.detect_spells(daily([0, 1, 5, 9]), cal(10))
    assert ev.loc[0, "event_type"] == "left_censored_start" and ev.loc[0, "censoring_flag"] == "left"
    assert ev.loc[2, "censoring_flag"] == "right"
    both = ce.detect_spells(daily(list(range(10))), cal(10))
    assert both.loc[0, "censoring_flag"] == "both"


def test_only_unknown_days_between_never_create_reentry():
    ev = ce.detect_spells(daily([2, 6]), cal(10, unknown={3, 4, 5}))
    assert len(ev) == 1


def test_peak_and_days_to_peak():
    ev = ce.detect_spells(daily([2, 3, 4, 5], ranks=[30, 12, 8, 15]), cal(10))
    r = ev.iloc[0]
    assert r["entry_rank"] == 30 and r["peak_rank"] == 8 and r["days_to_peak_observed"] == 2
    assert r["peak_date"] == D0 + pd.Timedelta(days=4)


def test_naive_method_overcounts_missing_days():
    d = daily([2, 3, 5, 6])
    assert ce.naive_spells(d).loc[0, "naive_spells"] == 2       # wrong: counts the missing day
    assert len(ce.detect_spells(d, cal(10, unknown={4}))) == 1  # right


def test_presence_grid_statuses():
    g = ce.presence_grid(daily([2, 5]), cal(10, unknown={3}))
    assert list(g["status"]) == ["present", "unknown", "absent", "present"]
