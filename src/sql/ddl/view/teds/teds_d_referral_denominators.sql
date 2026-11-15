-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- Denominator and outcome-availability audit for the primary comparison.
-- Includes unknown/invalid referral rows so their exclusion is visible.
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :gold_schema || '.teds_d_referral_denominators')
AS
WITH source_records AS (
  SELECT
    t._source_release,
    t._source_sha256,
    t.PSOURCE,
    CASE
      WHEN t.PSOURCE = 7 THEN 'justice_referral'
      WHEN t.PSOURCE BETWEEN 1 AND 6 THEN 'other_known_referral'
      WHEN t.PSOURCE = -9 THEN 'unknown_referral'
      ELSE 'invalid_or_unmapped_referral'
    END AS comparison_group,
    t.REASON,
    t.LOS
  FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t
),
counts AS (
  SELECT
    _source_release,
    _source_sha256,
    comparison_group,
    COUNT(*) AS records_in_group,
    SUM(CASE WHEN REASON BETWEEN 1 AND 7 THEN 1 ELSE 0 END) AS valid_reason_records,
    SUM(CASE WHEN REASON BETWEEN 1 AND 7 THEN 0 ELSE 1 END) AS missing_or_invalid_reason_records,
    SUM(CASE WHEN REASON = 1 THEN 1 ELSE 0 END) AS treatment_completed_records,
    SUM(CASE WHEN LOS BETWEEN 1 AND 37 THEN 1 ELSE 0 END) AS valid_los_records,
    SUM(CASE WHEN LOS BETWEEN 1 AND 37 THEN 0 ELSE 1 END) AS missing_or_invalid_los_records
  FROM source_records
  GROUP BY
    _source_release,
    _source_sha256,
    comparison_group
),
reporting AS (
  SELECT
    *,
    records_in_group < 11
      OR valid_reason_records BETWEEN 1 AND 10
      OR missing_or_invalid_reason_records BETWEEN 1 AND 10
      OR treatment_completed_records BETWEEN 1 AND 10
      OR valid_los_records BETWEEN 1 AND 10
      OR missing_or_invalid_los_records BETWEEN 1 AND 10 AS suppress_group
  FROM counts
)
SELECT
  'comparison' AS summary_level,
  c._source_release AS source_release,
  c._source_sha256 AS source_sha256,
  c.comparison_group,
  CASE WHEN c.suppress_group THEN 'small_group_suppressed' ELSE 'reported' END AS reporting_status,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.records_in_group END AS records_in_group,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.valid_reason_records END AS valid_reason_records,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.missing_or_invalid_reason_records END AS missing_or_invalid_reason_records,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.treatment_completed_records END AS treatment_completed_records,
  CASE WHEN c.suppress_group THEN CAST(NULL AS DOUBLE)
    ELSE ROUND(100.0 * c.treatment_completed_records / NULLIF(c.valid_reason_records, 0), 2)
  END AS treatment_completion_percent,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.valid_los_records END AS valid_los_records,
  CASE WHEN c.suppress_group THEN CAST(NULL AS BIGINT) ELSE c.missing_or_invalid_los_records END AS missing_or_invalid_los_records
FROM reporting AS c;
