# TEDS-D research methods

**Question:** Among 2024 discharge records with known referral sources, how do discharge reasons and length-of-stay categories differ between justice referrals and other known referrals?

Use the 2024 DS0001 PUF, originally 1,284,867 records. A row is a discharge event, not a unique person or longitudinal patient. The file is unweighted and reflects state/provider reporting, not all U.S. treatment or treatment need. Original geography includes 46 states, DC, and Puerto Rico; NC, SC, WA, and WV have no records in this snapshot. Coverage differs across jurisdictions; avoid state rankings.

| Measure | Definition |
| --- | --- |
| Justice referral | PSOURCE=7; includes court/criminal justice, DUI/DWI, civil commitment and related contexts |
| Other known referral | PSOURCE=1–6; examine each pathway separately too |
| Unknown referral | PSOURCE=-9; show in flow counts, exclude from primary contrast |
| Discharge reason | REASON=1–7; present all categories |
| Completion | REASON=1 / records with valid REASON within group |
| LOS | 1–30 exact days; 31–37 intervals: 31–45, 46–60, 61–90, 91–120, 121–180, 181–365, >365 |

Report counts, outcome-specific denominators, missingness, and categorical distributions. Keep interval LOS categories intact. Non-completion includes transfer, incarceration, and death; do not call it treatment failure. DETCRIM applies only to justice referrals. The [variable map](../teds-d-variable-map.csv) records candidate fields and timing.

Results are descriptive associations. Selection, repeated events, coarsened/swapped public-use values, missingness, measurement differences, and clinical/service/jurisdiction confounding limit interpretation. PSOURCE=7 does not isolate coercion or incarceration. No national prevalence, person-level effects, or causal claims are supported. Define an estimand and causal diagram before adjustment; review subgroup cell sizes and reporting suppression.

Original v1.0 reconciliation targets: 278,988 justice referrals, 123,449 unknown referrals, 614,138 completions, and 218,164 transfers. Refresh totals for revised bytes; do not treat historical counts as validation requirements for every revision.

Sources: [SAMHSA codebook v1.0](https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf) and [TEDS files](https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles).

## Mentor feedback questions

1. Is justice versus other known referral clinically meaningful, or should individual referral pathways be primary?
2. Should all seven discharge reasons be primary, with completion only a secondary summary?
3. Which admission-time variables and service settings are appropriate for descriptive stratification, given timing and missingness?
4. Should mixed exact-day/interval LOS remain categorical, and what would justify an ordinal model?
5. What sensitivity checks and small-cell safeguards are needed before sharing subgroup results?
