# Databricks notebook source
"""Apply new DDL and safely reconcile changes in this environment."""
import json
import sys

dbutils.widgets.text("source_root", "")
dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "")
dbutils.widgets.text("commit_sha", "unknown")
source_root = dbutils.widgets.get("source_root")
if not source_root.startswith("/Workspace/"):
    raise ValueError("Expected a deployed /Workspace/ source root")
sys.path.insert(0, source_root + "/src/notebooks")
from helpers.ddl_deploy import apply
result = apply(spark, source_root, dbutils.widgets.get("catalog"),
               dbutils.widgets.get("schema"), dbutils.widgets.get("commit_sha"))
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
