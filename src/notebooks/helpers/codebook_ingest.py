# Databricks notebook source
# MAGIC %pip install pypdf==6.21.4

# COMMAND ----------
"""Extract PDF/CSV labels into string Bronze with original-file provenance and batch receipts."""
import csv
import hashlib
import io
import json
import re
from pathlib import Path

PARSER_VERSION = 'teds-frequency-v1'


def validate_mappings(rows):
    result = {}
    for row in rows:
        variable = row['variable'].strip().upper()
        code = str(row['code']).strip()
        label = ' '.join(row['label'].split())
        if not re.fullmatch(r'[A-Z][A-Z0-9_]*', variable) or not code or not label:
            raise ValueError('Mappings require a valid variable, nonempty code and label')
        key = (variable, code)
        if key in result:
            raise ValueError(f'Duplicate mapping: {key}')
        result[key] = dict(row, variable=variable, code=code, label=label)
    if not result:
        raise ValueError('No label mappings extracted; review the source document')
    return list(result.values())


def parse_teds_pages(pages):
    """Read frequency tables, preserving physical pages and checking totals.

    Handles wrapped labels and LOS continuing on a second page. Text outside
    frequency tables is never treated as a mapping. Unknown table text fails closed.
    """
    rows, totals = [], {}
    variable = None
    active = False
    pending = ''
    pending_page = None
    for page_number, text in enumerate(pages, 1):
        active = False
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            heading = re.match(r'^([A-Z][A-Z0-9_]+):', line)
            if heading:
                if pending:
                    raise ValueError('Incomplete codebook row before variable heading')
                variable = heading[1]
                active = False
            if re.fullmatch(r'Value\s+Label\s+Frequency\s+%', line):
                if not variable:
                    raise ValueError('Frequency table without a variable heading')
                active = True
                continue
            if not active:
                continue
            total = re.fullmatch(r'Total\s+([\d,]+)\s+100\s*%', line)
            if total:
                if pending:
                    raise ValueError('Incomplete codebook row before total')
                if variable in totals:
                    raise ValueError(f'Duplicate total for {variable}')
                totals[variable] = int(total[1].replace(',', ''))
                active = False
                continue
            if not pending:
                if not re.match(r'^-?\d+\s+\S', line):
                    raise ValueError(f'Unrecognized table row on PDF page {page_number}: {line}')
                pending_page = page_number
            pending = (pending + ' ' + line).strip()
            match = re.fullmatch(r'(-?\d+)\s+(.+?)\s+([\d,]+)\s+\d+\s*(?:\.\s*\d+)?\s*%', pending)
            if match:
                rows.append(dict(variable=variable, code=match[1], label=match[2],
                                 frequency=int(match[3].replace(',', '')), pdf_page=pending_page))
                pending = ''
        if pending:
            raise ValueError(f'Incomplete codebook row on PDF page {page_number}')
    rows = validate_mappings(rows)
    counts = {}
    for row in rows:
        counts[row['variable']] = counts.get(row['variable'], 0) + row['frequency']
    if set(counts) != set(totals) or any(counts[v] != totals[v] for v in counts):
        raise ValueError('Codebook frequency totals do not reconcile; no mappings published')
    return rows


def parse_file(path):
    """Snapshot bytes once: checksum always describes the bytes actually parsed."""
    path = Path(path)
    if path.suffix.lower() not in {'.pdf', '.csv'}:
        raise ValueError(f'Unsupported label file extension: {path.suffix}')
    if path.stat().st_size > 100_000_000:
        raise ValueError('Label files are limited to 100 MB')
    content = path.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if path.suffix.lower() == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            raise ValueError('Encrypted PDFs are unsupported')
        rows = parse_teds_pages([page.extract_text() or '' for page in reader.pages])
        method = PARSER_VERSION
    elif path.suffix.lower() == '.csv':
        reader = csv.DictReader(io.StringIO(content.decode('utf-8-sig')), strict=True)
        if reader.fieldnames != ['variable', 'code', 'label']:
            raise ValueError('Label CSV header must be variable,code,label in that order')
        rows = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError('Malformed label CSV row')
            rows.append(dict(row, frequency=None, pdf_page=None))
        rows = validate_mappings(rows)
        method = 'mapping-csv-v1'
    else:
        raise ValueError(f'Unsupported label file extension: {path.suffix}')
    return dict(rows=rows, sha256=digest, size=len(content), method=method)


