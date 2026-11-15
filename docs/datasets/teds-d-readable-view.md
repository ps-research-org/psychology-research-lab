# TEDS-D readable view

`workspace.gold.teds_d_readable` (prod) and
`workspace.gold_dev.teds_d_readable` (dev) expose one row per discharge episode.
Retained categorical columns use descriptive snake_case names and contain codebook
label strings instead of numeric codes. This covers demographics, referral sources,
treatment settings, outcomes, and other coded fields. Substance names are combined
in one `substances_used` display column.

`case_id` remains the numeric record identifier and `year` remains the numeric
discharge year. All five provenance columns are retained. `CBSA2020` is omitted
because the ingested codebook has no mappings for it; it remains available in
Silver and the other views. The new view does not expose the redundant
`age_label`, `sex_label`, `race_label`, or `educ_label` columns: `age_group`, `sex`,
`race`, and `education` themselves hold those labels.

`substances_used` is a comma-separated list of distinct substance labels from
`SUB1`, `SUB2`, `SUB3`, `SUB1_D`, `SUB2_D`, and `SUB3_D`, in that order. For example:
`Alcohol, Marijuana/hashish`. A substance reported at both admission and discharge
appears once. This display list does not distinguish admission from discharge or
primary from secondary/tertiary use.

Code 1 (None), -9 (missing), null codes, and unmapped labels are omitted. If no
known substance remains, the list is NULL; that does not establish that the person
used no substances. The six SUB columns, individual *FLG substance flags,
slot-specific ROUTE/FREQ/FRSTUSE columns, METHUSE, IDU, and ALCDRUG are omitted from
this simplified view. Self-help attendance frequency remains. All source fields
remain available in Silver and the detailed views.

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
SELECT case_id, year, age_group, sex, race, education, marriage_status, substances_used, discharge_reason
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
filter `source_release` and `source_sha256` for a particular snapshot.

See [the full column mapping](../view-column-names.md) for readable and detailed-view aliases.
