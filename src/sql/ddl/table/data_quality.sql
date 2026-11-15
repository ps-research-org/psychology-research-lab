CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :silver_schema || '.data_quality_runs') (
  validation_id STRING,
  batch_id STRING,
  source_table STRING,
  target_table STRING,
  source_sha256 STRING,
  source_release STRING,
  rule_version STRING,
  source_row_count BIGINT,
  valid_row_count BIGINT,
  quarantined_row_count BIGINT,
  expected_missing_row_count BIGINT,
  reason_counts_json STRING,
  missing_counts_json STRING,
  status STRING COMMENT 'passed or blocked; validation status, not a Silver commit receipt.',
  recorded_at TIMESTAMP
)
USING DELTA
COMMENT 'Per-file validation results. Input count equals valid plus quarantined row counts.';

CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :silver_schema || '.quarantine_records') (
  validation_id STRING,
  source_table STRING,
  target_table STRING,
  source_sha256 STRING,
  source_release STRING,
  record_sha256 STRING,
  raw_record_json STRING COMMENT 'Original Bronze values, including provenance; access as source data.',
  reasons ARRAY<STRING>,
  occurrences BIGINT COMMENT 'Identical rejected rows are grouped, preserving their multiplicity.',
  recorded_at TIMESTAMP
)
USING DELTA
COMMENT 'Rejected source rows with reasons; no source values are written to job logs.';
