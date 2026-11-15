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
