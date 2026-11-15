> Namespace update: use the [medallion migration guide](medallion-migration.md) for current schema names, grants, and landing paths. Older examples below describe the previous single-schema layout.

# Dataset file layout

Use the same two folders for every dataset:

```text
data/
  TEDS/
    raw/
      tedsd_puf_2024.csv
    labels/
      TEDS-D-2024-DS0001-info-codebook_v1_0.pdf
  another_dataset/
    raw/
    labels/
```

`raw/` contains observation or episode files. `labels/` contains codebooks and code-to-label mappings. A CSV belongs in either folder according to its purpose, not its extension. Keep different releases in separate subdirectories when needed; loaders scan only the directory supplied to the job.

Git tracks the directory structure through empty `.gitkeep` files. All other files under `data/`, including CSVs, PDFs, and local notes, remain ignored. When adding a dataset or subdirectory, add a `.gitkeep` in each folder you want represented on GitHub. Never force-add downloaded datasets.

## Databricks Volume layout

Mirror the layout inside each environment's landing Volume:

```text
/Volumes/workspace/psychology_lab_dev/landing/teds/raw/2024/
/Volumes/workspace/psychology_lab_dev/landing/teds/labels/2024/
```

Paths are case sensitive. The Volume dataset directory is lowercase `teds`; the local directory is `TEDS`. Use `psychology_lab_prod` for production. Upload files to a Unity Catalog Volume, rather than the workspace notebook folder, so jobs can read them as files.

The CSV job defaults to `landing/teds/raw/2024/`. Complete the upload to this directory before running it. Changing the local folder does not move files in Databricks.

## Label ingestion contract

The label ingestion helper selects a reader by case-insensitive file extension:

- `.pdf`: extract codebook tables using a dataset-specific PDF parser.
- `.csv`: read explicit mappings with `variable`, `code`, and `label` columns.
- Other extensions: reject with an actionable error.

Both readers must produce the same normalized mapping structure and retain source filename, checksum, dataset release, and PDF page where applicable. Validate duplicate/conflicting keys and empty labels before publishing mappings. The extension chooses the reader; it cannot identify the layout of every PDF. Scanned or unrecognized PDFs need a separate extraction/review path rather than guessed labels.

See [label ingestion](labels-ingestion.md) for job instructions. The Bronze CSV loader ingests observation files only.
