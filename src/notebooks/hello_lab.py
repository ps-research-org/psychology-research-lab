# Databricks notebook source
"""Deployment smoke test; no source data, tables, or schemas are modified."""
import json

dbutils.widgets.text("environment", "dev")
dbutils.widgets.text("catalog", "workspace")
for layer in ("bronze", "silver", "gold"):
    dbutils.widgets.text(layer + "_schema", layer + "_dev")
environment = dbutils.widgets.get("environment")
assert environment in {"dev", "prod"}, f"Unexpected environment: {environment}"
for layer in ("bronze", "silver", "gold"):
    expected = layer + ("_dev" if environment == "dev" else "")
    assert dbutils.widgets.get(layer + "_schema") == expected, "Environment/schema mismatch"
assert spark.range(10).count() == 10, "Spark smoke test failed"
result = {
    "status": "ok",
    "project": "psychology-research-lab",
    "environment": environment,
    "catalog": dbutils.widgets.get("catalog"),
    "schemas": {layer: dbutils.widgets.get(layer + "_schema") for layer in ("bronze", "silver", "gold")},
    "note": "Deployment smoke test only; no schema has been created.",
}
print(json.dumps(result, indent=2))
dbutils.notebook.exit(json.dumps(result))
