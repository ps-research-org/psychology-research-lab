> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# Reusable CSV-to-Bronze helper

`src/notebooks/helpers/bronze_ingest.py` exposes `ingest_csv_to_bronze`. It is independent of TEDS columns, years, keys, URLs, and table names. This same helper notebook is also the only ingestion job entry point; its guarded `run_job` ingests the selected directory using the shared per-file function. There is no separate driver notebook. TEDS columns, keys, release, URL, and target names are declared in `resources/teds/ingest_teds.job.yml`; there is no TEDS-specific Python wrapper.

## Positional mapping

The helper reads the CSV header and the **deployed Delta table schema**, which reflects the executed DDL. The first CSV field maps to the first target source column, second to second, and so on. Source and destination names may differ; CSV order is never sorted or matched by name. Spark reads with the CSV header's names, then `toDF` assigns target names by position before the insert-only merge.

All target source columns must be STRING and followed by these columns, in this order:

```text
_source_file STRING
_source_sha256 STRING
_source_release STRING
_ingestion_run_id STRING
_ingested_at TIMESTAMP
```

Source/target widths must match. Duplicate/blank headers, invalid target identifiers, misplaced provenance fields, invalid keys, or nontext Bronze types fail before writes. Pass `expected_source_columns` to pin CSV header names and order; TEDS does this. Without that optional contract, equal-width reordered source headers cannot be recognized as semantic drift. Positional loading intentionally does not infer column meaning.

## Configuration for another dataset

Point its YAML `notebook_task.notebook_path` to `../src/notebooks/helpers/bronze_ingest.py` and supply the same parameters. No dataset-specific driver notebook is required. The equivalent function call inside the notebook is:

```python
# The function is defined in this helper notebook.

result = ingest_csv_to_bronze(
    spark=spark,
    root=deployed_source_root,
    catalog="workspace",
    schema="psychology_lab_dev",
    source_path="/Volumes/workspace/psychology_lab_dev/landing/example.csv",
    target_table="bronze_example",
    manifest_table="bronze_ingestion_manifest",
    key_columns=["participant_id"],  # Target names after positional mapping
    source_release="unversioned",
    run_id=job_run_id,
    source_url="https://example.org/dataset",
    expected_source_columns=["subject", "score"],
)
```

The example destination starts with `participant_id STRING, response STRING` followed by the five provenance columns. Its DDL must be created before ingestion. `subject` maps to `participant_id`, and `score` maps to `response`.

## Checks and manifest

Shared behavior includes streaming SHA-256/size calculation, optional expected checksum and row count, strict CSV structure validation, environment Volume boundaries, all-STRING reads, missing/duplicate configured keys, original source codes, insert-only merge retries, committed-count verification, and manifest receipts. The lower-level Python API retains optional independently verified checksum/count checks for programmatic use and tests. Normal job runs do not expose or require them. Bronze calculates the actual checksum/count and records a full per-run file snapshot in bronze_ingestion_batches after all selected files succeed. It publishes the batch ID and summary metrics through taskValues.set. Silver reads the stored file receipts automatically; file lists do not need to fit in task parameter payloads.

The shared `bronze_ingestion_manifest` scopes receipts by **fully qualified target table, file checksum, and release**. This allows separate destinations to ingest the same file without incorrectly skipping each other. New checksums retain separate source versions in Bronze. A completed receipt with matching counts skips data writes; a missing receipt after an earlier Bronze commit safely merges existing keys and records success.

The helper currently supports UTF-8, comma-delimited, headered CSVs with standard double quoting and caller-declared unique record keys. It is not yet a generic Excel/JSON parser or a loader for keyless datasets. Domain-specific code validation and Silver casts remain separate. Original download time stays NULL unless provided, and source Volume files must remain immutable during execution.

The previous TEDS-specific manifest table may already exist in dev from the verified first load. It is retained as historical evidence and is not dropped automatically. The generic helper records a new target-scoped receipt after reconciling existing Bronze records; it does not duplicate them or automatically migrate/delete the old manifest.

See `docs/teds-ingestion.md` for permissions and running the cloud verification. Keep a single writer job per target; Delta does not enforce key uniqueness and Bronze/manifest commits are separate transactions.

Shared merge statements live in `src/sql/utils/ingest_csv_bronze.sql` and `src/sql/utils/record_bronze_manifest.sql`.

## Directory entry point

`ingest_directory_to_bronze` takes source_directory instead of source_path and calls the per-file helper for every nonhidden CSV directly inside it. It is nonrecursive; uppercase .CSV is accepted, PDFs and other files are ignored, and an empty selection fails. Completed files are skipped through the existing checksum manifest. Identical bytes under different names are one source version in the batch.

Each batch is identified by a hash of job run ID and target table. Its receipt table is atomically replaced for that batch only after all files succeed, so repair runs publish a complete snapshot. Individual files can have committed to Bronze before another file fails; subsequent runs recover through per-file receipts and merge keys. No full-directory rollback is promised. Files added after listing are picked up on the next run. Files must stay unchanged while being read.

The single-file Python API remains available for reusable lower-level ingestion; the public job only asks for a directory, release, and optional retrieval time.

## Source release labels

`source_release` is a free-form provenance/grouping label, not a required TEDS version number. The job defaults to `unversioned`; operators can leave that default or provide a stable label for a particular source snapshot. Observations and their matching codebook must use the same label. SHA-256 checksums continue to identify individual file contents and support safe reruns.

When retrying data already ingested under a label, retain that label. Changing an existing file from `teds-d-2024-puf-v1.0` to `unversioned` is a metadata change, not a new file; the existing cross-release checksum guard will reject it. Override `source_release` with the original value for those reruns. Separate incompatible codebooks with distinct labels.
