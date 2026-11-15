-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

-- One row per discharge episode, with codebook labels replacing category codes.
-- Preserve case identity, discharge year, and provenance. CBSA2020 has no mapping.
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
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('METHUSE:', CAST(t.`METHUSE` AS STRING))) AS `METHUSE`,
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
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1:', CAST(t.`SUB1` AS STRING))) AS `SUB1`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2:', CAST(t.`SUB2` AS STRING))) AS `SUB2`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3:', CAST(t.`SUB3` AS STRING))) AS `SUB3`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB1_D:', CAST(t.`SUB1_D` AS STRING))) AS `SUB1_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB2_D:', CAST(t.`SUB2_D` AS STRING))) AS `SUB2_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SUB3_D:', CAST(t.`SUB3_D` AS STRING))) AS `SUB3_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ROUTE1:', CAST(t.`ROUTE1` AS STRING))) AS `ROUTE1`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ROUTE2:', CAST(t.`ROUTE2` AS STRING))) AS `ROUTE2`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ROUTE3:', CAST(t.`ROUTE3` AS STRING))) AS `ROUTE3`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ1:', CAST(t.`FREQ1` AS STRING))) AS `FREQ1`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ2:', CAST(t.`FREQ2` AS STRING))) AS `FREQ2`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ3:', CAST(t.`FREQ3` AS STRING))) AS `FREQ3`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ1_D:', CAST(t.`FREQ1_D` AS STRING))) AS `FREQ1_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ2_D:', CAST(t.`FREQ2_D` AS STRING))) AS `FREQ2_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ3_D:', CAST(t.`FREQ3_D` AS STRING))) AS `FREQ3_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FRSTUSE1:', CAST(t.`FRSTUSE1` AS STRING))) AS `FRSTUSE1`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FRSTUSE2:', CAST(t.`FRSTUSE2` AS STRING))) AS `FRSTUSE2`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FRSTUSE3:', CAST(t.`FRSTUSE3` AS STRING))) AS `FRSTUSE3`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('HLTHINS:', CAST(t.`HLTHINS` AS STRING))) AS `HLTHINS`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PRIMPAY:', CAST(t.`PRIMPAY` AS STRING))) AS `PRIMPAY`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP:', CAST(t.`FREQ_ATND_SELF_HELP` AS STRING))) AS `FREQ_ATND_SELF_HELP`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('FREQ_ATND_SELF_HELP_D:', CAST(t.`FREQ_ATND_SELF_HELP_D` AS STRING))) AS `FREQ_ATND_SELF_HELP_D`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ALCFLG:', CAST(t.`ALCFLG` AS STRING))) AS `ALCFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('COKEFLG:', CAST(t.`COKEFLG` AS STRING))) AS `COKEFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('MARFLG:', CAST(t.`MARFLG` AS STRING))) AS `MARFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('HERFLG:', CAST(t.`HERFLG` AS STRING))) AS `HERFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('METHFLG:', CAST(t.`METHFLG` AS STRING))) AS `METHFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('OPSYNFLG:', CAST(t.`OPSYNFLG` AS STRING))) AS `OPSYNFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('PCPFLG:', CAST(t.`PCPFLG` AS STRING))) AS `PCPFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('HALLFLG:', CAST(t.`HALLFLG` AS STRING))) AS `HALLFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('MTHAMFLG:', CAST(t.`MTHAMFLG` AS STRING))) AS `MTHAMFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('AMPHFLG:', CAST(t.`AMPHFLG` AS STRING))) AS `AMPHFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('STIMFLG:', CAST(t.`STIMFLG` AS STRING))) AS `STIMFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('BENZFLG:', CAST(t.`BENZFLG` AS STRING))) AS `BENZFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('TRNQFLG:', CAST(t.`TRNQFLG` AS STRING))) AS `TRNQFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('BARBFLG:', CAST(t.`BARBFLG` AS STRING))) AS `BARBFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('SEDHPFLG:', CAST(t.`SEDHPFLG` AS STRING))) AS `SEDHPFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('INHFLG:', CAST(t.`INHFLG` AS STRING))) AS `INHFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('OTCFLG:', CAST(t.`OTCFLG` AS STRING))) AS `OTCFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('OTHERFLG:', CAST(t.`OTHERFLG` AS STRING))) AS `OTHERFLG`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('DIVISION:', CAST(t.`DIVISION` AS STRING))) AS `DIVISION`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('REGION:', CAST(t.`REGION` AS STRING))) AS `REGION`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('IDU:', CAST(t.`IDU` AS STRING))) AS `IDU`,
  TRY_ELEMENT_AT(labels.code_labels, CONCAT('ALCDRUG:', CAST(t.`ALCDRUG` AS STRING))) AS `ALCDRUG`,
  t.`_source_file`,
  t.`_source_sha256`,
  t.`_source_release`,
  t.`_ingestion_run_id`,
  t.`_ingested_at`
FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t
LEFT JOIN labels_by_release AS labels
  ON labels._source_release = t._source_release;
