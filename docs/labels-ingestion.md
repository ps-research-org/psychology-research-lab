> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# TEDS-D label ingestion

Upload the codebook to `/Volumes/workspace/psychology_lab_dev/landing/teds/labels/2024/`.
Use the corresponding production schema for production. Complete uploads before starting the job.

## Standard loader

After deployment, run **psychology-research-lab-ingest-teds-d** in Jobs (the dev prefix includes the deployment principal). Set `labels_source_directory` for the codebook and `raw_source_directory` for the observation files. Both use the shared `source_release`; `source_retrieved_at` is optional metadata for raw files. Use the same release as the observation ingestion job: `teds-d-2024-puf-v1.0`.

The unified job runs raw Bronze first, then these labels stages. Its raw Silver task follows labels Silver so code membership can be checked:

1. `ingest_teds_d_labels_bronze` extracts PDF/CSV mappings into `workspace.psychology_lab_dev.bronze_teds_d_labels`. All extracted fields are STRING; `_ingested_at` is an audit TIMESTAMP, matching the observation Bronze convention.
2. `ingest_teds_d_labels_silver` calls the shared `silver_ingest.py` helper with `src/sql/tasks/teds/ingest_teds_d_labels_silver.sql`. It converts code/page to INT and published frequency/file size to BIGINT, writing `workspace.psychology_lab_dev.silver_teds_d_labels`.

Both tables are declared together in `src/sql/ddl/table/mappings/teds_d_labels.sql`. Label mappings live under the shared table-level `mappings/` folder. TEDS-specific tables, views, task SQL, and job resources live in their corresponding `teds/` folders; the codebook parser and optional AI parser live with the shared notebook helpers. DDL deployment creates new tables before ingestion; it does not automatically run ingestion on each push. The former `teds_d_labels` table, if already deployed, is retained without further writes; query the new Silver table.

- PDF: the pinned pypdf dependency extracts text; a TEDS-specific parser reads frequency tables, handles wrapped labels and multi-page tables, and reconciles published totals.
- CSV: supply exactly `variable,code,label` as the header. Codes are text. This supports reviewed mappings exported from other extraction tools.
- Hidden files are ignored; unsupported nonhidden file types fail with an error. Scans are nonrecursive. Keep each release in its own directory.

Before writing, the loader validates the entire directory, rejects duplicate/overlapping keys, rejects unknown variables and requires coverage of all TEDS-D categorical fields except CASEID and CBSA2020 (the codebook does not provide frequency mappings for these). Do not include both the PDF and a CSV containing the same mappings. Byte-identical copies are deduplicated. A different codebook layout needs its own parser; this is not a universal PDF-to-table converter.

Each row retains source SHA-256, file size/path, release, parser version, run ID, ingestion time, physical PDF page and published frequency where available. Checksums and counts are computed automatically. Bronze inserts missing checksum/variable/code keys and records file manifests and a complete directory batch in the same audit tables as the observation loader. A failed directory never publishes a complete batch.

The Bronze task passes the batch ID through task values to Silver. The shared Silver helper validates casts, measured counts and typed-key collisions before executing the SQL merge. Invalid numeric values remain in Bronze, are recorded in quarantine, and block Silver under the zero-invalid-row policy. Reruns insert missing rows only. Silver also enforces one mapping per release/variable/typed code across files; a different checksum for an existing key requires review and a new release. Delta does not enforce this as a unique constraint, so route writes through the single-concurrency labels job.

```sql
SELECT variable, code, label, pdf_page
FROM workspace.psychology_lab_dev.silver_teds_d_labels
WHERE variable IN ('PSOURCE', 'REASON')
ORDER BY variable, TRY_CAST(code AS INT);
```

Join using release AND variable AND code; never join on code alone:

```sql
SELECT s.CASEID, s.PSOURCE, l.label AS referral_source_label
FROM workspace.psychology_lab_dev.silver_teds_d s
LEFT JOIN workspace.psychology_lab_dev.silver_teds_d_labels l
  ON l._source_release = s._source_release
 AND l.variable = 'PSOURCE'
 AND l.code = s.PSOURCE;
```

## Optional AI review path

The optional `src/notebooks/helpers/labels_ai_parse.py` notebook can be run separately in Databricks for experiments. It is not a task in the four-stage ingestion job. Set its `catalog`, `schema`, `source_directory`, `source_release` and `run_id` widgets to call Databricks `ai_parse_document` v2 for PDFs. It saves JSON/provenance in `teds_d_label_documents` with `pending_review` or `parse_error`; it never promotes mappings.

AI output is not automatically converted into approved labels. Inspect the JSON and source pages, then export verified mappings to a CSV in a separate labels directory and set `labels_source_directory` to that directory when running the unified job. The TEDS PDF already works through deterministic extraction, so AI is optional for this release.

The AI function requires supported regions and runtime/serverless capabilities (Runtime 17.3+, serverless environment 3+). Free Edition offers a subset of features and quotas; deployment alone does not verify AI availability. No external API key or custom model endpoint is required by this implementation.

References: [ai_parse_document](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_parse_document), [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).

## Validation

Local verification against the downloaded 2024 codebook extracted 522 mappings for 74 variables. Every extracted frequency matched the corresponding value count in the local TEDS-D CSV. The two fields without mappings were CASEID and CBSA2020. Raw source files remain excluded from Git.
