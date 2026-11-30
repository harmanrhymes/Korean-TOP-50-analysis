"""Quality-assurance checks on the generated outputs (brief section 17)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "data" / "processed"
pytestmark = pytest.mark.skipif(not (P / "chart_events_kpis.csv").exists(), reason="pipeline not run")


@pytest.fixture(scope="module")
def t():
    return {
        "daily": pd.read_csv(P / "chart_daily_clean.csv", parse_dates=["date"]),
        "ev": pd.read_csv(P / "chart_events_kpis.csv", parse_dates=["first_observed_date", "last_observed_date"]),
        "cal": pd.read_csv(P / "snapshot_calendar.csv", parse_dates=["date"]),
        "win": pd.read_csv(P / "event_window_metrics.csv"),
        "rk": pd.read_csv(P / "recording_kpis.csv"),
    }


def test_ranks_valid_and_snapshots_complete(t):
    d = t["daily"]
    assert d["position"].between(1, 50).all()
    g = d.groupby("date")
    assert (g.size() == 50).all() and (g["position"].nunique() == 50).all() and (g["recording_id"].nunique() == 50).all()


def test_quarantined_and_missing_dates_absent_from_primary(t):
    bad = t["cal"].loc[t["cal"].snapshot_status != "valid", "date"]
    assert not t["daily"]["date"].isin(bad).any()
    assert len(bad) == 5


def test_every_reentry_has_a_confirmed_absence(t):
    re = t["ev"][t["ev"].event_type == "re_entry"]
    assert (re["preceding_absence_days"] >= 1).all()
    valid = set(t["cal"].loc[t["cal"].snapshot_status == "valid", "date"])
    # independent recount: at least one valid day strictly inside every gap
    ev = t["ev"].sort_values(["recording_id", "spell_number"])
    prev_last = ev.groupby("recording_id")["last_observed_date"].shift()
    for pl, fo in zip(prev_last[ev.event_type == "re_entry"], ev.loc[ev.event_type == "re_entry", "first_observed_date"]):
        days = pd.date_range(pl + pd.Timedelta(days=1), fo - pd.Timedelta(days=1))
        assert any(x in valid for x in days)


def test_spells_reconstruct_daily_rows(t):
    assert t["ev"]["observed_retention_days"].sum() == len(t["daily"])


def test_composite_scores_in_range_and_undefined_not_zero(t):
    w = t["win"]
    s = w["momentum_score"].dropna()
    assert s.between(0, 100).all()
    comp_missing = w[["P_pop_gain", "P_rank_improvement", "P_recovery_speed"]].isna().any(axis=1)
    assert w.loc[comp_missing, "momentum_score"].isna().all()
    f = t["rk"]["fandom_proxy_score"].dropna()
    assert f.between(0, 100).all()
    assert t["rk"].loc[~t["rk"]["eligible"], "fandom_proxy_score"].isna().all()


def test_immediate_peak_speed_is_missing_not_zero(t):
    w = t["win"]
    assert w.loc[w.recovery_speed_category == "immediate_peak", "rank_recovery_speed"].isna().all()


def test_reported_numbers_match_outputs(t):
    f3 = json.loads((ROOT / "reports/phase3/phase3_facts.json").read_text())
    assert f3["event_types"]["re_entry"] == (t["ev"].event_type == "re_entry").sum() == 868
    paper = (ROOT / "reports/final/research_paper.md").read_text(encoding="utf-8")
    for s in ["868 confirmed re-entries", "103.7", "584", "1,393 chart spells", "234 false re-entries"]:
        assert s in paper
    f4 = json.loads((ROOT / "reports/phase4/phase4_facts.json").read_text())
    assert f4["album_comeback_advantage_index"]["all_reentries"]["index"] == 103.7
