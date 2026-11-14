-- Record success only after checking the committed Bronze row count.
MERGE INTO IDENTIFIER(:manifest_table) AS target
USING _bronze_manifest_source AS source
ON target.target_table = source.target_table
  AND target.source_sha256 = source.source_sha256
  AND target.source_release = source.source_release
WHEN NOT MATCHED THEN INSERT *;
