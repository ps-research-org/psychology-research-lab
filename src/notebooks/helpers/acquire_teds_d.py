# Databricks notebook source
"""Acquire the public TEDS-D 2024 CSV into the target environment's UC Volume."""

import hashlib
import json
import re
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SOURCE_PAGE_URL = "https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024"
DOWNLOAD_URL = "https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-bndl-data-csv_v1.zip"
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_immutable(source_path, destination_path, expected_sha256):
    """Copy a file only when absent; accept an existing exact byte-for-byte match."""
    destination = Path(destination_path)
    if destination.exists():
        if sha256_file(destination) == expected_sha256:
            return "already_present"
        raise RuntimeError("An existing Volume file does not match the expected checksum.")

    created = False
    try:
        with Path(source_path).open("rb") as source, destination.open("xb") as target:
            created = True
            shutil.copyfileobj(source, target, length=CHUNK_SIZE)
        if sha256_file(destination) != expected_sha256:
            raise RuntimeError("The uploaded Volume file failed checksum verification.")
    except FileExistsError:
        if destination.is_file() and sha256_file(destination) == expected_sha256:
            return "already_present"
        raise RuntimeError("An existing Volume file does not match the expected checksum.")
    except Exception:
        if created and destination.exists():
            destination.unlink()
        raise
    return "uploaded"


def existing_metadata(path):
    metadata_path = Path(path)
    if not metadata_path.exists():
        return None
    try:
        return json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError("Existing acquisition metadata could not be read.") from error


def acquire(source_release, catalog, bronze_schema):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", source_release) or source_release in {".", ".."}:
        raise ValueError("source_release may contain letters, numbers, dots, underscores, and hyphens only.")
    for identifier in (catalog, bronze_schema):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
            raise ValueError("Catalog and schema must be simple Unity Catalog identifiers.")

    volume_root = Path(f"/Volumes/{catalog}/{bronze_schema}/landing/teds/raw/2024")
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    # Use driver-local temporary storage for downloading and expanding the ZIP.
    # Unity Catalog Volumes do not support random writes required by ZIP extraction.
    with tempfile.TemporaryDirectory(prefix="teds-d-acquire-") as temporary:
        work = Path(temporary)
        archive_path = work / "source.zip"
        request = urllib.request.Request(
            DOWNLOAD_URL,
            headers={"User-Agent": "psychology-research-lab/1.0 (public dataset acquisition)"},
        )
        archive_size = 0
        with urllib.request.urlopen(request, timeout=90) as response, archive_path.open("wb") as target:
            while True:
                chunk = response.read(CHUNK_SIZE)
                if not chunk:
                    break
                archive_size += len(chunk)
                if archive_size > MAX_DOWNLOAD_BYTES:
                    raise RuntimeError("Downloaded archive exceeds the 2 GiB safety limit.")
                target.write(chunk)

        archive_sha = sha256_file(archive_path)
        try:
            with zipfile.ZipFile(archive_path) as archive:
                csv_members = [
                    member for member in archive.infolist()
                    if not member.is_dir() and PurePosixPath(member.filename).suffix.lower() == ".csv"
                ]
                if len(csv_members) != 1:
                    raise RuntimeError(f"Expected exactly one CSV in the SAMHSA archive; found {len(csv_members)}.")
                member = csv_members[0]
                member_path = PurePosixPath(member.filename)
                if member_path.is_absolute() or ".." in member_path.parts or member.file_size > MAX_DOWNLOAD_BYTES:
                    raise RuntimeError("The archive contains an unsafe path or an oversized CSV.")
                csv_name = member_path.name
                csv_path = work / csv_name
                with archive.open(member) as source, csv_path.open("xb") as target:
                    shutil.copyfileobj(source, target, length=CHUNK_SIZE)
        except zipfile.BadZipFile as error:
            raise RuntimeError("The SAMHSA download is not a valid ZIP archive.") from error

        csv_size = csv_path.stat().st_size
        csv_sha = sha256_file(csv_path)
        target_directory = volume_root / source_release / csv_sha
        target_directory.mkdir(parents=True, exist_ok=True)
        csv_destination = target_directory / csv_name
        csv_status = copy_immutable(csv_path, csv_destination, csv_sha)

        metadata_destination = target_directory / "acquisition.json"
        metadata = existing_metadata(metadata_destination)
        if metadata is not None:
            if metadata.get("source_release") != source_release or metadata.get("source_csv_sha256") != csv_sha:
                raise RuntimeError("Existing acquisition metadata conflicts with the requested release or CSV checksum.")
            retrieved_at = metadata["source_retrieved_at"]
            metadata_status = "already_present"
        else:
            metadata = {
                "source_release": source_release,
                "source_page_url": SOURCE_PAGE_URL,
                "download_url": DOWNLOAD_URL,
                "source_retrieved_at": retrieved_at,
                "archive_sha256": archive_sha,
                "archive_size_bytes": archive_size,
                "source_file": csv_name,
                "source_csv_sha256": csv_sha,
                "source_size_bytes": csv_size,
            }
            metadata_path = work / "acquisition.json"
            metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
            metadata_status = copy_immutable(
                metadata_path,
                metadata_destination,
                sha256_file(metadata_path),
            )

    result = {
        "raw_source_directory": str(target_directory),
        "source_release": source_release,
        "source_retrieved_at": retrieved_at,
        "source_csv_sha256": csv_sha,
        "source_size_bytes": csv_size,
        "archive_sha256": archive_sha,
        "archive_size_bytes": archive_size,
        "csv_upload": csv_status,
        "metadata_upload": metadata_status,
    }
    for key in ("raw_source_directory", "source_retrieved_at", "source_release", "source_csv_sha256"):
        dbutils.jobs.taskValues.set(key=key, value=result[key])
    return result


for widget_name, default_value in (
    ("source_release", "TEDS-D-2024-DS0001-v1"),
    ("catalog", "workspace"),
    ("bronze_schema", "bronze_dev"),
):
    try:
        dbutils.widgets.get(widget_name)
    except Exception:
        dbutils.widgets.text(widget_name, default_value)

result = acquire(
    source_release=dbutils.widgets.get("source_release"),
    catalog=dbutils.widgets.get("catalog"),
    bronze_schema=dbutils.widgets.get("bronze_schema"),
)
print(json.dumps(result, indent=2))
