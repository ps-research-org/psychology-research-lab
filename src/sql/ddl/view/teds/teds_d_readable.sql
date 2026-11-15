-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- One row per discharge episode, with codebook labels replacing category codes.
-- Preserve case identity, discharge year, and provenance. CBSA2020 has no mapping.
-- substances_used combines known admission/discharge substances, excluding None/missing codes.
-- Missing mappings return NULL; never fall back to displaying a numeric code.
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :gold_schema || '.teds_d_readable')
AS
WITH labels_by_release AS (
  SELECT
    _source_release,
    MAP_FROM_ENTRIES(COLLECT_LIST(NAMED_STRUCT(
      'key', CONCAT(variable, ':', CAST(code AS STRING)),
      'value', label
    ))) AS code_labels
  FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels')
  GROUP BY _source_release
)
SELECT
  t.`DISYR`,
  t.`CASEID`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('STFIPS:', CAST(t.`STFIPS` AS STRING))) AS `STFIPS`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EDUC:', CAST(t.`EDUC` AS STRING))) AS `EDUC`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('MARSTAT:', CAST(t.`MARSTAT` AS STRING))) AS `MARSTAT`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SERVICES:', CAST(t.`SERVICES` AS STRING))) AS `SERVICES`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETCRIM:', CAST(t.`DETCRIM` AS STRING))) AS `DETCRIM`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LOS:', CAST(t.`LOS` AS STRING))) AS `LOS`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PSOURCE:', CAST(t.`PSOURCE` AS STRING))) AS `PSOURCE`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('NOPRIOR:', CAST(t.`NOPRIOR` AS STRING))) AS `NOPRIOR`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ARRESTS:', CAST(t.`ARRESTS` AS STRING))) AS `ARRESTS`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EMPLOY:', CAST(t.`EMPLOY` AS STRING))) AS `EMPLOY`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PSYPROB:', CAST(t.`PSYPROB` AS STRING))) AS `PSYPROB`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PREG:', CAST(t.`PREG` AS STRING))) AS `PREG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SEX:', CAST(t.`SEX` AS STRING))) AS `SEX`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('VET:', CAST(t.`VET` AS STRING))) AS `VET`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LIVARAG:', CAST(t.`LIVARAG` AS STRING))) AS `LIVARAG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DAYWAIT:', CAST(t.`DAYWAIT` AS STRING))) AS `DAYWAIT`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SERVICES_D:', CAST(t.`SERVICES_D` AS STRING))) AS `SERVICES_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('REASON:', CAST(t.`REASON` AS STRING))) AS `REASON`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EMPLOY_D:', CAST(t.`EMPLOY_D` AS STRING))) AS `EMPLOY_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LIVARAG_D:', CAST(t.`LIVARAG_D` AS STRING))) AS `LIVARAG_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ARRESTS_D:', CAST(t.`ARRESTS_D` AS STRING))) AS `ARRESTS_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DSMCRIT:', CAST(t.`DSMCRIT` AS STRING))) AS `DSMCRIT`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('AGE:', CAST(t.`AGE` AS STRING))) AS `AGE`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('RACE:', CAST(t.`RACE` AS STRING))) AS `RACE`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ETHNIC:', CAST(t.`ETHNIC` AS STRING))) AS `ETHNIC`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETNLF:', CAST(t.`DETNLF` AS STRING))) AS `DETNLF`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETNLF_D:', CAST(t.`DETNLF_D` AS STRING))) AS `DETNLF_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PRIMINC:', CAST(t.`PRIMINC` AS STRING))) AS `PRIMINC`,
  NULLIF(CONCAT_WS(', ', ARRAY_DISTINCT(ARRAY(
    CASE WHEN t.`SUB1` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1:', CAST(t.`SUB1` AS STRING))) END,
    CASE WHEN t.`SUB2` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2:', CAST(t.`SUB2` AS STRING))) END,
    CASE WHEN t.`SUB3` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3:', CAST(t.`SUB3` AS STRING))) END,
    CASE WHEN t.`SUB1_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1_D:', CAST(t.`SUB1_D` AS STRING))) END,
    CASE WHEN t.`SUB2_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2_D:', CAST(t.`SUB2_D` AS STRING))) END,
    CASE WHEN t.`SUB3_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3_D:', CAST(t.`SUB3_D` AS STRING))) END
  ))), '') AS `substances_used`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('HLTHINS:', CAST(t.`HLTHINS` AS STRING))) AS `HLTHINS`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PRIMPAY:', CAST(t.`PRIMPAY` AS STRING))) AS `PRIMPAY`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP:', CAST(t.`FREQ_ATND_SELF_HELP` AS STRING))) AS `FREQ_ATND_SELF_HELP`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP_D:', CAST(t.`FREQ_ATND_SELF_HELP_D` AS STRING))) AS `FREQ_ATND_SELF_HELP_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DIVISION:', CAST(t.`DIVISION` AS STRING))) AS `DIVISION`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('REGION:', CAST(t.`REGION` AS STRING))) AS `REGION`,
  t.`_source_file`,
  t.`_source_sha256`,
  t.`_source_release`,
  t.`_ingestion_run_id`,
  t.`_ingested_at`
FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t
LEFT JOIN labels_by_release AS labels
  ON labels._source_release = t._source_release;
