"""TEDS-D source contract and job settings; shared mechanics live in bronze_ingest."""
from teds_contract import SOURCE_COLUMNS
from bronze_ingest import (
    ingest_csv_to_bronze, inspect_csv as inspect_source_csv,
    fingerprint, validate_location, retrieval_time, NULL_SENTINEL,
)

DEFAULT_SOURCE_URL = "https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles"


def inspect_csv(path, expected_sha256="", expected_rows=None):
    return inspect_source_csv(path, expected_sha256, expected_rows, SOURCE_COLUMNS)


def ingest(spark, root, catalog, schema, source_path, source_release, run_id,
           expected_sha256="", expected_rows=None, source_url=DEFAULT_SOURCE_URL,
           source_retrieved_at=""):
    return ingest_csv_to_bronze(
        spark=spark, root=root, catalog=catalog, schema=schema,
        source_path=source_path, source_release=source_release, run_id=run_id,
        target_table="bronze_teds_d", manifest_table="bronze_ingestion_manifest",
        key_columns=["DISYR", "CASEID"], source_url=source_url,
        expected_sha256=expected_sha256, expected_rows=expected_rows,
        expected_source_columns=SOURCE_COLUMNS, source_retrieved_at=source_retrieved_at,
    )
