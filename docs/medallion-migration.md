# Move to medallion schemas

Production tables use `workspace.bronze.<table>`, `workspace.silver.<table>`, and
`workspace.gold.<view>`. Dev uses `bronze_dev`, `silver_dev`, and `gold_dev` in the
same catalog. Bundle job/state paths stay unchanged.

| Layer | Objects |
| --- | --- |
| bronze | teds_d, teds_d_labels, teds_d_label_documents, ingestion_manifest, ingestion_batches, _ddl_deployment_history |
| silver | teds_d, teds_d_labels, teds_d_labeled, data_quality_runs, quarantine_records |
| gold | teds_d_substance_profile |

## Cutover

1. Run [setup-environment-schemas.sql](setup-environment-schemas.sql) as the workspace admin before deploying this branch. It uses the existing dev and prod service-principal IDs. If those identities change, update the grants first.
2. Copy the existing landing inputs into the new volumes. Run this in an admin Python notebook; it preserves the old files:

   ```python
   for old_schema, new_schema in [("psychology_lab_dev", "bronze_dev"), ("psychology_lab_prod", "bronze")]:
       dbutils.fs.cp(
           f"/Volumes/workspace/{old_schema}/landing/teds/",
           f"/Volumes/workspace/{new_schema}/landing/teds/",
           recurse=True,
       )
   ```

3. Deploy to dev and run `apply_new_ddl`, `hello_lab`, and `quality_checks`. Run `ingest_teds_d` twice and verify the second run adds no rows. The new schemas begin empty; ingestion rebuilds current data, receipts, and validation results from the copied source inputs.
4. Merge and deploy to prod, then run `ingest_teds_d`. Compare old and new row counts by release/checksum, verify labels and the gold view, and switch dashboard datasets to the new names.
5. Keep the old schemas until the new pipeline and dashboards are verified. This change does not drop, rename, or overwrite old production tables. Old audit/quarantine history remains available in the old schemas; it is not copied into the new deployment history.

Example checks:

```sql
SELECT _source_release, COUNT(*) FROM workspace.silver.teds_d GROUP BY 1;
SELECT _source_release, COUNT(*) FROM workspace.psychology_lab_prod.silver_teds_d GROUP BY 1;
SELECT * FROM workspace.silver.teds_d_labeled LIMIT 10;
SELECT * FROM workspace.gold.teds_d_substance_profile LIMIT 10;
```

Landing paths default to `/Volumes/workspace/bronze/landing/teds/raw/2024/` and
`/Volumes/workspace/bronze/landing/teds/labels/2024/` in prod; dev substitutes
`bronze_dev`. Input validation requires the landing files to belong to the
Bronze target schema. Update scheduled job overrides that still specify old paths.

To roll back, redeploy the previous main revision and reconnect dashboards to the
old schema. Keep source ingestion paused during cutover so comparisons use the same inputs.
