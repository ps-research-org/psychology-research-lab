# TEDS-D source acquisition

The first task in the Databricks **`ingest_teds_d`** job retrieves the public TEDS-D 2024 delimited PUF from SAMHSA and stores the extracted CSV in the target environment's landing Volume. Raw data and ZIP contents are never committed to Git.

## Source

- Publisher landing page: https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024
- Delimited public-use ZIP: https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-bndl-data-csv_v1_0.zip
- The SAMHSA TEDS page lists the public-use formats. The matching 2024 distribution metadata lists the delimited ZIP as a public, unrestricted resource.

The archive is downloaded fresh for each job run by [`acquire_teds_d.py`](../src/notebooks/helpers/acquire_teds_d.py). The notebook requires exactly one CSV member, checks path and size limits, and computes SHA-256 plus byte size for both the ZIP and extracted CSV. It downloads and expands the ZIP in temporary driver storage, then copies the extracted CSV to a Unity Catalog Volume. It does not alter CSV bytes.

## Run

1. Deploy the bundle to the intended target (`dev` or `prod`).
2. In Databricks Jobs, open **`psychology-research-lab-ingest-teds-d`** and click **Run now**.
3. Keep the release label `unversioned` for the current dataset snapshot so it matches the existing Bronze/Silver records. Choose another label only when intentionally treating different source bytes as a new snapshot.

The acquisition task and ingestion tasks run together in one Databricks job. The bundle target supplies the catalog and Bronze schema, so a `dev` run writes under the dev schema and a `prod` run writes under the production schema. The job's run-as identity needs outbound access to SAMHSA and write permission on the target landing Volume.

## Immutable layout and safe reruns

```text
/Volumes/<catalog>/<bronze-schema>/landing/teds/raw/2024/<release>/<csv-sha256>/<source-file>.csv
```

The accompanying `acquisition.json` records the publisher page, direct download URL, retrieval timestamp, release label, archive checksum/size, and extracted CSV checksum/size. The timestamp is the UTC time this workflow first retrieves that checksum. On a rerun, the script uses the release/checksum path, verifies any existing CSV bytes before skipping the upload, and preserves the original metadata timestamp. It never overwrites a mismatched file.

The acquisition notebook passes its exact directory, release label, CSV checksum, and original retrieval timestamp to the raw Bronze task as Databricks task values. The Bronze ingestion manifest independently records the ingested file's SHA-256, byte size, row counts, release, source-page URL, retrieval time, and ingestion receipt.

The checksum verifies byte identity after download and upload; it does not establish publisher authenticity. The dataset version and publisher URL provide release provenance. Raw files remain ignored by Git.

## Verification still required

The Databricks acquisition task has not yet been run against SAMHSA from job compute. On the first dev run, verify the CSV and sidecar paths in the dev Volume and compare their reported sizes/checksums. Run the job again and confirm that upload is skipped after an exact checksum match and ingestion is idempotent. Record both Databricks run URLs on [issue #3](https://github.com/ps-research-org/psychology-research-lab/issues/3).

See [TEDS-D landed-file ingestion](teds-ingestion.md) for the existing Bronze/Silver and retry contract.
