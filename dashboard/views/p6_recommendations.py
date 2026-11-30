import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data as D  # noqa: E402

d = D.load_all()
st.title("Business Recommendations")
st.write("Each recommendation links to the verified finding behind it. Evidence strength reflects the analysis, not "
         "industry convention: **strong** = robust across sensitivity checks, **moderate** = consistent association, "
         "**weak** = case examples or fragile results. None of these findings are causal.")
D.scope_note("history")
f3, f4, f6 = D.load_json("phase3/phase3_facts.json"), D.load_json("phase4/phase4_facts.json"), D.load_json("phase6/phase6_facts.json")
if not (f3 and f4 and f6):
    st.warning("Run the analysis pipeline first."); st.stop()
acai = f4["album_comeback_advantage_index"]["all_reentries"]
reg = f6["regression_log_retention"]["coefficients"]
rows = [
    ("Analytics & reporting", "Track comebacks as long-gap returns (> 7 days off chart) and report boundary flicker separately.",
     f"{f3['boundary_flicker_reentries']} of 868 re-entries are short-gap returns at ranks 41–50; the median gap is 2 days.", "High", "Strong"),
    ("Promotional timing", "Concentrate promotion on the release or return day and the first 48 hours.",
     "The median entry peaks on its first day; re-entries keep a median of 2 days on chart.", "High", "Moderate"),
    ("Promotional timing", "Aim for a higher entry position rather than a longer tail: entry rank, not 'being a comeback', drives retention.",
     f"Each place lower at entry is linked to about {100*(1-pow(2.718281828,reg['entry_rank']['coef'])):.0f}% shorter retention; the re-entry effect vanishes once entry rank is controlled (p = {reg['is_reentry']['p_value']:.2f}).", "High", "Moderate"),
    ("Release strategy", "Choose single vs album format on other grounds; comeback strength does not differ.",
     f"Album Comeback Advantage Index {acai['index']} (95% CI {acai['ci95'][0]}–{acai['ci95'][1]}); H1 not rejected in all 8 scenarios.", "Medium", "Strong"),
    ("Release strategy", "For full-album drops, expect a burst of short stays and back one or two focus tracks.",
     "Largest daily turnover = album drops (18 entries on 5 Jul 2024, 15 by one artist); larger releases link to shorter stays (ρ = −0.21).", "Medium", "Moderate"),
    ("Catalogue marketing", "Monitor dormant catalogue: long-gap returns can become major runs.",
     "DAY6 'HAPPY' returned after 160 days and reached No. 4 for 91 days; NewJeans 'Ditto', 'Hype Boy', 'OMG' each returned 6 times after > 7 days.", "Medium", "Weak"),
    ("Catalogue marketing", "Plan seasonal catalogue pushes ahead of December.",
     "Mariah Carey, Wham!, Sia and Jimin holiday tracks re-entered in Dec 2024 (one season observed).", "Low", "Weak"),
    ("Artist prioritisation", "Protect the sustained core: about a quarter of songs hold most chart positions.",
     "134 'sustained' songs (longest spell ≥ 45 days) account for 82% of all chart days.", "High", "Strong"),
    ("Audience engagement", "Use the fandom proxy as a shortlist for deeper research, not as a fandom ranking.",
     "Its recurrence and surge components correlate at −0.73; the long-gap variant keeps only 4 of the top 20.", "Medium", "Weak"),
    ("Content", "Do not change explicit-content strategy on this data.",
     "Explicit songs show shorter stays, but they are mostly hip-hop album drops, and the effect disappears under two sensitivity checks.", "Low", "Weak"),
    ("Data investment", "Add track IDs, stream counts, release and promotion calendars, and ranks beyond 50.",
     "No track ID (11 credit changes found), popularity calculation undocumented, nothing observed below rank 50.", "High", "Strong"),
]
t = pd.DataFrame(rows, columns=["Area", "Recommendation", "Supporting evidence", "Expected impact", "Evidence strength"])
area = st.multiselect("Area", t["Area"].unique(), default=list(t["Area"].unique()))
strength = st.multiselect("Evidence strength", ["Strong", "Moderate", "Weak"], default=["Strong", "Moderate", "Weak"])
v = t[t["Area"].isin(area) & t["Evidence strength"].isin(strength)]
if v.empty:
    D.empty_state("No recommendations match.")
else:
    st.dataframe(v, hide_index=True, width="stretch", height=min(80 + 75 * len(v), 900))
D.download(v, "recommendations.csv")
