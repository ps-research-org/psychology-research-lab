# TEDS-D substance profile view

`workspace.psychology_lab_dev.silver_teds_d_substance_profile` is a long-form analytical view over admission substance fields `SUB1`, `SUB2`, and `SUB3`.

It returns three rows per discharge episode, one for each primary, secondary, and tertiary substance slot. Each row retains the coded value in `substance_code` and provides the codebook field in `substance_name`, using the release-matched `silver_teds_d_labels` table. `substance_variable` shows the original source field. Episode context includes year, case ID, referral source, discharge reason, length-of-stay category, service settings, demographic codes, and source provenance.

The view keeps code `1` (“None”), code `-9` (“Missing/unknown/not collected/invalid”), and any NULL code as separate rows. Its label is NULL only if that code has no matching label. The view does not filter episodes, infer a specific substance for the combined “Other” category, or change the source code.

Because it has three rows per episode, count distinct `CASEID` (within the release and year) when counting episodes after grouping by substance. Count view rows when asking how often a substance occupies a particular slot.

Example: admission episode counts by substance and slot:

```sql
SELECT
    substance_name,
    substance_slot,
    COUNT(DISTINCT CASEID) AS episodes
FROM workspace.psychology_lab_dev.silver_teds_d_substance_profile
WHERE _source_release = 'teds-d-2024-puf-v1.0'
GROUP BY substance_name, substance_slot
ORDER BY episodes DESC;
```

Example: compare criminal justice referral episodes by primary substance and discharge reason:

```sql
SELECT
    substance_name,
    REASON,
    COUNT(DISTINCT CASEID) AS episodes
FROM workspace.psychology_lab_dev.silver_teds_d_substance_profile
WHERE _source_release = 'teds-d-2024-puf-v1.0'
  AND substance_slot = 'primary'
  AND PSOURCE = 7
GROUP BY substance_name, REASON
ORDER BY substance_name, REASON;
```

The DDL is in `src/sql/ddl/view/teds_d_substance_profile.sql`. The create-only DDL deployment discovers it automatically. After deployment, validate in dev before production promotion.
