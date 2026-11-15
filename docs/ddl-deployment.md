> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# DDL deployment and change handling

## Triggers

- Push any branch other than `main`: deploy the branch bundle and reconcile new DDLs in dev.
- Push/merge to `main`: deploy and reconcile new DDLs in prod automatically.
- Pull requests: offline checks only, with no Databricks secrets.
- Manual dispatch: target is selected from the branch (`main` = prod, other = dev).

`DATABRICKS_DEPLOY_ENABLED=true` is still required. Existing GitHub environment branch restrictions/reviewer rules also apply: allow feature branches in the dev environment, and allow only main in prod. Protect main with required PRs if direct main pushes should be prevented; the workflow sees pushes, not whether a push resulted from a PR merge.

## New-file semantics

The job scans the complete deployed DDL tree and consults `<catalog>.<schema>._ddl_deployment_history`. A new object means a (file path, object type, object name) not yet recorded in that environment, not merely an addition in the last Git diff. Thus dev application never suppresses later prod application, a failed run can retry, and cumulative changes survive delayed workflow runs.

The first run bootstraps all current DDL files. Unchanged, previously applied objects are skipped only after checking that the fully qualified table, view, or function still exists. Missing objects are recreated and recorded as `recreated_missing`; existing deployment history does not need to be deleted. When a recorded DDL definition changes, views and SQL functions are applied with `CREATE OR REPLACE`. Tables are handled without replacing the table: the deployer compares the live schema with the DDL, then adds new columns only when they are appended after every existing column and the existing names and types are unchanged. This preserves the table and its data. A type change, removed or reordered column, or a new column inserted between existing columns fails with an explicit-migration error. Changing table or column comments alone updates the deployment receipt but does not modify those comments in the live table.

New objects appended to a combined file can be created. Renaming a file makes it a new path; an existing target object is adopted without comparing definitions. Objects already present before automation are also adopted without comparing definitions. A previously recorded object that has gone missing is recreated from its current DDL. This mechanism applies source changes; it is not a general drift detector and does not perform destructive schema migrations.

All branch deployments share the dev schema and dev service principal. Each environment reconciles DDL changes independently. GitHub serializes deployment chains, and the bundle job allows one run at a time. Do not run additional deployments outside this workflow concurrently against these shared paths. GitHub may coalesce pending runs; cumulative reconciliation applies files still present in the next branch snapshot. This is logical environment separation, not per-branch isolation.

## File contract

Place one or more SQL object definitions per file in `src/sql/ddl/table`, `view`, or `udf`. Dataset-specific definitions can live in a subfolder such as `src/sql/ddl/table/teds`. Every statement must use the object type matching its folder and one of these create-only forms:

```sql
CREATE TABLE IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.object_name') ...;
CREATE VIEW IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.object_name') AS ...;
CREATE FUNCTION IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.object_name') (...) RETURNS ... RETURN ...;
```

The source files use `CREATE ... IF NOT EXISTS` as their declarative contract. At deployment time, changed views/functions are converted to `CREATE OR REPLACE`; tables use a constrained add-only schema reconciliation. The runner restricts targets to its environment and rejects non-CREATE statements and mismatched object folders. Each object gets its own deployment receipt, so a partial file failure can resume safely. This is a policy check, not a complete SQL parser or sandbox: only trusted repository collaborators should push deployable branches. UDF support initially targets Unity Catalog SQL functions; external-language/runtime dependencies are not configured.

Default order is tables, functions, then views, sorted by path within a type. To declare a prerequisite (including cross-type dependencies), add a comment for each dependency:

```sql
-- depends-on: src/sql/ddl/table/teds/teds_d.sql
```

Files are topologically sorted by their dependencies; statements within each file execute in written order. Missing prerequisites, cycles, and duplicate target names fail before creation. Object updates and history insertion are separate transactions. If a history write fails, rerunning safely retries the view/function replacement or compares the current table schema before adding columns. A later failure leaves earlier successful changes in place; no automatic rollback or deletion occurs.

## Prerequisites

Run `docs/setup-environment-schemas.sql` once in the SQL editor under your admin identity. It uses the configured dev/prod application IDs and keeps their schema privileges separate.

For each environment's service principal: USE CATALOG, USE SCHEMA, CREATE TABLE (including views/history), CREATE FUNCTION for UDFs, and access to referenced objects. Provision each schema once under your admin identity and grant its deployer the schema privileges above. The routine job only describes the schema to check access; it does not require CREATE SCHEMA on the catalog. Do not grant workspace admin. Set optional GitHub environment variable DATABRICKS_CATALOG if the writable catalog is not `workspace`.

Schema creation is administrative setup separate from the source DDL registry. The deployment history table is the only additional internal table created by the runner. Source data is never uploaded by this workflow because `/data/` remains ignored and the bundle respects repository ignore rules.

Implementation: `src/notebooks/helpers/ddl_deploy.py`, `src/notebooks/apply_new_ddl.py`, and `resources/apply_new_ddl.job.yml`. Local tests cover policy validation, dependencies, changed-DDL reconciliation, and adoption. Authenticated Databricks execution is verified by GitHub Actions for each deployment run.