def prepare_directory(directory, allowed_variables):
    files = sorted(p for p in Path(directory).iterdir() if p.is_file() and not p.name.startswith('.'))
    if not files:
        raise ValueError('Labels directory is empty')
    merged = {}
    for path in files:
        parsed = parse_file(path)
        for row in parsed['rows']:
            if row['variable'] not in allowed_variables:
                raise ValueError(f"Unknown dataset variable: {row['variable']}")
            key = (row['variable'], row['code'])
            record = dict(row, source_file=str(path), source_sha256=parsed['sha256'],
                          file_size_bytes=parsed['size'], parser_method=parsed['method'])
            if key in merged:
                old = merged[key]
                # Identical bytes can safely appear under multiple filenames.
                if old['source_sha256'] == record['source_sha256']:
                    continue
                raise ValueError(f'Overlapping label sources for {key}; use one reviewed mapping per key')
            merged[key] = record
    return list(merged.values())


LABEL_COLUMNS = ['variable', 'code', 'label', 'pdf_page', 'codebook_frequency',
                 'file_size_bytes', 'parser_method']
METADATA_COLUMNS = ['_source_file', '_source_sha256', '_source_release',
                    '_ingestion_run_id', '_ingested_at']


def bronze_record(row):
    """Keep extracted source values as strings; Silver owns numeric conversion."""
    values = [row['variable'], row['code'], row['label'], row['pdf_page'],
              row['frequency'], row['file_size_bytes'], row['parser_method']]
    return tuple(None if value is None else str(value) for value in values)


