-- Conversions are checked by the shared Silver helper before this insert-only merge.
MERGE INTO IDENTIFIER(:target_table) AS target
USING (
  SELECT
    `variable` AS `variable`,
    TRY_CAST(NULLIF(TRIM(`code`), '') AS INT) AS `code`,
    `label` AS `label`,
    TRY_CAST(NULLIF(TRIM(`pdf_page`), '') AS INT) AS `pdf_page`,
    TRY_CAST(NULLIF(TRIM(`codebook_frequency`), '') AS BIGINT) AS `codebook_frequency`,
    TRY_CAST(NULLIF(TRIM(`file_size_bytes`), '') AS BIGINT) AS `file_size_bytes`,
    `parser_method` AS `parser_method`,
    `_source_file`,
    `_source_sha256`,
    `_source_release`,
    `_ingestion_run_id`,
    `_ingested_at`
  FROM IDENTIFIER(:source_table)
  WHERE _source_sha256 = :source_sha256
    AND _source_release = :source_release
) AS source
ON target._source_sha256 = source._source_sha256
  AND target.variable = source.variable
  AND target.code = source.code
WHEN NOT MATCHED THEN INSERT *;
