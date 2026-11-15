# Deployment

Both targets use one Databricks Free Edition workspace and catalog `workspace`.

| Setting | Dev | Prod |
| --- | --- | --- |
| Schemas | bronze_dev, silver_dev, gold_dev | bronze, silver, gold |
| Landing Volume | bronze_dev.landing | bronze.landing |
| Principal | psychology-lab-dev-deployer | psychology-lab-prod-deployer |
| Application ID | b4496147-c4f7-4554-93af-ab0f6942a28e | 21097cc4-115d-4bb4-9d4b-e6ca10cbc885 |
| Bundle root | /Workspace/Shared/.bundle/psychology-research-lab/dev/<identity> | /Workspace/Users/<identity>/.bundle/psychology-research-lab/prod |

Run [setup-environment-schemas.sql](setup-environment-schemas.sql) once as an administrator. Each principal needs its environment's schema privileges and READ/WRITE VOLUME; keep principals non-admin. This is logical isolation within one workspace. Feature branches share dev resources.

Configure GitHub Environments `dev` and `prod` with variable `DATABRICKS_CLIENT_ID` and secret `DATABRICKS_CLIENT_SECRET`. Set repository variable `DATABRICKS_DEPLOY_ENABLED=true`. Keep secrets outside source and logs.

PRs run offline checks. Feature pushes deploy dev; main pushes deploy prod. Deployment applies DDL and smoke checks. Ingestion is manual: run `ingest_teds_d` in Jobs, or dispatch the workflow's dev ingestion option. See [acquisition](teds-acquisition.md).

Operational jobs and notebooks are grouped by purpose:

| Purpose | Job YAML | Notebook |
| --- | --- | --- |
| DDL deployment | `resources/deployment/apply_new_ddl.job.yml` | `src/notebooks/deployment/apply_new_ddl.py` |
| Deployment smoke test | `resources/validation/hello_lab.job.yml` | `src/notebooks/validation/hello_lab.py` |
| Synthetic quality checks | `resources/validation/quality_checks.job.yml` | `src/notebooks/validation/quality_checks.py` |

Job resource keys remain `apply_new_ddl`, `hello_lab`, and `quality_checks`, so workflow commands are unchanged.

```sh
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run -t dev ingest_teds_d
```

Authenticate as the intended principal. Offline checks cannot verify cloud grants or execution. Verify dev ingestion twice: counts and checksums should reconcile and the repeat should add zero rows. Record run URLs on the relevant issue; historical verification evidence remains in Git history and issues.

For an unfinished migration from `psychology_lab_dev/prod`, copy landing files into the matching Bronze Volume, rebuild and compare release/checksum counts, then switch dashboards. Retain old schemas and audit history until verified. Redeploying old code does not roll back data.

## Engineering demo (10 minutes)

Use dev, one fixed source snapshot, and aggregate output. Trace SAMHSA → immutable Volume files → string Bronze and receipts → codebook/observation Silver with validation → Gold summaries. The five ingestion tasks and failure/recovery contract are in [ingestion](teds-ingestion.md).

1. **Source and provenance (2 min):** show the YAML-supplied URL, acquisition checksums/sidecar, shared release, and exact landed directories. Raw files stay outside Git.
2. **Successful ingestion (2 min):** run `databricks bundle run -t dev ingest_teds_d`; show the completed batch, matching source/Bronze/Silver counts, and one selected release/checksum.
3. **Controlled failure (2 min):** run `databricks bundle run -t dev quality_checks`. Explain the synthetic invalid records, quarantine with zero Silver writes for the blocked file, corrected-source load, and unchanged retry. The notebook cleans up its disposable tables; use its assertions/run evidence.
4. **Safe rerun (2 min):** rerun ingestion for unchanged bytes and the same release. Show checksum verification, skipped completed receipts, stable counts, and zero additional Silver rows. If discovery selects revised bytes, that is a new snapshot, not an idempotence test; pause and review it.
5. **Deployment and interpretation (2 min):** show PR checks, feature→dev/main→prod deployment, DDL handling, and the Gold denominator/reporting-status fields. Describe discharge events and unweighted associations; do not infer treatment effects.

Capture commit, environment, job/run URLs, release/checksums, counts, quality status, and rows added for a repeatable handoff. If a task fails, use the recovery steps before retrying; a repair of an older run can retain older parameters.

### Recorded evidence

| Evidence | Verified scope |
| --- | --- |
| [Real-data workflow 43628775933](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43628775933), commit `bf9319d` | 1,284,867 observation rows and 522 mappings reconciled; the repeat added zero rows to both Silver targets |
| [Dev workflow 43760451850](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43760451850), commit `58a50be` | DDL, smoke test, and synthetic quality-check job passed; real-data ingestion was skipped |

These are historical run evidence, not a new validation of the current acquisition path or latest report snapshot. The original real-data run predates the current schema layout. Refresh the report against an explicitly selected current release/checksum before publishing.
