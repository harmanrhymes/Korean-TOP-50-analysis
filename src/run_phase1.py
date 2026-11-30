"""
Run Phase One end to end:  python src/run_phase1.py
(from the project root; works on Windows and Linux because it uses pathlib).

Reads   data/raw/Atlantic_South_Korea.csv   (never modified)
Writes  data/processed/*.csv   and   reports/phase1/*.{csv,md}
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import data_cleaning as dc  # noqa: E402

RAW = ROOT / "data" / "raw" / "Atlantic_South_Korea.csv"
PROC = ROOT / "data" / "processed"
REP = ROOT / "reports" / "phase1"


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    REP.mkdir(parents=True, exist_ok=True)
    log = dc.CleaningLog()
    sha = hashlib.sha256(RAW.read_bytes()).hexdigest()

    # 1. Load as text and validate schema ------------------------------------------------
    raw_text = dc.load_raw(RAW)
    schema = dc.validate_schema(raw_text)
    log.add("load", "Read raw CSV with every column as text; no rows altered",
            len(raw_text), f"SHA-256 {sha} recorded so the input can be re-verified")

    typed, parse_failures = dc.coerce_types(raw_text)
    log.add("parse_types", "Parsed date with explicit DD-MM-YYYY; numerics and booleans explicitly",
            len(parse_failures), "Parse failures are listed, not coerced silently")
    typed = dc.add_identifiers(typed)
    typed = dc.flag_duration(typed)
    before = dc.quality_summary(typed, "raw (typed)")

    # 2. Snapshot integrity ---------------------------------------------------------------
    prof = dc.snapshot_profile(typed)
    bad_dates = prof.loc[~prof["is_valid_snapshot"], "date"].tolist()

    # 3. Over-full dates: split into blocks, compare with neighbours, quarantine -----------
    block_frames, comparisons = [], []
    for d in bad_dates:
        day = dc.split_conflicting_snapshot(typed[typed["date"] == d])
        block_frames.append(day)
        neighbours = {}
        for label, delta in [("previous_day", -1), ("next_day", 1)]:
            nd = d + pd.Timedelta(days=delta)
            if nd in set(prof.loc[prof["is_valid_snapshot"], "date"]):
                neighbours[f"{label} ({nd.date()})"] = typed[typed["date"] == nd]
        cmp_ = dc.compare_blocks(day, neighbours)
        cmp_.insert(0, "ambiguous_date", d.date())
        comparisons.append(cmp_)
    blocks = pd.concat(block_frames) if block_frames else typed.iloc[0:0].assign(snapshot_block="")
    block_cmp = pd.concat(comparisons) if comparisons else pd.DataFrame()

    quarantine = blocks.copy()
    quarantine["quarantine_reason"] = (
        "Date has " + quarantine.groupby("date")["source_row"].transform("size").astype(str)
        + " records forming " + quarantine.groupby("date")["snapshot_block"].transform("nunique").astype(str)
        + " complete 1-50 rankings that disagree; the correct snapshot cannot be established")
    quarantine["is_exact_duplicate_within_date"] = quarantine.drop(
        columns=["source_row", "snapshot_block"]).duplicated(keep=False)
    log.add("quarantine_ambiguous_snapshot",
            f"Quarantined all records on {', '.join(str(d.date()) for d in bad_dates)} from the primary analysis",
            len(quarantine),
            "Keeping either block arbitrarily would invent chart positions; date is treated as unknown, "
            "not as absence. Both blocks are kept as sensitivity scenarios.")

    exact_dups_total = int(typed.drop(columns=["source_row"]).duplicated().sum())
    exact_dups_outside = int(typed[~typed["date"].isin(bad_dates)].drop(columns=["source_row"]).duplicated().sum())
    log.add("exact_duplicates",
            f"{exact_dups_total} exact duplicate rows found; {exact_dups_outside} outside the quarantined date",
            exact_dups_total,
            "All exact duplicates sit inside the quarantined date, so no separate de-duplication was needed"
            if exact_dups_outside == 0 else "Duplicates outside quarantined dates need review")

    primary = typed[~typed["date"].isin(bad_dates)].copy()

    # 4. Identifier normalisation effects --------------------------------------------------
    merges = dc.identifier_merge_report(primary)
    log.add("normalise_identifiers",
            "Built song_id = NFKC + casefold + whitespace-collapsed song || artist",
            int(merges["records"].sum()) if len(merges) else 0,
            f"{merges['song_id'].nunique() if len(merges) else 0} song_ids combine more than one raw spelling "
            "(capitalisation only); version tags such as Remix or English Version are preserved")
    same_day_dupes = int(primary.duplicated(["date", "song_id"]).sum())
    log.add("same_day_song_duplicates", "Checked for one song_id twice on the same valid date",
            same_day_dupes, "Would indicate a merge error or a duplicated listing")

    # 4b. Recordings listed under changing artist credits --------------------------------
    rec_map = dc.build_recording_ids(primary)
    primary = primary.merge(rec_map[["song_id", "recording_id"]], on="song_id", how="left")
    linked = rec_map[rec_map["members_in_recording"] > 1].sort_values(["recording_id", "days"], ascending=[True, False])
    log.add("recording_id",
            "Built recording_id linking song_ids with the same title whose artist credit changed over time",
            int(primary.loc[primary["song_id"] != primary["recording_id"], "song_id"].size),
            f"{linked['recording_id'].nunique()} recordings combine {len(linked)} song_ids "
            "(same title, never on the same date, shared artist, duration within 2 s). "
            "Without this, credit changes such as 'Jung Kook & Jack Harlow' -> 'Jung Kook' create false exits/re-entries. "
            "song_id is kept for sensitivity analysis.")

    # 5. Popularity zeros ------------------------------------------------------------------
    primary = dc.flag_popularity(primary)
    zero_ctx = primary.loc[primary["popularity_zero_flag"], "popularity_zero_context"].value_counts()
    log.add("popularity_zero",
            "Kept raw zeros in popularity; set popularity_for_analysis to missing (not 0, not an average) for every zero",
            int(primary["popularity_for_analysis"].isna().sum()),
            "A Top-50 song scoring 0 is implausible; zero contexts: "
            + "; ".join(f"{k}={v}" for k, v in zero_ctx.items()))

    # 6. Durations, metadata ---------------------------------------------------------------
    dur_flags = primary.groupby("duration_flag")["song_id"].nunique()
    log.add("duration", "Added duration_minutes = duration_ms / 60000; flagged <1 min and >7 min",
            int((primary["duration_flag"] != "ok").sum()),
            "Flags are informational (intros, interludes, long tracks are real); nothing removed. "
            + "; ".join(f"{k}: {v} songs" for k, v in dur_flags.items()))
    meta = dc.metadata_change_report(primary)
    canon = dc.canonical_attributes(primary)
    canon_rec = dc.canonical_attributes(primary, id_col="recording_id")
    log.add("metadata_changes",
            "Kept event-date metadata on every record; added canonical (modal) song-level attributes",
            int(canon["metadata_changed"].sum()),
            "Song-level comparisons use canonical values; record-level analysis uses event-date values")

    # 7. Calendar ------------------------------------------------------------------------
    cal = dc.build_snapshot_calendar(typed, ambiguous_dates=bad_dates)
    log.add("calendar", "Built complete daily calendar with valid / missing / ambiguous status",
            int((cal["snapshot_status"] != "valid").sum()),
            "Missing and ambiguous dates can never count as a confirmed chart absence")

    # 8. Sensitivity scenario tables for the ambiguous date --------------------------------
    scenarios = {}
    for blk in sorted(blocks["snapshot_block"].unique()):
        sc = pd.concat([typed[~typed["date"].isin(bad_dates)], blocks[blocks["snapshot_block"] == blk].drop(columns="snapshot_block")])
        sc = dc.flag_popularity(sc)
        sc = sc.merge(rec_map[["song_id", "recording_id"]], on="song_id", how="left")
        sc["recording_id"] = sc["recording_id"].fillna(sc["song_id"])  # songs only seen in that block
        scenarios[blk] = sc

    after = dc.quality_summary(primary, "primary (cleaned)")

    # ---- write outputs -------------------------------------------------------------------
    keep_cols = ["source_row", "date", "position", "song", "artist", "recording_id", "song_id", "song_key", "artist_key",
                 "popularity", "popularity_for_analysis", "popularity_zero_flag", "popularity_zero_context",
                 "duration_ms", "duration_minutes", "duration_flag", "album_type", "total_tracks",
                 "is_explicit", "album_cover_url"]
    primary[keep_cols].sort_values(["date", "position"]).to_csv(PROC / "chart_daily_clean.csv", index=False)
    for blk, sc in scenarios.items():
        sc[keep_cols].sort_values(["date", "position"]).to_csv(PROC / f"chart_daily_scenario_march1_block{blk}.csv", index=False)
    canon.to_csv(PROC / "song_dimension.csv", index=False)
    canon_rec.to_csv(PROC / "recording_dimension.csv", index=False)
    linked.to_csv(REP / "recording_links.csv", index=False)
    cal.to_csv(PROC / "snapshot_calendar.csv", index=False)
    quarantine.to_csv(REP / "quarantined_records.csv", index=False)
    block_cmp.to_csv(REP / "ambiguous_snapshot_block_comparison.csv", index=False)
    merges.to_csv(REP / "identifier_merges.csv", index=False)
    meta.to_csv(REP / "metadata_changes.csv", index=False)
    parse_failures.to_csv(REP / "parse_failures.csv", index=False)
    prof.to_csv(REP / "snapshot_profile.csv", index=False)
    log.to_frame().to_csv(REP / "cleaning_log.csv", index=False)
    ba = pd.DataFrame([before, after]).set_index("table").T
    ba.to_csv(REP / "before_after_quality.csv")

    # Block membership difference for the ambiguous date
    blk_diff = []
    if len(blocks):
        for d, day in blocks.groupby("date"):
            sets = {b: set(x["song_id"]) for b, x in day.groupby("snapshot_block")}
            keys = sorted(sets)
            for b in keys:
                others = set().union(*[sets[o] for o in keys if o != b])
                for sid in sorted(sets[b] - others):
                    blk_diff.append({"date": d.date(), "only_in_block": b, "song_id": sid})
    blk_diff = pd.DataFrame(blk_diff, columns=["date", "only_in_block", "song_id"])
    # Impact preview: is each block-only song present on the nearest valid dates either side?
    valid_dates = cal.loc[cal["snapshot_status"] == "valid", "date"]
    for i, r in blk_diff.iterrows():
        d = pd.Timestamp(r["date"])
        prev_d, next_d = valid_dates[valid_dates < d].max(), valid_dates[valid_dates > d].min()
        on = lambda day: bool(((primary["date"] == day) & (primary["song_id"] == r["song_id"])).any())
        blk_diff.loc[i, "prev_valid_date"] = prev_d.date()
        blk_diff.loc[i, "present_prev"] = on(prev_d)
        blk_diff.loc[i, "next_valid_date"] = next_d.date()
        blk_diff.loc[i, "present_next"] = on(next_d)
    blk_diff.to_csv(REP / "ambiguous_snapshot_membership_diff.csv", index=False)

    facts = {
        "raw_sha256": sha,
        "schema": schema,
        "before": {k: str(v) for k, v in before.items()},
        "after": {k: str(v) for k, v in after.items()},
        "invalid_snapshot_dates": [str(d.date()) for d in bad_dates],
        "missing_calendar_dates": [str(d.date()) for d in cal.loc[cal["snapshot_status"] == "missing", "date"]],
        "calendar_days": len(cal),
        "valid_snapshot_days": int((cal["snapshot_status"] == "valid").sum()),
        "exact_duplicates_total": exact_dups_total,
        "exact_duplicates_outside_quarantine": exact_dups_outside,
        "same_day_song_id_duplicates_primary": same_day_dupes,
        "recordings": int(primary["recording_id"].nunique()),
        "recordings_with_multiple_credits": int(linked["recording_id"].nunique()),
        "song_ids_linked": int(len(linked)),
        "identifier_merged_song_ids": int(merges["song_id"].nunique()) if len(merges) else 0,
        "album_type_counts_records": primary["album_type"].value_counts().to_dict(),
        "album_type_counts_songs_canonical": canon["canonical_album_type"].value_counts().to_dict(),
        "explicit_counts_records": {str(k): int(v) for k, v in primary["is_explicit"].value_counts().items()},
        "explicit_counts_songs_canonical": {str(k): int(v) for k, v in canon["canonical_is_explicit"].value_counts().items()},
        "zero_popularity_context": zero_ctx.to_dict(),
        "popularity_set_missing_for_analysis": int(primary["popularity_for_analysis"].isna().sum()),
        "songs_with_metadata_change": int(canon["metadata_changed"].sum()),
        "metadata_change_songs_by_attribute": meta.groupby("attribute")["song_id"].nunique().to_dict() if len(meta) else {},
        "duration_flag_records": primary["duration_flag"].value_counts().to_dict(),
        "duration_minutes_describe": primary["duration_minutes"].astype(float).describe().round(3).to_dict(),
        "popularity_describe": primary["popularity"].astype(float).describe().round(3).to_dict(),
        "version_tag_songs": canon["version_tags"].value_counts().to_dict(),
        "unique_artist_field_values": int(primary["artist_key"].nunique()),
    }
    (REP / "phase1_facts.json").write_text(json.dumps(facts, indent=2, default=str), encoding="utf-8")
    print(json.dumps(facts, indent=2, default=str))


if __name__ == "__main__":
    main()
