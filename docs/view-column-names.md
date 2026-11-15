# Reporting view column names

All reporting views use descriptive snake_case output names. Source tables retain
the original TEDS fields. These are output aliases; no ingestion changes are needed.

The detailed labeled and substance-profile views retain category codes with a
`_code` suffix. Their four demographic labels use `age_group`, `sex`, `race`,
and `education`. The readable view substitutes labels for all retained categories,
so those output names have no `_code` suffix. Provenance fields drop the leading
underscore. The readable view still omits the substance detail/flag columns.

Changing these view columns requires updating existing dashboard queries that use
the old uppercase names. Run apply_new_ddl after deployment to replace the views.

| Source field | Readable/base name | Detailed code/identity column |
| --- | --- | --- |
| `DISYR` | `year` | `year` |
| `CASEID` | `case_id` | `case_id` |
| `STFIPS` | `state` | `state_code` |
| `EDUC` | `education` | `education_code` |
| `MARSTAT` | `marriage_status` | `marriage_status_code` |
| `SERVICES` | `treatment_setting_at_admission` | `treatment_setting_at_admission_code` |
| `DETCRIM` | `criminal_justice_referral` | `criminal_justice_referral_code` |
| `LOS` | `length_of_stay` | `length_of_stay_code` |
| `PSOURCE` | `referral_source` | `referral_source_code` |
| `NOPRIOR` | `prior_treatment_history` | `prior_treatment_history_code` |
| `ARRESTS` | `arrests_at_admission` | `arrests_at_admission_code` |
| `EMPLOY` | `employment_status_at_admission` | `employment_status_at_admission_code` |
| `METHUSE` | `medication_assisted_therapy` | `medication_assisted_therapy_code` |
| `PSYPROB` | `cooccurring_mental_health_condition` | `cooccurring_mental_health_condition_code` |
| `PREG` | `pregnancy_status` | `pregnancy_status_code` |
| `SEX` | `sex` | `sex_code` |
| `VET` | `veteran_status` | `veteran_status_code` |
| `LIVARAG` | `living_arrangement_at_admission` | `living_arrangement_at_admission_code` |
| `DAYWAIT` | `days_waiting_for_treatment` | `days_waiting_for_treatment_code` |
| `SERVICES_D` | `treatment_setting_at_discharge` | `treatment_setting_at_discharge_code` |
| `REASON` | `discharge_reason` | `discharge_reason_code` |
| `EMPLOY_D` | `employment_status_at_discharge` | `employment_status_at_discharge_code` |
| `LIVARAG_D` | `living_arrangement_at_discharge` | `living_arrangement_at_discharge_code` |
| `ARRESTS_D` | `arrests_at_discharge` | `arrests_at_discharge_code` |
| `DSMCRIT` | `dsm_diagnosis` | `dsm_diagnosis_code` |
| `AGE` | `age_group` | `age_group_code` |
| `RACE` | `race` | `race_code` |
| `ETHNIC` | `ethnicity` | `ethnicity_code` |
| `DETNLF` | `reason_not_in_labor_force_at_admission` | `reason_not_in_labor_force_at_admission_code` |
| `DETNLF_D` | `reason_not_in_labor_force_at_discharge` | `reason_not_in_labor_force_at_discharge_code` |
| `PRIMINC` | `primary_income_source` | `primary_income_source_code` |
| `SUB1` | `primary_substance_at_admission` | `primary_substance_at_admission_code` |
| `SUB2` | `secondary_substance_at_admission` | `secondary_substance_at_admission_code` |
| `SUB3` | `tertiary_substance_at_admission` | `tertiary_substance_at_admission_code` |
| `SUB1_D` | `primary_substance_at_discharge` | `primary_substance_at_discharge_code` |
| `SUB2_D` | `secondary_substance_at_discharge` | `secondary_substance_at_discharge_code` |
| `SUB3_D` | `tertiary_substance_at_discharge` | `tertiary_substance_at_discharge_code` |
| `ROUTE1` | `primary_substance_route` | `primary_substance_route_code` |
| `ROUTE2` | `secondary_substance_route` | `secondary_substance_route_code` |
| `ROUTE3` | `tertiary_substance_route` | `tertiary_substance_route_code` |
| `FREQ1` | `primary_substance_frequency_at_admission` | `primary_substance_frequency_at_admission_code` |
| `FREQ2` | `secondary_substance_frequency_at_admission` | `secondary_substance_frequency_at_admission_code` |
| `FREQ3` | `tertiary_substance_frequency_at_admission` | `tertiary_substance_frequency_at_admission_code` |
| `FREQ1_D` | `primary_substance_frequency_at_discharge` | `primary_substance_frequency_at_discharge_code` |
| `FREQ2_D` | `secondary_substance_frequency_at_discharge` | `secondary_substance_frequency_at_discharge_code` |
| `FREQ3_D` | `tertiary_substance_frequency_at_discharge` | `tertiary_substance_frequency_at_discharge_code` |
| `FRSTUSE1` | `primary_substance_age_at_first_use` | `primary_substance_age_at_first_use_code` |
| `FRSTUSE2` | `secondary_substance_age_at_first_use` | `secondary_substance_age_at_first_use_code` |
| `FRSTUSE3` | `tertiary_substance_age_at_first_use` | `tertiary_substance_age_at_first_use_code` |
| `HLTHINS` | `health_insurance` | `health_insurance_code` |
| `PRIMPAY` | `primary_payment_source` | `primary_payment_source_code` |
| `FREQ_ATND_SELF_HELP` | `self_help_attendance_at_admission` | `self_help_attendance_at_admission_code` |
| `FREQ_ATND_SELF_HELP_D` | `self_help_attendance_at_discharge` | `self_help_attendance_at_discharge_code` |
| `ALCFLG` | `alcohol_flag` | `alcohol_flag_code` |
| `COKEFLG` | `cocaine_flag` | `cocaine_flag_code` |
| `MARFLG` | `marijuana_flag` | `marijuana_flag_code` |
| `HERFLG` | `heroin_flag` | `heroin_flag_code` |
| `METHFLG` | `methadone_flag` | `methadone_flag_code` |
| `OPSYNFLG` | `other_opioids_flag` | `other_opioids_flag_code` |
| `PCPFLG` | `pcp_flag` | `pcp_flag_code` |
| `HALLFLG` | `hallucinogens_flag` | `hallucinogens_flag_code` |
| `MTHAMFLG` | `methamphetamine_flag` | `methamphetamine_flag_code` |
| `AMPHFLG` | `amphetamines_flag` | `amphetamines_flag_code` |
| `STIMFLG` | `other_stimulants_flag` | `other_stimulants_flag_code` |
| `BENZFLG` | `benzodiazepines_flag` | `benzodiazepines_flag_code` |
| `TRNQFLG` | `other_tranquilizers_flag` | `other_tranquilizers_flag_code` |
| `BARBFLG` | `barbiturates_flag` | `barbiturates_flag_code` |
| `SEDHPFLG` | `other_sedatives_flag` | `other_sedatives_flag_code` |
| `INHFLG` | `inhalants_flag` | `inhalants_flag_code` |
| `OTCFLG` | `over_the_counter_medication_flag` | `over_the_counter_medication_flag_code` |
| `OTHERFLG` | `other_substances_flag` | `other_substances_flag_code` |
| `DIVISION` | `census_division` | `census_division_code` |
| `REGION` | `census_region` | `census_region_code` |
| `IDU` | `injection_drug_use` | `injection_drug_use_code` |
| `ALCDRUG` | `alcohol_drug_use_category` | `alcohol_drug_use_category_code` |
| `CBSA2020` | `core_based_statistical_area` | `core_based_statistical_area_code` |
| `_source_file` | `source_file` | `source_file` |
| `_source_sha256` | `source_sha256` | `source_sha256` |
| `_source_release` | `source_release` | `source_release` |
| `_ingestion_run_id` | `ingestion_run_id` | `ingestion_run_id` |
| `_ingested_at` | `ingested_at` | `ingested_at` |

The table lists the naming convention for all source fields. Fields omitted from
the readable view remain available only in the detailed views/source tables.
`substances_used`, `substance_slot`, `substance_variable`, `substance_code`, and
`substance_name` retain their existing descriptive names.
