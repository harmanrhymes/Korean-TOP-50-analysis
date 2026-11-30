"""
Phase One: data validation and cleaning for the South Korea Top 50 playlist.

Design rules (from the project brief):
- The raw CSV is never modified. Every output is written to data/processed or reports/.
- Nothing is silently dropped. Every record is either in the primary analysis table
  or in the quarantine file, with a reason.
- Missing calendar dates and unreliable snapshots are "unknown", never "absent".
- Raw values are kept next to any derived or cleaned value.

All functions are pure (DataFrame in, DataFrame out) so they can be unit tested
on small synthetic tables.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

EXPECTED_COLUMNS = [
    "date", "position", "song", "artist", "popularity", "duration_ms",
    "album_type", "total_tracks", "is_explicit", "album_cover_url",
]
CHART_SIZE = 50
DATE_FORMAT = "%d-%m-%Y"  # DD-MM-YYYY, parsed explicitly, never inferred

# Version markers that make a recording legitimately different from the original.
# They are detected for labelling only; they are never stripped from the identifier.
VERSION_PATTERNS = {
    "remix": r"\bremix\b",
    "english_version": r"\benglish\s+(ver\.?|version)\b",
    "explicit_version": r"\bexplicit\s+ver",
    "instrumental": r"\binstrumental\b",
    "acoustic": r"\bacoustic\b",
    "sped_up": r"\bsped\s*up\b",
    "slowed": r"\bslowed\b",
    "alternate_version": r"\balternate\s+ver",
    "live_or_stage": r"\b(live|coachella\s+ver)",
    "remastered": r"\bremaster",
    "interlude_intro_outro": r"\b(interlude|intro|outro)\b",
    "trailer_version": r"\btrailer\s+version\b",
}


@dataclass
class CleaningLog:
    """Ordered audit trail of every cleaning decision and the rows it touched."""
    entries: list = field(default_factory=list)

    def add(self, step: str, decision: str, rows_affected: int, rationale: str):
        self.entries.append({
            "step_no": len(self.entries) + 1,
            "step": step,
            "decision": decision,
            "rows_affected": int(rows_affected),
            "rationale": rationale,
        })

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.entries)


# ----------------------------------------------------------------------------
# Loading and schema validation
# ----------------------------------------------------------------------------
def load_raw(path: str | Path) -> pd.DataFrame:
    """Read every column as text so that no value is coerced before we inspect it."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")
    df.insert(0, "source_row", np.arange(len(df)))  # 0-based row in the raw file (excl. header)
    return df


def validate_schema(df: pd.DataFrame) -> dict:
    cols = [c for c in df.columns if c != "source_row"]
    return {
        "columns_match": cols == EXPECTED_COLUMNS,
        "missing_columns": sorted(set(EXPECTED_COLUMNS) - set(cols)),
        "unexpected_columns": sorted(set(cols) - set(EXPECTED_COLUMNS)),
        "blank_cells_per_column": {c: int((df[c].str.strip() == "").sum()) for c in cols},
    }


