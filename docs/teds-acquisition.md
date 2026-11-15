# TEDS-D source acquisition

The manual **Acquire TEDS-D source** workflow retrieves the public TEDS-D 2024 delimited PUF from SAMHSA and stores the extracted CSV in the dev landing Volume. Raw data and ZIP contents are never committed to Git.

## Source

- Publisher landing page: https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024
- Delimited public-use ZIP: https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-bndl-data-csv_v1.zip
- The SAMHSA TEDS page lists the public-use formats. The matching 2024 distribution metadata lists the delimited ZIP as a public, unrestricted resource.

The archive is downloaded fresh for each workflow run. The script requires exactly one CSV member, checks for unsafe archive paths and size limits, and computes SHA-256 plus byte size for both the ZIP and extracted CSV. It does not alter CSV bytes.

## Run

1. Push the acquisition branch to deploy the workflow code to the repository.
2. In GitHub, open **Actions → Acquire TEDS-D source → Run workflow** and select the ticket branch.
3. Keep the release label `TEDS-D-2024-DS0001-v1` unless intentionally using another stable label.
4. Leave **Run dev ingestion** off to acquire only. Turn it on to pass the exact immutable directory, release label, and original retrieval timestamp to the existing dev `ingest_teds_d` job.

The workflow uses only the GitHub `dev` environment and verifies its Databricks CLI credentials. It does not target production. It requires the existing `dev` environment variables/secrets and a deployed `ingest_teds_d` job if ingestion is selected.

## Immutable layout and safe reruns

```text
/Volumes/workspace/bronze_dev/landing/teds/raw/2024/<release>/<csv-sha256>/<source-file>.csv
```

The accompanying `acquisition.json` records the publisher page, direct download URL, retrieval timestamp, release label, archive checksum/size, and extracted CSV checksum/size. The timestamp is the UTC time this workflow first retrieves that checksum. On a rerun, the script uses the release/checksum path, verifies any existing CSV bytes before skipping the upload, and preserves the original metadata timestamp. It never overwrites a mismatched file.

To ingest the source, the workflow passes its directory as `raw_source_directory` and its retrieval timestamp as `source_retrieved_at`. The Bronze ingestion manifest independently records the ingested file's SHA-256, byte size, row counts, release, source-page URL, retrieval time, and ingestion receipt.

The checksum verifies byte identity after download and upload; it does not establish publisher authenticity. The dataset version and publisher URL provide release provenance. Raw files remain ignored by Git.

## Verification still required

The workflow has not yet been run on the ticket branch. After its first successful run, verify the CSV and sidecar paths in the dev Volume, compare their reported sizes/checksums, optionally ingest to dev, and run the workflow again. On the repeat, confirm that upload is skipped after an exact checksum match and that ingestion is idempotent. Record both run URLs on [issue #3](https://github.com/ps-research-org/psychology-research-lab/issues/3).

See [TEDS-D landed-file ingestion](teds-ingestion.md) for the existing Bronze/Silver and retry contract.
