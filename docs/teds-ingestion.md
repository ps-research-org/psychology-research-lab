> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# TEDS-D landed-file ingestion — tickets #3 and #4

## Scope and execution

The job loads a manually uploaded TEDS-D 2024 PUF v1.0 CSVs from one directory into Bronze. It does not download from SAMHSA or upload local records; Silver transformation is a dependent task in the same job. Acquisition automation remains future work.

Default dev source: `/Volumes/workspace/psychology_lab_dev/landing/teds/raw/2024/`.

Pushes deploy the job and manifest DDL without loading data. Manually dispatch **Databricks CI and deployment** on the feature branch with **run_ingestion** checked to load dev, then immediately rerun expecting `skipped_already_loaded`. Alternatively run the deployed `psychology-research-lab-ingest-teds-d` job in Databricks Jobs. There is no schedule or automatic prod ingestion.

The Run now form exposes raw_source_directory, labels_source_directory, source_release, and optional source_retrieved_at, with defaults for the uploaded directories and `unversioned` as the source label. `source_release` accepts any stable label; a TEDS version number is not required. Retain the original label when retrying already-ingested files. Operators do not enter checksums or expected counts. Bronze measures each CSV, stores a completed batch snapshot in bronze_ingestion_batches, and passes only its batch ID to Silver as a task value. The input must stay in the target environment's Volume and remain immutable during execution. A computed checksum identifies content and detects changes; it is not proof of publisher authenticity without an independently trusted reference.

## Provenance

`bronze_ingestion_manifest` records the fully qualified target table plus release, official landing-page URL, source path, SHA-256, byte size, source/output counts, job run ID, and receipt time. The URL is not a claimed automated download endpoint. Supply optional `source_retrieved_at` as a timezone-qualified ISO timestamp if the original download time is known. Otherwise it stays NULL; receipt time is not retrieval time. Raw datasets remain ignored by Git.

Nonhidden CSV files directly in the directory are processed in sorted order. PDFs, non-CSV files, and subdirectories are ignored. No CSVs is an error. All selected files must match the configured TEDS-D header and release; use separate directories/jobs for incompatible datasets or releases. Identical file bytes under different names count once. Different checksums with overlapping episodes remain distinct source versions; research must not pool them accidentally.

The TEDS job configures the shared `src/notebooks/helpers/bronze_ingest.py` notebook, which delegates to [the reusable Bronze helper](bronze-ingestion-helper.md); columns map to the deployed DDL order by position.

## Validation and retry behavior

A strict Python CSV scan checks header order, field counts, quoting, nonempty data, and the reserved null marker. It measures the source row count for downstream reconciliation. Original bytes are checksummed before inspection and checked again before writing. Spark reads all source columns as STRING, with inference disabled and explicit quote, escape, whitespace, null, and empty-value options. The original file preserves byte-level details that CSV decoding cannot retain.

The job rejects a mismatched existing Bronze schema, missing/duplicate (DISYR, CASEID) identities, or disagreement between the Python and Spark row counts. Research codes, including -9, stay unchanged; domain validation is performed before Silver and persisted in quality metrics/quarantine. Labels are not substituted for source values.

The insert-only Delta MERGE uses (_source_sha256, DISYR, CASEID). This permits recovery if Bronze commits but receipt recording fails. After verifying the committed row count, record success in the manifest. A receipt plus matching counts skips future data writes. Do not run competing writers outside this job; max_concurrent_runs is 1, Delta does not enforce a unique key, and Bronze/manifest are separate transactions.

A different checksum is a separate source version, not replacement of earlier records. Downstream research must select a release/checksum explicitly, not pool revisions as independent episodes. File paths must not be overwritten while the Spark lazy reader is active.

## Permissions and first verification

The environment service principal requires USE CATALOG, USE SCHEMA, READ VOLUME on its landing Volume, and SELECT/MODIFY on Bronze and the manifest. Tables created by the principal normally have the needed ownership rights. If earlier numeric Bronze DDL was executed, migrate it deliberately; CREATE IF NOT EXISTS will not fix its types.

Inspect notebook output for checksum, input/output counts, and status. First load should report 1,284,867 records; the next batch should report its existing files in files_skipped, with Silver rows_added=0 and unchanged counts. Verification evidence will be recorded after the cloud run.

## TEDS workflow stages

`resources/teds/ingest_teds.job.yml` defines one bundle job, `ingest_teds_d`, displayed as `psychology-research-lab-ingest-teds-d`. Run it with `databricks bundle run -t dev ingest_teds_d`.

All four tasks are siblings in its `tasks` list:

1. `ingest_teds_d_bronze`: raw CSVs to string Bronze.
2. `ingest_teds_d_labels_bronze`: PDF/CSV label mappings to string Bronze, after raw Bronze.
3. `ingest_teds_d_silver`: typed observations, after labels Silver so reference codes can be validated.
4. `ingest_teds_d_labels_silver`: typed mappings, after both Bronze tasks.

The labels Silver task runs before observation Silver; both receive measured batch IDs from their corresponding Bronze task. See [Silver ingestion](silver-ingestion.md) and [label ingestion](labels-ingestion.md).

## Code lookup

Use `silver_teds_d_labels`, scoped by `_source_release`, `variable`, and integer `code`, for labels. Keep original coded integers in observation Silver and use LEFT JOINs to retain unmapped records. Lookup ingestion validates uniqueness to avoid multiplying episode rows. The 2024 PDF yields 522 mappings across 74 fields; CASEID and CBSA2020 do not have frequency mappings in this document. See [label ingestion](labels-ingestion.md) for a join example.
