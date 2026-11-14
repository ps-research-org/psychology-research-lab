# Databricks notebook source
"""Reusable keyed CSV-to-Bronze ingestion with positional mapping and file provenance."""
import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
METADATA_COLUMNS = ["_source_file", "_source_sha256", "_source_release", "_ingestion_run_id", "_ingested_at"]

NULL_SENTINEL = "__PSYCHOLOGY_LAB_RESERVED_NULL__"


def fingerprint(path):
    sha = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        while True:
            block = stream.read(8 * 1024 * 1024)
            if not block: break
            size += len(block)
            sha.update(block)
    return sha.hexdigest(), size


def inspect_csv(path, expected_sha256="", expected_rows=None, expected_source_columns=None):
    digest, size = fingerprint(path)
    if expected_sha256 and digest != expected_sha256.lower():
        raise ValueError("Source checksum mismatch; preserve the file and review the release")
    count = 0
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream, strict=True)
        source_columns = next(reader, None)
        if not source_columns or any(not name.strip() for name in source_columns):
            raise ValueError("CSV header must contain nonempty column names")
        if len({name.casefold() for name in source_columns}) != len(source_columns):
            raise ValueError("CSV header has duplicate column names")
        if expected_source_columns is not None and source_columns != list(expected_source_columns):
            raise ValueError("CSV header differs from the configured contract (including order)")
        for row in reader:
            count += 1
            if len(row) != len(source_columns):
                raise ValueError(f"Wrong field count at CSV record {count}; no records loaded")
            if NULL_SENTINEL in row:
                raise ValueError("Reserved parser null marker occurs in source")
    if not count: raise ValueError("Empty source dataset")
    if expected_rows is not None and count != expected_rows:
        raise ValueError(f"Expected {expected_rows} records, found {count}")
    if fingerprint(path) != (digest, size):
        raise ValueError("Source file changed during inspection")
    return dict(sha256=digest, file_size_bytes=size, source_row_count=count, source_columns=source_columns)


def validate_location(path, catalog, schema):
    for name in (catalog, schema):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Catalog/schema must be simple identifiers")
    prefix = f"/Volumes/{catalog}/{schema}/"
    if not path.startswith(prefix) or ".." in Path(path).parts or Path(path).suffix.lower() != ".csv":
        raise ValueError("Input must be a CSV in the target environment's Volume")
    if any(c in path for c in "*?[]{}"):
        raise ValueError("Use one exact source file, not a glob")


def retrieval_time(value):
    if not value: return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None: raise ValueError("Retrieval timestamp must include its timezone")
    return parsed.astimezone(timezone.utc)


def column_mapping(source_columns, target_columns, key_columns):
    """Map each CSV header position to the deployed DDL's source-column position."""
    if not source_columns or any(not c.strip() for c in source_columns) or len({c.casefold() for c in source_columns}) != len(source_columns):
        raise ValueError("Source headers must be nonempty and unique")
    if target_columns[-len(METADATA_COLUMNS):] != METADATA_COLUMNS:
        raise ValueError("Target must end with the standard provenance columns in order")
    data_columns = target_columns[:-len(METADATA_COLUMNS)]
    if len(source_columns) != len(data_columns):
        raise ValueError("CSV and target source-column counts differ")
    if len(set(c.casefold() for c in target_columns)) != len(target_columns):
        raise ValueError("Duplicate target column names")
    if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) for name in target_columns):
        raise ValueError("Target columns must be simple SQL identifiers")
    if not key_columns or len(set(key_columns)) != len(key_columns) or not set(key_columns).issubset(data_columns):
        raise ValueError("Configure unique record key columns from the target source columns")
    return list(zip(source_columns, data_columns))


