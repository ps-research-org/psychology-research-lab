-- depends-on: src/sql/ddl/table/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- Long form: one row per discharge episode and admission-substance slot.
-- Keep code 1 (None) and -9 (missing/unknown) visible with their source labels.
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_substance_profile')
AS
WITH substance_slots AS (
  SELECT
    DISYR, CASEID, PSOURCE, REASON, LOS, SERVICES, SERVICES_D,
    AGE, SEX, RACE, ETHNIC, _source_file, _source_sha256, _source_release,
    _ingestion_run_id, _ingested_at,
    'primary' AS substance_slot,
    'SUB1' AS substance_variable,
    SUB1 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d')

  UNION ALL

  SELECT
    DISYR, CASEID, PSOURCE, REASON, LOS, SERVICES, SERVICES_D,
    AGE, SEX, RACE, ETHNIC, _source_file, _source_sha256, _source_release,
    _ingestion_run_id, _ingested_at,
    'secondary' AS substance_slot,
    'SUB2' AS substance_variable,
    SUB2 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d')

  UNION ALL

  SELECT
    DISYR, CASEID, PSOURCE, REASON, LOS, SERVICES, SERVICES_D,
    AGE, SEX, RACE, ETHNIC, _source_file, _source_sha256, _source_release,
    _ingestion_run_id, _ingested_at,
    'tertiary' AS substance_slot,
    'SUB3' AS substance_variable,
    SUB3 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d')
)
SELECT
  s.DISYR,
  s.CASEID,
  s.PSOURCE,
  s.REASON,
  s.LOS,
  s.SERVICES,
  s.SERVICES_D,
  s.AGE,
  s.SEX,
  s.RACE,
  s.ETHNIC,
  s.substance_slot,
  s.substance_variable,
  s.substance_code,
  labels.label AS substance_name,
  s._source_file,
  s._source_sha256,
  s._source_release,
  s._ingestion_run_id,
  s._ingested_at
FROM substance_slots AS s
LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS labels
  ON labels._source_release = s._source_release
  AND labels.variable = s.substance_variable
  AND labels.code = s.substance_code;
