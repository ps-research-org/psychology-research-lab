# Databricks notebook source
# MAGIC %pip install pypdf==6.21.4

# COMMAND ----------
"""Validated label ingestion. PDF tables are TEDS-specific; CSV mappings are generic."""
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


def run_job(spark, dbutils):
    from pyspark.sql import functions as F
    for name, default in dict(catalog='workspace', schema='', source_directory='',
                              source_release='', run_id='').items():
        dbutils.widgets.text(name, default)
    args = {name: dbutils.widgets.get(name) for name in
            ('catalog', 'schema', 'source_directory', 'source_release', 'run_id')}
    catalog, schema = args['catalog'], args['schema']
    for name in (catalog, schema):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
            raise ValueError('Invalid catalog or schema')
    directory = Path(args['source_directory'])
    boundary = Path(f'/Volumes/{catalog}/{schema}')
    if not directory.is_absolute() or not directory.resolve().is_relative_to(boundary):
        raise ValueError('Labels must be in a Volume in the target environment')
    if not args['source_release'].strip():
        raise ValueError('source_release is required')
    target = f'{catalog}.{schema}.teds_d_labels'
    spark.table(target).limit(0).collect()  # Provision the DDL before reading files.
    variables = {f.name for f in spark.table(f'{catalog}.{schema}.silver_teds_d').schema.fields
                 if not f.name.startswith('_')}
    rows = prepare_directory(directory, variables)  # Validate the WHOLE directory before writing.
    missing = variables - {'CASEID', 'CBSA2020'} - {r['variable'] for r in rows}
    if missing:
        raise ValueError(f'Incomplete TEDS codebook coverage: {sorted(missing)}')
    records = [(args['source_release'], r['variable'], r['code'], r['label'],
                r['pdf_page'], r['frequency'], r['source_file'], r['source_sha256'],
                r['file_size_bytes'], r['parser_method'], args['run_id']) for r in rows]
    schema_ddl = ('source_release STRING, variable STRING, code STRING, label STRING, '
                  'pdf_page INT, codebook_frequency BIGINT, source_file STRING, '
                  'source_sha256 STRING, file_size_bytes BIGINT, parser_method STRING, ingestion_run_id STRING')
    incoming = spark.createDataFrame(records, schema_ddl).withColumn('ingested_at', F.current_timestamp())
    existing = spark.table(target).where(F.col('source_release') == args['source_release'])
    if existing.groupBy('source_release', 'variable', 'code').count().where('count > 1').limit(1).count():
        raise ValueError('Existing lookup table contains duplicate keys')
    joined = incoming.alias('n').join(existing.alias('e'), ['source_release', 'variable', 'code'])
    if joined.where((F.col('n.label') != F.col('e.label')) |
                    (F.col('n.source_sha256') != F.col('e.source_sha256'))).limit(1).count():
        raise ValueError('Existing release has different labels/provenance; review and use a new release')
    incoming.createOrReplaceTempView('_incoming_teds_labels')
    spark.sql(f'''MERGE INTO {target} t USING _incoming_teds_labels s
        ON t.source_release = s.source_release AND t.variable = s.variable AND t.code = s.code
        WHEN NOT MATCHED THEN INSERT *''').collect()
    verified = incoming.alias('n').join(spark.table(target).alias('t'),
                                       ['source_release', 'variable', 'code'])
    if verified.count() != len(records):
        raise ValueError('Label publication row count mismatch')
    print(json.dumps(dict(status='completed', mappings=len(records),
                          variables=len({r['variable'] for r in rows}), source_release=args['source_release'])))


if __name__ == '__main__':
    run_job(spark, dbutils)
