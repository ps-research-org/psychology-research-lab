-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- Long-form outcomes by individual known primary-source code.
-- Percentages use valid outcomes within each source snapshot and PSOURCE code;
-- they are unweighted PUF summaries.
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :gold_schema || '.teds_d_referral_source_outcomes')
AS
WITH source_records AS (
  SELECT
    t._source_release,
    t._source_sha256,
    t.PSOURCE,
    t.REASON,
    t.LOS
  FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t
  WHERE t.PSOURCE BETWEEN 1 AND 7
),
outcome_observations AS (
  SELECT
    _source_release,
    _source_sha256,
    PSOURCE,
    'REASON' AS outcome_variable,
    REASON AS outcome_code
  FROM source_records

  UNION ALL

  SELECT
    _source_release,
    _source_sha256,
    PSOURCE,
    'LOS' AS outcome_variable,
    LOS AS outcome_code
  FROM source_records
),
category_counts AS (
  SELECT
    _source_release,
    _source_sha256,
    PSOURCE,
    outcome_variable,
    outcome_code,
    COUNT(*) AS category_record_count
  FROM outcome_observations
  GROUP BY
    _source_release,
    _source_sha256,
    PSOURCE,
    outcome_variable,
    outcome_code
),
partition_metrics AS (
  SELECT
    *,
    SUM(CASE
      WHEN (outcome_variable = 'REASON' AND outcome_code BETWEEN 1 AND 7)
        OR (outcome_variable = 'LOS' AND outcome_code BETWEEN 1 AND 37)
      THEN category_record_count ELSE 0
    END) OVER (
      PARTITION BY _source_release, _source_sha256, PSOURCE, outcome_variable
    ) AS valid_outcome_denominator,
    SUM(CASE
      WHEN (outcome_variable = 'REASON' AND outcome_code BETWEEN 1 AND 7)
        OR (outcome_variable = 'LOS' AND outcome_code BETWEEN 1 AND 37)
      THEN 0 ELSE category_record_count
    END) OVER (
      PARTITION BY _source_release, _source_sha256, PSOURCE, outcome_variable
    ) AS missing_or_invalid_outcome_count,
    MIN(category_record_count) OVER (
      PARTITION BY _source_release, _source_sha256, PSOURCE, outcome_variable
    ) AS smallest_outcome_cell_count
  FROM category_counts
)
SELECT
  p._source_release AS source_release,
  p._source_sha256 AS source_sha256,
  p.PSOURCE AS referral_source_code,
  COALESCE(referral_source_label.label, CAST(p.PSOURCE AS STRING)) AS referral_source,
  CASE WHEN p.PSOURCE = 7 THEN 'justice_referral' ELSE 'other_known_referral' END AS comparison_group,
  p.outcome_variable,
  p.outcome_code,
  outcome_label.label AS outcome_category,
  CASE WHEN COALESCE(p.smallest_outcome_cell_count, 0) < 11
    THEN 'small_cell_suppressed' ELSE 'reported' END AS reporting_status,
  CASE WHEN COALESCE(p.smallest_outcome_cell_count, 0) < 11
    THEN CAST(NULL AS BIGINT) ELSE p.category_record_count END AS outcome_record_count,
  CASE WHEN COALESCE(p.smallest_outcome_cell_count, 0) < 11
    THEN CAST(NULL AS BIGINT) ELSE p.valid_outcome_denominator END AS valid_outcome_denominator,
  CASE WHEN COALESCE(p.smallest_outcome_cell_count, 0) < 11
    THEN CAST(NULL AS BIGINT) ELSE p.missing_or_invalid_outcome_count END AS missing_or_invalid_outcome_count,
  CASE WHEN COALESCE(p.smallest_outcome_cell_count, 0) < 11
    THEN CAST(NULL AS DOUBLE)
    ELSE ROUND(100.0 * p.category_record_count / NULLIF(p.valid_outcome_denominator, 0), 2)
  END AS percent_of_valid_outcomes
FROM partition_metrics AS p
LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS referral_source_label
  ON referral_source_label._source_release = p._source_release
  AND referral_source_label.variable = 'PSOURCE'
  AND referral_source_label.code = p.PSOURCE
LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS outcome_label
  ON outcome_label._source_release = p._source_release
  AND outcome_label.variable = p.outcome_variable
  AND outcome_label.code = p.outcome_code
WHERE (p.outcome_variable = 'REASON' AND p.outcome_code BETWEEN 1 AND 7)
   OR (p.outcome_variable = 'LOS' AND p.outcome_code BETWEEN 1 AND 37);
