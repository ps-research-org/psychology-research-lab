# Databricks notebook source
"""Apply new DDL and safely reconcile changes in this environment."""
import json
import sys

dbutils.widgets.text("source_root", "")
dbutils.widgets.text("catalog", "workspace")
for layer in ("bronze", "silver", "gold"):
    dbutils.widgets.text(layer + "_schema", "")
dbutils.widgets.text("commit_sha", "unknown")
source_root = dbutils.widgets.get("source_root")
if not source_root.startswith("/Workspace/"):
    raise ValueError("Expected a deployed /Workspace/ source root")
sys.path.insert(0, source_root + "/src/notebooks")
from helpers.ddl_deploy import apply
result = apply(spark, source_root, dbutils.widgets.get("catalog"),
               dbutils.widgets.get("bronze_schema"), dbutils.widgets.get("commit_sha"),
               schemas={layer + "_schema": dbutils.widgets.get(layer + "_schema")
                        for layer in ("bronze", "silver", "gold")})
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
