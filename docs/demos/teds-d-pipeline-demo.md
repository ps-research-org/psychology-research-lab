# TEDS-D pipeline engineering demo

A 10–15 minute walkthrough for data-engineering interviews and research-methods feedback. Use the dev target and the synthetic quality-check dataset. Do not show raw research rows, credentials, or secrets.

## Before the demo

- Select the branch that has been deployed to dev and confirm the Databricks Actions run succeeded.
- Use the dev GitHub environment and the workspace path in the current deployment docs.
- Confirm the TEDS-D 2024 source and codebook already exist in the dev landing Volume. If demonstrating acquisition, use the manual acquisition workflow with ingestion turned off first.
- Keep the report query filtered to the intended source release and checksum.
- Have a second tab ready with the [pipeline architecture and data-quality runbook](../data-quality.md), [ingestion guide](../teds-ingestion.md), and [research results draft](../datasets/teds-d-results-draft.md).

## Demo flow

### 1. Research question and source (1 minute)

Explain the descriptive research question and why the unit is a discharge record rather than a person. Name the main limits: unweighted PUF, variable state/provider reporting, no causal interpretation, and PSOURCE 7 includes several court/criminal-justice/DUI-DWI contexts.

### 2. Pipeline architecture (2 minutes)

Show the GitHub repository and the four flat tasks in resources/teds/ingest_teds.job.yml:

1. Raw TEDS-D CSV to string Bronze.
2. Codebook PDF to label Bronze.
3. Label mappings to typed Silver.
4. Observation records to typed, validated Silver.

Explain the medallion namespaces: workspace.bronze / silver / gold in prod and workspace.bronze_dev / silver_dev / gold_dev in dev. Landing files live in the matching bronze schema's landing Volume.

### 3. Provenance and repeatable acquisition (2 minutes)

Show the manual Acquire TEDS-D source workflow and docs/teds-acquisition.md. Explain that the workflow downloads the public SAMHSA ZIP, hashes both the archive and extracted CSV, uploads to a release/checksum-specific Volume directory, and writes an acquisition sidecar. Raw data is never committed to Git. Re-running with the same bytes verifies the existing file and skips an overwrite.

The optional ingestion checkbox should remain off unless the demo explicitly includes a dev job run. It is off by default.

### 4. Bronze/Silver quality controls (3 minutes)

Show the reusable Bronze helper and describe: checksum before/after read, exact header and row-width checks, all-string Bronze ingestion, and receipt records. Show the Silver helper's typing, domain validation, quarantine/audit records, and insert-only merge. Emphasize that tasks can commit independently, so recovery checks manifests and counts before retrying.

Run the quality_checks job with synthetic records if a live demonstration is desired. Show that bad mappings are quarantined and Silver remains unchanged, then show corrected input and an idempotent rerun. Do not use malformed real research rows for a failure demo.

### 5. Idempotent rerun (2 minutes)

Run the TEDS job in dev, then rerun it. Compare file checksums/receipts, Silver row counts, and rows added. The observed project run reconciled 1,284,867 TEDS-D observation records and 522 label mappings, with zero additional Silver rows on the repeat.

Example provenance query:

```sql
SELECT target_table, source_release, source_sha256, source_file, source_url,
       source_retrieved_at, file_size_bytes, source_row_count, bronze_row_count,
       ingestion_run_id, recorded_at
FROM workspace.bronze.ingestion_manifest
WHERE target_table = 'workspace.bronze.teds_d'
ORDER BY recorded_at DESC;
```

Use bronze_dev in place of bronze for a dev query, and confirm actual column names with the deployed DDL before presenting.

### 6. Reporting output and interpretation (2 minutes)

Open the Gold referral outcome views. Show one primary contrast plus the detailed view that preserves the individual known referral-source codes. Point out the valid outcome denominator, unknown-source flow counts, and LOS interval categories. Explain the result is descriptive and not evidence that referral source causes completion or length of stay.

### 7. Deployment and handoff (1–2 minutes)

Show pull-request offline checks, branch deployment to dev, and main deployment to prod. Explain the production principal, scoped schemas/Volumes, and user-specific production bundle root. Point to the recovery runbook and note that production TEDS ingestion has not been run; do not imply the dev data test is a production-data test.

## Demo completion checklist

- [ ] Explain unit of analysis, primary comparison, and two key limitations.
- [ ] Trace the source file from SAMHSA to the Volume, Bronze, Silver, and Gold.
- [ ] Show source checksum, retrieval/release provenance, row-count reconciliation, and repeat-run behavior.
- [ ] Show a synthetic failed validation, quarantine evidence, corrected recovery, and no duplicate Silver rows.
- [ ] Show that dev and prod use separate schemas, Volumes, service principals, and bundle roots.
- [ ] End with the descriptive results draft and mentor questions; label any unfinished source-specific output.

