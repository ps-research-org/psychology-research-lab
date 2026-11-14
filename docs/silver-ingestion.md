# Reusable Silver helper and TEDS-D SQL task

`src/notebooks/helpers/silver_ingest.py` is both the reusable helper and its job notebook. The job task `ingest_teds_d_silver` depends on `ingest_teds_d_bronze`. Both run when the TEDS job is called; neither has a schedule. Source/target names and the SQL task are fixed task configuration. Bronze supplies the measured checksum, row count, and release automatically through task values; operators do not enter verification data.

The helper selects exactly one Bronze release and SHA-256, verifies the schema against the deployed Silver table, and validates conversions and typed keys before writing. Each dataset supplies its reviewed SQL task; TEDS uses `src/sql/tasks/ingest_teds_d_silver.sql`.

## TEDS conversion rules

- CASEID becomes BIGINT; the other 75 coded fields become INT.
- Trim whitespace and convert empty strings to NULL for numeric fields.
- Nonblank values that overflow or cannot be converted cause the entire task to fail before writing. Integer targets also require an integer text representation, so fractional values cannot silently truncate.
- Original nonresponse codes such as -9 remain coded integers. No labels, eligibility filters, or research recodes are applied.
- Retain all five Bronze provenance fields, including the original ingestion timestamp and run ID.
- Check duplicates after casting, since different string keys can collapse to the same numeric identity.

The SQL task performs an insert-only MERGE by file checksum, DISYR, and CASEID. It does not update existing rows, delete other releases, or automatically apply transformation changes to historical Silver rows. A changed transformation requires a reviewed reprocessing/migration strategy.

After the merge, the helper verifies that Silver has exactly the selected Bronze row count. A second job run uses the same ordinary inputs. Bronze skips the completed file receipt, and the insert-only Silver merge must retain the same count. Silver publishes its final row count and rows_added as task values for inspection; no testing-only job parameters are exposed. Inference/domain-code validation and PDF lookup enrichment remain separate work; type validity alone does not establish that a code is allowed by the codebook.

## Permissions and execution

The runtime identity needs SELECT on Bronze and SELECT/MODIFY on Silver, plus USE CATALOG and USE SCHEMA. Existing ownership normally supplies table rights. Run the optional Actions `run_ingestion` dispatch on the feature branch to execute both tasks in dev. Prod data execution remains a separate deliberate action after source provisioning.

The generic helper supports matching source/target column names and order, standardized provenance columns, simple scalar target types, caller-configured record keys, and a trusted SQL task under `src/sql/tasks`. Dataset SQL is reviewed executable code, not a sandbox. Only aggregate conversion-error counts are logged; original invalid values are not printed. Current failures block the batch; a quarantine table is not implemented here.
