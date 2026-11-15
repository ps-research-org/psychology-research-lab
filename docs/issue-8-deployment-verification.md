# Issue #8 — deployment verification and recovery runbook

Evidence updated: 2026-11-15 (UTC). Repository: `ps-research-org/psychology-research-lab`.

## Verified from GitHub Actions

- **Dev**: [workflow 43628775933](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43628775933), source commit `bf9319dbbdafb4460eb069858ff66c62a2a2b8b6`, ran the four-task TEDS job twice successfully. Observation Silver reconciled at 1,284,867 rows; label Silver reconciled at 522 mappings; the second run added zero rows to either Silver target.
- **Prod**: [workflow 43629079252](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43629079252), checked on 2026-11-14, completed successfully at source commit `d0f5df224a6012646d92ec01ca50be3b12a6bdd1`. Offline checks, authenticated bundle validation, deployment, DDL application, and `hello_lab` all succeeded. Deployment reported one job created and two updated. Comparing dev-tested commit `bf9319d` with deployed commit `d0f5df2` shows only blank-line formatting changes in `resources/ingest_teds.job.yml`; the functional pipeline configuration was the same.
- Prod DDL execution [Databricks run 587193667958916](https://dbc-529dd4ff-5e81.cloud.databricks.com/jobs/755077782906754/runs/587193667958916?o=7474653295409284) terminated successfully. It created both ingestion-manifest tables and the three label tables, and **adopted** the existing Bronze/Silver observation tables. Adoption is not a schema-drift check.
- Prod smoke [Databricks run 935885257086893](https://dbc-529dd4ff-5e81.cloud.databricks.com/jobs/792790260959374/runs/935885257086893?o=7474653295409284) terminated successfully and reported `environment=prod`, `catalog=workspace`, `schema=psychology_lab_prod`.

**Scope of evidence:** Production *deployment* and the minimal hello smoke test passed. The production TEDS-D ingestion tasks were skipped in this workflow. These results do not prove production Volume read/write access, row-count reconciliation, or complete catalog/table permissions.

## Environment paths and permissions: verified

The production bundle migration preflight passed on 2026-11-15 in [workflow run 43751153952](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43751153952), source commit `b9baa3d1b4cb4bb8676c4c2a7667b3389b3fc9aa). It authenticated as production service principal `21097cc4-115d-4bb4-9d4b-e6ca10cbc885` and resolved the production bundle root to `/Workspace/Users/21097cc4-115d-4bb4-9d4b-e6ca10cbc885/.bundle/psychology-research-lab/prod`.

The shared Databricks screenshot of the `prod` folder shows inherited `Can Manage` for `Admins` and `psychology-lab-prod-deployer`; no general users group or dev deployer is shown. The TEDS prod job's `Run as` is `psychology-lab-prod-deployer`, matching the preflight identity.

Unity Catalog grants were reviewed:
- Both deployers have `USE CATALOG` on `workspace`.
- Production principal has `USE SCHEMA`, `SELECT`, `MODIFY`, `CREATE TABLE`, and `CREATE FUNCTION` on `workspace.bronze` and `workspace.silver`; it has `READ VOLUME` and `WRITE VOLUME` on `workspace.bronze.landing`.
- Dev principal has corresponding schema privileges on `workspace.bronze_dev` and `workspace.silver_dev`; it has `READ VOLUME` and `WRITE VOLUME` on `workspace.bronze_dev.landing`.
- The grants shared show each deployer scoped to its respective bronze/silver schemas.

This verifies the production bundle path, the visible production folder ACL, the job identity, and the reported production/dev catalog, schema, and landing Volume grants. The successful prod deployment still skipped TEDS ingestion, so no production file read or data reconciliation was exercised.

## Operator follow-ups beyond the verified access checks

- [ ] Run an approved, bounded production TEDS ingestion smoke test if/when production source files are intentionally staged there. Capture the run URL and row reconciliation. Do not replay full ingestion just to close this ticket.
- [ ] Inspect the live definitions of the preexisting Bronze/Silver observation tables that the DDL deployer adopted; adoption did not compare them against the repository DDL.
- [x] Reconcile the dev-tested source commit `bf9319dbbdafb4460eb069858ff66c62a2a2b8b6` with production deployment commit `d0f5df224a6012646d92ec01ca50be3b12a6bdd1`. Their only difference is blank-line formatting in the TEDS job YAML.
- [x] Exercise controlled failure and recovery in dev using synthetic data. The successful [quality-check run 43747915647](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43747915647) exercised invalid label mappings, quarantine without Silver writes, corrected-source recovery, and idempotent rerun behavior.
- [x] Verify effective production job `run_as`, the visible production folder ACL, catalog/schema grants, and source Volume grants against the dev identity as recorded above.

## Issue #8 acceptance status

All four GitHub issue acceptance criteria are satisfied: CI covers ingestion/transformation/rerun behavior; the dev pipeline integration smoke and rerun passed; environment-specific bundle paths and the reported workspace/resource permissions were verified; and production promotion of the tested configuration plus recovery guidance are documented.

Production TEDS ingestion itself was not run. The bounded production smoke test and adopted-table definition review above are operational follow-ups, not evidence that the dev tests or production deployment failed.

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

## Issue #8 acceptance status

All four acceptance criteria have evidence:
- CI covers ingestion, transformation, and rerun behavior.
- The four-task TEDS-D dev integration and rerun passed.
- Environment-specific bundle paths, production folder ACL, job identity, catalog/schema grants, and dev/prod landing Volume grants were verified.
- The production deployment promoted the dev-tested functional configuration, and the recovery procedure is documented and exercised by the synthetic quality-check run.

The runbook update is in [PR #24](https://github.com/ps-research-org/psychology-research-lab/pull/24). Merge the documentation PR before closing issue #8 so the verified evidence is on `main`.

The production TEDS-D ingestion itself was skipped. A bounded production data smoke test (when production source files are intentionally staged) and review of the adopted preexisting observation-table definitions remain operational follow-ups; no full production replay should be run solely to close this ticket. Optional AI notebook availability remains outside this verification.
