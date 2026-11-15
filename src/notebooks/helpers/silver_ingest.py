# Databricks notebook source
"""Reusable Bronze-to-Silver validation and execution of a dataset-specific SQL task."""
import re
from pathlib import Path

METADATA_COLUMNS = ["_source_file", "_source_sha256", "_source_release", "_ingestion_run_id", "_ingested_at"]
INTEGER_TYPES = {"tinyint", "smallint", "int", "bigint"}


def validate_contract(source_types, target_types, key_columns):
    """Check declared table contracts before evaluating any source records."""
    names = list(target_types)
    if list(source_types) != names:
        raise ValueError("Bronze and Silver column names/order must match")
    if names[-len(METADATA_COLUMNS):] != METADATA_COLUMNS:
        raise ValueError("Both tables must end with standard provenance columns")
    data_columns = names[:-len(METADATA_COLUMNS)]
    if not data_columns or not key_columns or not set(key_columns).issubset(data_columns):
        raise ValueError("Configure record keys from the source columns")
    if len(set(key_columns)) != len(key_columns): raise ValueError("Duplicate key columns")
    for name in names:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Columns must be simple SQL identifiers")
        if name in METADATA_COLUMNS:
            expected = "timestamp" if name == "_ingested_at" else "string"
            if source_types[name] != expected or target_types[name] != expected:
                raise ValueError(f"Provenance type mismatch: {name}")
        else:
            if source_types[name] != "string": raise ValueError(f"Bronze field must be string: {name}")
            if not re.fullmatch(r"(?:string|tinyint|smallint|int|bigint|float|double|boolean|date|timestamp|decimal\(\d+,\d+\))", target_types[name]):
                raise ValueError(f"Unsupported Silver target type: {name}")
    return data_columns


def task_file(root, relative):
    path = Path(relative)
    base = Path("src/sql/tasks")
    if path.is_absolute() or ".." in path.parts or path.parts[:len(base.parts)] != base.parts or path.suffix != ".sql":
        raise ValueError("SQL task must be a file under src/sql/tasks")
    resolved = (Path(root) / path).resolve()
    resolved.relative_to(Path(root).resolve() / base)
    if not resolved.is_file(): raise ValueError("SQL task file not found")
    return resolved


def ingest_to_silver(spark, root, catalog, schema, source_table, target_table,
                     sql_file, source_sha256, source_release, key_columns, source_row_count=None, unique_per_release=False, quality_rules="", batch_id="", quality_tables=None, source_schema=None):
    from pyspark.sql import functions as F
    source_schema = source_schema or schema
    for value in (catalog, schema, source_schema, source_table, target_table):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("Catalog, schema, and table names must be simple identifiers")
    if source_schema == schema and source_table == target_table: raise ValueError("Bronze and Silver tables must differ")
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256): raise ValueError("Select one source SHA-256")
    if not source_release: raise ValueError("Select one source release")
    sql = task_file(root, sql_file).read_text()
    source_name, target_name = f"{catalog}.{source_schema}.{source_table}", f"{catalog}.{schema}.{target_table}"
    source_all = spark.table(source_name)
    target_all = spark.table(target_name)
    source_types = {f.name:f.dataType.simpleString() for f in source_all.schema}
    target_types = {f.name:f.dataType.simpleString() for f in target_all.schema}
    data_columns = validate_contract(source_types, target_types, key_columns)
    source = source_all.where((F.col("_source_sha256") == source_sha256) &
                              (F.col("_source_release") == source_release))
    source_count = source.count()
    if not source_count: raise ValueError("No Bronze records for the selected release/checksum")
    if source_row_count is not None and source_count != source_row_count:
        raise ValueError("Bronze source row count differs from the upstream measured source count")
    if quality_rules:
        from helpers.quality import load_rules, code_maps, validate_and_record
        rules = load_rules(root, quality_rules, data_columns)
        allowed, missing = {}, dict(rules['missing_codes'])
        if rules.get('code_lookup_table'):
            lookup = spark.table(f"{catalog}.{schema}.{rules['code_lookup_table']}")
            rows = [r.asDict() for r in lookup.where(F.col('_source_release') == source_release)
                    .select('variable', 'code', 'label', '_source_sha256').collect()]
            expected = set(data_columns) - set(rules['code_exempt_columns'])
            allowed, reference_missing = code_maps(rows, expected)
            rules = dict(rules, reference_source_sha256=sorted({r['_source_sha256'] for r in rows}))
            for name, codes in reference_missing.items():
                missing[name] = sorted(set(missing.get(name, [])) | set(codes))
        metrics_table, quarantine_table = quality_tables or (f"{catalog}.{schema}.data_quality_runs", f"{catalog}.{schema}.quarantine_records")
        validate_and_record(spark, source, target_types, key_columns, rules, allowed, missing,
                            source_name, target_name, source_sha256, source_release, batch_id,
                            source_count, metrics_table, quarantine_table)
    projected, invalid = [], []
    for name in data_columns:
        value = F.col(name)
        nonblank = value.isNotNull() & (F.trim(value) != "")
        target_type = target_types[name]
        expression = f"TRY_CAST(NULLIF(TRIM(`{name}`), '') AS {target_type})"
        converted = F.expr(expression) if target_type != "string" else value
        bad = nonblank & converted.isNull()
        if target_type in INTEGER_TYPES:
            bad = bad | (nonblank & ~F.trim(value).rlike(r"^[+-]?[0-9]+$"))
        invalid.append(F.sum(F.when(bad,1).otherwise(0)).alias(name))
        projected.append(converted.alias(name))
    errors = {name:count for name,count in source.agg(*invalid).first().asDict().items() if count}
    if errors: raise ValueError(f"Invalid Silver conversions by column; no write performed: {errors}")
    typed = source.select(*projected, *[F.col(c) for c in METADATA_COLUMNS])
    null_key = None
    for name in key_columns:
        condition = F.col(name).isNull() | (F.trim(F.col(name).cast("string")) == "")
        null_key = condition if null_key is None else null_key | condition
    if typed.where(null_key).limit(1).count(): raise ValueError("Missing typed record identity")
    if typed.groupBy(*key_columns).count().where("count > 1").limit(1).count():
        raise ValueError("Keys collide after type conversion; no write performed")
    if unique_per_release:
        # Lookup tables need one label per release/key even across different files.
        release_rows = target_all.where(F.col("_source_release") == source_release)
        if release_rows.groupBy(*key_columns).count().where("count > 1").limit(1).count():
            raise ValueError("Existing Silver release contains duplicate lookup keys")
        overlap = typed.alias("s").join(release_rows.alias("t"), key_columns)
        if overlap.where(~F.col("t._source_sha256").eqNullSafe(F.lit(source_sha256))).limit(1).count():
            raise ValueError("Lookup keys already belong to a different source checksum in this release; review before publishing")
    target_file = target_all.where(F.col("_source_sha256") == source_sha256)
    if target_file.where(F.col("_source_release") != source_release).limit(1).count():
        raise ValueError("Existing Silver checksum belongs to another release")
    if target_file.groupBy(*key_columns).count().where("count > 1").limit(1).count():
        raise ValueError("Existing Silver duplicates prevent safe merge")
    before = target_file.count()
    # The reviewed dataset SQL owns the projection and insert-only merge.
    spark.sql(sql, args={"source_table":source_name, "target_table":target_name,
                        "source_sha256":source_sha256, "source_release":source_release}).collect()
    after = spark.table(target_name).where(F.col("_source_sha256") == source_sha256).count()
    if after != source_count: raise ValueError("Silver count differs from selected Bronze count")
    return dict(status="merged", source_row_count=source_count, silver_row_count=after,
                rows_added=after-before, source_sha256=source_sha256, source_release=source_release)


