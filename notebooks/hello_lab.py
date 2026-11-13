# Databricks notebook source
"""Deployment smoke test; no source data, tables, or schemas are modified."""
import json

dbutils.widgets.text("environment", "dev")
dbutils.widgets.text("catalog", "workspace")
dbutils.widgets.text("schema", "psychology_lab_dev")
environment = dbutils.widgets.get("environment")
assert environment in {"dev", "prod"}, f"Unexpected environment: {environment}"
expected_schema = f"psychology_lab_{environment}"
assert dbutils.widgets.get("schema") == expected_schema, "Environment/schema mismatch"
assert spark.range(10).count() == 10, "Spark smoke test failed"
result = {
    "status": "ok",
    "project": "psychology-research-lab",
    "environment": environment,
    "catalog": dbutils.widgets.get("catalog"),
    "schema": dbutils.widgets.get("schema"),
    "note": "Deployment smoke test only; no schema has been created.",
}
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
