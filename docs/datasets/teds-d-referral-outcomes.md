# TEDS-D referral outcome summaries

This issue adds three Gold views for report-ready descriptive summaries:

- `workspace.gold_dev.teds_d_referral_outcomes` (production: `workspace.gold.teds_d_referral_outcomes`) is the primary long-form comparison. Its grain is one source snapshot, comparison group, outcome, and valid outcome code. It compares justice referral (`PSOURCE = 7`) with other known referral sources (`PSOURCE = 1–6`).
- `workspace.gold_dev.teds_d_referral_source_outcomes` (production: `workspace.gold.teds_d_referral_source_outcomes`) is the detailed long-form view. Its grain is one source snapshot, individual known `PSOURCE` code, outcome, and valid outcome code. It includes the readable source label, so the six non-justice sources can be examined separately from one another.
- `workspace.gold_dev.teds_d_referral_denominators` (production: `workspace.gold.teds_d_referral_denominators`) is an audit summary. Its grain is one source snapshot and referral group. It shows total records, usable/missing outcome counts, and the descriptive completion percentage. It includes unknown/invalid referral groups so exclusions are visible.

The primary comparison intentionally treats codes 1–6 as a broad comparator for the justice-referral question; this does not imply that those referral pathways are interchangeable. Use the detailed view to examine individual known source codes. Both outcome views exclude unknown and invalid referral codes; the denominator view reports them separately. All views retain `source_release` and `source_sha256`; always select the intended snapshot.

## Outcome definitions and denominators

- Each row in the source is a discharge record, not a unique person. Counts are records.
- The discharge-reason distribution includes valid `REASON` codes 1–7. Each percentage is the category count divided by all records in that group/source code with a valid `REASON` code. `REASON = 1` is the numerator for the secondary completion proportion. Other reasons are not labeled treatment failure; they include transfers, incarceration, death, and other discontinuation reasons.
- The LOS distribution includes valid `LOS` codes 1–37. Each percentage is the category count divided by all records in that group/source code with a valid LOS code. Codes 1–30 are exact days; 31–37 are ordered intervals, not exact durations.
- Unknown or invalid outcome values do not enter the corresponding valid-outcome denominator. The views count them separately. The source quality rules should prevent invalid codes from reaching Silver; the summary still classifies anything outside the documented domain as missing/invalid.
- Counts and percentages are unweighted descriptions of the selected TEDS-D PUF snapshot. The PUF codebook states that its values are unweighted; no survey weights or design-based confidence intervals are applied. These are not population prevalence estimates or causal effects.

## Small groups and interpretation

For this shared reporting layer, cells with 1–10 records are suppressed. In each outcomes view, if any valid or missing/invalid category within a group/source/outcome distribution has 1–10 records, all counts and percentages for that distribution are suppressed, preventing a rare category from being recovered by subtraction. The denominator view suppresses all counts and percentages if the group or any displayed outcome-availability/completion count is 1–10. This is a project reporting rule, not a SAMHSA-prescribed threshold. The views avoid demographic or geographic cross-tabulations; add subgroup analyses only with a prespecified rationale, adequate cell sizes, and complementary suppression where totals could reveal hidden values.

Do not interpret `PSOURCE = 7` as incarceration, probation, or coercion alone: it includes criminal-justice, court, DUI/DWI, civil commitment, and related referral pathways. The summaries cannot establish that referral source caused an outcome, diagnose an individual, assess treatment quality, or represent all people needing/receiving care. Source-specific percentages are unadjusted descriptions; source groups may differ in many ways beyond referral pathway.

## Example queries

Main discharge-reason distribution by comparison group:

```sql
SELECT source_release, source_sha256, comparison_group,
       outcome_category, outcome_record_count,
       valid_outcome_denominator, percent_of_valid_outcomes,
       missing_or_invalid_outcome_count, reporting_status
FROM workspace.gold_dev.teds_d_referral_outcomes
WHERE outcome_variable = 'REASON'
  AND source_sha256 = '<selected checksum>'
ORDER BY comparison_group, outcome_code;
```

Detailed discharge-reason distribution by each referral source:

```sql
SELECT referral_source_code, referral_source, outcome_category,
       outcome_record_count, valid_outcome_denominator,
       percent_of_valid_outcomes, reporting_status
FROM workspace.gold_dev.teds_d_referral_source_outcomes
WHERE outcome_variable = 'REASON'
  AND source_sha256 = '<selected checksum>'
ORDER BY referral_source_code, outcome_code;
```

Detailed LOS distribution by each referral source:

```sql
SELECT referral_source_code, referral_source, outcome_category,
       outcome_record_count, valid_outcome_denominator,
       percent_of_valid_outcomes, reporting_status
FROM workspace.gold_dev.teds_d_referral_source_outcomes
WHERE outcome_variable = 'LOS'
  AND source_sha256 = '<selected checksum>'
ORDER BY referral_source_code, outcome_code;
```

Outcome availability and completion proportion:

```sql
SELECT comparison_group, records_in_group, valid_reason_records,
       missing_or_invalid_reason_records, treatment_completed_records,
       treatment_completion_percent, valid_los_records,
       missing_or_invalid_los_records, reporting_status
FROM workspace.gold_dev.teds_d_referral_denominators
WHERE source_sha256 = '<selected checksum>'
ORDER BY comparison_group;
```

Deploy with the existing DDL deployment workflow. Validate the created Gold views in dev before promoting them to production.

Reference: [SAMHSA TEDS-D 2024 PUF codebook](https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf), including code definitions, record frequencies, and the note that published frequencies are unweighted.
