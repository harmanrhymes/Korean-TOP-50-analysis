"""Unit tests for Phase One cleaning functions, on small synthetic tables.
Run from the project root:  python -m pytest -q
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import data_cleaning as dc  # noqa: E402


def chart(date, songs, start_row=0, pops=None):
    """Build one synthetic daily chart in typed form (positions 1..len(songs))."""
    n = len(songs)
    return pd.DataFrame({
        "source_row": np.arange(start_row, start_row + n),
        "date": pd.Timestamp(date),
        "position": pd.array(range(1, n + 1), dtype="Int64"),
        "song": songs, "artist": ["A"] * n,
        "popularity": pd.array(pops if pops is not None else [80] * n, dtype="Int64"),
        "duration_ms": pd.array([180000] * n, dtype="Int64"),
        "album_type": ["single"] * n,
        "total_tracks": pd.array([1] * n, dtype="Int64"),
        "is_explicit": pd.array([False] * n, dtype="boolean"),
        "album_cover_url": ["u"] * n,
    })


def test_normalize_text_folds_case_unicode_and_space():
    assert dc.normalize_text("  Ｓｐｉｃｙ  ") == "spicy"          # full-width + NBSP
    assert dc.normalize_text("Standing Next to You (USHER Remix)") == dc.normalize_text("Standing Next to You (Usher Remix)")


def test_normalize_text_keeps_versions_distinct():
    a = dc.normalize_text("Like Crazy")
    b = dc.normalize_text("Like Crazy (English Version)")
    c = dc.normalize_text("Seven (feat. Latto) (Explicit Ver.)")
    assert a != b and c.endswith("(explicit ver.)")


def test_song_id_keeps_collaborations_distinct():
    df = pd.DataFrame({"song": ["Spicy", "Spicy"], "artist": ["aespa", "aespa & Nitepunk"]})
    out = dc.add_identifiers(df)
    assert out["song_id"].nunique() == 2


def test_version_tags():
    assert dc.detect_version_tags("3D (feat. Jack Harlow) (Instrumental)") == "instrumental"
    assert dc.detect_version_tags("Like Crazy") == "original_or_untagged"
    assert "remix" in dc.detect_version_tags("Standing Next to You - Sped Up - Remix")


def test_coerce_types_parses_dd_mm_yyyy_not_mm_dd():
    raw = pd.DataFrame({"source_row": [0, 1], "date": ["01-03-2025", "13-03-2025"], "position": ["1", "2"],
                        "song": ["x", "y"], "artist": ["a", "a"], "popularity": ["5", "bad"],
                        "duration_ms": ["1", "1"], "album_type": ["Single ", "album"], "total_tracks": ["1", "1"],
                        "is_explicit": ["TRUE", "FALSE"], "album_cover_url": ["u", "u"]})
    typed, fails = dc.coerce_types(raw)
    assert typed["date"].iloc[0] == pd.Timestamp(2025, 3, 1)   # 1 March, not 3 January
    assert typed["date"].iloc[1] == pd.Timestamp(2025, 3, 13)
    assert typed["album_type"].iloc[0] == "single"
    assert list(fails["column"]) == ["popularity"]


def test_snapshot_profile_flags_double_snapshot():
    songs = [f"s{i}" for i in range(50)]
    ok = chart("2025-02-28", songs)
    double = pd.concat([chart("2025-03-01", songs, 50), chart("2025-03-01", songs[::-1], 100)])
    df = dc.add_identifiers(pd.concat([ok, double]))
    prof = dc.snapshot_profile(df).set_index("date")
    assert prof.loc["2025-02-28", "is_valid_snapshot"]
    assert not prof.loc["2025-03-01", "is_valid_snapshot"]


def test_split_conflicting_snapshot_into_blocks():
    songs = [f"s{i}" for i in range(50)]
    double = dc.add_identifiers(pd.concat([chart("2025-03-01", songs, 0), chart("2025-03-01", songs, 50)]))
    out = dc.split_conflicting_snapshot(double)
    assert out["snapshot_block"].value_counts().to_dict() == {"A": 50, "B": 50}


def test_calendar_missing_and_ambiguous_are_not_valid():
    songs = [f"s{i}" for i in range(50)]
    df = pd.concat([chart("2025-03-01", songs), chart("2025-03-03", songs, 50), chart("2025-03-04", songs, 100)])
    cal = dc.build_snapshot_calendar(df, ambiguous_dates=[pd.Timestamp("2025-03-04")]).set_index("date")
    assert cal.loc["2025-03-02", "snapshot_status"] == "missing"
    assert cal.loc["2025-03-04", "snapshot_status"] == "ambiguous"
    assert cal.loc["2025-03-03", "snapshot_status"] == "valid"
    assert cal["absence_is_confirmable"].sum() == 2


def test_popularity_zero_kept_raw_but_missing_for_analysis():
    d1 = chart("2025-01-01", ["new"], pops=[0])
    d2 = chart("2025-01-02", ["new"], 1, pops=[70])
    df = dc.add_identifiers(pd.concat([d1, d2]))
    out = dc.flag_popularity(df).sort_values("date")
    assert out["popularity"].tolist() == [0, 70]                      # raw untouched
    assert np.isnan(out["popularity_for_analysis"].iloc[0])           # not 0, not an average
    assert out["popularity_for_analysis"].iloc[1] == 70
    assert out["popularity_zero_context"].iloc[0] == "first_observation_then_positive"
    kept = dc.flag_popularity(df, include_zero_as_observed=True).sort_values("date")
    assert kept["popularity_for_analysis"].iloc[0] == 0


def test_duration_minutes_and_flags():
    df = chart("2025-01-01", ["a", "b", "c"])
    df["duration_ms"] = pd.array([36000, 180000, 547733], dtype="Int64")
    out = dc.flag_duration(df)
    assert out["duration_minutes"].iloc[1] == pytest.approx(3.0)
    assert out["duration_flag"].tolist() == ["under_1_minute", "ok", "over_7_minutes"]


def test_canonical_attributes_mode_with_recency_tiebreak():
    d = [chart(f"2025-01-0{i}", ["x"], i) for i in range(1, 5)]
    df = pd.concat(d)
    df["album_type"] = ["single", "single", "album", "album"]          # tie -> most recent wins
    df = dc.add_identifiers(df)
    canon = dc.canonical_attributes(df).iloc[0]
    assert canon["canonical_album_type"] == "album"
    assert canon["n_distinct_album_type"] == 2 and canon["metadata_changed"]


def _credit_df(rows):
    df = pd.DataFrame(rows, columns=["date", "song", "artist", "duration_ms"])
    df["date"] = pd.to_datetime(df["date"])
    df["source_row"] = range(len(df))
    return dc.add_identifiers(df)


def test_recording_id_links_credit_change_without_overlap():
    df = _credit_df([
        ("2025-01-18", "3D", "Jung Kook & Jack Harlow", 201812),
        ("2025-01-19", "3D", "Jung Kook & Jack Harlow", 201812),
        ("2025-01-20", "3D", "Jung Kook", 201812),
        ("2025-01-21", "3D", "Jung Kook", 201812),
        ("2025-01-22", "3D", "Jung Kook", 201812),
    ])
    m = dc.build_recording_ids(df)
    assert m["recording_id"].nunique() == 1
    assert set(m["recording_id"]) == {"3d || jung kook"}            # named after the most-charted credit


def test_recording_id_keeps_different_artists_and_co_occurring_listings_apart():
    df = _credit_df([
        ("2025-01-01", "Somebody", "D.O.", 158733),                    # no shared artist, different length
        ("2025-02-01", "Somebody", "Jung Kook", 168599),
        ("2025-03-01", "Song", "A", 180000),                           # same day: two real listings
        ("2025-03-01", "Song", "A & B", 180000),
        ("2025-04-01", "Tune", "C", 180000),                           # shared artist but 5 s longer
        ("2025-04-02", "Tune", "C & D", 185000),
    ])
    m = dc.build_recording_ids(df)
    assert m["recording_id"].nunique() == 6
