"""Shared strict validation and persisted quarantine, without Python row UDFs."""
import hashlib
import json
import re
from pathlib import Path

INTEGER_TYPES = {'tinyint', 'smallint', 'int', 'bigint'}


def load_rules(root, relative, columns):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts or path.parts[:2] != ('config', 'data_quality') or path.suffix != '.json':
        raise ValueError('Quality rules must be a JSON file under config/data_quality')
    resolved = (Path(root) / path).resolve()
    resolved.relative_to(Path(root).resolve() / 'config/data_quality')
    rules = json.loads(resolved.read_text())
    allowed = {'version', 'required_columns', 'code_lookup_table', 'code_exempt_columns',
               'missing_codes', 'positive_columns', 'nonnegative_columns', 'max_invalid_rows'}
    if set(rules) - allowed or not rules.get('version') or rules.get('max_invalid_rows') != 0:
        raise ValueError('Quality rules require a version and zero-invalid-row blocking policy')
    for key in ('required_columns', 'code_exempt_columns', 'positive_columns', 'nonnegative_columns'):
        values = rules.get(key, [])
        if key == 'required_columns' and values == 'all':
            values = list(columns)
        if not isinstance(values, list) or len(set(values)) != len(values) or not set(values).issubset(columns):
            raise ValueError(f'Unknown or duplicate quality columns: {key}')
        rules[key] = values
    missing = rules.setdefault('missing_codes', {})
    if not isinstance(missing, dict) or not set(missing).issubset(columns):
        raise ValueError('Missing-code configuration contains unknown columns')
    if any(not isinstance(codes, list) or not all(type(c) is int for c in codes) for codes in missing.values()):
        raise ValueError('Missing codes must be integer lists')
    lookup = rules.get('code_lookup_table', '')
    if lookup and not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', lookup):
        raise ValueError('Invalid code lookup table name')
    return rules


def code_maps(rows, expected_columns):
    """Approved lookup labels identify nonresponse only when they start with Missing.

    For example, 'Some attendance, frequency is unknown' is a valid category,
    and '-9: No substances reported' is not classified as nonresponse.
    """
    allowed, missing, seen = {}, {}, set()
    for row in rows:
        variable, code, label = row['variable'], row['code'], row['label']
        if variable not in expected_columns or type(code) is not int or not label or not label.strip():
            raise ValueError('Invalid reference codebook mapping')
        if (variable, code) in seen:
            raise ValueError('Duplicate reference codebook mapping')
        seen.add((variable, code))
        allowed.setdefault(variable, []).append(code)
        if label.strip().lower().startswith('missing'):
            missing.setdefault(variable, []).append(code)
    if set(allowed) != set(expected_columns):
        raise ValueError('Reference codebook coverage is incomplete for this release')
    return ({v: sorted(c) for v, c in allowed.items()}, {v: sorted(c) for v, c in missing.items()})


def rule_fingerprint(rules, types, allowed, missing):
    payload = json.dumps([rules, types, allowed, missing], sort_keys=True, separators=(',', ':'))
    return rules['version'] + ':' + hashlib.sha256(payload.encode()).hexdigest()


def classify(source, target_types, keys, rules, allowed=None, missing=None):
    from pyspark.sql import functions as F, Window
    allowed, missing = allowed or {}, missing or {}
    if any(name.startswith('_dq_') for name in source.columns):
        raise ValueError('Source uses reserved quality column prefix')
    errors, nonresponse = [], []
    converted = {}
    for name, kind in target_types.items():
        if name.startswith('_'):
            continue
        value, text = F.col(name), F.trim(F.col(name))
        nonblank = value.isNotNull() & (text != '')
        typed = value if kind == 'string' else F.expr(f"TRY_CAST(NULLIF(TRIM(`{name}`), '') AS {kind})")
        converted[name] = typed
        invalid = nonblank & typed.isNull()
        if kind in INTEGER_TYPES:
            invalid = invalid | (nonblank & ~text.rlike(r'^[+-]?[0-9]+$'))
        errors.append(F.when(invalid, F.lit('invalid_type:' + name)))
        if name in rules['required_columns'] or name in keys:
            errors.append(F.when(~nonblank, F.lit('missing_required:' + name)))
        if name in allowed:
            errors.append(F.when(nonblank & ~invalid & ~typed.isin(allowed[name]), F.lit('invalid_code:' + name)))
        if name in missing:
            nonresponse.append(F.when(nonblank & ~invalid & typed.isin(missing[name]), F.lit(name)))
        if name in rules['positive_columns']:
            errors.append(F.when(nonblank & ~invalid & (typed <= 0), F.lit('not_positive:' + name)))
        if name in rules['nonnegative_columns']:
            errors.append(F.when(nonblank & ~invalid & (typed < 0), F.lit('negative:' + name)))
    result = source
    key_names = []
    for i, key in enumerate(keys):
        name = f'_dq_key_{i}'
        result = result.withColumn(name, converted[key])
        key_names.append(name)
    complete_key = F.lit(True)
    for name in key_names:
        complete_key = complete_key & F.col(name).isNotNull() & (F.trim(F.col(name).cast('string')) != '')
    result = result.withColumn('_dq_key_count', F.count(F.lit(1)).over(Window.partitionBy(*key_names)))
    errors.append(F.when(complete_key & (F.col('_dq_key_count') > 1), F.lit('duplicate_typed_key')))
    empty = F.array().cast('array<string>')
    result = result.withColumn('_dq_errors', F.filter(F.array(*errors), lambda x: x.isNotNull()))
    result = result.withColumn('_dq_missing', F.filter(F.array(*nonresponse), lambda x: x.isNotNull()) if nonresponse else empty)
    return result.drop(*key_names, '_dq_key_count')


