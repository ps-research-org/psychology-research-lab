-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labeled')
AS
SELECT
    t.`DISYR` AS `year`,
    t.`CASEID` AS `case_id`,
    t.`STFIPS` AS `state_code`,
    t.`EDUC` AS `education_code`,
    t.`MARSTAT` AS `marriage_status_code`,
    t.`SERVICES` AS `treatment_setting_at_admission_code`,
    t.`DETCRIM` AS `criminal_justice_referral_code`,
    t.`LOS` AS `length_of_stay_code`,
    t.`PSOURCE` AS `referral_source_code`,
    t.`NOPRIOR` AS `prior_treatment_history_code`,
    t.`ARRESTS` AS `arrests_at_admission_code`,
    t.`EMPLOY` AS `employment_status_at_admission_code`,
    t.`METHUSE` AS `medication_assisted_therapy_code`,
    t.`PSYPROB` AS `cooccurring_mental_health_condition_code`,
    t.`PREG` AS `pregnancy_status_code`,
    t.`SEX` AS `sex_code`,
    t.`VET` AS `veteran_status_code`,
    t.`LIVARAG` AS `living_arrangement_at_admission_code`,
    t.`DAYWAIT` AS `days_waiting_for_treatment_code`,
    t.`SERVICES_D` AS `treatment_setting_at_discharge_code`,
    t.`REASON` AS `discharge_reason_code`,
    t.`EMPLOY_D` AS `employment_status_at_discharge_code`,
    t.`LIVARAG_D` AS `living_arrangement_at_discharge_code`,
    t.`ARRESTS_D` AS `arrests_at_discharge_code`,
    t.`DSMCRIT` AS `dsm_diagnosis_code`,
    t.`AGE` AS `age_group_code`,
    t.`RACE` AS `race_code`,
    t.`ETHNIC` AS `ethnicity_code`,
    t.`DETNLF` AS `reason_not_in_labor_force_at_admission_code`,
    t.`DETNLF_D` AS `reason_not_in_labor_force_at_discharge_code`,
    t.`PRIMINC` AS `primary_income_source_code`,
    t.`SUB1` AS `primary_substance_at_admission_code`,
    t.`SUB2` AS `secondary_substance_at_admission_code`,
    t.`SUB3` AS `tertiary_substance_at_admission_code`,
    t.`SUB1_D` AS `primary_substance_at_discharge_code`,
    t.`SUB2_D` AS `secondary_substance_at_discharge_code`,
    t.`SUB3_D` AS `tertiary_substance_at_discharge_code`,
    t.`ROUTE1` AS `primary_substance_route_code`,
    t.`ROUTE2` AS `secondary_substance_route_code`,
    t.`ROUTE3` AS `tertiary_substance_route_code`,
    t.`FREQ1` AS `primary_substance_frequency_at_admission_code`,
    t.`FREQ2` AS `secondary_substance_frequency_at_admission_code`,
    t.`FREQ3` AS `tertiary_substance_frequency_at_admission_code`,
    t.`FREQ1_D` AS `primary_substance_frequency_at_discharge_code`,
    t.`FREQ2_D` AS `secondary_substance_frequency_at_discharge_code`,
    t.`FREQ3_D` AS `tertiary_substance_frequency_at_discharge_code`,
    t.`FRSTUSE1` AS `primary_substance_age_at_first_use_code`,
    t.`FRSTUSE2` AS `secondary_substance_age_at_first_use_code`,
    t.`FRSTUSE3` AS `tertiary_substance_age_at_first_use_code`,
    t.`HLTHINS` AS `health_insurance_code`,
    t.`PRIMPAY` AS `primary_payment_source_code`,
    t.`FREQ_ATND_SELF_HELP` AS `self_help_attendance_at_admission_code`,
    t.`FREQ_ATND_SELF_HELP_D` AS `self_help_attendance_at_discharge_code`,
    t.`ALCFLG` AS `alcohol_flag_code`,
    t.`COKEFLG` AS `cocaine_flag_code`,
    t.`MARFLG` AS `marijuana_flag_code`,
    t.`HERFLG` AS `heroin_flag_code`,
    t.`METHFLG` AS `methadone_flag_code`,
    t.`OPSYNFLG` AS `other_opioids_flag_code`,
    t.`PCPFLG` AS `pcp_flag_code`,
    t.`HALLFLG` AS `hallucinogens_flag_code`,
    t.`MTHAMFLG` AS `methamphetamine_flag_code`,
    t.`AMPHFLG` AS `amphetamines_flag_code`,
    t.`STIMFLG` AS `other_stimulants_flag_code`,
    t.`BENZFLG` AS `benzodiazepines_flag_code`,
    t.`TRNQFLG` AS `other_tranquilizers_flag_code`,
    t.`BARBFLG` AS `barbiturates_flag_code`,
    t.`SEDHPFLG` AS `other_sedatives_flag_code`,
    t.`INHFLG` AS `inhalants_flag_code`,
    t.`OTCFLG` AS `over_the_counter_medication_flag_code`,
    t.`OTHERFLG` AS `other_substances_flag_code`,
    t.`DIVISION` AS `census_division_code`,
    t.`REGION` AS `census_region_code`,
    t.`IDU` AS `injection_drug_use_code`,
    t.`ALCDRUG` AS `alcohol_drug_use_category_code`,
    t.`CBSA2020` AS `core_based_statistical_area_code`,
    t.`_source_file` AS `source_file`,
    t.`_source_sha256` AS `source_sha256`,
    t.`_source_release` AS `source_release`,
    t.`_ingestion_run_id` AS `ingestion_run_id`,
    t.`_ingested_at` AS `ingested_at`,
    age_codes.label AS age_group,
    sex_codes.label AS sex,
    race_codes.label AS race,
    educ_codes.label AS education
FROM IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d') AS t

LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS age_codes
    ON age_codes.variable = 'AGE'
    AND age_codes.code = t.AGE
    AND age_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS sex_codes
    ON sex_codes.variable = 'SEX'
    AND sex_codes.code = t.SEX
    AND sex_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS race_codes
    ON race_codes.variable = 'RACE'
    AND race_codes.code = t.RACE
    AND race_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :silver_schema || '.teds_d_labels') AS educ_codes
    ON educ_codes.variable = 'EDUC'
    AND educ_codes.code = t.EDUC
    AND educ_codes._source_release = t._source_release;
