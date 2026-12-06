from __future__ import annotations

import subprocess

import pytest

from upi_pulse.config import DATASETS, DATASETS_BY_NAME
from upi_pulse.source import (
    SourceError,
    SourceFile,
    download,
    files_for_dataset,
    git_blob_sha,
    list_tree,
    parse_source_path,
)

MAP_TXN = DATASETS_BY_NAME["map_transaction"]


def test_parses_state_file_path():
    parsed = parse_source_path(
        "data/map/transaction/hover/country/india/state/jammu-&-kashmir/2019/4.json", "abc", MAP_TXN
    )
    assert parsed == SourceFile(
        dataset="map_transaction",
        path="data/map/transaction/hover/country/india/state/jammu-&-kashmir/2019/4.json",
        blob_sha="abc",
        state="jammu-&-kashmir",
        year=2019,
        quarter=4,
    )


@pytest.mark.parametrize(
    "path",
    [
        "data/map/transaction/hover/country/india/2019/4.json",  # country-level file
        "data/map/user/hover/country/india/state/goa/2019/4.json",  # another dataset
        "data/map/transaction/hover/country/india/state/goa/2019/5.json",  # no such quarter
        "data/map/transaction/hover/country/india/state/goa/2019/4.csv",
        "data/map/transaction/hover/country/india/state/goa/extra/2019/4.json",
        "README.md",
    ],
)
def test_ignores_paths_outside_the_dataset(path):
    assert parse_source_path(path, "abc", MAP_TXN) is None


def test_landing_key_is_partitioned_by_year_and_quarter():
    source_file = SourceFile("map_user", "ignored", "abc", "tamil-nadu", 2023, 2)
    assert source_file.landing_key("phonepe_pulse") == "phonepe_pulse/map_user/year=2023/quarter=2/tamil-nadu.json"


def test_dataset_names_and_prefixes_are_unique():
    assert len({d.name for d in DATASETS}) == len(DATASETS)
    assert len({d.source_prefix for d in DATASETS}) == len(DATASETS)


def test_files_for_dataset_keeps_only_that_dataset_in_period_order(source):
    files = files_for_dataset(source.tree(), MAP_TXN)
    assert [(f.year, f.quarter, f.state) for f in files] == [
        (2024, 1, "goa"),
        (2024, 2, "goa"),
        (2024, 2, "jammu-&-kashmir"),
    ]


def test_git_blob_sha_matches_git():
    content = b'{"success": true}\n'
    expected = subprocess.run(
        ["git", "hash-object", "--stdin"], input=content, capture_output=True, check=True
    ).stdout.decode()
    assert git_blob_sha(content) == expected.strip()


def test_list_tree_refuses_a_truncated_listing(source):
    source.truncated = True
    with pytest.raises(SourceError, match="truncated"):
        list_tree(source, "PhonePe/pulse", "main")


def test_download_rejects_content_that_differs_from_the_listing(source):
    listed = files_for_dataset(source.tree(), MAP_TXN)[0]
    source.files[listed.path] = b'{"changed": "after the listing"}'
    with pytest.raises(SourceError, match="downloaded content has SHA"):
        download(source, "PhonePe/pulse", "main", listed)
