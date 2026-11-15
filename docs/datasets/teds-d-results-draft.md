# TEDS-D justice-referral outcomes: results draft

**Status:** exploratory descriptive draft. Numbers below are from the dev report queries shared during project review. The detailed source-specific referral view should accompany the primary justice-versus-other-known comparison before this becomes a final report.

## Research question

Among 2024 TEDS-D discharge records with a known referral source, how do recorded discharge reasons and length-of-stay categories differ between records referred through the court/criminal-justice system (including DUI/DWI) and records with other known referral sources?

## Data and unit of analysis

The analysis uses the TEDS-D 2024 Public Use File, DS0001, codebook version 1.0. The analytic unit is a released discharge record, not a unique person. A person may contribute multiple records, including linked service records. The PUF is unweighted, covers records received and processed by SAMHSA for the release, and reflects facilities reporting through state/jurisdiction systems rather than all treatment in the United States. See the [dataset assessment](assessments/teds-d-assessment.md) and [SAMHSA's TEDS-D 2024 codebook](https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf).

## Definitions and analysis

- Justice referral: PSOURCE = 7, which includes court/criminal-justice, DUI/DWI, civil commitment, and related contexts.
- Other known referral: PSOURCE codes 1–6. This is a broad comparator for the primary contrast, not a claim that the six pathways are homogeneous. The [source-specific Gold view](teds-d-referral-outcomes.md) supports separate results by referral code.
- Unknown referral (PSOURCE = -9) is reported in the sample flow but excluded from the justice-versus-other-known comparison.
- Discharge reason is summarized using documented codes 1–7. The completion percentage is REASON = 1 divided by all records in the referral group with a valid reason code.
- Length of stay is summarized using the ordered codebook categories. Codes 1–30 are exact days; codes 31–37 are ranges. They are not converted to exact durations.
- Counts and percentages are unweighted descriptions of this PUF snapshot. No inferential test, population estimate, adjusted model, or causal effect is reported.

## Data reconciliation

| Referral classification | Discharge records |
| --- | ---: |
| Justice referral (PSOURCE = 7) | 278,988 |
| Other known referral (PSOURCE = 1–6) | 882,430 |
| Unknown referral (PSOURCE = -9) | 123,449 |
| **Total** | **1,284,867** |

The total reconciles to the observed Silver record count. All 1,284,867 records had valid documented referral-source and length-of-stay codes in the shared summary output. The records with unknown referral remain visible in the sample flow, not in the two-group contrast.

## Discharge reason

| Referral classification | Records | Valid reason records | Missing/invalid reason records | Treatment completed | Completion among valid reasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Justice referral | 278,988 | 278,988 | 0 | 130,693 | 46.85% |
| Other known referral | 882,430 | 882,430 | 0 | 390,735 | 44.28% |
| Unknown referral (shown for transparency) | 123,449 | 123,449 | 0 | 92,710 | 75.10% |

In this unadjusted two-group summary, coded treatment completion is 2.57 percentage points higher among justice-referred records than among records with other known referral sources. This is a descriptive difference only. The broad comparator combines six distinct pathways; consult the detailed view before interpreting it. The unknown-referral percentage is not part of the primary contrast.

Do not call all non-completion reasons “treatment failure.” The other recorded reasons include dropout, facility termination, transfer, incarceration, death, and other reasons. The seven categories and outcome-specific denominators should be shown in the full report.

## Length of stay

The verified summary reported valid LOS codes for all records. The report should present the full ordered category distribution and valid-outcome denominator by referral group, using the LOS codes as documented. Numeric comparisons of exact days should be limited to codes 1–30; interval codes 31–37 must remain ordered ranges. The detailed distribution and source-specific tables should be refreshed from the current Gold views before publication.

## Interpretation and limitations

This project describes administrative discharge records, not individual people. It cannot determine whether referral source caused a discharge reason or length of stay. Justice referral code 7 is broader than arrest, incarceration, probation, or coercion alone. TEDS coverage depends on state and provider reporting and is not a census of all treatment or treatment need. The data are unweighted; the percentages are not national population estimates. Demographic, clinical, service-setting, and jurisdictional differences may confound group comparisons. No adjusted model should be added until an estimand and causal diagram are reviewed.

## Mentor questions

1. Is the distinction between justice referral (PSOURCE = 7) and the six other known referral sources clinically and theoretically useful, or should the primary question center on specific referral pathways?
2. Should the primary outcome be the full seven-category discharge reason, with completion presented only as a secondary descriptive contrast?
3. Which admission-time covariates would be defensible for stratified descriptions, and which should be excluded or treated cautiously because of measurement timing or missingness?
4. Would an ordinal LOS model be appropriate given exact-day values for codes 1–30 and interval categories for codes 31–37, or should the analysis remain categorical?
5. What additional sensitivity checks or disclosure safeguards would be expected before presenting source-specific or subgroup estimates?

Before finalizing, refresh the detailed source-specific referral and LOS query outputs from the selected source_release and source_sha256, paste the exact n/denominators into this draft, and have the methods/claims reviewed. Do not generalize beyond the selected TEDS-D PUF.
