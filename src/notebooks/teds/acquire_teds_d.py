# Databricks notebook source
"""Discover and acquire the public TEDS-D 2024 CSV and codebook into the target environment's UC Volume."""

import hashlib
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import json
import re
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SOURCE_PAGE_URL = "https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles/teds-d-2024"
MAX_DOWNLOAD_BYTES = 2 * 1024 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.extend(value for key, value in attrs if key == "href" and value)


def discover_sources(page_url, year="2024"):
    """Resolve the newest matching CSV bundle and codebook linked by SAMHSA.

    Use the publisher's dataset page or an actual HTML directory listing. A bare
    storage prefix without a listing cannot be enumerated over HTTP.
    """
    parsed = urlparse(page_url)
    if parsed.scheme != "https" or parsed.hostname != "www.samhsa.gov":
        raise ValueError("Source listing must be an HTTPS www.samhsa.gov URL.")
    request = urllib.request.Request(page_url, headers={"User-Agent": "psychology-research-lab/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        if urlparse(response.geturl()).hostname != parsed.hostname:
            raise ValueError("Source listing redirected to another host.")
        html = response.read(4 * 1024 * 1024 + 1)
    if len(html) > 4 * 1024 * 1024:
        raise ValueError("Source listing is too large.")
    parser = Links()
    parser.feed(html.decode("utf-8"))
    found = {"data": [], "labels": []}
    for href in parser.links:
        url = urljoin(page_url, href)
        parts = urlparse(url)
        if parts.scheme != "https" or parts.hostname != parsed.hostname:
            continue
        name = PurePosixPath(parts.path).name
        for kind, suffix in (("data", r"bndl-data-csv"), ("labels", r"info-codebook")):
            match = re.fullmatch(rf"TEDS-D-{year}-DS0001-{suffix}_v(\d+(?:_\d+)*)\.(?:zip|pdf)", name, re.I)
            if match and name.lower().endswith(".zip" if kind == "data" else ".pdf"):
                found[kind].append((tuple(map(int, match[1].split("_"))), url))
    selected = {}
    for kind, candidates in found.items():
        if not candidates:
            raise RuntimeError(f"No matching TEDS-D {year} {kind} link found at {page_url}.")
        version = max(version for version, url in candidates)
        urls = {url for candidate_version, url in candidates if candidate_version == version}
        if len(urls) != 1:
            raise RuntimeError(f"Ambiguous latest {kind} links: {sorted(urls)}")
        selected[kind] = urls.pop()
    return selected


def download(url, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "psychology-research-lab/1.0"})
    size = 0
    with urllib.request.urlopen(request, timeout=90) as response, destination.open("wb") as target:
        final = urlparse(response.geturl())
        if final.scheme != "https" or final.hostname != "www.samhsa.gov":
            raise ValueError("Download redirected outside the publisher host.")
        for chunk in iter(lambda: response.read(CHUNK_SIZE), b""):
            size += len(chunk)
            if size > MAX_DOWNLOAD_BYTES:
                raise RuntimeError("Download exceeds the 2 GiB safety limit.")
            target.write(chunk)
    return size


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


def acquire(source_release, catalog, bronze_schema, source_page_url=SOURCE_PAGE_URL):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", source_release) or source_release in {".", ".."}:
        raise ValueError("source_release may contain letters, numbers, dots, underscores, and hyphens only.")
    for identifier in (catalog, bronze_schema):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
            raise ValueError("Catalog and schema must be simple Unity Catalog identifiers.")

    sources = discover_sources(source_page_url)
    volume_root = Path(f"/Volumes/{catalog}/{bronze_schema}/landing/teds/raw/2024")
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")

    # Use driver-local temporary storage for downloading and expanding the ZIP.
    # Unity Catalog Volumes do not support random writes required by ZIP extraction.
    with tempfile.TemporaryDirectory(prefix="teds-d-acquire-") as temporary:
        work = Path(temporary)
        archive_path = work / "source.zip"
        archive_size = download(sources["data"], archive_path)
        labels_path = work / PurePosixPath(urlparse(sources["labels"]).path).name
        download(sources["labels"], labels_path)
        with labels_path.open("rb") as source:
            if source.read(5) != b"%PDF-":
                raise RuntimeError("The codebook download is not a PDF.")
        labels_sha = sha256_file(labels_path)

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
        if source_release == "auto":
            source_release = "2024-" + hashlib.sha256((csv_sha + labels_sha).encode()).hexdigest()
        labels_directory = Path(f"/Volumes/{catalog}/{bronze_schema}/landing/teds/labels/2024") / source_release / labels_sha
        labels_directory.mkdir(parents=True, exist_ok=True)
        copy_immutable(labels_path, labels_directory / labels_path.name, labels_sha)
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
                "source_page_url": source_page_url,
                "download_url": sources["data"],
                "codebook_url": sources["labels"],
                "codebook_sha256": labels_sha,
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
        "labels_source_directory": str(labels_directory),
        "source_page_url": source_page_url,
        "source_release": source_release,
        "source_retrieved_at": retrieved_at,
        "source_csv_sha256": csv_sha,
        "source_size_bytes": csv_size,
        "archive_sha256": archive_sha,
        "archive_size_bytes": archive_size,
        "csv_upload": csv_status,
        "metadata_upload": metadata_status,
    }
    for key in ("raw_source_directory", "labels_source_directory", "source_page_url", "source_retrieved_at", "source_release", "source_csv_sha256"):
        dbutils.jobs.taskValues.set(key=key, value=result[key])
    return result


for widget_name, default_value in (
    ("source_release", "unversioned"),
    ("source_page_url", SOURCE_PAGE_URL),
    ("catalog", "workspace"),
    ("bronze_schema", "bronze_dev"),
):
    try:
        dbutils.widgets.get(widget_name)
    except Exception:
        dbutils.widgets.text(widget_name, default_value)

result = acquire(
    source_release=dbutils.widgets.get("source_release"),
    source_page_url=dbutils.widgets.get("source_page_url"),
    catalog=dbutils.widgets.get("catalog"),
    bronze_schema=dbutils.widgets.get("bronze_schema"),
)
print(json.dumps(result, indent=2))

