"""Landing new and changed source files in S3.

A manifest object per dataset records the Git blob SHA of every file already
landed. A run compares the source listing with the manifest and moves only
what is new or has changed, so a run with nothing to do costs one API call.
"""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from upi_pulse.config import DATASETS_BY_NAME, Settings
from upi_pulse.source import SourceFile, download, files_for_dataset, list_tree

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LandingResult:
    dataset: str
    files_in_source: int
    files_landed: int
    latest_period: str | None  # newest year-quarter present in the source, e.g. "2026-Q3"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def manifest_key(landing_prefix: str, dataset: str) -> str:
    # Kept outside the dataset folders, so COPY INTO never picks it up.
    return f"{landing_prefix}/_manifest/{dataset}.json"


def read_manifest(s3_client: Any, bucket: str, key: str) -> dict[str, str]:
    """Return {source path: blob SHA} for files already landed; empty on the first run."""
    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
    except s3_client.exceptions.NoSuchKey:
        return {}
    return json.loads(response["Body"].read())["files"]


def write_manifest(s3_client: Any, bucket: str, key: str, files: dict[str, str], source_ref: str) -> None:
    body = {
        "source_ref": source_ref,
        "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "files": dict(sorted(files.items())),
    }
    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(body, indent=1).encode(),
        ContentType="application/json",
    )


def plan(source_files: list[SourceFile], manifest: dict[str, str]) -> list[SourceFile]:
    """Files that are new, or whose content changed since they were landed."""
    return [f for f in source_files if manifest.get(f.path) != f.blob_sha]


def http_session() -> requests.Session:
    session = requests.Session()
    retry = Retry(total=5, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET",))
    session.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=32))
    session.headers["User-Agent"] = "upi-pulse-warehouse"
    return session


def land_dataset(
    dataset_name: str,
    settings: Settings,
    s3_client: Any,
    session: requests.Session | None = None,
) -> LandingResult:
    """Copy one dataset's new and changed files from the source repository to S3."""
    dataset = DATASETS_BY_NAME[dataset_name]
    session = session or http_session()

    tree = list_tree(session, settings.source_repo, settings.source_ref, settings.github_token)
    source_files = files_for_dataset(tree, dataset)
    if not source_files:
        # An empty listing means the source layout changed; landing "nothing" quietly would hide that.
        raise RuntimeError(f"No files found for {dataset_name} under {dataset.source_prefix}")

    key = manifest_key(settings.landing_prefix, dataset_name)
    manifest = read_manifest(s3_client, settings.bucket, key)
    to_land = plan(source_files, manifest)
    log.info("%s: %d files in source, %d new or changed", dataset_name, len(source_files), len(to_land))

    def transfer(source_file: SourceFile) -> SourceFile:
        content = download(session, settings.source_repo, settings.source_ref, source_file)
        s3_client.put_object(
            Bucket=settings.bucket,
            Key=source_file.landing_key(settings.landing_prefix),
            Body=content,
            ContentType="application/json",
            Metadata={"source-path": source_file.path, "source-sha": source_file.blob_sha},
        )
        return source_file

    if to_land:
        with ThreadPoolExecutor(max_workers=settings.download_workers) as pool:
            landed = list(pool.map(transfer, to_land))
        # Written only after every upload succeeded. If the run dies half-way the
        # manifest is unchanged, and the retry repeats the uploads, which simply
        # overwrite the same keys with the same content.
        manifest.update({f.path: f.blob_sha for f in landed})
        write_manifest(s3_client, settings.bucket, key, manifest, settings.source_ref)

    newest = max(source_files, key=lambda f: (f.year, f.quarter))
    return LandingResult(
        dataset=dataset_name,
        files_in_source=len(source_files),
        files_landed=len(to_land),
        latest_period=f"{newest.year}-Q{newest.quarter}",
    )
