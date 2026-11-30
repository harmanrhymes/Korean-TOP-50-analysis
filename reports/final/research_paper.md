# Repeated Momentum on the South Korea Top 50: Chart Re-Entry, Comeback Momentum and a Fandom-Intensity Proxy

**Harmandeep Singh**
Industry analytics project for Atlantic Recording Corporation, Unified Mentor
Dataset: Atlantic_South_Korea.csv (daily Top 50 playlist snapshots, 18 May 2024 – 27 November 2025)

---

## Abstract
The brief for this project describes South Korea's music market as one in which success comes from repeated momentum bursts rather than longevity alone. This study tests that view on 27,800 daily Top 50 playlist records covering 559 calendar days. A reproducible pipeline validated the data. It quarantined one date that contained two conflicting charts, kept four missing dates as unknown rather than treating them as exits, and linked 11 recordings whose artist credits changed partway through. Chart spells, exits and re-entries were then detected with a rule that only a valid snapshot can confirm an absence. The pipeline found 868 confirmed re-entries across 226 of 525 recordings. Most were not comebacks. Two-thirds (584) were songs flickering around the rank-50 cut-off within a week, and only 0.8% of re-entry spells reached the Top 10, compared with 19.6% of first-observed entries. Retention was shorter after a re-entry (Kaplan–Meier median 2 vs 5 days), but this difference disappeared once entry rank was controlled. No difference in comeback momentum was found between singles and album tracks (Album Comeback Advantage Index 103.7, 95% CI 98.1–109.4). Album size, duration and explicit content showed weak or fragile associations. The proposed Fandom Intensity Proxy combines two behaviours that are negatively related (recurrence and surge, Spearman ρ = −0.73), so it is better read as two dimensions than as one score. The data support a narrower conclusion than the brief: long-gap returns are rare but can be large (for example, DAY6 "HAPPY" returned after 160 days and reached No. 4), while most "re-entries" reflect how a 50-slot playlist cut-off works.

**Keywords:** K-pop, chart re-entry, comeback momentum, survival analysis, playlist analytics, fandom proxy, censoring

## 1. Introduction
Daily playlist charts are among the most visible signals of music demand. In South Korea, industry commentary commonly links chart movement to organised fan activity, promotional cycles and event-driven spikes. Atlantic Recording Corporation has a daily Top 50 dataset but no systematic view of which songs return to the chart, how strong those returns are, and whether release format or content relates to comeback strength. This paper builds that view and tests how far it can be pushed.

## 2. Industry background
K-pop's international growth has been described as unusually concentrated in highly engaged listeners. Using Last.fm listening data from 2005 to 2019, Nakamura et al. (2025) report that the top 10% of users account for about 90% of K-pop plays, a higher concentration than in comparable genres. Zhang and Negus (2020) describe "data fandom" in East Asian idol industries, where fans act deliberately to influence charts and social-media metrics. Survey work links fandom activities to listening intention and loyalty (Choi, 2024). These studies motivate the hypothesis that fan behaviour leaves traces in chart data. None of them shows that a given chart movement was caused by fans.

