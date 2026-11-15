#!/usr/bin/env python3
"""Acquire the public TEDS-D 2024 CSV into a dev Unity Catalog Volume."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import PurePosixPath
from pathlib import Path

SOURCE_PAGE_URL = "https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024"
DOWNLOAD_URL = "https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-bndl-data-csv_v1.zip"
VOLUME_ROOT = "/Volumes/workspace/bronze_dev/landing/teds/raw/2024"
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def databricks_fs(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["databricks", "fs", *args],
        check=False,
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise RuntimeError("Databricks file operation failed. Check the CLI identity and Volume permissions.")
    return result


def copy_to_volume(local_path: Path, remote_path: str, expected_sha: str) -> str:
    result = databricks_fs("cp", str(local_path), remote_path, check=False)
    if result.returncode == 0:
        return "uploaded"

    with tempfile.TemporaryDirectory(prefix="teds-verify-") as temporary:
        remote_copy = Path(temporary) / local_path.name
        download = databricks_fs("cp", remote_path, str(remote_copy), check=False)
        if download.returncode == 0 and remote_copy.is_file() and sha256_file(remote_copy) == expected_sha:
            return "already_present"
    raise RuntimeError("Upload failed or an existing destination did not match the expected checksum.")


def download_existing_metadata(remote_path: str) -> dict | None:
    with tempfile.TemporaryDirectory(prefix="teds-metadata-") as temporary:
        local_path = Path(temporary) / "acquisition.json"
        result = databricks_fs("cp", remote_path, str(local_path), check=False)
        if result.returncode != 0:
            return None
        try:
            return json.loads(local_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError("Existing acquisition metadata could not be read.") from error


def acquire(source_release: str) -> dict:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", source_release):
        raise ValueError("source_release may contain letters, numbers, dots, underscores, and hyphens only.")
    if source_release in {".", ".."}:
        raise ValueError("source_release cannot be a path component.")

    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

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
            with archive.open(member) as source, csv_path.open("wb") as target:
                shutil.copyfileobj(source, target, length=CHUNK_SIZE)

        csv_size = csv_path.stat().st_size
        csv_sha = sha256_file(csv_path)
        target_directory = f"{VOLUME_ROOT}/{source_release}/{csv_sha}"
        remote_directory = f"dbfs:{target_directory}"
        remote_csv = f"{remote_directory}/{csv_name}"
        remote_metadata = f"{remote_directory}/acquisition.json"

        databricks_fs("mkdir", remote_directory)
        upload_status = copy_to_volume(csv_path, remote_csv, csv_sha)

        metadata = download_existing_metadata(remote_metadata)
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
            metadata_status = copy_to_volume(
                metadata_path,
                remote_metadata,
                sha256_file(metadata_path),
            )

    outputs = {
        "raw_source_directory": target_directory,
        "source_release": source_release,
        "source_retrieved_at": retrieved_at,
        "source_csv_sha256": csv_sha,
        "source_size_bytes": csv_size,
        "archive_sha256": archive_sha,
        "archive_size_bytes": archive_size,
        "csv_upload": upload_status,
        "metadata_upload": metadata_status,
    }
    output_file = os.environ.get("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as target:
            for key in ("raw_source_directory", "source_retrieved_at"):
                target.write(f"{key}={outputs[key]}\n")
    return outputs


def main() -> int:
    source_release = os.environ.get("SOURCE_RELEASE", "TEDS-D-2024-DS0001-v1")
    try:
        print(json.dumps(acquire(source_release), indent=2))
    except Exception as error:
        print(f"TEDS-D acquisition failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
