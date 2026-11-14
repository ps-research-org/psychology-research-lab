# Databricks notebook source
"""Load one landed TEDS-D release without putting source records in GitHub."""
import json
import sys

for name, default in {
    "source_root":"", "catalog":"workspace", "schema":"", "source_path":"",
    "source_release":"teds-d-2024-puf-v1.0", "expected_sha256":"",
    "expected_rows":"1284867", "source_retrieved_at":"", "run_id":"", "expected_status":""
}.items():
    dbutils.widgets.text(name, default)
root = dbutils.widgets.get("source_root")
if not root.startswith("/Workspace/"): raise ValueError("Expected deployed source root")
sys.path.insert(0, root + "/src")
from teds_ingest import ingest
result = ingest(
    spark, root, dbutils.widgets.get("catalog"), dbutils.widgets.get("schema"),
    dbutils.widgets.get("source_path"), dbutils.widgets.get("source_release"),
    dbutils.widgets.get("run_id"), expected_sha256=dbutils.widgets.get("expected_sha256"),
    expected_rows=int(dbutils.widgets.get("expected_rows")),
    source_retrieved_at=dbutils.widgets.get("source_retrieved_at"))
expected_status = dbutils.widgets.get("expected_status")
if expected_status and result["status"] != expected_status:
    raise ValueError(f"Expected {expected_status}, got {result['status']}")
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