def ingest_csv_to_bronze(spark, root, catalog, schema, source_path, source_release, run_id,
                         target_table, manifest_table, key_columns, source_url,
                         expected_sha256="", expected_rows=None, expected_source_columns=None,
                         source_retrieved_at=""):
    from pyspark.sql import functions as F, types as T
    validate_location(source_path, catalog, schema)
    if not source_release or not run_id: raise ValueError("Release and run ID are required")
    downloaded_at = retrieval_time(source_retrieved_at)
    info = inspect_csv(source_path, expected_sha256, expected_rows, expected_source_columns)
    source_columns = info.pop("source_columns")
    for name in (target_table, manifest_table):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Table names must be simple SQL identifiers")
    if target_table == manifest_table: raise ValueError("Data and manifest tables must differ")
    bronze = f"{catalog}.{schema}.{target_table}"
    manifest = f"{catalog}.{schema}.{manifest_table}"
    target_schema = spark.table(bronze).schema
    mapping = column_mapping(source_columns, [f.name for f in target_schema], key_columns)
    data_columns = [target for source, target in mapping]
    if any(not isinstance(f.dataType, T.StringType) for f in target_schema if f.name != "_ingested_at"):
        raise ValueError("Bronze source/provenance fields must be STRING")
    if not isinstance(target_schema["_ingested_at"].dataType, T.TimestampType):
        raise ValueError("Bronze _ingested_at must be TIMESTAMP")
    digest = info["sha256"]
    target_file = spark.table(bronze).where(F.col("_source_sha256") == digest)
    receipt = spark.table(manifest).where(
        (F.col("target_table") == bronze) &
        (F.col("source_sha256") == digest) & (F.col("source_release") == source_release)).collect()
    if len(receipt) > 1: raise ValueError("Duplicate manifest receipts; investigate concurrent writers")
    if receipt:
        count = target_file.count()
        if count != info["source_row_count"] or count != receipt[0].bronze_row_count:
            raise ValueError("Manifest and Bronze counts disagree; refusing to silently skip")
        return dict(status="skipped_already_loaded", bronze_row_count=count, **info)
    if target_file.where(F.col("_source_release") != source_release).limit(1).count():
        raise ValueError("Identical file bytes already associated with another release")
    spark_schema = T.StructType([T.StructField(c, T.StringType(), True) for c in source_columns])
    source = (spark.read.schema(spark_schema).option("header", "true")
              .option("enforceSchema", "false").option("inferSchema", "false")
              .option("mode", "FAILFAST").option("encoding", "UTF-8")
              .option("multiLine", "true").option("quote", '"').option("escape", '"')
              .option("ignoreLeadingWhiteSpace", "false").option("ignoreTrailingWhiteSpace", "false")
              .option("nullValue", NULL_SENTINEL).option("emptyValue", "").csv(source_path)
              .toDF(*data_columns))  # Rename by ordinal position, not header-name matching.
    # Identity checks protect merge retry behavior. No research-domain recoding occurs here.
    missing_key = None
    for name in key_columns:
        condition = F.col(name).isNull() | (F.trim(F.col(name)) == "")
        missing_key = condition if missing_key is None else missing_key | condition
    if source.where(missing_key).limit(1).count():
        raise ValueError("Missing source record identity")
    if source.groupBy(*key_columns).count().where("count > 1").limit(1).count():
        raise ValueError("Duplicate source record identity; no data loaded")
    if source.count() != info["source_row_count"]:
        raise ValueError("Spark and CSV parser row counts differ")
    if target_file.groupBy(*key_columns).count().where("count > 1").limit(1).count():
        raise ValueError("Existing Bronze duplicates prevent safe retry")
    # Check original bytes again immediately before the write. Landing paths must remain immutable.
    if fingerprint(source_path) != (digest, info["file_size_bytes"]):
        raise ValueError("Source changed before commit")
    staged = (source.withColumn("_source_file", F.lit(source_path))
              .withColumn("_source_sha256", F.lit(digest))
              .withColumn("_source_release", F.lit(source_release))
              .withColumn("_ingestion_run_id", F.lit(run_id))
              .withColumn("_ingested_at", F.current_timestamp()))
    staged.createOrReplaceTempView("_bronze_csv_source")
    sql_root = Path(root) / "src/sql/utils"
    merge_sql = (sql_root / "ingest_csv_bronze.sql").read_text()
    predicate = " AND ".join(f"target.`{name}` = source.`{name}`" for name in key_columns)
    spark.sql(merge_sql.replace("{{key_predicate}}", predicate), args={"bronze_table":bronze}).collect()
    count = spark.table(bronze).where(F.col("_source_sha256") == digest).count()
    if count != info["source_row_count"]:
        raise ValueError("Committed Bronze row count mismatch; manifest not written")
    receipt_schema = "target_table STRING, source_sha256 STRING, source_release STRING, source_file STRING, source_url STRING, source_retrieved_at TIMESTAMP, file_size_bytes BIGINT, source_row_count BIGINT, bronze_row_count BIGINT, ingestion_run_id STRING"
    row = (bronze, digest, source_release, source_path, source_url, downloaded_at,
           info["file_size_bytes"], info["source_row_count"], count, run_id)
    receipt_df = spark.createDataFrame([row], schema=receipt_schema).withColumn("recorded_at", F.current_timestamp())
    receipt_df.createOrReplaceTempView("_bronze_manifest_source")
    spark.sql((sql_root / "record_bronze_manifest.sql").read_text(), args={"manifest_table":manifest}).collect()
    return dict(status="loaded", bronze_row_count=count, **info)


def discover_csv_files(directory):
    path = Path(directory)
    if not path.is_dir(): raise ValueError("Source directory does not exist")
    files = sorted(p for p in path.iterdir() if p.is_file() and not p.name.startswith(".") and p.suffix.lower() == ".csv")
    if not files: raise ValueError("Source directory contains no CSV files")
    return [str(p) for p in files]