def coerce_types(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse types explicitly. Returns (typed frame, frame of values that failed to parse)."""
    out = df.copy()
    out["date"] = pd.to_datetime(df["date"], format=DATE_FORMAT, errors="coerce")
    for c in ["position", "popularity", "duration_ms", "total_tracks"]:
        out[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    explicit_map = {"true": True, "false": False}
    out["is_explicit"] = df["is_explicit"].str.strip().str.lower().map(explicit_map).astype("boolean")
    out["album_type"] = df["album_type"].str.strip().str.lower()

    failures = []
    for c in ["date", "position", "popularity", "duration_ms", "total_tracks", "is_explicit"]:
        bad = out[c].isna() & (df[c].str.strip() != "")
        for i in out.index[bad]:
            failures.append({"source_row": int(df.at[i, "source_row"]), "column": c, "raw_value": df.at[i, c]})
    return out, pd.DataFrame(failures, columns=["source_row", "column", "raw_value"])


# ----------------------------------------------------------------------------
# Identifier normalisation
# ----------------------------------------------------------------------------
def normalize_text(s: str) -> str:
    """Unicode NFKC normalisation + case folding + whitespace collapsing.

    NFKC folds compatibility characters (full-width letters, ligatures, non-breaking
    spaces) to their standard form. casefold() is a stronger lower() that also
    handles non-English characters. Punctuation and version tags are kept on purpose,
    so 'Song (Remix)' stays different from 'Song'.
    """
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKC", str(s))
    s = s.casefold()
    s = re.sub(r"\s+", " ", s).strip()
    return s


def add_identifiers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["song_key"] = out["song"].map(normalize_text)
    out["artist_key"] = out["artist"].map(normalize_text)
    out["song_id"] = out["song_key"] + " || " + out["artist_key"]
    return out


def detect_version_tags(song_title: str) -> str:
    t = normalize_text(song_title)
    tags = [name for name, pat in VERSION_PATTERNS.items() if re.search(pat, t)]
    return ";".join(tags) if tags else "original_or_untagged"


def split_artists(artist_key: str) -> set:
    """Artist tokens of a normalised artist field ('jung kook & latto' -> {'jung kook', 'latto'})."""
    return {a.strip() for a in re.split(r"\s*&\s*", artist_key) if a.strip()}


def build_recording_ids(df: pd.DataFrame, duration_tol_ms: int = 2000) -> pd.DataFrame:
    """Link song_ids that are the same recording listed under a changed artist credit.

    Observed in this dataset: '3D (feat. Jack Harlow)' is credited to 'Jung Kook & Jack Harlow'
    until 19 Jan 2025 and to 'Jung Kook' from 20 Jan 2025; 'Seven' at No. 1 is credited
    '... & BTS' for two days and then reverts. Treating those as different songs would invent
    exits and re-entries. Two song_ids are linked only if ALL hold:
      1. identical song_key (same normalised title, version tags included);
      2. they never appear on the same date (a real second listing would co-occur);
      3. their artist fields share at least one artist;
      4. their median durations differ by at most `duration_tol_ms`.
    Returns a mapping table song_id -> recording_id (recording_id = the song_id with most chart days).
    """
    info = (df.groupby("song_id")
              .agg(song_key=("song_key", "first"), artist_key=("artist_key", "first"),
                   dur=("duration_ms", "median"), days=("date", "nunique"))
              .reset_index())
    dates = df.groupby("song_id")["date"].apply(set).to_dict()
    parent = {sid: sid for sid in info["song_id"]}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for _, grp in info.groupby("song_key"):
        rows = grp.to_dict("records")
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if dates[a["song_id"]] & dates[b["song_id"]]:
                    continue
                if not split_artists(a["artist_key"]) & split_artists(b["artist_key"]):
                    continue
                if abs(float(a["dur"]) - float(b["dur"])) > duration_tol_ms:
                    continue
                parent[find(a["song_id"])] = find(b["song_id"])

    info["root"] = info["song_id"].map(find)
    # name each recording after its most-charted member
    best = info.sort_values(["days", "song_id"], ascending=[False, True]).drop_duplicates("root")
    root_to_rec = dict(zip(best["root"], best["song_id"]))
    info["recording_id"] = info["root"].map(root_to_rec)
    info["members_in_recording"] = info.groupby("recording_id")["song_id"].transform("size")
    return info[["song_id", "recording_id", "artist_key", "dur", "days", "members_in_recording"]]


def identifier_merge_report(df: pd.DataFrame) -> pd.DataFrame:
    """Raw song/artist spellings that normalisation merged into one song_id."""
    raw = (df.groupby(["song_id", "song", "artist"], dropna=False)
             .agg(records=("source_row", "size"),
                  first_date=("date", "min"), last_date=("date", "max"),
                  durations_ms=("duration_ms", lambda x: sorted(set(int(v) for v in x.dropna()))),
                  album_types=("album_type", lambda x: sorted(set(x))))
             .reset_index())
    multi = raw.groupby("song_id")["song"].transform("size") > 1
    return raw[multi].sort_values(["song_id", "first_date"]).reset_index(drop=True)


# ----------------------------------------------------------------------------
# Snapshot integrity
# ----------------------------------------------------------------------------
def snapshot_profile(df: pd.DataFrame) -> pd.DataFrame:
    """One row per observed date with integrity checks."""
    g = df.groupby("date")
    prof = pd.DataFrame({
        "records": g.size(),
        "distinct_positions": g["position"].nunique(),
        "distinct_song_ids": g["song_id"].nunique(),
        "min_position": g["position"].min(),
        "max_position": g["position"].max(),
        "source_row_min": g["source_row"].min(),
        "source_row_max": g["source_row"].max(),
    })
    prof["positions_1_to_50_complete"] = (
        (prof["distinct_positions"] == CHART_SIZE) & (prof["min_position"] == 1) & (prof["max_position"] == CHART_SIZE)
    )
    prof["is_valid_snapshot"] = (prof["records"] == CHART_SIZE) & prof["positions_1_to_50_complete"] & (
        prof["distinct_song_ids"] == CHART_SIZE)
    return prof.reset_index()


def split_conflicting_snapshot(day: pd.DataFrame) -> pd.DataFrame:
    """Label the records of an over-full date into contiguous blocks by raw file order.

    A new block starts whenever position fails to increase (e.g. ... 49, 50, 1, 2 ...).
    """
    day = day.sort_values("source_row").copy()
    restart = day["position"].diff().fillna(1) <= 0
    day["snapshot_block"] = restart.cumsum().map(lambda k: chr(ord("A") + int(k)))
    return day


def compare_blocks(day_blocks: pd.DataFrame, neighbours: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Compare each block of an ambiguous date against neighbouring valid snapshots.

    Smaller mean absolute differences mean the block is more similar to that neighbour.
    Similarity is evidence, not proof, of which block is correct.
    """
    rows = []
    for block, b in day_blocks.groupby("snapshot_block"):
        b = b.set_index("song_id")
        for label, n in neighbours.items():
            n = n.set_index("song_id")
            common = b.index.intersection(n.index)
            rows.append({
                "snapshot_block": block,
                "neighbour": label,
                "songs_in_block": len(b),
                "songs_shared_with_neighbour": len(common),
                "mean_abs_position_diff": round(float((b.loc[common, "position"] - n.loc[common, "position"]).abs().mean()), 3),
                "mean_abs_popularity_diff": round(float((b.loc[common, "popularity"] - n.loc[common, "popularity"]).abs().mean()), 3),
            })
    return pd.DataFrame(rows)


def build_snapshot_calendar(df: pd.DataFrame, ambiguous_dates: list) -> pd.DataFrame:
    """Every calendar day from first to last observation, with a reliability status.

    snapshot_status:
      valid      - exactly one complete 50-row chart exists; absence on this date is confirmed
      missing    - no records for this calendar date; presence is unknown
      ambiguous  - records exist but cannot be trusted as one chart; presence is unknown
    """
    full = pd.DataFrame({"date": pd.date_range(df["date"].min(), df["date"].max(), freq="D")})
    counts = df.groupby("date").size().rename("records_in_raw").reset_index()
    cal = full.merge(counts, on="date", how="left")
    cal["records_in_raw"] = cal["records_in_raw"].fillna(0).astype(int)
    amb = set(pd.to_datetime(ambiguous_dates))
    cal["snapshot_status"] = np.select(
        [cal["records_in_raw"] == 0, cal["date"].isin(amb), cal["records_in_raw"] == CHART_SIZE],
        ["missing", "ambiguous", "valid"],
        default="ambiguous",
    )
    cal["absence_is_confirmable"] = cal["snapshot_status"] == "valid"
    return cal


# ----------------------------------------------------------------------------
# Field-level quality checks
# ----------------------------------------------------------------------------
def flag_popularity(df: pd.DataFrame, include_zero_as_observed: bool = False) -> pd.DataFrame:
    """Flag zero popularity scores without deleting or imputing them.

    The raw value stays in `popularity`. `popularity_for_analysis` is set to missing (NaN)
    for every zero: a track ranked inside the Top 50 of the same platform is very unlikely
    to have a true popularity of 0, and the context labels show most zeros fall on a
    song's first one or two observed days (consistent with a score not yet computed for a
    newly listed track). Zeros are NOT replaced with averages. The context label records
    why each zero looks the way it does, so the rule can be revisited in sensitivity
    analysis (set include_zero_as_observed=True to keep them).
    """
    out = df.sort_values(["song_id", "date", "source_row"]).copy()
    pop = out["popularity"].astype(float)  # plain float: NaN-safe comparisons
    out["_prev_pop"] = pop.groupby(out["song_id"]).shift(1)
    out["_next_pop"] = pop.groupby(out["song_id"]).shift(-1)
    out["_obs_no"] = out.groupby("song_id").cumcount() + 1
    zero = (pop == 0).to_numpy()
    out["popularity_zero_flag"] = zero
    prev, nxt, obs = out["_prev_pop"].to_numpy(), out["_next_pop"].to_numpy(), out["_obs_no"].to_numpy()
    out["popularity_zero_context"] = np.select(
        [
            ~zero,
            zero & (obs == 1) & (np.nan_to_num(nxt) > 0),
            zero & (obs == 1) & (nxt == 0),
            zero & (prev == 0) & (obs == 2),
            zero & (np.nan_to_num(prev) > 0) & (np.nan_to_num(nxt) > 0),
            zero & np.isnan(nxt) & np.isnan(prev),
        ],
        [
            "not_zero",
            "first_observation_then_positive",
            "first_two_observations_zero",
            "first_two_observations_zero",
            "isolated_drop_between_positive_values",
            "single_observation_song",
        ],
        default="other_zero_pattern",
    )
    out["popularity_for_analysis"] = pop if include_zero_as_observed else pop.mask(zero)
    return out.drop(columns=["_prev_pop", "_next_pop", "_obs_no"]).sort_values(["date", "position", "source_row"])


def flag_duration(df: pd.DataFrame, short_ms: int = 60_000, long_ms: int = 420_000) -> pd.DataFrame:
    out = df.copy()
    out["duration_minutes"] = out["duration_ms"].astype("Float64") / 60000
    out["duration_flag"] = np.select(
        [out["duration_ms"] <= 0, out["duration_ms"] < short_ms, out["duration_ms"] > long_ms],
        ["non_positive", "under_1_minute", "over_7_minutes"], default="ok")
    return out


def metadata_change_report(df: pd.DataFrame,
                           cols=("duration_ms", "album_type", "total_tracks", "is_explicit", "album_cover_url")) -> pd.DataFrame:
    """Every song_id whose metadata changes across appearances, with each value's date range."""
    rows = []
    for c in cols:
        n = df.groupby("song_id")[c].nunique(dropna=False)
        for sid in n.index[n > 1]:
            sub = df[df["song_id"] == sid]
            for val, v in sub.groupby(c, dropna=False):
                rows.append({
                    "song_id": sid, "attribute": c, "value": val, "records": len(v),
                    "first_date": v["date"].min().date(), "last_date": v["date"].max().date(),
                })
    return pd.DataFrame(rows, columns=["song_id", "attribute", "value", "records", "first_date", "last_date"])


def canonical_attributes(df: pd.DataFrame, id_col: str = "song_id") -> pd.DataFrame:
    """One row per song_id with a canonical value for each attribute.

    Rule: the value observed on the most chart days (the mode); ties go to the most
    recently observed value. The number of distinct values is kept so users can see
    which canonical values were contested. Event-date values stay on the daily table.
    """
    def pick(sub: pd.DataFrame, c: str):
        stats = sub.groupby(c, dropna=False)["date"].agg(["size", "max"])
        stats = stats.sort_values(["size", "max"], ascending=[False, False])
        return stats.index[0]

    records = []
    for sid, sub in df.groupby(id_col):
        rec = {
            id_col: sid,
            "song_display": sub.sort_values("date")["song"].iloc[-1],
            "artist_display": sub.sort_values("date")["artist"].iloc[-1],
            "raw_spellings": sub[["song", "artist"]].drop_duplicates().shape[0],
            "artist_credits": sub["artist_key"].nunique(),
            "version_tags": detect_version_tags(sub["song"].iloc[0]),
            "observed_days": sub["date"].nunique(),
            "first_observed_date": sub["date"].min(),
            "last_observed_date": sub["date"].max(),
        }
        for c in ["duration_ms", "album_type", "total_tracks", "is_explicit"]:
            rec[f"canonical_{c}"] = pick(sub, c)
            rec[f"n_distinct_{c}"] = sub[c].nunique(dropna=False)
        rec["n_distinct_album_cover_url"] = sub["album_cover_url"].nunique()
        rec["canonical_duration_minutes"] = rec["canonical_duration_ms"] / 60000
        records.append(rec)
    out = pd.DataFrame(records)
    out["metadata_changed"] = (out[[c for c in out.columns if c.startswith("n_distinct_")]] > 1).any(axis=1)
    return out


def quality_summary(df: pd.DataFrame, label: str) -> dict:
    """Comparable headline quality metrics for before/after tables."""
    by_date = df.groupby("date").size()
    return {
        "table": label,
        "records": len(df),
        "observed_dates": df["date"].nunique(),
        "dates_with_not_50_records": int((by_date != CHART_SIZE).sum()),
        "exact_duplicate_rows": int(df.drop(columns=[c for c in ["source_row"] if c in df.columns]).duplicated().sum()),
        "duplicate_date_position_pairs": int(df.duplicated(["date", "position"]).sum()),
        "duplicate_date_song_id_pairs": int(df.duplicated(["date", "song_id"]).sum()) if "song_id" in df else None,
        "invalid_positions": int((~df["position"].between(1, CHART_SIZE)).sum()),
        "unique_raw_song_artist": df[["song", "artist"]].drop_duplicates().shape[0],
        "unique_song_ids": df["song_id"].nunique() if "song_id" in df else None,
        "zero_popularity_records": int((df["popularity"] == 0).sum()),
        "first_date": df["date"].min().date(),
        "last_date": df["date"].max().date(),
    }
