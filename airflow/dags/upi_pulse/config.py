"""Datasets taken from the PhonePe Pulse repository, and runtime settings."""

from __future__ import annotations

import os
from dataclasses import dataclass

SOURCE_REPO = "PhonePe/pulse"
SOURCE_REF = "main"


@dataclass(frozen=True)
class Dataset:
    """One family of files in the source repository.

    ``name`` is used three times: as the folder under the landing prefix in S3,
    as the raw table name in Snowflake, and as the dbt source table name.
    """

    name: str
    source_prefix: str
    description: str


# Source layout: <source_prefix>/<state>/<year>/<quarter>.json
DATASETS: tuple[Dataset, ...] = (
    Dataset(
        name="aggregated_transaction",
        source_prefix="data/aggregated/transaction/country/india/state",
        description="Transaction counts per state and quarter, split by payment category.",
    ),
    Dataset(
        name="map_transaction",
        source_prefix="data/map/transaction/hover/country/india/state",
        description="Transaction count and amount per district and quarter.",
    ),
    Dataset(
        name="map_user",
        source_prefix="data/map/user/hover/country/india/state",
        description="Registered users per district and quarter.",
    ),
    Dataset(
        name="map_merchant",
        source_prefix="data/map/merchant/hover/country/india/state",
        description="Registered merchants per district and quarter.",
    ),
)

DATASETS_BY_NAME: dict[str, Dataset] = {dataset.name: dataset for dataset in DATASETS}


@dataclass(frozen=True)
class Settings:
    bucket: str
    landing_prefix: str = "phonepe_pulse"
    source_repo: str = SOURCE_REPO
    source_ref: str = SOURCE_REF
    # Optional. Unauthenticated calls to the GitHub API are limited to 60 an
    # hour, and a run makes one call per dataset, so a token is rarely needed.
    github_token: str | None = None
    download_workers: int = 8

    @classmethod
    def from_env(cls) -> Settings:
        bucket = os.environ.get("UPI_PULSE_S3_BUCKET", "")
        if not bucket:
            raise RuntimeError("UPI_PULSE_S3_BUCKET is not set")
        return cls(
            bucket=bucket,
            landing_prefix=os.environ.get("UPI_PULSE_S3_PREFIX", "phonepe_pulse").strip("/"),
            source_repo=os.environ.get("UPI_PULSE_SOURCE_REPO", SOURCE_REPO),
            source_ref=os.environ.get("UPI_PULSE_SOURCE_REF", SOURCE_REF),
            github_token=os.environ.get("GITHUB_TOKEN") or None,
            download_workers=int(os.environ.get("UPI_PULSE_DOWNLOAD_WORKERS", "8")),
        )
