> Namespace update: use the [medallion migration guide](../medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# TEDS-D substance profile view

`workspace.gold_dev.teds_d_substance_profile` is a long-form analytical view over admission substance fields `SUB1`, `SUB2`, and `SUB3`.

It returns three rows per discharge episode, one for each primary, secondary, and tertiary substance slot. It starts from `teds_d_labeled`, so it includes the existing readable age, sex, race, and education labels, then adds the source fields `substance_slot`, `substance_variable`, and `substance_code`, plus the release-matched `substance_name`. The substance lookup is one join keyed by release, variable, and code. The source observation columns and provenance remain available.
The view keeps code `1` (“None”), code `-9` (“Missing/unknown/not collected/invalid”), and any NULL code as separate rows. A mapped field’s label is NULL only if that code has no matching label. The view does not filter episodes, infer a specific substance for the combined “Other” category, or change the source code.

Because it has three rows per episode, count distinct `case_id` (within the release and year) when counting episodes after grouping by substance. Count view rows when asking how often a substance occupies a particular slot.

Example: admission episode counts by substance and slot:

```sql
SELECT
    substance_name,
    substance_slot,
    COUNT(DISTINCT case_id) AS episodes
FROM workspace.gold_dev.teds_d_substance_profile
WHERE source_release = 'teds-d-2024-puf-v1.0'
GROUP BY substance_name, substance_slot
ORDER BY episodes DESC;
```

Example: compare criminal justice referral episodes by primary substance and discharge reason:

```sql
SELECT
    substance_name,
    REASON,
    COUNT(DISTINCT case_id) AS episodes
FROM workspace.gold_dev.teds_d_substance_profile
WHERE source_release = 'teds-d-2024-puf-v1.0'
  AND substance_slot = 'primary'
  AND PSOURCE = 7
GROUP BY substance_name, REASON
ORDER BY substance_name, REASON;
```

The DDL is in `src/sql/ddl/view/teds/teds_d_substance_profile.sql`. The DDL deployer discovers it automatically from the existing view directory. After deployment, validate in dev before production promotion.

Output columns use descriptive names inherited from the labeled view, including `year`, `case_id`, `education`, and `age_group`. Numeric categories have `_code` suffixes. See [the full column mapping](../view-column-names.md).
