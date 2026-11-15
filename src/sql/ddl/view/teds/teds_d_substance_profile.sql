-- depends-on: src/sql/ddl/view/teds/teds_d_labeled.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- Long form: one row per discharge episode and admission-substance slot.
-- Keep code 1 (None) and -9 (missing/unknown) visible with their source labels.
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_substance_profile')
AS
WITH substance_slots AS (
  SELECT
    t.*,
    'primary' AS substance_slot,
    'SUB1' AS substance_variable,
    t.SUB1 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labeled') AS t

  UNION ALL

  SELECT
    t.*,
    'secondary' AS substance_slot,
    'SUB2' AS substance_variable,
    t.SUB2 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labeled') AS t

  UNION ALL

  SELECT
    t.*,
    'tertiary' AS substance_slot,
    'SUB3' AS substance_variable,
    t.SUB3 AS substance_code
  FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labeled') AS t
)
SELECT
  s.*,
  labels.label AS substance_name
FROM substance_slots AS s
LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS labels
  ON labels._source_release = s._source_release
  AND labels.variable = s.substance_variable
  AND labels.code = s.substance_code;
