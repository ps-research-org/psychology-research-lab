# Ingestion and recovery

`resources/teds/ingest_teds.job.yml` defines five ordered tasks: acquisition, observation Bronze, label Bronze, label Silver, observation Silver. [Acquisition](teds-acquisition.md) supplies matching directories and release. The job has one concurrent run; no schedule is configured.

## Loader contracts

| Stage | Contract |
| --- | --- |
| Observation Bronze | UTF-8 headered CSV; exact pinned column order and width; all source columns STRING; configured keys required and unique |
| Label Bronze | TEDS PDF frequency-table parser or CSV header `variable,code,label`; full categorical coverage except CASEID/CBSA2020; no overlapping mappings |
| Label Silver | Typed code/page/frequency fields; unique release/variable/code mapping |
| Observation Silver | CASEID BIGINT; other 75 fields INT; strict casts, typed-key uniqueness, release-matched code validation |

The reusable CSV helper maps source fields to the deployed target schema **by position**, not name. Target source columns must be STRING followed by `_source_file`, `_source_sha256`, `_source_release`, `_ingestion_run_id` (STRING), and `_ingested_at` (TIMESTAMP). Other datasets supply their DDL, keys, header contract, SQL transformation, and quality configuration.

Directory scans are nonrecursive. CSV Bronze ignores non-CSV files; the labels loader rejects unsupported nonhidden files. Byte-identical files are deduplicated. Completed directory batches publish only after every file succeeds; individual file writes may already have committed.

Bronze records SHA-256, size, counts, URL, release, and retrieval time in `bronze[ _dev].ingestion_manifest` and `ingestion_batches`. Silver reads the completed batch receipts and uses insert-only merges. Matching reruns add no rows. Identical bytes cannot be silently reassigned to another release; changed codebooks need a reviewed release/reprocessing plan. Delta does not enforce unique keys: use the job as the sole writer.

## Validation

Rules live in `config/data_quality/`; implementations are shared helpers. Invalid casts, missing identities, typed-key collisions, and unknown codes block the affected file before Silver writes. The threshold is zero invalid rows. CASEID is not a person ID; CBSA2020 has no codebook membership mapping. Published missing categories such as -9 remain unchanged and are counted separately from invalid codes.

`silver[ _dev].data_quality_runs` records counts and rule fingerprints; `quarantine_records` stores original rejected records with reasons and multiplicity. Input count equals valid plus quarantined count. A validation pass does not itself prove the later merge committed. Historical Silver is not automatically retracted when rules change.

## Recovery

1. Record environment, commit, task/run URL, release, checksum, batch, and exception.
2. Fix grants/paths or inspect quality summaries and originals. Correct reviewed rules or land new immutable inputs; never edit Bronze or promote quarantine directly.
3. Retry and reconcile source, manifest, Bronze, quality, and Silver counts. Earlier tasks may have committed; there is no cross-table rollback.
4. Confirm an unchanged repeat adds zero rows. Reverting code does not undo data or DDL.

Use `workspace.bronze_dev` and `workspace.silver_dev` for dev; omit `_dev` for prod. Source files stay outside Git. Optional `helpers/labels_ai_parse.py` stores unapproved parsing output only; review and export mappings before using them.
