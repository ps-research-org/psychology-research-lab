-- depends-on: src/sql/ddl/table/teds/teds_d.sql
-- depends-on: src/sql/ddl/table/mappings/teds_d_labels.sql

CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labeled')
AS
SELECT
    t.*,
    age_codes.label AS age_label,
    sex_codes.label AS sex_label,
    race_codes.label AS race_label,
    educ_codes.label AS educ_label
FROM IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d') AS t

LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS age_codes
    ON age_codes.variable = 'AGE'
    AND age_codes.code = t.AGE
    AND age_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS sex_codes
    ON sex_codes.variable = 'SEX'
    AND sex_codes.code = t.SEX
    AND sex_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS race_codes
    ON race_codes.variable = 'RACE'
    AND race_codes.code = t.RACE
    AND race_codes._source_release = t._source_release

LEFT JOIN IDENTIFIER(:catalog || '.' || :schema || '.silver_teds_d_labels') AS educ_codes
    ON educ_codes.variable = 'EDUC'
    AND educ_codes.code = t.EDUC
    AND educ_codes._source_release = t._source_release;
