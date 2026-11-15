# Databricks notebook source
"""Dev-only integration checks with synthetic records and disposable Delta tables."""
import json
import sys
import uuid
from datetime import datetime, timezone
from pyspark.sql import functions as F

for name, default in {'source_root': '', 'catalog': 'workspace', 'bronze_schema': '', 'silver_schema': '', 'gold_schema': ''}.items():
    dbutils.widgets.text(name, default)
root, catalog, bronze_schema, schema = [dbutils.widgets.get(n) for n in ('source_root', 'catalog', 'bronze_schema', 'silver_schema')]
assert root.startswith('/Workspace/') and (bronze_schema, schema, dbutils.widgets.get('gold_schema')) == ('bronze_dev', 'silver_dev', 'gold_dev'), 'Synthetic quality checks run only in dev'
sys.path.insert(0, root + '/src/notebooks')
from pathlib import Path
from helpers.quality import classify, load_rules, validate_and_record

suffix = uuid.uuid4().hex[:12]
names = {kind: f'_quality_check_{suffix}_{kind}' for kind in ('source', 'target', 'runs', 'quarantine')}
qualified = {kind: f'{catalog}.{schema}.{name}' for kind, name in names.items()}
created = []
try:
    for kind, template in [('source', f'{bronze_schema}.teds_d_labels'), ('target', f'{schema}.teds_d_labels'),
                           ('runs', f'{schema}.data_quality_runs'), ('quarantine', f'{schema}.quarantine_records')]:
        spark.sql(f'CREATE TABLE {qualified[kind]} LIKE {catalog}.{template}').collect()
        created.append(qualified[kind])
    now = datetime.now(timezone.utc)
    bad_sha, good_sha = 'a' * 64, 'b' * 64
    release = 'synthetic-quality-test'
    payloads = [
        ('PSOURCE', '7', 'Court', '41', '1', '100', 'fixture'),
        ('PSOURCE', '-9', 'Missing', None, None, '100', 'fixture'),
        ('PSOURCE', 'oops', 'Bad numeric representation', '41', '1', '100', 'fixture'),
        ('', '2', 'Missing variable identity', '41', '1', '100', 'fixture'),
        ('REASON', '1', 'Zero page', '0', '1', '100', 'fixture'),
        ('AGE', '1', 'Negative frequency', '41', '-1', '100', 'fixture'),
        ('SEX', '01', 'Duplicate after cast', '41', '1', '100', 'fixture'),
        ('SEX', '1', 'Duplicate after cast', '41', '1', '100', 'fixture'),
    ]
    source_schema = spark.table(qualified['source']).schema
    def frame(payload, digest):
        return spark.createDataFrame([tuple(row) + ('/synthetic/fixture.csv', digest, release, 'synthetic-run', now)
                                      for row in payload], source_schema)
    frame(payloads, bad_sha).write.format('delta').mode('append').saveAsTable(qualified['source'])
    def run(digest, count):
        # Test the importable quality module and the production SQL, not notebook imports.
        source = spark.table(qualified['source']).where(F.col('_source_sha256') == digest)
        types = {f.name: f.dataType.simpleString() for f in spark.table(qualified['target']).schema.fields}
        rules = load_rules(root, 'config/data_quality/teds_d_labels.json', [n for n in types if not n.startswith('_')])
        validate_and_record(spark, source, types, ['variable', 'code'], rules, {}, {},
                            qualified['source'], qualified['target'], digest, release, digest, count,
                            qualified['runs'], qualified['quarantine'])
        before = spark.table(qualified['target']).where(F.col('_source_sha256') == digest).count()
        sql = (Path(root) / 'src/sql/tasks/teds/ingest_teds_d_labels_silver.sql').read_text()
        spark.sql(sql, args=dict(source_table=qualified['source'], target_table=qualified['target'],
                                source_sha256=digest, source_release=release)).collect()
        after = spark.table(qualified['target']).where(F.col('_source_sha256') == digest).count()
        assert after == count
        return dict(rows_added=after-before)
    for attempt in range(2):
        try:
            run(bad_sha, 8)
        except ValueError as exc:
            assert 'invalid rows quarantined' in str(exc), str(exc)
        else:
            raise AssertionError('Invalid fixture unexpectedly reached Silver')
        assert spark.table(qualified['target']).count() == 0, 'Blocked file wrote Silver rows'
        summary = spark.table(qualified['runs']).first()
        assert (summary.source_row_count, summary.valid_row_count, summary.quarantined_row_count) == (8, 2, 6)
        assert spark.table(qualified['runs']).count() == 1, 'Retry duplicated the validation receipt'
        assert spark.table(qualified['quarantine']).agg(F.sum('occurrences')).first()[0] == 6, 'Retry duplicated quarantined rows'
    frame(payloads[:2], good_sha).write.format('delta').mode('append').saveAsTable(qualified['source'])
    assert run(good_sha, 2)['rows_added'] == 2
    assert run(good_sha, 2)['rows_added'] == 0
    assert spark.table(qualified['target']).where('code = -9').count() == 1
    assert spark.table(qualified['source']).count() == 10, 'Original rejected Bronze rows must remain'
    # Domain membership and nonresponse classification on synthetic observation rows.
    rules = dict(version='synthetic-domain-v1', required_columns=['CASEID', 'PSOURCE', 'ALCDRUG'], positive_columns=[], nonnegative_columns=[])
    sample = spark.createDataFrame([('1', '7', '-9'), ('2', '-9', '-9'), ('3', '999', '-9')],
                                   'CASEID STRING, PSOURCE STRING, ALCDRUG STRING')
    tagged = classify(sample, {'CASEID': 'bigint', 'PSOURCE': 'int', 'ALCDRUG': 'int'}, ['CASEID'], rules,
                      {'PSOURCE': [-9, 7], 'ALCDRUG': [-9]}, {'PSOURCE': [-9]})
    rows = {r.CASEID: r for r in tagged.collect()}
    assert rows['1']['_dq_errors'] == [] and rows['1']['_dq_missing'] == []
    assert rows['2']['_dq_errors'] == [] and rows['2']['_dq_missing'] == ['PSOURCE']
    assert rows['3']['_dq_errors'] == ['invalid_code:PSOURCE']
    try:
        validate_and_record(spark, sample, {'CASEID': 'bigint', 'PSOURCE': 'int', 'ALCDRUG': 'int'},
                            ['CASEID'], rules, {'PSOURCE': [-9, 7], 'ALCDRUG': [-9]}, {'PSOURCE': [-9]},
                            qualified['source'], qualified['target'], 'c' * 64, release, 'c' * 64, 3,
                            qualified['runs'], qualified['quarantine'])
    except ValueError as exc:
        assert 'invalid rows quarantined' in str(exc)
    else:
        raise AssertionError('Unknown domain code was not blocked')
    domain = spark.table(qualified['runs']).where(F.col('source_sha256') == 'c' * 64).first()
    assert (domain.valid_row_count, domain.quarantined_row_count, domain.expected_missing_row_count) == (2, 1, 1)
    print(json.dumps(dict(status='passed', invalid_fixture_rows=8, quarantined_rows=6,
                          valid_rows=2, retry_duplicates=0, corrected_source_silver_rows=2)))
finally:
    for table in reversed(created):
        spark.sql(f'DROP TABLE IF EXISTS {table}').collect()
