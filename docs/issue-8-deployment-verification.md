# Issue #8 — deployment verification and recovery runbook

Evidence date: 2026-11-14 (UTC). Repository: `ps-research-org/psychology-research-lab`.

## Verified from GitHub Actions

- **Dev**: [workflow 43628775933](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43628775933), as recorded in [issue #8](https://github.com/ps-research-org/psychology-research-lab/issues/8): two full four-task executions succeeded. Observation Bronze/Silver totals reconciled at 1,284,867, label mappings at 522, and a second run added zero Silver rows. This supports idempotent rerun behavior on the tested dataset.
- **Prod**: [workflow 43629079252](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43629079252), checked on 2026-11-14, completed successfully at source commit `d0f5df224a6012646d92ec01ca50be3b12a6bdd1`. Offline checks, authenticated bundle validation, deployment, DDL application, and `hello_lab` all succeeded. Deployment reported one job created and two updated.
- Prod DDL execution [Databricks run 587193667958916](https://dbc-529dd4ff-5e81.cloud.databricks.com/jobs/755077782906754/runs/587193667958916?o=7474653295409284) terminated successfully. It created both ingestion-manifest tables and the three label tables, and **adopted** the existing Bronze/Silver observation tables. Adoption is not a schema-drift check.
- Prod smoke [Databricks run 935885257086893](https://dbc-529dd4ff-5e81.cloud.databricks.com/jobs/792790260959374/runs/935885257086893?o=7474653295409284) terminated successfully and reported `environment=prod`, `catalog=workspace`, `schema=psychology_lab_prod`.

**Scope of evidence:** Production *deployment* and the minimal hello smoke test passed. The production TEDS-D ingestion tasks were skipped in this workflow. These results do not prove production Volume read/write access, row-count reconciliation, or complete catalog/table permissions.

## Security finding: production bundle folder is broadly writable

Authenticated validation, deployment and job execution each warned that `/Workspace/Shared/.bundle/psychology-research-lab/prod` is **writable by all workspace users**. This is not a harmless green-check detail. Shared write access could let another workspace identity change production deployment files.

Before closing issue #8:
1. Inspect the production bundle folder ACLs in Databricks, including inherited permissions.
2. Prefer a restricted production location managed by the production deployer; if moving the bundle root, assess existing job/state migration and avoid deleting the old deployment state before validating the new path. Do **not** merely suppress the warning with a broad `CAN_MANAGE` grant.
3. Confirm that the development deployer cannot change the production folder, production schema, or production jobs, and that the production deployer can write only the necessary production resources.
4. Record sanitized permission evidence, the tested commit, and the corresponding deployment run; do not put OAuth secrets or raw research data in logs, documentation, or comments.

## Operator verification checklist (not yet completed)

- [ ] Inspect prod Volume paths used by TEDS-D sources; verify the production job identity can read the required files and has only the intended scope.
- [ ] Run an authorized production ingestion smoke test against approved data, or use a bounded non-destructive test in the prod environment; capture run URL and Bronze/Silver count reconciliation. **Do not automatically replay full production ingestion solely to close this checklist.**
- [ ] Inspect `workspace.psychology_lab_prod._ddl_deployment_history` and ensure adopted preexisting tables have the intended definitions (adoption does not compare definitions).
- [ ] Verify production job `run_as`, folder permissions, catalog/schema grants, and source Volume permissions against the corresponding dev identity.
- [ ] Verify the deployed commit matches the tested/reviewed source commit and record its hash and workflow links.
- [ ] Exercise a controlled failure and recovery in dev with synthetic/approved test data, recording audit/manifest changes, quarantined records, retry outcome, and no unintended Silver duplicates.

## Recovery procedure

The workflow is **not** a single transaction across Bronze, label Silver, and observation Silver. If a task fails, earlier task/table writes may already be committed.

1. **Stop and preserve evidence.** Capture environment, job/run URL, commit SHA, task name, source file/checksum and batch, exact exception, and timestamps. Do not print raw records or credentials to shared logs.
2. **Classify the failure.**
   - Authentication, folder, schema or Volume permission failure: repair grants or path settings under the right deployer identity; validate before retrying.
   - Invalid rows or mismatched reference labels: query `data_quality_runs` and `quarantine_records` for the validation ID (see [data-quality runbook](data-quality.md)). Inspect originals; correct a reviewed rule or land a new immutable source/release. Never overwrite original Bronze or insert quarantine directly into Silver.
   - Partial DDL deployment: inspect `_ddl_deployment_history`, actual objects and logs. The deployer reapplies changed views and SQL functions, and adds only appended table columns after checking the live schema. Type changes, removed or reordered columns, and non-appended new columns require an explicit migration. Preexisting objects adopted before automation are not checked against their original definitions.
   - Task cancellation/transient compute issue: inspect committed manifest receipts and table counts before retry.
3. **Rerun only after the cause is addressed.** Use the workflow's intended target and an authorized operator. The ingestion manifest and insert-only Silver merge are designed for reruns; verify this on the affected batch rather than assuming every failure is safe.
4. **Reconcile.** Compare source/manifest/quality counts with Bronze/Silver for the affected file and release, check reference mappings, review quarantine and audit history, and confirm no duplicate Silver inserts. Keep historical failure evidence. For a recovered production failure, link both the failed and successful runs in the incident record.
5. **Rollback decision.** Reverting source code and redeploying does *not* automatically roll back data or CREATE-only DDL. Assess manual data repair, table versions, and schema compatibility explicitly; do not delete tables or original files as a reflex.

## Exit criteria for issue #8

CI tests and dev rerun behavior are evidenced, and production bundle deployment/hello smoke succeeded. Keep #8 open until production folder access is restricted, production Volume/identity grants are evidenced, the tested source commit is reconciled with the deployment, and a controlled failure/recovery exercise is documented. Optional AI notebook availability remains outside this verification.
