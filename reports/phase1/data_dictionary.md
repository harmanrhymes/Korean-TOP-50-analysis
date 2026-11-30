# Data dictionary (Phase One outputs)

All tables are produced by `python src/run_phase1.py` from `data/raw/Atlantic_South_Korea.csv`
(SHA-256 `3d131d568c37fab12e85a5e9d919b754e809ced1a855e5e0fc48089b9cf69fc4`). The raw file is never edited.

## data/processed/chart_daily_clean.csv — primary analysis table (27,700 rows, one per song per valid date)

| Column | Type | Meaning | Notes |
|---|---|---|---|
| source_row | int | 0-based row number in the raw CSV (header excluded) | Links every record back to the raw file |
| date | date | Playlist snapshot date | Parsed with explicit DD-MM-YYYY |
| position | int 1–50 | Playlist rank; 1 is best | Lower number = better rank |
| song | text | Song title exactly as in raw | Display only |
| artist | text | Artist field exactly as in raw | Can hold several artists joined by " & " |
| recording_id | text | One id per recording, linking song_ids whose artist credit changed over time | Primary id for chart events (Phase 3+) |
| song_id | text | `song_key || artist_key` | Strict identifier; kept for sensitivity analysis |
| song_key / artist_key | text | NFKC-normalised, case-folded, whitespace-collapsed title / artist | Version tags kept |
| popularity | int 0–100 | Popularity score from Atlantic API (per project brief), raw | Not a stream count; calculation method undocumented |
| popularity_for_analysis | float | `popularity`, with zeros set to missing | Zeros are not imputed |
| popularity_zero_flag | bool | Raw popularity was 0 | 95 records |
| popularity_zero_context | text | Where the zero sits in the song's own history | e.g. first_observation_then_positive |
| duration_ms | int | Track length in milliseconds, as of that date | Event-date value |
| duration_minutes | float | duration_ms / 60000 | |
| duration_flag | text | ok / under_1_minute / over_7_minutes | Informational, nothing removed |
| album_type | text | single / album / compilation, as of that date | Can change over a song's life |
| total_tracks | int | Tracks on the associated release, as of that date | Changes when a single is folded into an album |
| is_explicit | bool | Explicit content indicator | Never changes within a song_id here |
| album_cover_url | text | Artwork URL as of that date | Changes for 65 songs |

## data/processed/chart_daily_scenario_march1_blockA.csv / blockB.csv
Same columns as the primary table, plus 1 March 2025 restored using only block A (raw rows 14350–14399)
or only block B (raw rows 14400–14449). Used only for sensitivity analysis.

## data/processed/snapshot_calendar.csv — one row per calendar day (559 rows)

| Column | Meaning |
|---|---|
| date | Calendar date, 18 May 2024 – 27 Nov 2025 |
| records_in_raw | Raw rows on that date (0, 50 or 100) |
| snapshot_status | valid / missing / ambiguous |
| absence_is_confirmable | True only for valid snapshots: only then can "not on chart" be confirmed |

## data/processed/song_dimension.csv — one row per song_id (537 rows)

| Column | Meaning |
|---|---|
| song_display / artist_display | Most recently observed raw spelling |
| raw_spellings | Number of raw song/artist spellings merged into this id |
| version_tags | Detected version markers (remix, instrumental, english_version, ...) |
| observed_days | Distinct valid dates on chart |
| first_observed_date / last_observed_date | First and last valid date seen (not release or debut dates) |
| canonical_* | Most frequent value across the song's chart days; ties go to the most recent value |
| n_distinct_* | How many different values the attribute took |
| metadata_changed | Any attribute (incl. artwork) changed |

## data/processed/recording_dimension.csv — one row per recording_id (525 rows)
Same columns as song_dimension, keyed by recording_id, plus `artist_credits` (number of artist credits seen).

## reports/phase1/
| File | Content |
|---|---|
| cleaning_log.csv | Ordered list of every cleaning decision, rows affected, rationale |
| quarantined_records.csv | The 100 records of 1 March 2025 with block label and reason |
| ambiguous_snapshot_block_comparison.csv | Each block vs 28 Feb and 2 Mar 2025 |
| ambiguous_snapshot_membership_diff.csv | Songs in only one block, and whether they charted the day before/after |
| identifier_merges.csv | Raw spellings merged by normalisation |
| recording_links.csv | song_ids linked into one recording_id (artist-credit changes) |
| metadata_changes.csv | Every attribute change per song, with value date ranges |
| snapshot_profile.csv | Per-date integrity checks |
| before_after_quality.csv | Headline quality metrics before vs after cleaning |
| parse_failures.csv | Values that failed type parsing (empty: none) |
| phase1_facts.json | Machine-readable numbers quoted in the reports |
