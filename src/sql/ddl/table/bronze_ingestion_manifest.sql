-- One successful file receipt per target table, SHA-256, and release.
CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :bronze_schema || '.ingestion_manifest') (
  target_table STRING COMMENT 'Fully qualified destination; receipt keys are scoped per target.',
  source_sha256 STRING COMMENT 'SHA-256 of original CSV bytes.',
  source_release STRING COMMENT 'Source dataset and codebook release identifier.',
  source_file STRING COMMENT 'Access-controlled Volume file path.',
  source_url STRING COMMENT 'Official release page; not a claim of automated download.',
  source_retrieved_at TIMESTAMP COMMENT 'Original download time if known; NULL means not supplied.',
  file_size_bytes BIGINT,
  source_row_count BIGINT,
  bronze_row_count BIGINT,
  ingestion_run_id STRING,
  recorded_at TIMESTAMP
)
USING DELTA
COMMENT 'Successful CSV Bronze ingestion receipts; original retrieval time may be unknown.';


-- Complete directory snapshots, published only after all selected files succeed.
CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :bronze_schema || '.ingestion_batches') (
  batch_id STRING,
  target_table STRING,
  source_sha256 STRING,
  source_release STRING,
  source_file STRING,
  source_row_count BIGINT,
  recorded_at TIMESTAMP
)
USING DELTA
COMMENT 'Per-run directory file receipts; duplicate file bytes appear once per batch.';
