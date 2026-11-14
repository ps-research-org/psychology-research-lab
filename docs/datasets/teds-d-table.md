# TEDS-D Bronze table

DDL: `src/sql/ddl/table/bronze_teds_d.sql`.

Creates `<catalog>.<schema>.bronze_teds_d` as a managed Delta table with all 76 CSV columns in source order, plus five provenance columns. `CASEID` uses BIGINT because record identifiers may exceed the INT range; other source columns use INT for the integer codes. Negative codes remain unchanged. Labels and derived research variables belong in later transformations.

## Run

Use an existing catalog/schema and an identity with USE CATALOG, USE SCHEMA, and CREATE TABLE permission. In the Databricks SQL editor, paste the DDL and bind the `catalog` and `schema` parameters. Use `psychology_lab_dev` for dev and `psychology_lab_prod` for prod, after those schemas have been created.

Alternatively, execute the SQL file from a Python notebook with:

```python
from pathlib import Path

# Point to the SQL file in your checked-out/deployed workspace source tree.
ddl = Path("<path-to-source>/src/sql/ddl/table/bronze_teds_d.sql").read_text()
spark.sql(ddl, args={"catalog": "<existing-catalog>", "schema": "psychology_lab_dev"})
```

The table DDL has not been executed in Databricks or wired into a job yet. It does not create schemas, volumes, permissions, or load records.

## Loading contract

The CSV header contains only the 76 source columns. A loader must select those columns explicitly and append `_source_file`, `_source_sha256`, `_source_release`, `_ingestion_run_id`, and `_ingested_at`; do not insert `SELECT *` from the CSV into the 81-column table. Use an explicit read schema and FAILFAST parsing; preserve the original file in the landing volume for diagnosis of malformed values. The later loader must validate schema, codes, identity, and provenance and define safe rerun behavior before production use.

No primary key or uniqueness enforcement is declared. A Delta table does not automatically prevent duplicate episodes. No domain constraints or partitioning are imposed at this raw layer. The eventual key/rerun policy must account for revised releases, rather than assuming CASEID is a stable cross-release identifier.

`IF NOT EXISTS` supports safe initial creation but does not modify an existing schema. Future column changes require reviewed migrations. No source data is included in the DDL.
