CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :bronze_schema || '.teds_d_labels') (
  `variable` STRING,
  `code` STRING,
  `label` STRING,
  `pdf_page` STRING,
  `codebook_frequency` STRING,
  `file_size_bytes` STRING,
  `parser_method` STRING,
  `_source_file` STRING,
  `_source_sha256` STRING,
  `_source_release` STRING,
  `_ingestion_run_id` STRING,
  `_ingested_at` TIMESTAMP
)
USING DELTA
COMMENT 'Extracted label values as strings with original-file provenance.';

CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') (
  `variable` STRING,
  `code` INT,
  `label` STRING,
  `pdf_page` INT,
  `codebook_frequency` BIGINT,
  `file_size_bytes` BIGINT,
  `parser_method` STRING,
  `_source_file` STRING,
  `_source_sha256` STRING,
  `_source_release` STRING,
  `_ingestion_run_id` STRING,
  `_ingested_at` TIMESTAMP
)
USING DELTA
COMMENT 'Typed TEDS-D code mappings; logical key is release, variable and code.';

CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :bronze_schema || '.teds_d_label_documents') (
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
COMMENT 'Optional AI codebook extraction. No automatic publication into Silver labels.';
