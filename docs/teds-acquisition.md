# TEDS-D source discovery

`src/notebooks/teds/acquire_teds_d.py` is the first task of `ingest_teds_d`. The dataset URL is defined only in `resources/teds/ingest_teds.job.yml` as the `source_page_url` job parameter and passed to the acquisition task. The notebook requires that value and has no URL default. Each run reads `source_page_url` and discovers the highest numeric version of the linked **2024 DS0001 CSV bundle** and **2024 DS0001 PDF codebook**. Versions are compared numerically, so v1_10 follows v1_9. Duplicate links are accepted; missing or ambiguous candidates fail before landing data.

Default listing: [SAMHSA TEDS-D 2024](https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024). A directory URL works only if the server exposes an HTML file listing. HTTP cannot enumerate an unlisted storage prefix. Discovery accepts HTTPS links on www.samhsa.gov and validates redirect destinations.

The year stays pinned because the table/header and codebook parser implement the 2024 contract. New years require review. Discovery chooses versions for data and codebook independently; Silver validates compatibility rather than assuming their version suffixes match.

Files download to temporary driver storage with a 2 GiB limit. The ZIP must contain one safe CSV; the codebook must have a PDF signature. SHA-256 checks protect immutable Volume copies:

- `landing/teds/raw/2024/<release>/<csv-sha256>/<file>.csv`
- `landing/teds/labels/2024/<release>/<pdf-sha256>/<file>.pdf`

Paths sit beneath `/Volumes/<catalog>/<bronze-schema>/`. The raw directory also contains `acquisition.json`, recording URLs, checksums, sizes, and retrieval time. Task values supply exact directories and one shared release to downstream loaders. Reruns verify existing bytes and preserve original metadata.

`source_release` defaults to `unversioned` for compatibility with existing receipts. Retain the original label for existing bytes. Optional `auto` derives a content-based label for fresh datasets; it cannot relabel already-ingested bytes. Changed labels within an existing release, schema drift, or existing cross-release checksum conflicts stop ingestion for review. Downloads update automatically; validation remains mandatory. Historical snapshots remain in tables, so reports must select release and checksum.

Run twice in dev to verify publisher access, discovered URLs, both landed files, counts, and idempotence before promotion. Live publisher access and Databricks execution must be verified from job compute; offline discovery tests use HTML fixtures.