def ingest_batch_to_silver(spark, root, catalog, schema, source_table, target_table,
                           sql_file, batch_table, batch_id, source_release, key_columns, unique_per_release=False, quality_rules="", source_schema=None):
    from pyspark.sql import functions as F
    source_schema = source_schema or schema
    for name in (catalog,schema,source_schema,source_table,target_table,batch_table):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",name): raise ValueError("Invalid table identifier")
    if not re.fullmatch(r"[0-9a-f]{64}",batch_id): raise ValueError("Invalid upstream batch ID")
    receipts = (spark.table(f"{catalog}.{source_schema}.{batch_table}")
                .where((F.col("batch_id") == batch_id) &
                       (F.col("target_table") == f"{catalog}.{source_schema}.{source_table}"))
                .orderBy("source_file").collect())
    if not receipts: raise ValueError("No completed Bronze file receipts for this batch")
    digests = [r.source_sha256 for r in receipts]
    if len(set(digests)) != len(digests): raise ValueError("Duplicate file receipts in Bronze batch")
    if any(r.source_release != source_release for r in receipts):
        raise ValueError("Batch release differs from the requested release")
    results = [ingest_to_silver(
        spark,root,catalog,schema,source_table,target_table,sql_file,
        row.source_sha256,row.source_release,key_columns,row.source_row_count,unique_per_release,quality_rules,batch_id,source_schema=source_schema) for row in receipts]
    return dict(status="completed",batch_id=batch_id,files_processed=len(results),
                source_row_count=sum(r["source_row_count"] for r in results),
                silver_row_count=sum(r["silver_row_count"] for r in results),
                rows_added=sum(r["rows_added"] for r in results))


# COMMAND ----------
def run_job(spark, dbutils):
    import json
    for name, default in {
        "source_root":"", "catalog":"workspace", "schema":"", "source_schema":"", "source_table":"",
        "target_table":"", "sql_file":"", "batch_id":"", "batch_table":"ingestion_batches",
        "source_release":"", "key_columns":"[]", "unique_per_release":"false", "quality_rules":""
    }.items():
        dbutils.widgets.text(name, default)
    root = dbutils.widgets.get("source_root")
    if not root.startswith("/Workspace/"): raise ValueError("Expected deployed source root")
    import sys
    if root + "/src/notebooks" not in sys.path: sys.path.insert(0, root + "/src/notebooks")
    keys = json.loads(dbutils.widgets.get("key_columns"))
    if not isinstance(keys,list) or not all(isinstance(k,str) for k in keys):
        raise ValueError("key_columns must be a JSON array of column names")
    uniqueness = dbutils.widgets.get("unique_per_release").lower()
    if uniqueness not in ("true", "false"): raise ValueError("unique_per_release must be true or false")
    result = ingest_batch_to_silver(
        spark, root, dbutils.widgets.get("catalog"), dbutils.widgets.get("schema"),
        dbutils.widgets.get("source_table"), dbutils.widgets.get("target_table"),
        dbutils.widgets.get("sql_file"), dbutils.widgets.get("batch_table"),
        dbutils.widgets.get("batch_id"), dbutils.widgets.get("source_release"), keys, uniqueness == "true", dbutils.widgets.get("quality_rules"), source_schema=dbutils.widgets.get("source_schema"))
    dbutils.jobs.taskValues.set(key="silver_row_count",value=result["silver_row_count"])
    dbutils.jobs.taskValues.set(key="rows_added",value=result["rows_added"])
    print(json.dumps(result,indent=2))
    dbutils.notebook.exit(json.dumps(result))


if __name__ == "__main__":
    run_job(spark,dbutils)
