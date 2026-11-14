# Databricks notebook source
"""Generic CSV Bronze job driver; dataset-specific settings are job parameters."""
import json
import sys

for name, default in {
    "source_root":"", "catalog":"workspace", "schema":"", "source_path":"",
    "target_table":"", "manifest_table":"bronze_ingestion_manifest", "key_columns":"[]",
    "source_release":"", "source_url":"", "expected_source_columns":"",
    "expected_sha256":"", "expected_rows":"", "source_retrieved_at":"",
    "run_id":"", "expected_status":""
}.items():
    dbutils.widgets.text(name, default)
root = dbutils.widgets.get("source_root")
if not root.startswith("/Workspace/"): raise ValueError("Expected deployed source root")
sys.path.insert(0, root + "/src/notebooks")
from helpers.bronze_ingest import ingest_csv_to_bronze

def string_list(name, optional=False):
    value = dbutils.widgets.get(name)
    if optional and not value: return None
    parsed = json.loads(value)
    if not isinstance(parsed, list) or not all(isinstance(item,str) for item in parsed):
        raise ValueError(f"{name} must be a JSON array of column names")
    return parsed

rows = dbutils.widgets.get("expected_rows")
result = ingest_csv_to_bronze(
    spark=spark, root=root,
    catalog=dbutils.widgets.get("catalog"), schema=dbutils.widgets.get("schema"),
    source_path=dbutils.widgets.get("source_path"),
    target_table=dbutils.widgets.get("target_table"),
    manifest_table=dbutils.widgets.get("manifest_table"),
    key_columns=string_list("key_columns"),
    source_release=dbutils.widgets.get("source_release"),
    source_url=dbutils.widgets.get("source_url"), run_id=dbutils.widgets.get("run_id"),
    expected_sha256=dbutils.widgets.get("expected_sha256"),
    expected_rows=int(rows) if rows else None,
    expected_source_columns=string_list("expected_source_columns", optional=True),
    source_retrieved_at=dbutils.widgets.get("source_retrieved_at"))
expected_status = dbutils.widgets.get("expected_status")
if expected_status and result["status"] != expected_status:
    raise ValueError(f"Expected {expected_status}, got {result['status']}")
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
