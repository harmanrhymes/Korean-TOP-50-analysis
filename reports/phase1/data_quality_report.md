# Phase One data quality report

Generated from executed code (`src/run_phase1.py`, Python 3.13, pandas 3.0.5) on 29 Nov 2026.
Every number below is read from `reports/phase1/phase1_facts.json` or the CSVs beside it.

## 1. Verification of the initial inspection

| Claim in brief | Verified result | Status |
|---|---|---|
| 27,800 records, 10 columns | 27,800 x 10, column names match | Confirmed |
| 555 unique dates | 555 | Confirmed |
| 541 unique raw song–artist combinations | 541 (537 after normalisation) | Confirmed |
| 194 unique artist field values | 194 raw (193 after normalisation: "JIN" and "Jin") | Confirmed |
| 18 May 2024 – 27 Nov 2025 | Same; 559 calendar days | Confirmed |
| No nulls | 0 blank cells in every column; 0 parse failures | Confirmed |
| 16 exact duplicates | 16, all on 1 March 2025 | Confirmed |
| 1 March 2025 has 100 records | 100 records = two complete 1–50 rankings | Confirmed |
| Missing 14 Mar, 25 Mar, 11 Jul, 13 Aug 2025 | Exactly those four | Confirmed |
| Popularity 0–100, 95 zeros | 0–100, 95 zeros | Confirmed |
| Album types single/album/compilation | single 17,950, album 9,849, compilation 1 record | Confirmed |
| Metadata inconsistencies | 65 songs change at least one attribute | Confirmed |

## 2. Checks that passed
- Every position is an integer from 1 to 50; every valid date has exactly positions 1–50 once each.
- No song_id appears twice on the same valid date after normalisation.
- is_explicit never changes within a song_id.
- No negative or zero durations.

## 3. Problems found and decisions

**1 March 2025 (two conflicting snapshots).** Raw rows 14350–14399 (block A) and 14400–14449 (block B) are each a full 1–50 chart. They share 48 songs. Only 16 of those pairs are exact duplicates; 28 shared songs sit at different positions and 11 have different popularity scores. Two songs appear only in A ("Please Don't Change", "wherever u r"), both of which charted on 28 Feb and 2 Mar. Two appear only in B ("AK47", "I Like Me Better"), neither of which charted on 28 Feb. Popularity in A is closer to 28 Feb (mean absolute difference 0.06 vs 0.29); B is closer to 2 Mar (0.18 vs 0.40). That pattern is consistent with two captures taken at different times, but it does not prove which is the official chart. **Decision:** quarantine all 100 rows; treat 1 March as an unknown date. Both blocks are saved as sensitivity scenarios. Preview of impact: using block B would create one-day exits for the two A-only songs, and so 2 re-entries that the quarantine approach does not create.

**Missing dates.** The four missing dates plus 1 March give 5 non-valid days out of 559. They are labelled `missing` / `ambiguous` in the calendar and can never count as confirmed absences.

**Identifier normalisation.** Four song_ids merge capitalisation variants: "Standing Next to You (Usher/USHER Remix)", "Don't Look Back in/In Anger - Remastered" (alternating case day to day), "The Astronaut" (JIN/Jin), and "Jealousyvalhalla/JEALOUSYVALHALLA". Without the merge, the Oasis song alone would show false exits and re-entries. Caveat: the Jealousyvalhalla pair also differs in duration (148,186 vs 148,200 ms) and album type (single then album), so it may be two releases of one recording.

**Artist credits change for the same recording (found during Phase Two).** 11 recordings appear under 23 song_ids because the artist field changes while title and duration stay the same, and the two credits never appear on the same day. Examples: "3D (feat. Jack Harlow)" is credited "Jung Kook & Jack Harlow" until 19 Jan 2025 and "Jung Kook" from 20 Jan; "Seven (Explicit Ver.)" at No. 1 is credited "... & BTS" for 17–18 Jul 2024 and then reverts; "Supernova" is credited "aespa & Grimes & Flava D" for 21 Sep 2025 only. A song–artist identifier would turn each of these into a false exit and re-entry. **Decision:** add `recording_id`, linking song_ids that share the title, share at least one artist, differ in duration by at most 2 s and never co-occur. 537 song_ids become 525 recordings. "Somebody" by D.O. and by Jung Kook stay separate (no shared artist, 10 s apart). song_id is kept for sensitivity analysis.

**Zero popularity (95 records).** 55 are a song's first observed day followed by positive scores; 26 are a song's first two days; 11 are songs seen on a single day; 3 are isolated drops between positive values. A Top 50 track with a true score of 0 is implausible, so the raw value is kept and `popularity_for_analysis` is missing for all 95. Zeros are never replaced with averages. This matters for momentum KPIs, which use popularity on entry day.

**Metadata changes.** album_type changes for 27 songs (25 go single → album, 2 album → single), total_tracks for 32, artwork for 65, duration for 6 (mostly small re-encodings; "アイドル" by YOASOBI changes by 1.5 s). This is most likely a single being folded into a later album. **Decision:** daily records keep event-date values; song-level comparisons use a canonical (most frequent) value. For the single-vs-album question, album type at the start of each chart event is the defensible choice, because the same song can be a single in its first spell and an album track when it re-enters.

**Duration.** Median 3.14 min. 38 records (1 song, NewJeans "Get Up", 36 s) are under 1 minute and 11 records (1 song, "Runaway", 9.1 min) are over 7 minutes. Both are real tracks; flagged, not removed.

**Compilation.** One record, one song. Too small for any group comparison; will be reported but not tested.

## 4. Before and after

| Metric | Raw (typed) | Primary (cleaned) |
|---|---|---|
| Records | 27,800 | 27,700 |
| Observed dates | 555 | 554 |
| Dates without exactly 50 rows | 1 | 0 |
| Exact duplicate rows | 16 | 0 |
| Duplicate date–position pairs | 50 | 0 |
| Duplicate date–song pairs | 48 | 0 |
| Unique song_ids | 537 | 537 |
| Unique recordings | — | 525 |
| Zero-popularity records (raw value) | 95 | 95 (all set missing for analysis) |

## 5. Limitations that carry forward
- No track ID: the song_id can wrongly merge two releases with the same title and artist, or split one track whose artist credit is written differently.
- The brief describes popularity as a "popularity score from Atlantic API"; its calculation method is undocumented, so it is treated as a relative 0–100 score, not a stream count.
- No genre field: not every song can be called K-pop (the chart includes Taylor Swift, Oasis, Travis Scott, Lady Gaga & Bruno Mars).
- Chart is truncated at rank 50; nothing is observed while a song is off the chart.
- 74 of 537 songs chart on a single day and 221 on fewer than 7, so many song-level KPIs need a minimum-exposure rule.
