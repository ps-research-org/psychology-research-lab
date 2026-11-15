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
  t.`DISYR` AS `year`,
  t.`CASEID` AS `case_id`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('STFIPS:', CAST(t.`STFIPS` AS STRING))) AS `state`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EDUC:', CAST(t.`EDUC` AS STRING))) AS `education`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('MARSTAT:', CAST(t.`MARSTAT` AS STRING))) AS `marriage_status`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SERVICES:', CAST(t.`SERVICES` AS STRING))) AS `treatment_setting_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETCRIM:', CAST(t.`DETCRIM` AS STRING))) AS `criminal_justice_referral`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LOS:', CAST(t.`LOS` AS STRING))) AS `length_of_stay`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PSOURCE:', CAST(t.`PSOURCE` AS STRING))) AS `referral_source`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('NOPRIOR:', CAST(t.`NOPRIOR` AS STRING))) AS `prior_treatment_history`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ARRESTS:', CAST(t.`ARRESTS` AS STRING))) AS `arrests_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EMPLOY:', CAST(t.`EMPLOY` AS STRING))) AS `employment_status_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PSYPROB:', CAST(t.`PSYPROB` AS STRING))) AS `cooccurring_mental_health_condition`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PREG:', CAST(t.`PREG` AS STRING))) AS `pregnancy_status`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SEX:', CAST(t.`SEX` AS STRING))) AS `sex`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('VET:', CAST(t.`VET` AS STRING))) AS `veteran_status`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LIVARAG:', CAST(t.`LIVARAG` AS STRING))) AS `living_arrangement_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DAYWAIT:', CAST(t.`DAYWAIT` AS STRING))) AS `days_waiting_for_treatment`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SERVICES_D:', CAST(t.`SERVICES_D` AS STRING))) AS `treatment_setting_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('REASON:', CAST(t.`REASON` AS STRING))) AS `discharge_reason`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('EMPLOY_D:', CAST(t.`EMPLOY_D` AS STRING))) AS `employment_status_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('LIVARAG_D:', CAST(t.`LIVARAG_D` AS STRING))) AS `living_arrangement_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ARRESTS_D:', CAST(t.`ARRESTS_D` AS STRING))) AS `arrests_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DSMCRIT:', CAST(t.`DSMCRIT` AS STRING))) AS `dsm_diagnosis`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('AGE:', CAST(t.`AGE` AS STRING))) AS `age_group`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('RACE:', CAST(t.`RACE` AS STRING))) AS `race`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ETHNIC:', CAST(t.`ETHNIC` AS STRING))) AS `ethnicity`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETNLF:', CAST(t.`DETNLF` AS STRING))) AS `reason_not_in_labor_force_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DETNLF_D:', CAST(t.`DETNLF_D` AS STRING))) AS `reason_not_in_labor_force_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PRIMINC:', CAST(t.`PRIMINC` AS STRING))) AS `primary_income_source`,
  NULLIF(CONCAT_WS(', ', ARRAY_DISTINCT(ARRAY(
    CASE WHEN t.`SUB1` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1:', CAST(t.`SUB1` AS STRING))) END,
    CASE WHEN t.`SUB2` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2:', CAST(t.`SUB2` AS STRING))) END,
    CASE WHEN t.`SUB3` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3:', CAST(t.`SUB3` AS STRING))) END,
    CASE WHEN t.`SUB1_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1_D:', CAST(t.`SUB1_D` AS STRING))) END,
    CASE WHEN t.`SUB2_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2_D:', CAST(t.`SUB2_D` AS STRING))) END,
    CASE WHEN t.`SUB3_D` NOT IN (1, -9) THEN TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3_D:', CAST(t.`SUB3_D` AS STRING))) END
  ))), '') AS `substances_used`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('HLTHINS:', CAST(t.`HLTHINS` AS STRING))) AS `health_insurance`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PRIMPAY:', CAST(t.`PRIMPAY` AS STRING))) AS `primary_payment_source`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP:', CAST(t.`FREQ_ATND_SELF_HELP` AS STRING))) AS `self_help_attendance_at_admission`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP_D:', CAST(t.`FREQ_ATND_SELF_HELP_D` AS STRING))) AS `self_help_attendance_at_discharge`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DIVISION:', CAST(t.`DIVISION` AS STRING))) AS `census_division`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('REGION:', CAST(t.`REGION` AS STRING))) AS `census_region`,
  t.`_source_file` AS `source_file`,
  t.`_source_sha256` AS `source_sha256`,
  t.`_source_release` AS `source_release`,
  t.`_ingestion_run_id` AS `ingestion_run_id`,
  t.`_ingested_at` AS `ingested_at`
FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t
LEFT JOIN labels_by_release AS labels
  ON labels._source_release = t._source_release;