def validate_and_record(spark, source, target_types, keys, rules, allowed, missing,
                        source_name, target_name, digest, release, batch_id, expected_count,
                        metrics_table, quarantine_table):
    from pyspark.sql import functions as F
    for name in (metrics_table, quarantine_table, source_name, target_name):
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*', name):
            raise ValueError('Invalid quality table name')
    for table in (metrics_table, quarantine_table): spark.table(table).limit(0).collect()
    version = rule_fingerprint(rules, target_types, allowed, missing)
    validation_id = hashlib.sha256(json.dumps([batch_id, source_name, target_name, digest, release, version]).encode()).hexdigest()
    tagged = classify(source, target_types, keys, rules, allowed, missing)
    summary = tagged.agg(F.count('*').alias('total'),
                        F.sum(F.when(F.size('_dq_errors') > 0, 1).otherwise(0)).alias('invalid'),
                        F.sum(F.when(F.size('_dq_missing') > 0, 1).otherwise(0)).alias('missing')).first()
    total, invalid, missing_rows = summary['total'], summary['invalid'] or 0, summary['missing'] or 0
    if total != expected_count:
        raise ValueError('Validation input does not reconcile with measured Bronze count')
    reasons = {r['reason']: r['count'] for r in tagged.select(F.explode('_dq_errors').alias('reason')).groupBy('reason').count().collect()}
    missing_counts = {r['variable']: r['count'] for r in tagged.select(F.explode('_dq_missing').alias('variable')).groupBy('variable').count().collect()}
    rejected = (tagged.where(F.size('_dq_errors') > 0)
                .select(F.to_json(F.struct(*[F.col(c) for c in source.columns]), {'ignoreNullFields': 'false'}).alias('raw_record_json'),
                        F.col('_dq_errors').alias('reasons'))
                .groupBy('raw_record_json', 'reasons').count().withColumnRenamed('count', 'occurrences'))
    rejected = (rejected.withColumn('validation_id', F.lit(validation_id))
                .withColumn('source_table', F.lit(source_name)).withColumn('target_table', F.lit(target_name))
                .withColumn('source_sha256', F.lit(digest)).withColumn('source_release', F.lit(release))
                .withColumn('record_sha256', F.sha2('raw_record_json', 256)).withColumn('recorded_at', F.current_timestamp()))
    fields = ['validation_id', 'source_table', 'target_table', 'source_sha256', 'source_release',
              'record_sha256', 'raw_record_json', 'reasons', 'occurrences', 'recorded_at']
    (rejected.select(*fields).write.format('delta').mode('overwrite')
     .option('replaceWhere', f"validation_id = '{validation_id}'").saveAsTable(quarantine_table))
    stored = spark.table(quarantine_table).where(F.col('validation_id') == validation_id).agg(F.sum('occurrences')).first()[0] or 0
    if stored != invalid:
        raise ValueError('Quarantine persistence count mismatch; Silver blocked')
    row = (validation_id, batch_id, source_name, target_name, digest, release, version,
           total, total-invalid, invalid, missing_rows, json.dumps(reasons, sort_keys=True),
           json.dumps(missing_counts, sort_keys=True), 'blocked' if invalid else 'passed')
    schema = ('validation_id STRING, batch_id STRING, source_table STRING, target_table STRING, '
              'source_sha256 STRING, source_release STRING, rule_version STRING, source_row_count BIGINT, '
              'valid_row_count BIGINT, quarantined_row_count BIGINT, expected_missing_row_count BIGINT, '
              'reason_counts_json STRING, missing_counts_json STRING, status STRING')
    record = spark.createDataFrame([row], schema).withColumn('recorded_at', F.current_timestamp())
    record.createOrReplaceTempView('_quality_run_source')
    spark.sql(f'''MERGE INTO {metrics_table} t USING _quality_run_source s ON t.validation_id = s.validation_id
                  WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *''').collect()
    result = dict(validation_id=validation_id, input_rows=total, valid_rows=total-invalid,
                  quarantined_rows=invalid, expected_missing_rows=missing_rows, status='blocked' if invalid else 'passed')
    print(json.dumps(result))  # Aggregate counts only; never print rejected source values.
    if invalid:
        raise ValueError(f'{invalid} invalid rows quarantined; zero-invalid-row policy blocked Silver (validation_id={validation_id})')
    return result
