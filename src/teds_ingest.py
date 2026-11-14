"""Inspect a landed TEDS CSV and ingest it into an existing Bronze Delta table."""
import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from teds_contract import SOURCE_COLUMNS, METADATA_COLUMNS

NULL_SENTINEL = "__PSYCHOLOGY_LAB_RESERVED_NULL__"
DEFAULT_SOURCE_URL = "https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles"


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


def inspect_csv(path, expected_sha256="", expected_rows=None):
    digest, size = fingerprint(path)
    if expected_sha256 and digest != expected_sha256.lower():
        raise ValueError("Source checksum mismatch; preserve the file and review the release")
    count = 0
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != SOURCE_COLUMNS:
            raise ValueError("CSV header differs from the TEDS-D 2024 contract (including order)")
        for row in reader:
            count += 1
            if len(row) != len(SOURCE_COLUMNS):
                raise ValueError(f"Wrong field count at CSV record {count}; no records loaded")
            if NULL_SENTINEL in row:
                raise ValueError("Reserved parser null marker occurs in source")
    if not count: raise ValueError("Empty source dataset")
    if expected_rows is not None and count != expected_rows:
        raise ValueError(f"Expected {expected_rows} records, found {count}")
    if fingerprint(path) != (digest, size):
        raise ValueError("Source file changed during inspection")
    return dict(sha256=digest, file_size_bytes=size, source_row_count=count)


def validate_location(path, catalog, schema):
    for name in (catalog, schema):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise ValueError("Catalog/schema must be simple identifiers")
    prefix = f"/Volumes/{catalog}/{schema}/"
    if not path.startswith(prefix) or ".." in Path(path).parts or not path.endswith(".csv"):
        raise ValueError("Input must be a CSV in the target environment's Volume")
    if any(c in path for c in "*?[]{}"):
        raise ValueError("Use one exact source file, not a glob")


def retrieval_time(value):
    if not value: return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None: raise ValueError("Retrieval timestamp must include its timezone")
    return parsed.astimezone(timezone.utc)


def ingest(spark, root, catalog, schema, source_path, source_release, run_id,
           expected_sha256="", expected_rows=None, source_url=DEFAULT_SOURCE_URL,
           source_retrieved_at=""):
    from pyspark.sql import functions as F, types as T
    validate_location(source_path, catalog, schema)
    if not source_release or not run_id: raise ValueError("Release and run ID are required")
    downloaded_at = retrieval_time(source_retrieved_at)
    info = inspect_csv(source_path, expected_sha256, expected_rows)
    bronze = f"{catalog}.{schema}.bronze_teds_d"
    manifest = f"{catalog}.{schema}.teds_ingestion_manifest"
    target_schema = spark.table(bronze).schema
    if [f.name for f in target_schema] != SOURCE_COLUMNS + METADATA_COLUMNS:
        raise ValueError("Bronze table columns differ from contract; review its DDL/migration")
    if any(not isinstance(f.dataType, T.StringType) for f in target_schema if f.name != "_ingested_at"):
        raise ValueError("Bronze source/provenance fields must be STRING")
    if not isinstance(target_schema["_ingested_at"].dataType, T.TimestampType):
        raise ValueError("Bronze _ingested_at must be TIMESTAMP")
    digest = info["sha256"]
    target_file = spark.table(bronze).where(F.col("_source_sha256") == digest)
    receipt = spark.table(manifest).where(
        (F.col("source_sha256") == digest) & (F.col("source_release") == source_release)).collect()
    if len(receipt) > 1: raise ValueError("Duplicate manifest receipts; investigate concurrent writers")
    if receipt:
        count = target_file.count()
        if count != info["source_row_count"] or count != receipt[0].bronze_row_count:
            raise ValueError("Manifest and Bronze counts disagree; refusing to silently skip")
        return dict(status="skipped_already_loaded", bronze_row_count=count, **info)
    if target_file.where(F.col("_source_release") != source_release).limit(1).count():
        raise ValueError("Identical file bytes already associated with another release")
    spark_schema = T.StructType([T.StructField(c, T.StringType(), True) for c in SOURCE_COLUMNS])
    source = (spark.read.schema(spark_schema).option("header", "true")
              .option("enforceSchema", "false").option("inferSchema", "false")
              .option("mode", "FAILFAST").option("encoding", "UTF-8")
              .option("multiLine", "true").option("quote", '"').option("escape", '"')
              .option("ignoreLeadingWhiteSpace", "false").option("ignoreTrailingWhiteSpace", "false")
              .option("nullValue", NULL_SENTINEL).option("emptyValue", "").csv(source_path))
    # Identity checks protect merge retry behavior. No research-domain recoding occurs here.
    if source.where(F.col("CASEID").isNull() | (F.trim(F.col("CASEID")) == "") |
                    F.col("DISYR").isNull() | (F.trim(F.col("DISYR")) == "")).limit(1).count():
        raise ValueError("Missing source record identity")
    if source.groupBy("DISYR", "CASEID").count().where("count > 1").limit(1).count():
        raise ValueError("Duplicate source record identity; no data loaded")
    if source.count() != info["source_row_count"]:
        raise ValueError("Spark and CSV parser row counts differ")
    if target_file.groupBy("DISYR", "CASEID").count().where("count > 1").limit(1).count():
        raise ValueError("Existing Bronze duplicates prevent safe retry")
    # Check original bytes again immediately before the write. Landing paths must remain immutable.
    if fingerprint(source_path) != (digest, info["file_size_bytes"]):
        raise ValueError("Source changed before commit")
    staged = (source.withColumn("_source_file", F.lit(source_path))
              .withColumn("_source_sha256", F.lit(digest))
              .withColumn("_source_release", F.lit(source_release))
              .withColumn("_ingestion_run_id", F.lit(run_id))
              .withColumn("_ingested_at", F.current_timestamp()))
    staged.createOrReplaceTempView("_teds_bronze_source")
    sql_root = Path(root) / "src/sql/tasks"
    spark.sql((sql_root / "ingest_teds_bronze.sql").read_text(), args={"bronze_table":bronze}).collect()
    count = spark.table(bronze).where(F.col("_source_sha256") == digest).count()
    if count != info["source_row_count"]:
        raise ValueError("Committed Bronze row count mismatch; manifest not written")
    receipt_schema = "source_sha256 STRING, source_release STRING, source_file STRING, source_url STRING, source_retrieved_at TIMESTAMP, file_size_bytes BIGINT, source_row_count BIGINT, bronze_row_count BIGINT, ingestion_run_id STRING"
    row = (digest, source_release, source_path, source_url, downloaded_at,
           info["file_size_bytes"], info["source_row_count"], count, run_id)
    receipt_df = spark.createDataFrame([row], schema=receipt_schema).withColumn("recorded_at", F.current_timestamp())
    receipt_df.createOrReplaceTempView("_teds_manifest_source")
    spark.sql((sql_root / "record_teds_manifest.sql").read_text(), args={"manifest_table":manifest}).collect()
    return dict(status="loaded", bronze_row_count=count, **info)
