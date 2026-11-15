# TEDS-D readable view

`workspace.gold.teds_d_readable` (prod) and
`workspace.gold_dev.teds_d_readable` (dev) expose one row per discharge episode.
Categorical columns keep their original names but contain codebook label strings
instead of numeric codes. This covers demographics, admission/discharge substances,
referral sources, treatment settings, outcomes, flags, and other coded fields.

`CASEID` remains the numeric record identifier and `DISYR` remains the numeric
discharge year. All five provenance columns are retained. `CBSA2020` is omitted
because the ingested codebook has no mappings for it; it remains available in
Silver and the other views. The new view does not expose the redundant
`age_label`, `sex_label`, `race_label`, or `educ_label` columns: `AGE`, `SEX`,
`RACE`, and `EDUC` themselves now hold those labels.

Admission substances are `SUB1`, `SUB2`, `SUB3`; discharge substances are
`SUB1_D`, `SUB2_D`, `SUB3_D`, all containing names. There are no three-slot
expanded rows in this view. Use the existing substance-profile view for long-form
reporting by slot.

The view reads typed Silver observations and a single grouped label lookup joined
by `_source_release`. It does not depend on the four-field labeled view or expand
and regroup observations. Each release has one lookup map, preserving observation
cardinality. Duplicate variable/code mappings are invalid and must be corrected in
Silver; they are not silently chosen. Missing label mappings return NULL while
retaining the source row. Missing/nonresponse codes with codebook mappings retain
their published labels. Code numbers are never used as a display fallback.

Run `apply_new_ddl` after deployment to create the view. Existing data does not
need to be ingested again, and existing views are unchanged.

```sql
SELECT CASEID, DISYR, AGE, SEX, RACE, EDUC, SUB1, SUB2, SUB3, REASON
FROM workspace.gold_dev.teds_d_readable
LIMIT 25;

SELECT 'dev' AS environment,
       (SELECT COUNT(*) FROM workspace.silver_dev.teds_d) AS source_rows,
       (SELECT COUNT(*) FROM workspace.gold_dev.teds_d_readable) AS readable_rows
UNION ALL
SELECT 'prod',
       (SELECT COUNT(*) FROM workspace.silver.teds_d),
       (SELECT COUNT(*) FROM workspace.gold.teds_d_readable);
```

Counts must match within each environment. Source revisions remain distinct;
filter `_source_release` and `_source_sha256` for a particular snapshot.
