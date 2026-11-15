# Recreate tables in medallion schemas

Reset and reingest; no table data, audit history, or DDL receipts are migrated.

| Layer | Production objects |
| --- | --- |
| bronze | teds_d, teds_d_labels, teds_d_label_documents, ingestion_manifest, ingestion_batches, _ddl_deployment_history |
| silver | teds_d, teds_d_labels, teds_d_labeled, data_quality_runs, quarantine_records |
| gold | teds_d_substance_profile |

Production uses `workspace.bronze`, `workspace.silver`, and `workspace.gold`.
Dev uses `workspace.bronze_dev`, `workspace.silver_dev`, and `workspace.gold_dev`.
DDL and job parameters already use these namespaces without layer prefixes in table names.

## Reset dev first

1. Ensure schemas/grants exist using [setup-environment-schemas.sql](setup-environment-schemas.sql), if not already done. Ensure the landing inputs are present in the new Bronze volume. The reset does not move files.
2. Let active DDL/ingestion runs finish and pause schedules during the reset. Run [reset-medallion-dev.sql](reset-medallion-dev.sql) in the SQL editor as admin. This drops the explicitly named old and new dev objects, including `_ddl_deployment_history`, while retaining schemas, grants, and landing volumes.
3. From the repository revision containing the medallion changes, run `databricks bundle run -t dev apply_new_ddl`, then `hello_lab` and `quality_checks`.
4. Run `databricks bundle run -t dev ingest_teds_d` twice. Verify that the second run adds zero Silver rows and that Bronze reports already loaded files.

## Reset prod

After dev passes, run [reset-medallion-prod.sql](reset-medallion-prod.sql) as admin,
then run `apply_new_ddl`, `hello_lab`, and `ingest_teds_d` for `-t prod`.
Run ingestion twice and verify stable row counts. Update dashboards to the new
Silver/Gold names and resume schedules. Synthetic `quality_checks` runs only in dev.

The scripts intentionally leave the legacy `psychology_lab_dev` and
`psychology_lab_prod` schemas and their landing volumes in place. No `CASCADE`
is used, so unrelated objects/files are not removed. Dropped table data and audit
records are not preserved by this workflow; recovery requires reingestion.

## Landing inputs

The default paths are `/Volumes/workspace/bronze/landing/teds/raw/2024/` and
`/Volumes/workspace/bronze/landing/teds/labels/2024/`; dev uses `bronze_dev`.
Upload the inputs there if needed. The reset keeps any files already present.
`source_release` defaults to `unversioned`; any stable label is accepted as long
as observations and their matching codebook use the same label.

## Verify

```sql
SELECT _source_release, COUNT(*) FROM workspace.silver_dev.teds_d GROUP BY 1;
SELECT * FROM workspace.silver_dev.teds_d_labeled LIMIT 10;
SELECT * FROM workspace.gold_dev.teds_d_substance_profile LIMIT 10;
```

For prod, substitute `silver` and `gold`. Row counts must stay stable on the
second ingestion run; compare per-release/checksum counts between runs rather
than relying only on the overall total.
