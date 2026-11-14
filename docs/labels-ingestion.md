# TEDS-D label ingestion

Upload the codebook to `/Volumes/workspace/psychology_lab_dev/landing/TEDS/labels/2024/`.
Use the corresponding production schema for production. Complete uploads before starting the job.

## Standard loader

After deployment, run **psychology-research-lab-ingest-teds-labels** in Jobs (the dev prefix includes the deployment principal). Only `source_directory` and `source_release` are operator parameters. Use the same release as the observation ingestion job: `teds-d-2024-puf-v1.0`.

The job writes `workspace.psychology_lab_dev.teds_d_labels`. DDL deployment creates the table before ingestion; it does not run label ingestion automatically on every push.

- PDF: the pinned pypdf dependency extracts text; a TEDS-specific parser reads frequency tables, handles wrapped labels and multi-page tables, and reconciles published totals.
- CSV: supply exactly `variable,code,label` as the header. Codes are text. This supports reviewed mappings exported from other extraction tools.
- Hidden files are ignored; unsupported nonhidden file types fail with an error. Scans are nonrecursive. Keep each release in its own directory.

Before writing, the loader validates the entire directory, rejects duplicate/overlapping keys, rejects unknown variables and requires coverage of all TEDS-D categorical fields except CASEID and CBSA2020 (the codebook does not provide frequency mappings for these). Do not include both the PDF and a CSV containing the same mappings. Byte-identical copies are deduplicated. A different codebook layout needs its own parser; this is not a universal PDF-to-table converter.

Each row retains source SHA-256, file size/path, release, parser version, run ID, ingestion time, physical PDF page and published frequency where available. Checksums are computed automatically. Reruns insert missing keys only; different labels or source checksums for existing keys fail for review. Release + variable + code is the logical key, enforced by the loader rather than a Delta unique constraint. All writes should go through this single-concurrency job.

```sql
SELECT variable, code, label, pdf_page
FROM workspace.psychology_lab_dev.teds_d_labels
WHERE variable IN ('PSOURCE', 'REASON')
ORDER BY variable, TRY_CAST(code AS INT);
```

Join using release AND variable AND code; never join on code alone:

```sql
SELECT s.CASEID, s.PSOURCE, l.label AS referral_source_label
FROM workspace.psychology_lab_dev.silver_teds_d s
LEFT JOIN workspace.psychology_lab_dev.teds_d_labels l
  ON l.source_release = s._source_release
 AND l.variable = 'PSOURCE'
 AND l.code = CAST(s.PSOURCE AS STRING);
```

## Optional AI review path

Run **psychology-research-lab-teds-labels-ai-review** separately to call Databricks `ai_parse_document` v2 for PDFs. It saves the full JSON response and provenance in `teds_d_label_documents`, marked `pending_review` or `parse_error`. Successful responses are cached by release/checksum; failed attempts can retry. SQL/permissions/availability failures fail the job visibly.

AI output is not automatically converted into approved labels. Inspect the JSON and source pages, then export verified mappings to a CSV in a separate labels directory and run the standard loader. The TEDS PDF already works through deterministic extraction, so AI is optional for this release.

The AI function requires supported regions and runtime/serverless capabilities (Runtime 17.3+, serverless environment 3+). Free Edition offers a subset of features and quotas; deployment alone does not verify AI availability. No external API key or custom model endpoint is required by this implementation.

References: [ai_parse_document](https://docs.databricks.com/aws/en/sql/language-manual/functions/ai_parse_document), [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).

## Validation

Local verification against the downloaded 2024 codebook extracted 522 mappings for 74 variables. Every extracted frequency matched the corresponding value count in the local TEDS-D CSV. The two fields without mappings were CASEID and CBSA2020. Raw source files remain excluded from Git.
