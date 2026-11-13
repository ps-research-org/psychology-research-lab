# Databricks deployment setup

## Current state

Deployment configuration is prepared for https://dbc-529dd4ff-5e81.cloud.databricks.com.
No credentials are stored in this repository. Remote authentication, deployment, and job execution have not yet been verified. Deploy jobs are skipped until the repository variable `DATABRICKS_DEPLOY_ENABLED` equals `true`; offline checks run immediately.

## Environment layout

| Target | Bundle deployment root | Job prefix | Future schema |
|---|---|---|---|
| dev | /Workspace/Shared/.bundle/psychology-research-lab/dev/<deploying-identity> | [dev <identity-short-name>] | psychology_lab_dev |
| prod | /Workspace/Shared/.bundle/psychology-research-lab/prod | [prod] | psychology_lab_prod |

Development mode requires identity-specific deployment paths and resource prefixes; the bundle resolves these from the authenticated service principal.

Both targets share one Free Edition workspace and its quotas. These are logically separated portfolio environments, not separate security boundaries. The hello job creates no tables or schemas and has no schedule. Schemas will be provisioned when a data pipeline is added and a writable catalog has been confirmed. The catalog default is only a placeholder for that future work.

## 1. Create Databricks deployment identities

In your workspace: Settings → Identity and access → Service principals → Manage.

Create `psychology-lab-dev-deployer` and `psychology-lab-prod-deployer`. Grant workspace access and the ability to create/run the serverless notebook job. They need write permission on their corresponding deployment root under `/Workspace/Shared/.bundle/psychology-research-lab/`; create those folders and grant the respective identity permission to manage its own folder if default permissions do not allow it. Keep dev and prod ownership separate.

For each identity, open its Secrets tab and generate an OAuth secret. Record the application/client ID and save the secret directly in the matching GitHub environment (next step). Do not paste secrets into chat or commit them. Choose an expiry and record a rotation reminder outside the repository. Select `all-apis` for the OAuth secret: the CLI requests this scope by default. This does not grant admin access; keep each service principal non-admin and restrict its resource permissions. The service principal's permissions still determine which resources it can access.

The bundle uses the deploying identity as `run_as`. The identity must be permitted to run as itself. No account API is required by this workflow. OAuth workload identity federation would avoid a stored secret, but its documented policy setup uses account administration, which Free Edition does not expose; it is a future option if available in the account.

## 2. Configure GitHub environments

Open https://github.com/ps-research-org/psychology-research-lab/settings/environments and create `dev` and `prod`.

In **each environment**, configure:

| Type | Name | Value |
|---|---|---|
| Environment variable | DATABRICKS_CLIENT_ID | Application ID of that environment's service principal |
| Environment secret | DATABRICKS_CLIENT_SECRET | OAuth secret value for that service principal |

The host is already set in bundle/workflow configuration. A GitHub SSH key only authenticates Git pushes; it does not authenticate Databricks deployment.

If your GitHub plan supports it, restrict both deployment environments to `main` and optionally require a reviewer for prod. Manual prod dispatch is built into the workflow regardless of reviewer availability. Repository/branch protection is separately configured; this scaffold does not enable it automatically.

After both environments are ready, add a **repository Actions variable** `DATABRICKS_DEPLOY_ENABLED` with value `true` at Settings → Secrets and variables → Actions → Variables. Leave it unset while configuring credentials.

## 3. First deployment

Open Actions → Databricks CI and deployment → Run workflow, choose `main`, leave `promote_to_prod` false, and run it.

Expected results:
1. Offline syntax/YAML/schema checks pass.
2. The authenticated CLI validates and deploys dev.
3. The hello notebook runs on serverless, validates its environment parameters, and counts ten Spark rows.
4. In Databricks Jobs, `[dev <identity-short-name>] psychology-research-lab-hello` has a successful run.

Then dispatch again on `main` with `promote_to_prod` true. Dev must deploy and succeed before prod deploys. Both jobs check out the same triggering commit SHA, even if `main` advances during the workflow. Deployments do not delete old data or create recurring schedules.

Future pushes to `main` automatically deploy/test dev. Pull requests run offline checks without secrets. Prod promotion requires manual dispatch and a successful dev job in that same run. A failed prod smoke run does not automatically roll back the deployed definition; redeploy a known good reviewed commit through a deliberate recovery procedure.

## Local validation

Install the official Databricks CLI v1.26.0 and Python 3.9+:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
databricks bundle schema > /tmp/databricks-bundle-schema.json
python scripts/check_project.py --bundle-schema /tmp/databricks-bundle-schema.json
```

Offline schema checks cannot prove workspace permissions, authentication, or serverless execution. Authenticated `bundle validate`, deployment, and smoke runs are still required.

## Official references

- https://docs.databricks.com/aws/en/dev-tools/bundles/
- https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m
- https://docs.databricks.com/aws/en/dev-tools/bundles/deployment-modes
- https://docs.databricks.com/aws/en/getting-started/free-edition-limitations

## Actions run titles

Run titles show the intended destination (`dev`, `prod`, or PR `checks`), branch, and run number. A `prod` run still deploys and tests dev before promoting the same commit. GitHub displays the associated commit separately. Titles describe the requested destination, not a successful deployment result.
