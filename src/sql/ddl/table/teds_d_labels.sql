CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.teds_d_labels') (
  source_release STRING NOT NULL COMMENT 'Must match Silver _source_release when joining.',
  variable STRING NOT NULL COMMENT 'Source field name, for example PSOURCE.',
  code STRING NOT NULL COMMENT 'Code as text; preserves CSV code formatting.',
  label STRING NOT NULL,
  pdf_page INT COMMENT 'Physical PDF page, starting at 1; NULL for CSV mappings.',
  codebook_frequency BIGINT COMMENT 'Published frequency used to validate PDF extraction; NULL for CSV.',
  source_file STRING,
  source_sha256 STRING,
  file_size_bytes BIGINT,
  parser_method STRING,
  ingestion_run_id STRING,
  ingested_at TIMESTAMP
)
USING DELTA
COMMENT 'TEDS-D code labels. Ingestion enforces uniqueness on release, variable, code.';

CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.teds_d_label_documents') (
  source_release STRING,
  source_file STRING,
  source_sha256 STRING,
  file_size_bytes BIGINT,
  parsed_json STRING COMMENT 'Original ai_parse_document v2 response retained for review.',
  review_status STRING COMMENT 'pending_review or parse_error; never automatically approved.',
  ingestion_run_id STRING,
  recorded_at TIMESTAMP
)
USING DELTA
COMMENT 'Optional AI codebook extraction. No automatic publication into teds_d_labels.';
