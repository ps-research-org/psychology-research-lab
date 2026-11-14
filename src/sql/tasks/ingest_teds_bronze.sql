-- The notebook registers the validated all-STRING source plus provenance.
-- Merge makes retries after a successful data write safe even if manifest recording failed.
MERGE INTO IDENTIFIER(:bronze_table) AS target
USING _teds_bronze_source AS source
ON target._source_sha256 = source._source_sha256
  AND target.DISYR = source.DISYR
  AND target.CASEID = source.CASEID
WHEN NOT MATCHED THEN INSERT *;
