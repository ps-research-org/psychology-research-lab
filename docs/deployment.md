# Databricks deployment setup

## Workspace and targets

The bundle targets the Databricks Free Edition workspace at https://dbc-529dd4ff-5e81.cloud.databricks.com. Dev and prod share that workspace and the `workspace` Unity Catalog, with separate service principals, schemas, landing Volumes, and bundle roots. This gives logical environment separation; it is not a separate workspace or account-level boundary.

| Setting | Dev | Prod |
| --- | --- | --- |
| Service principal | `psychology-lab-dev-deployer` | `psychology-lab-prod-deployer` |
| Application ID | `b4496147-c4f7-4554-93af-ab0f6942a28e` | `21097cc4-115d-4bb4-9d4b-e6ca10cbc885` |
| Bundle target | `dev` | `prod` |
| Bundle root | `/Workspace/Shared/.bundle/psychology-research-lab/dev/<identity>` | `/Workspace/Users/<identity>/.bundle/psychology-research-lab/prod` |
| Schemas | `workspace.bronze_dev`, `silver_dev`, `gold_dev` | `workspace.bronze`, `silver`, `gold` |
| Landing Volume | `workspace.bronze_dev.landing` | `workspace.bronze.landing` |

Production uses a user-scoped bundle root. Do not move production bundle files under a shared writable folder. The prod TEDS job runs as `psychology-lab-prod-deployer`; the dev target uses the dev deployer. Keep both principals non-admin.

Run [setup-environment-schemas.sql](setup-environment-schemas.sql) once as an appropriate workspace/catalog administrator when provisioning a new workspace. It creates the medallion schemas and Volumes and grants environment-specific privileges. See [medallion-migration](medallion-migration.md) for source file paths and cutover details.

## GitHub Actions credentials

The repository uses GitHub Environments named `dev` and `prod`. Each environment must contain:

| Type | Name | Value |
| --- | --- | --- |
| Variable | `DATABRICKS_CLIENT_ID` | The matching service principal application ID |
| Secret | `DATABRICKS_CLIENT_SECRET` | The matching Databricks OAuth secret |

The workspace host is set in workflow and bundle configuration. OAuth secrets require the `all-apis` scope requested by the Databricks CLI. Never put the secret in the repository, a workflow input, or a log.

A repository Actions variable named `DATABRICKS_DEPLOY_ENABLED` must be set to `true` to enable authenticated deploy jobs. Credentials are resolved from the GitHub environment chosen by the branch: non-main branches use `dev`; `main` uses `prod`.

## Workflow behavior

- Pull requests to `main` run offline configuration and code checks.
- Pushes to non-main branches deploy and apply DDL to dev.
- Pushes/merges to `main` deploy and apply DDL to prod.
- TEDS-D ingestion is not scheduled or run automatically on ordinary pushes. Use **Run now** in Databricks Jobs, or manually dispatch the deployment workflow with its dev ingestion option for an integration run.
- The first task in the Databricks `ingest_teds_d` job downloads TEDS-D into the target environment's landing Volume. See [TEDS-D acquisition](teds-acquisition.md).

Databricks deployment and job execution use the service principal stored in the selected environment. Keep dev workspace paths and data under dev resources; keep production resources under prod. No credentials are needed for offline PR checks.

## Local bundle validation

Install the Databricks CLI version used by the workflow and authenticate as the intended service principal before running authenticated commands. For local development:

```sh
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run -t dev hello_lab
```

For production, use `-t prod` only when intentionally validating a production deployment under the production identity. The production preflight workflow verifies the authenticated identity and resolved root before deployment. Do not use a production data ingestion run merely to test credentials.

Offline checks cannot prove workspace authentication, object ACLs, Unity Catalog grants, or serverless job execution. Use the workflow runs and the actual Databricks permissions when verifying these.

## Official references

- [Databricks Declarative Automation Bundles](https://docs.databricks.com/aws/en/dev-tools/bundles/)
- [OAuth machine-to-machine authentication](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m)
- [Deployment modes](https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes)
