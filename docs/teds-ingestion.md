# TEDS-D landed-file ingestion — tickets #3 and #4

## Scope and execution

The job loads a manually uploaded TEDS-D 2024 PUF v1.0 CSV into Bronze. It does not download from SAMHSA, upload local records, or transform Silver. Acquisition automation remains future work.

Default dev source: `/Volumes/workspace/psychology_lab_dev/landing/teds/discharges/2024/tedsd_puf_2024.csv`.

Pushes deploy the job and manifest DDL without loading data. Manually dispatch **Databricks CI and deployment** on the feature branch with **run_ingestion** checked to load dev, then immediately rerun expecting `skipped_already_loaded`. Alternatively run the deployed `psychology-research-lab-ingest-teds` job in Databricks Jobs. There is no schedule or automatic prod ingestion.

Defaults match the reviewed local release: 1,284,867 records and SHA-256 `5a3de7d547c64c50aecb88d440b2e4b9ed7d7fcf78c6bcfd1b49edb110ca3232`. Parameters can select an explicit file/release/checksum/expected count. The input must stay in the target environment's Volume and remain immutable during execution.

## Provenance

`bronze_ingestion_manifest` records the fully qualified target table plus release, official landing-page URL, source path, SHA-256, byte size, source/output counts, job run ID, and receipt time. The URL is not a claimed automated download endpoint. Supply optional `source_retrieved_at` as a timezone-qualified ISO timestamp if the original download time is known. Otherwise it stays NULL; receipt time is not retrieval time. Raw datasets remain ignored by Git.

The TEDS job configures the shared `src/notebooks/helpers/bronze_ingest.py` notebook, which delegates to [the reusable Bronze helper](bronze-ingestion-helper.md); columns map to the deployed DDL order by position.

## Validation and retry behavior

A strict Python CSV scan checks header order, field counts, quoting, nonempty data, expected row count, and the reserved null marker. Original bytes are checksummed before inspection and checked again before writing. Spark reads all source columns as STRING, with inference disabled and explicit quote, escape, whitespace, null, and empty-value options. The original file preserves byte-level details that CSV decoding cannot retain.

The job rejects a mismatched existing Bronze schema, missing/duplicate (DISYR, CASEID) identities, or disagreement between the Python and Spark row counts. Research codes, including -9, stay unchanged; domain validation is a later task. Labels are not substituted for source values.

The insert-only Delta MERGE uses (_source_sha256, DISYR, CASEID). This permits recovery if Bronze commits but receipt recording fails. After verifying the committed row count, record success in the manifest. A receipt plus matching counts skips future data writes. Do not run competing writers outside this job; max_concurrent_runs is 1, Delta does not enforce a unique key, and Bronze/manifest are separate transactions.

A different checksum is a separate source version, not replacement of earlier records. Downstream research must select a release/checksum explicitly, not pool revisions as independent episodes. File paths must not be overwritten while the Spark lazy reader is active.

## Permissions and first verification

The environment service principal requires USE CATALOG, USE SCHEMA, READ VOLUME on its landing Volume, and SELECT/MODIFY on Bronze and the manifest. Tables created by the principal normally have the needed ownership rights. If earlier numeric Bronze DDL was executed, migrate it deliberately; CREATE IF NOT EXISTS will not fix its types.

Inspect notebook output for checksum, input/output counts, and status. First load should report 1,284,867 records; the next run must report skipped_already_loaded with the same count. Verification evidence will be recorded after the cloud run.

## TEDS workflow stages

`resources/ingest_teds.job.yml` displays as `psychology-research-lab-ingest-teds`. Its implemented task is `ingest_teds_d_bronze`. The internal bundle key remains `ingest_teds_bronze` so a rename does not delete/recreate the existing job or its history; CLI calls use that stable key.

Planned next stage: `ingest_teds_d_silver`, depending on the Bronze task, will call a reusable Silver helper and execute `src/sql/tasks/ingest_teds_d_silver.sql`. That dataset-specific SQL will explicitly cast strings to the types declared in the Silver DDL and preserve provenance. Failed casts and invalid codes must not silently become valid research values. This stage is not implemented or enabled by this rename.

## Recommended code lookup design

A versioned lookup is useful for decoding and validating the PDF's categorical codes, but is not needed for numeric casting. Proposed grain: one row per (dataset, release, variable_name, code), with a label, missingness/applicability classification, and codebook source/page. Enforce uniqueness before joining to avoid multiplying episode rows. Use a LEFT JOIN so unknown/unmapped codes remain visible.

Keep original coded integers in Silver; expose labels such as referral_source_label or discharge_reason_label through an analysis view. Store LOS lower/upper day bounds and open-ended status separately from its display label. We have verified mappings for 20 selected variables, not all 76 source variables; do not claim a complete lookup until the remaining codes are reviewed. Lookup DDL and loading are future work.
