-- One successful file receipt per SHA-256 and release, within an environment.
CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.teds_ingestion_manifest') (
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
COMMENT 'Successful manual-landing TEDS ingestion receipts; original retrieval time may be unknown.';
