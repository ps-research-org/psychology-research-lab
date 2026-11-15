> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# TEDS-D acquisition and ingestion — tickets #3 and #4

## Scope and execution

The `ingest_teds_d` job acquires the public TEDS-D 2024 PUF from SAMHSA, stores the extracted CSV in the target environment's landing Volume, and processes it through Bronze and Silver. The codebook PDF is still uploaded to the labels Volume before the job runs.

Pushes deploy the job and manifest DDL without loading data. To load dev from GitHub, manually dispatch **Databricks CI and deployment** on a feature branch with **run_ingestion** checked; that workflow runs the job twice to verify reruns. Or run the deployed `psychology-research-lab-ingest-teds-d` job in Databricks Jobs. There is no schedule or automatic data ingestion on merge.

The `ingest_teds_d` job first downloads the public raw source from SAMHSA into the target environment's raw landing Volume. The Run now form exposes the labels directory and a stable `source_release` label (default `unversioned`, matching the existing records). The acquisition task passes its immutable source path and retrieval timestamp to Bronze. Operators do not enter checksums or expected counts. Bronze measures each CSV, stores a completed batch snapshot in `bronze_ingestion_batches`, and passes the batch ID to Silver as a task value. The downloaded input must remain immutable during execution. A computed checksum identifies content and detects changes; it is not proof of publisher authenticity without an independently trusted reference.

## Provenance

`bronze_ingestion_manifest` records the fully qualified target table plus release, official landing-page URL, source path, SHA-256, byte size, source/output counts, job run ID, and receipt time. The acquisition task supplies `source_retrieved_at` as a timezone-qualified UTC timestamp. Raw datasets remain ignored by Git.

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

All five tasks are siblings in its `tasks` list:

1. `acquire_teds_d_source`: download, checksum, and place the source CSV and acquisition metadata in the target Volume.
2. `ingest_teds_d_bronze`: acquired raw CSV to string Bronze.
3. `ingest_teds_d_labels_bronze`: uploaded PDF/CSV label mappings to string Bronze, after raw Bronze.
4. `ingest_teds_d_labels_silver`: typed mappings, after labels Bronze.
5. `ingest_teds_d_silver`: typed observations, after labels Silver so reference codes can be validated.

The acquisition task publishes its resolved file directory and retrieval timestamp for raw Bronze. Both Silver tasks receive measured batch IDs from their corresponding Bronze task. See [source acquisition](teds-acquisition.md), [Silver ingestion](silver-ingestion.md), and [label ingestion](labels-ingestion.md).

## Code lookup

Use `silver_teds_d_labels`, scoped by `_source_release`, `variable`, and integer `code`, for labels. Keep original coded integers in observation Silver and use LEFT JOINs to retain unmapped records. Lookup ingestion validates uniqueness to avoid multiplying episode rows. The 2024 PDF yields 522 mappings across 74 fields; CASEID and CBSA2020 do not have frequency mappings in this document. See [label ingestion](labels-ingestion.md) for a join example.
