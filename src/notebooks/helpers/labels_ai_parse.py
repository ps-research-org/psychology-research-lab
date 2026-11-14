# Databricks notebook source
"""Optional Databricks AI document parsing. Review output; never publish labels here."""
import hashlib
import json
import re
from pathlib import Path


def run_job(spark, dbutils):
    from pyspark.sql import functions as F
    for name, default in dict(catalog='workspace', schema='', source_directory='',
                              source_release='', run_id='').items():
        dbutils.widgets.text(name, default)
    args = {name: dbutils.widgets.get(name) for name in
            ('catalog', 'schema', 'source_directory', 'source_release', 'run_id')}
    for name in ('catalog', 'schema'):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', args[name]):
            raise ValueError('Invalid catalog/schema')
    if not args['source_release'].strip():
        raise ValueError('source_release is required')
    directory = Path(args['source_directory'])
    boundary = Path(f"/Volumes/{args['catalog']}/{args['schema']}")
    if not directory.is_absolute() or not directory.resolve().is_relative_to(boundary):
        raise ValueError('PDFs must be in a Volume in the target environment')
    target = f"{args['catalog']}.{args['schema']}.teds_d_label_documents"
    spark.table(target).limit(0).collect()
    paths = sorted(p for p in directory.iterdir() if p.is_file() and not p.name.startswith('.') and p.suffix.lower() == '.pdf')
    if not paths:
        raise ValueError('No PDFs in labels directory')
    for path in paths:
        if path.stat().st_size > 100_000_000:
            raise ValueError('AI parsing supports PDFs up to 100 MB')
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        # Completed responses are cached; failed attempts can be retried.
        if (spark.table(target).where((F.col('source_release') == args['source_release']) &
                (F.col('source_sha256') == digest) & (F.col('review_status') == 'pending_review')).limit(1).count()):
            continue
        source = spark.createDataFrame([(content,)], 'content BINARY')
        # Availability/permissions failures surface as job failures, with no false success.
        response = source.selectExpr("to_json(ai_parse_document(content, map('version', '2.0', 'descriptionElementTypes', ''))) AS response").first()['response']
        parsed = json.loads(response)
        error = parsed.get('error_status')
        status = 'parse_error' if error else 'pending_review'
        row = spark.createDataFrame([(args['source_release'], str(path), digest, len(content),
                                      response, status, args['run_id'])],
                'source_release STRING, source_file STRING, source_sha256 STRING, file_size_bytes BIGINT, parsed_json STRING, review_status STRING, ingestion_run_id STRING')
        row = row.withColumn('recorded_at', F.current_timestamp())
        row.write.format('delta').mode('append').saveAsTable(target)
        if error:
            raise ValueError('AI document parsing reported an error; inspect teds_d_label_documents')
    print('AI parsing complete. Review teds_d_label_documents; no labels were published.')


if __name__ == '__main__':
    run_job(spark, dbutils)
