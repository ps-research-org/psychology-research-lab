# Reporting views

Dev uses `workspace.gold_dev` and `workspace.silver_dev`; prod uses `workspace.gold` and `workspace.silver`. Always select `source_release` and `source_sha256` to avoid combining revisions.

| View | Grain and use |
| --- | --- |
| silver.teds_d_labeled | One discharge; source codes with descriptive aliases and four demographic labels |
| gold.teds_d_readable | One discharge; published labels replace categorical codes; case_id/year remain numeric |
| gold.teds_d_substance_profile | Three admission substance slots per discharge, with release-matched substance labels |
| gold.teds_d_referral_outcomes | Snapshot/group/outcome/code; justice vs other known referrals |
| gold.teds_d_referral_source_outcomes | Snapshot/referral source/outcome/code; each known pathway separately |
| gold.teds_d_referral_denominators | Snapshot/referral group; flow, missingness, and completion denominators |

The readable view omits CBSA2020 and detailed substance fields. `substances_used` combines distinct known admission/discharge substances, omitting None, -9, null, and unmapped values. NULL does not establish no use; slot, timing, and priority are lost in this display. Detailed Silver retains source fields. Missing mapped categories retain published labels; unmapped codes become NULL.

The substance profile retains None and missing slots; counting rows counts slots, not episodes. Count distinct episode keys within one snapshot/year for episode totals.

Referral summaries use PSOURCE=7 versus 1–6; unknown referrals appear only in the denominator audit. REASON=1–7 defines the valid reason denominator; completion is code 1. LOS=1–37 defines its own denominator; 31–37 are intervals. Missing/invalid outcomes are counted separately. All percentages are unweighted.

Reporting suppresses cells of 1–10. If any category in an outcome distribution is small, the entire distribution's counts/percentages are suppressed. The denominator view similarly suppresses groups with small displayed counts. This is a project rule. Read `reporting_status`; do not reconstruct suppressed values by subtraction.

```sql
SELECT * FROM workspace.gold_dev.teds_d_referral_outcomes
WHERE source_sha256 = '<selected checksum>'
  AND outcome_variable = 'REASON';
```

View DDL lives in `src/sql/ddl/view/teds/`. [Column aliases](../view-column-names.md) and [methods](assessments/teds-d-assessment.md) define naming and interpretation. Labels join by release, variable, and code; duplicate mappings are invalid. Views preserve historical snapshots and do not imply causal effects.