*[Reference to be added and verified: IFPI Global Music Report 2025, for market size and South Korea's market rank. It was not verified during this project and no figure from it is used.]*

## 3. Problem statement
Atlantic lacks evidence on (1) which songs re-enter the chart, (2) how comeback momentum differs from first-entry momentum, (3) how long momentum lasts, (4) whether singles or album tracks come back more strongly, and (5) how explicit content behaves. Without this, global release and promotion strategies may misread local chart dynamics.

## 4. Research objectives
1. Build a validated, reproducible daily chart timeline that separates confirmed absences from missing data.
2. Detect chart spells, exits and re-entries with censoring and uncertainty handled explicitly.
3. Define and compute six KPIs (re-entry frequency, Momentum Spike Score, post-comeback retention, rank recovery speed, Album Comeback Advantage Index, Fandom Intensity Proxy).
4. Test associations between content attributes and momentum or retention, accounting for repeated observations.
5. Translate verified findings into recommendations with stated evidence strength.

## 5. Research questions and hypotheses
RQ1–RQ10 follow the business questions in the brief. The formal null hypotheses are:
H1, re-entry momentum does not differ between album tracks and singles. H2, retention does not differ between first-observed entries and re-entries. H3, album size is unrelated to momentum. H4, duration is unrelated to momentum. H5, explicit and clean recordings do not differ in momentum. H6, re-entry frequency is unrelated to rank recovery speed.

## 6. Literature review
Three strands inform the design. First, studies of K-pop listening and fandom (Choi, 2024; Nakamura et al., 2025; Zhang & Negus, 2020) suggest concentrated, organised engagement. They justify looking for recurrence and surge patterns, and they also warn that chart metrics can be targeted deliberately. Second, the time a song stays on a chart is a duration with incomplete observation: some runs began before the data window and some are still running at its end. Kaplan and Meier (1958) provide the standard non-parametric estimator for such right-censored durations. Third, playlist popularity scores are platform-specific constructs. The brief describes the popularity field as a "popularity score from Atlantic API" without documenting its method, so it is treated here as a relative score and not as a stream count.

*[Gap to fill before submission: a peer-reviewed study of chart re-entry or chart survival in music, and official documentation of the popularity score. Neither was verified during this project.]*

## 7. Dataset description
The CSV holds 27,800 rows and 10 columns: date, position (1–50), song, artist, popularity (0–100), duration_ms, album_type, total_tracks, is_explicit and album_cover_url. It covers 555 observed dates between 18 May 2024 and 27 November 2025 (559 calendar days), with 541 raw song–artist pairs and 194 artist field values. There are no blank cells. All figures from the brief's initial inspection were reproduced exactly (reports/phase1/data_quality_report.md).

## 8. Data preprocessing methodology
- **Explicit date parsing** (DD-MM-YYYY), with typed columns and a parse-failure log (no failures).
- **1 March 2025** has 100 rows forming two complete 1–50 rankings. They share 48 songs, but only 16 rows are identical; 28 songs sit at different positions. Neither block could be confirmed as the official chart, so the date was quarantined and treated as unknown, and both blocks were kept as sensitivity scenarios.
- **Calendar.** Of 559 days, 554 are valid snapshots; 4 are missing and 1 is quarantined. Only valid days can confirm a chart absence.
- **Identifiers.** Titles and artists were normalised with Unicode NFKC, case folding and whitespace collapsing, keeping version tags (Remix, English Version, Instrumental and so on). This merged 4 capitalisation variants (537 song IDs). A recording ID then linked song IDs with the same title that never appear on the same day, share an artist, and differ in duration by 2 seconds or less. This covered 11 recordings whose credit changed, for example "3D" credited to "Jung Kook & Jack Harlow" up to 19 January 2025 and to "Jung Kook" afterwards. The result is 525 recordings.
- **Popularity.** All 95 zero scores were kept in the raw data and set to missing for analysis. 92 of them fall on a song's first one or two observed days, which is consistent with a score not yet computed. They were never averaged or imputed.
- **Metadata.** Album type changes for 27 songs, 25 of them from single to album. Event-level analysis therefore uses the value at each event's start, and song-level analysis uses the most frequent value.

## 9. Exploratory data analysis
The median recording charts on 11 valid days. 70 appear once, while "Like Crazy" (Jimin) is present on 553 of 554 valid days. Positions are concentrated: Lim Young Woong holds 17.3% of all chart positions, Jimin 15.7%, and the top five artist fields 55.4%. Only 9 recordings reached No. 1. Popularity relates only moderately to rank (within-day Spearman ρ = −0.30) and is flat from rank 20 to 50, so the two were treated as separate signals. A median of 2 songs enter per day, with bursts on album-release days (18 entries on 5 July 2024, 15 by Beenzino). Singles are 65% of chart records but 56% of recordings, which shows how record-level shares over-weight long-charting songs.

## 10. KPI development
The full dictionary is in reports/phase4/kpi_dictionary.md. Composite scores use percentile ranks (0–100) rather than min–max scaling, so that one extreme value cannot compress the rest. Undefined values stay missing. Three weaknesses of the brief's formulas were found and reported rather than hidden:
1. Rank improvement and recovery speed are nearly the same signal (ρ = 0.976), so rank effectively carries 60% of the Momentum Spike Score.
2. 57.6% of events peak on their entry day, which creates a floor at 30.6.
3. The two main fandom-proxy components are negatively related (ρ = −0.73).
Weight sensitivity: equal weights barely change the momentum ranking (ρ = 0.997), while dropping popularity changes half of the top 20.

## 11. Chart re-entry and momentum analysis
There are 1,393 chart spells: 50 left-censored starts, 475 first-observed entries and 868 confirmed re-entries. 50 spells are right-censored and 177 events carry an uncertainty flag. The median gap before a re-entry is 2 days, and 320 re-entries follow a single day off the chart. 89% of songs that later re-entered had left from ranks 41–50. The median re-entry rank is 48, against 36 for first-observed entries. A naive method that counts every calendar gap as an exit would add 234 false re-entries (+27%). The defensible alternatives (strict song ID, either 1 March block, splitting Jealousyvalhalla) change the total by at most 7.

In the aligned event study, first-observed entries move from a median rank of 36 on day 0 to 17 on day 14, and their popularity rises from 65 to 80. Re-entries move from 48 to 40 with flat popularity (about 75). These curves describe survivors only: 202 of 475 first entries and 183 of 868 re-entries are still charting on day 7. Kaplan–Meier median retention is 5 days for first-observed entries and 2 days for both short-gap and long-gap re-entries. 23% of first entries but 7% of re-entries remain after 30 days.

The comeback pattern the brief describes is real but rare. 163 re-entries follow a gap of more than 7 days. The strongest examples are DAY6 "HAPPY" (160 days off, No. 42 to No. 4, 91 days), Agust D "People Pt.2" (24 days off, peak 14, 126 days) and Taylor Swift "Cruel Summer" (63 days off, 115 days). Holiday songs returned in December 2024. By a transparent success rule (at least 7 days retained and a peak at or above No. 28, the median first-entry peak), 7.1% of re-entries succeed. Using a Top 10 peak instead, 0.7% succeed.

## 12. Statistical findings
Tests use one value per recording, correlations use artist-clustered bootstrap intervals, and regressions use artist-clustered standard errors. p-values are Holm-adjusted.

| Hypothesis | Result | Holm p | Robust? |
|---|---|---|---|
| H1 album vs single re-entry momentum | medians 46.3 vs 43.6; CI for difference −2.0 to +7.6 | 0.36 | Yes (null in all 8 scenarios) |
| H2 retention first vs re-entry | paired medians 10.5 vs 2 days (188 recordings) | < 0.001 | Yes |
| H3 album size vs momentum | ρ = −0.13 | 0.016 | No (not significant with a 3-day window) |
| H4 duration vs momentum | ρ = −0.08 | 0.13 | Borderline |
| H5 explicit vs clean | rank-biserial −0.17 | 0.047 | No (disappears under 2 variants) |
| H6 re-entry frequency vs recovery speed | ρ = −0.31 | < 0.001 | Yes |

In regression, entering one place lower is associated with about 6% shorter retention. Once entry rank is in the model, being a re-entry has no separate effect on retention (p = 0.58). Re-entry status is still associated with 12.7 points lower momentum (95% CI −16.2 to −9.3), and this comes from popularity gain: among events with complete 7-day windows, first entries gain a mean of 10.0 popularity points against 0.5 for re-entries.

## 13. Fandom intensity proxy analysis
272 of 525 recordings meet the eligibility rule (at least 7 chart days and at least 1 confirmed exit). Scores range from 19.3 to 91.8. The top of the ranking is dominated by new releases with a single re-entry and a sharp popularity ramp, such as Jin "I will come to you" and MEOVV "MEOW". Recordings that return most often score low on spike sharpness. The ranking is unstable: equal weights keep 14 of the top 20, and counting only long-gap re-entries keeps 4. Two separate dimensions are more honest. Recurrence describes catalogue that keeps returning (NewJeans' 2022–2023 catalogue, Lim Young Woong). Surge describes sharp launches. Neither dimension measures fans.

## 14. Results and discussion
The brief's premise of "repeated momentum bursts" holds in a weak form. Many songs return, but most returns are oscillations at the edge of a fixed-size chart and not renewed surges. That is a property of the measurement as much as of the market. Any 50-slot list will show songs near rank 50 flickering in and out. The sustained core is more striking than the comebacks: 134 recordings with a run of at least 45 days hold 82% of all chart days. Attribute effects are small and entangled with artist and release type. Explicit content in this chart is mainly hip-hop album drops, so an explicit "effect" cannot be separated from genre.

## 15. Business implications
Comeback reporting should separate long-gap returns from boundary flicker; otherwise re-entry counts overstate reactivation. Entry position matters more than whether a release is new or returning, so promotion that lifts the entry position may matter more than promotion that extends the tail. That inference is associational and would need testing. Release format (single or album track) shows no detectable difference in comeback strength.

## 16. Recommendations
See the dashboard page "Business Recommendations" for the evidence table. In summary:
1. Track comebacks as long-gap returns. *Strong evidence.*
2. Concentrate support on the release or return day. *Moderate evidence.*
3. Target entry position. *Moderate evidence.*
4. Choose format on other grounds, since comeback strength does not differ. *Strong evidence.*
5. Back one or two focus tracks in full-album drops. *Moderate evidence.*
6. Monitor dormant catalogue and seasonal windows. *Weak evidence, case-based.*
7. Treat the fandom proxy as a research shortlist, not a ranking. *Weak evidence.*
8. Invest in track IDs, stream counts, release calendars and ranks beyond 50. *Strong evidence of need.*

## 17. Research limitations
- One playlist and 18 months of data, from a single market.
- No track ID, so recordings had to be linked by rule.
- The popularity method is undocumented.
- No genre field, so not every song can be called K-pop.
- Nothing is observed below rank 50.
- No release, promotion or event dates, so "comeback" cannot be linked to a campaign.
- One quarantined date and four missing dates.
- Composite weights are assumptions.
- All results are observational.

## 18. Future research
- Link the chart data to release and promotion calendars to test event effects.
- Add stream counts and ranks beyond 50 to remove truncation.
- Add genre metadata.
- Validate the fandom proxy against independent fan-activity data.
- Model chart survival with covariates (for example, Cox models) once more data is available.
- Use several years of data to test whether seasonality repeats.

## 19. Conclusion
A careful treatment of missing data, conflicting snapshots and credit changes changes the picture materially. A naive analysis would report hundreds more re-entries and read them as fandom reactivation. The validated analysis finds that most re-entries are cut-off flicker, real comebacks are rare but identifiable, release format does not change comeback strength, and the fandom proxy as specified combines two opposing behaviours. These are useful, defensible insights, provided they are presented as chart-pattern evidence rather than as measurements of fans.

## References
Choi, H.-j. (2024). Do K-pop consumers' fandom activities affect their happiness, listening intention, and loyalty? *Behavioral Sciences, 14*(12), Article 1136. https://doi.org/10.3390/bs14121136

Kaplan, E. L., & Meier, P. (1958). Nonparametric estimation from incomplete observations. *Journal of the American Statistical Association, 53*(282), 457–481. https://doi.org/10.1080/01621459.1958.10501452 *(DOI verified; volume, issue and pages from the standard citation and should be checked against the publisher page.)*

Nakamura, R., Nishimoto, K., Sakata, I., & Asatani, K. (2025). *Unveiling the listener structure underlying K-pop's global success: A large-scale listening data analysis* [Preprint]. arXiv. https://arxiv.org/abs/2509.06606

Zhang, Q., & Negus, K. (2020). East Asian pop music idol production and the emergence of data fandom in China. *International Journal of Cultural Studies, 23*(4), 493–511. https://doi.org/10.1177/1367877920904064

*Still to add and verify: IFPI Global Music Report 2025; documentation of the popularity score; a peer-reviewed chart-survival study.*

## Appendices
- A. Data quality report: reports/phase1/data_quality_report.md
- B. Data dictionary: reports/phase1/data_dictionary.md
- C. Re-entry algorithm and synthetic tests: reports/phase3/phase3_reentry_report.md, tests/test_chart_events.py
- D. KPI dictionary: reports/phase4/kpi_dictionary.md
- E. Momentum and segments: reports/phase5/phase5_momentum_report.md
- F. Statistical tests and sensitivity: reports/phase6/phase6_statistics_report.md
- G. Every number above: reports/phase*/phase*_facts.json