def collect_file_receipts(files, ingest_one):
    receipts = {}
    for path in files:
        result = ingest_one(path)
        receipts.setdefault(result["sha256"], dict(result, source_file=path))
    return receipts


def ingest_directory_to_bronze(spark, root, catalog, schema, source_directory,
                               source_release, run_id, target_table, manifest_table,
                               batch_table, key_columns, source_url,
                               expected_source_columns=None, source_retrieved_at=""):
    from pyspark.sql import functions as F
    # Reuse the file boundary validation with a synthetic child name, before listing.
    validate_location(source_directory.rstrip("/") + "/_boundary_check.csv", catalog, schema)
    for name in (target_table, manifest_table, batch_table):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name): raise ValueError("Invalid table name")
    files = discover_csv_files(source_directory)
    batch_name = f"{catalog}.{schema}.{batch_table}"
    spark.table(batch_name)  # Require DDL provisioning before ingesting any file.
    target_name = f"{catalog}.{schema}.{target_table}"
    batch_id = hashlib.sha256((str(run_id) + "|" + target_name).encode()).hexdigest()
    def ingest_one(path):
        return ingest_csv_to_bronze(
            spark, root, catalog, schema, path, source_release, run_id,
            target_table, manifest_table, key_columns, source_url,
            expected_source_columns=expected_source_columns,
            source_retrieved_at=source_retrieved_at)
    receipts = collect_file_receipts(files, ingest_one)
    rows = [(batch_id, target_name, digest, source_release, result["source_file"], result["source_row_count"])
            for digest,result in receipts.items()]
    receipt_schema = "batch_id STRING, target_table STRING, source_sha256 STRING, source_release STRING, source_file STRING, source_row_count BIGINT"
    batch = spark.createDataFrame(rows, schema=receipt_schema).withColumn("recorded_at", F.current_timestamp())
    # Atomically publish the complete directory snapshot. A partial file failure never publishes a batch.
    (batch.write.format("delta").mode("overwrite")
     .option("replaceWhere", f"batch_id = '{batch_id}' AND target_table = '{target_name}'")
     .saveAsTable(batch_name))
    return dict(status="completed", batch_id=batch_id, files_discovered=len(files),
                unique_files=len(receipts), files_loaded=sum(r["status"] == "loaded" for r in receipts.values()),
                files_skipped=sum(r["status"] == "skipped_already_loaded" for r in receipts.values()),
                source_row_count=sum(r["source_row_count"] for r in receipts.values()))


def publish_task_values(dbutils, result, source_release):
    """Only publish batch identifiers and summary metrics; file receipts stay in Delta."""
    for key,value in {
        "batch_id":result["batch_id"],
        "source_row_count":result["source_row_count"],
        "source_release":source_release,
        "unique_files":result["unique_files"],
    }.items():
        dbutils.jobs.taskValues.set(key=key,value=value)


# COMMAND ----------
def run_job(spark, dbutils):
    """Run this same helper notebook for any configured CSV Bronze job."""
    import json

    for name, default in {
        "source_root":"", "catalog":"workspace", "schema":"", "source_directory":"",
        "target_table":"", "manifest_table":"bronze_ingestion_manifest", "batch_table":"bronze_ingestion_batches", "key_columns":"[]",
        "source_release":"", "source_url":"", "expected_source_columns":"",
        "source_retrieved_at":"", "run_id":""
    }.items():
        dbutils.widgets.text(name, default)
    root = dbutils.widgets.get("source_root")
    if not root.startswith("/Workspace/"): raise ValueError("Expected deployed source root")

    def string_list(name, optional=False):
        value = dbutils.widgets.get(name)
        if optional and not value: return None
        parsed = json.loads(value)
        if not isinstance(parsed, list) or not all(isinstance(item,str) for item in parsed):
            raise ValueError(f"{name} must be a JSON array of column names")
        return parsed

    result = ingest_directory_to_bronze(
        spark=spark, root=root,
        catalog=dbutils.widgets.get("catalog"), schema=dbutils.widgets.get("schema"),
        source_directory=dbutils.widgets.get("source_directory"),
        target_table=dbutils.widgets.get("target_table"),
        manifest_table=dbutils.widgets.get("manifest_table"),
        batch_table=dbutils.widgets.get("batch_table"),
        key_columns=string_list("key_columns"),
        source_release=dbutils.widgets.get("source_release"),
        source_url=dbutils.widgets.get("source_url"), run_id=dbutils.widgets.get("run_id"),
        expected_source_columns=string_list("expected_source_columns", optional=True),
        source_retrieved_at=dbutils.widgets.get("source_retrieved_at"))
    publish_task_values(dbutils, result, dbutils.widgets.get("source_release"))
    print(json.dumps(result, indent=2))
    dbutils.notebook.exit(json.dumps(result))


if __name__ == "__main__":
    run_job(spark, dbutils)
