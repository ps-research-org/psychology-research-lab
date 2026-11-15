> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# Validation and quarantine — issue #5

Validation checks whether a row satisfies its table and dataset contract. Quarantine is a durable holding table for rejected rows, with their original values and the reasons they failed. It is not a correction, deletion, or an additional analytical population.

## Flow and blocking policy

```text
CSV → raw Bronze → labels Bronze → labels Silver → validated raw Silver
                                     │                    │
                                     └── validation ──────┘
                                               │
                              data_quality_runs + quarantine_records
```

Both Silver tasks call the same validation helper. The five tasks remain flat siblings in `resources/teds/ingest_teds.job.yml`; raw Silver depends on labels Silver so it can check source codes against the correct release's reference mappings.

The initial blocking threshold is **zero invalid rows per file**. Every selected Bronze row is classified. If any row is invalid, persist the rejected rows and quality summary, then fail before that file's Silver merge. Valid rows in the same file are held too. This prevents an unnoticed change in research denominators. Earlier files or earlier tasks may already have committed; the workflow is not one cross-table transaction.

All original landed files and successfully ingested Bronze records are retained. Existing historical Silver rows are not automatically retracted when rules change; a failed revalidation requires a reviewed repair/reprocessing decision. A quality result marked `passed` records validation, not a successful Silver commit.

## Checks and missing values

- Exact Bronze/Silver schema contract and types, required nonblank fields, numeric conversion including integer range and representation, and key uniqueness after conversion.
- Observation codes must be in the release-matched `silver_teds_d_labels` table. Missing/incomplete/duplicate reference mappings block validation as a configuration error.
- CASEID has no enumerated code list: validate its type and required/unique identity. CBSA2020 has no frequency/code mapping in this codebook: require a nonblank integer but do not claim geographic-membership validation. No invented geographic-code bounds are applied.
- Label mappings require variable, code, label, file size, and parser method. Pages/file sizes must be positive when present; published frequencies must be nonnegative. CSV mappings can legitimately omit page/frequency.
- Documented nonresponse categories are accepted and counted separately. Reference labels starting with `Missing` identify these categories. A valid label such as `Some attendance, frequency is unknown` is not classified as missing, and `-9: No substances reported` is not automatically nonresponse.
- A combined source code such as `Missing/unknown/not collected/invalid` does not reveal which underlying cause occurred. These counts describe the published category; they cannot distinguish applicability, noncollection, and originally invalid responses without additional rules. Cross-field clinical/applicability checks remain future, reviewed research rules.

For PSOURCE, `7` is a recognized code, `-9` is accepted nonresponse, `999` is an invalid code, and `abc` is an invalid integer. Original coded values, including `-9`, remain unchanged in Bronze and Silver.

File-format, header/width, and source identity failures can stop the Bronze loader before there are database rows to quarantine. In those cases the original Volume file remains available and the job fails without publishing a completed batch. This feature quarantines row-level failures found in already-ingested Bronze; it does not guess how to reconstruct malformed CSV records.

## Tables and audit trail

`src/sql/ddl/table/data_quality.sql` creates:

- `data_quality_runs`: source/target, checksum/release, batch, rules/reference fingerprint, input/valid/quarantined counts, expected-missing row counts, per-rule error counts, per-field missing counts, status and timestamp.
- `quarantine_records`: original Bronze record as JSON, reason array, source provenance, record fingerprint, validation ID and occurrence count. Identical bad rows are grouped with their multiplicity retained.

Input count must equal valid count plus quarantined count. A row can violate several rules, so the sum of per-reason counts can exceed the quarantined-row count. A valid row may also contain an accepted nonresponse code. Missing counts and validity counts therefore overlap.

Validation IDs include batch, source/target, release/checksum, and rules/reference fingerprint. Retrying the same task replaces its quarantine snapshot and upserts its summary, avoiding duplicate rejects. A new job batch records a new validation result so there is an execution history. Source values are not printed to job logs; quarantine requires the same access discipline as Bronze. Audit/quarantine writes precede Silver and are separate Delta commits; persistence failure blocks Silver. A task retry repairs a partial audit write.

## Investigation and recovery

```sql
SELECT recorded_at, source_table, source_row_count, valid_row_count,
       quarantined_row_count, expected_missing_row_count, status,
       reason_counts_json, missing_counts_json, validation_id
FROM workspace.psychology_lab_dev.data_quality_runs
ORDER BY recorded_at DESC;

SELECT validation_id, reasons, occurrences, raw_record_json
FROM workspace.psychology_lab_dev.quarantine_records
WHERE validation_id = '<validation ID from the failed run>';
```

Inspect the rule and the original source. Fix an incorrect rule only after review, or land a corrected source as a new immutable file/release. Do not edit original Bronze records or lower the threshold to make a job green. Rerun the job; measured receipts and insert-only Silver merges allow safe recovery. Keep historical quarantine as evidence; do not copy its rows directly into Silver.

## Configuration and tests

Dataset-specific rules are in `src/quality/teds_d.json` and `src/quality/teds_d_labels.json`. The shared implementation is `src/notebooks/helpers/quality.py`, called from the existing Silver helper. These are developer task settings, not operator job parameters.

Unit tests exercise incomplete/duplicate codebooks, nonresponse semantics, invalid rule paths/configuration, and rule fingerprints. The dev-only `quality_checks` job uses disposable Delta tables and synthetic invalid numbers, missing identity, invalid page/frequency, typed-key collisions, unknown reference codes and accepted nonresponse. It verifies persisted rejects, zero Silver writes on failure, retry idempotence, and successful corrected-source ingestion. It drops its test tables in a `finally` block. A hard external cancellation can leave a `_quality_check_*` table for manual cleanup.

GitHub Actions runs those synthetic integration checks after every dev deployment. Real-data verification remains an explicit `run_ingestion` workflow dispatch. Production ingestion is not automatically triggered.