def ingest_labels_to_bronze(spark, root, catalog, schema, directory, release, run_id,
                            target_table='teds_d_labels', silver_schema=None):
    from pyspark.sql import functions as F
    if not release.strip() or not run_id:
        raise ValueError('Source release and run ID are required')
    silver_schema = silver_schema or schema
    for name in (catalog, schema, silver_schema, target_table):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
            raise ValueError('Invalid catalog/schema/table')
    directory = Path(directory)
    boundary = Path(f'/Volumes/{catalog}/{schema}')
    if not directory.is_absolute() or not directory.resolve().is_relative_to(boundary):
        raise ValueError('Labels must be in a Volume in the target environment')
    target = f'{catalog}.{schema}.{target_table}'
    target_fields = spark.table(target).schema.fields
    expected = LABEL_COLUMNS + METADATA_COLUMNS
    if [f.name for f in target_fields] != expected or any(
            f.dataType.simpleString() != ('timestamp' if f.name == '_ingested_at' else 'string')
            for f in target_fields):
        raise ValueError('Bronze labels schema differs from the all-string contract')
    manifest = f'{catalog}.{schema}.ingestion_manifest'
    batches = f'{catalog}.{schema}.ingestion_batches'
    for table in (manifest, batches): spark.table(table).limit(0).collect()
    variables = {f.name for f in spark.table(f'{catalog}.{silver_schema}.teds_d').schema.fields
                 if not f.name.startswith('_')}
    rows = prepare_directory(directory, variables)
    missing = variables - {'CASEID', 'CBSA2020'} - {r['variable'] for r in rows}
    if missing:
        raise ValueError(f'Incomplete TEDS codebook coverage: {sorted(missing)}')
    groups = {}
    for row in rows: groups.setdefault(row['source_sha256'], []).append(row)
    utils = Path(root) / 'src/sql/utils'
    merge = (utils / 'ingest_csv_bronze.sql').read_text().replace(
        '{{key_predicate}}', 'target.variable = source.variable AND target.code = source.code')
    receipt_sql = (utils / 'record_bronze_manifest.sql').read_text()
    receipts = []
    for digest, mappings in groups.items():
        selected = spark.table(target).where(F.col('_source_sha256') == digest)
        if selected.where(F.col('_source_release') != release).limit(1).count():
            raise ValueError('Existing Bronze checksum belongs to another release')
        if selected.groupBy('variable', 'code').count().where('count > 1').limit(1).count():
            raise ValueError('Existing Bronze duplicate mappings prevent safe retry')
        source = spark.createDataFrame([bronze_record(r) for r in mappings],
                                      ', '.join(f'{name} STRING' for name in LABEL_COLUMNS))
        source = (source.withColumn('_source_file', F.lit(mappings[0]['source_file']))
                  .withColumn('_source_sha256', F.lit(digest))
                  .withColumn('_source_release', F.lit(release))
                  .withColumn('_ingestion_run_id', F.lit(run_id))
                  .withColumn('_ingested_at', F.current_timestamp()))
        source.createOrReplaceTempView('_bronze_csv_source')
        spark.sql(merge, args={'bronze_table': target}).collect()
        count = spark.table(target).where(F.col('_source_sha256') == digest).count()
        if count != len(mappings):
            raise ValueError('Bronze labels count mismatch; no batch published')
        receipt = (target, digest, release, mappings[0]['source_file'], None, None,
                   mappings[0]['file_size_bytes'], len(mappings), count, run_id)
        receipt_schema = ('target_table STRING, source_sha256 STRING, source_release STRING, '
                          'source_file STRING, source_url STRING, source_retrieved_at TIMESTAMP, '
                          'file_size_bytes BIGINT, source_row_count BIGINT, bronze_row_count BIGINT, ingestion_run_id STRING')
        frame = spark.createDataFrame([receipt], receipt_schema).withColumn('recorded_at', F.current_timestamp())
        frame.createOrReplaceTempView('_bronze_manifest_source')
        spark.sql(receipt_sql, args={'manifest_table': manifest}).collect()
        receipts.append((digest, mappings[0]['source_file'], len(mappings)))
    batch_id = hashlib.sha256((str(run_id) + '|' + target).encode()).hexdigest()
    batch = spark.createDataFrame([(batch_id, target, sha, release, file, count)
                                  for sha, file, count in receipts],
            'batch_id STRING, target_table STRING, source_sha256 STRING, source_release STRING, source_file STRING, source_row_count BIGINT')
    batch = batch.withColumn('recorded_at', F.current_timestamp())
    (batch.write.format('delta').mode('overwrite')
     .option('replaceWhere', f"batch_id = '{batch_id}' AND target_table = '{target}'").saveAsTable(batches))
    return dict(status='completed', batch_id=batch_id, source_release=release,
                source_row_count=len(rows), unique_files=len(receipts))


def run_job(spark, dbutils):
    for name, default in dict(source_root='', catalog='workspace', schema='', silver_schema='', source_directory='',
                              source_release='', run_id='', target_table='teds_d_labels').items():
        dbutils.widgets.text(name, default)
    args = {name: dbutils.widgets.get(name) for name in
            ('source_root', 'catalog', 'schema', 'silver_schema', 'source_directory', 'source_release', 'run_id', 'target_table')}
    if not args['source_root'].startswith('/Workspace/'):
        raise ValueError('Expected deployed source root')
    result = ingest_labels_to_bronze(spark, args['source_root'], args['catalog'], args['schema'],
                                    args['source_directory'], args['source_release'], args['run_id'], args['target_table'], args['silver_schema'])
    for key in ('batch_id', 'source_release', 'source_row_count', 'unique_files'):
        dbutils.jobs.taskValues.set(key=key, value=result[key])
    print(json.dumps(result))
    dbutils.notebook.exit(json.dumps(result))


if __name__ == '__main__':
    run_job(spark, dbutils)
