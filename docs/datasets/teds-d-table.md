> Namespace update: use the [medallion migration guide](../medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# TEDS-D Bronze and Silver tables

| Layer | DDL | Source column types |
|---|---|---|
| Bronze | `src/sql/ddl/table/teds/teds_d.sql` | All 76 source fields are STRING (unbounded Databricks text) |
| Silver | `src/sql/ddl/table/teds/teds_d.sql` | CASEID is BIGINT; the other 75 source fields are INT |

Both are managed Delta tables with identical source column names/order and five provenance columns. Provenance fields remain STRING, except `_ingested_at`, which is TIMESTAMP in both layers. Silver carries the original ingestion metadata forward; it does not replace the original ingestion timestamp with the transformation time.

## Run

Use an existing catalog/schema and an identity with USE CATALOG, USE SCHEMA, and CREATE TABLE permission. In the Databricks SQL editor, paste each DDL and bind `catalog` and `schema`. Use `psychology_lab_dev` for dev and `psychology_lab_prod` for prod after creating those schemas.

Alternatively, execute one SQL file at a time from a Python notebook:

```python
from pathlib import Path

# Point to the SQL file in your checked-out/deployed workspace source tree.
# The file contains both CREATE statements; execute them individually.
ddl = Path("<path-to-source>/src/sql/ddl/table/teds/teds_d.sql").read_text()
from helpers.ddl_deploy import statements  # Add src/notebooks to sys.path first.
for statement in statements(ddl):
    spark.sql(statement, args={"catalog": "<existing-catalog>", "schema": "psychology_lab_dev"})
```

The combined `teds_d.sql` creates Bronze first, then Silver. Neither DDL has been executed in Databricks or wired into a job. They do not create schemas, volumes, permissions, or load records.

## Bronze loading contract

Read the CSV with an explicit all-STRING source schema and schema inference disabled. The CSV contains only the 76 source columns. Select them explicitly and append `_source_file`, `_source_sha256`, `_source_release`, `_ingestion_run_id`, and `_ingested_at`; do not insert `SELECT *` from the CSV into the 81-column table.

Preserve codes such as `-9` as text. Do not trim, numerically normalize, or translate those codes during ingestion. Specify CSV blank/null, whitespace, quote, and escape handling explicitly in the future loader; STRING columns alone do not guarantee byte-for-byte preservation. Keep the unchanged source file in the landing volume. Text types prevent numeric-conversion failures, but malformed CSV structure, wrong column counts, and encoding problems still need a fail-or-quarantine policy.

## Bronze-to-Silver contract

Use explicit column expressions and `TRY_CAST` when implementing the transformation: CASEID to BIGINT, the remaining source fields to INT. Identify nonblank source values that become NULL as conversion errors and route them for review rather than silently inserting them. Also validate integer syntax: depending on engine semantics, casting can accept or truncate numeric representations that should not count as valid integer codes. Distinguish blank input, failed conversion, out-of-range values, and documented nonresponse codes. Domain checks are separate from type checks: PSOURCE=99 can fit INT but is not a valid referral code.

Keep the original coded integers, including documented -9 values, in this initial Silver schema. Labels, missingness flags, eligibility, referral groups, completion indicators, and duration bounds can be added in reviewed transformations. AGE remains an age-band code; LOS values above 30 are duration categories, not exact days. A typed DDL alone neither casts nor validates data; the transformation task is still to be implemented.

## Reruns and migrations

No primary key or uniqueness enforcement is declared. The loader must define deduplication/rerun behavior and account for revised releases; CASEID is not a stable person identifier. No partitioning or domain constraints are imposed by these initial DDLs.

`IF NOT EXISTS` is non-destructive and does not migrate existing tables. If the earlier numeric Bronze DDL was already executed, this revision will not change it: inspect the existing schema and perform a reviewed migration before loading. Do not drop a populated table as an automatic migration. No source records are included in either SQL file.
