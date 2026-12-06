from __future__ import annotations

import json

import pytest

from upi_pulse.config import Settings
from upi_pulse.landing import land_dataset, manifest_key, plan, read_manifest
from upi_pulse.source import SourceFile

SETTINGS = Settings(bucket="test-bucket", download_workers=2)
MANIFEST_KEY = manifest_key("phonepe_pulse", "map_transaction")
PREFIX = "data/map/transaction/hover/country/india/state"


def landed_keys(s3) -> list[str]:
    return sorted(key for _, key in s3.objects if "/_manifest/" not in key)


def test_plan_selects_new_and_changed_files():
    unchanged = SourceFile("map_user", "a.json", "sha-a", "goa", 2024, 1)
    changed = SourceFile("map_user", "b.json", "sha-b2", "goa", 2024, 2)
    new = SourceFile("map_user", "c.json", "sha-c", "goa", 2024, 3)
    manifest = {"a.json": "sha-a", "b.json": "sha-b1"}
    assert plan([unchanged, changed, new], manifest) == [changed, new]


def test_first_run_lands_every_file_of_the_dataset(s3, source):
    result = land_dataset("map_transaction", SETTINGS, s3, session=source)

    assert result.files_in_source == 3
    assert result.files_landed == 3
    assert result.latest_period == "2024-Q2"
    assert landed_keys(s3) == [
        "phonepe_pulse/map_transaction/year=2024/quarter=1/goa.json",
        "phonepe_pulse/map_transaction/year=2024/quarter=2/goa.json",
        "phonepe_pulse/map_transaction/year=2024/quarter=2/jammu-&-kashmir.json",
    ]
    # The bytes in the bucket are the bytes of the source file, untouched.
    key = "phonepe_pulse/map_transaction/year=2024/quarter=1/goa.json"
    assert s3.objects[("test-bucket", key)] == source.files[f"{PREFIX}/goa/2024/1.json"]
    assert len(read_manifest(s3, "test-bucket", MANIFEST_KEY)) == 3


def test_second_run_with_no_source_changes_moves_nothing(s3, source):
    land_dataset("map_transaction", SETTINGS, s3, session=source)
    source.downloads.clear()
    s3.put_calls.clear()

    result = land_dataset("map_transaction", SETTINGS, s3, session=source)

    assert result.files_landed == 0
    assert source.downloads == []
    assert s3.put_calls == []


def test_only_new_and_revised_files_are_landed_on_later_runs(s3, source):
    land_dataset("map_transaction", SETTINGS, s3, session=source)
    source.downloads.clear()

    source.files[f"{PREFIX}/goa/2024/3.json"] = b'{"data": {"hoverDataList": []}, "q": 3}'  # new quarter
    source.files[f"{PREFIX}/goa/2024/1.json"] = b'{"data": {"hoverDataList": []}, "q": 1, "revised": true}'
    result = land_dataset("map_transaction", SETTINGS, s3, session=source)

    assert result.files_landed == 2
    assert result.latest_period == "2024-Q3"
    assert sorted(source.downloads) == [f"{PREFIX}/goa/2024/1.json", f"{PREFIX}/goa/2024/3.json"]
    revised = s3.objects[("test-bucket", "phonepe_pulse/map_transaction/year=2024/quarter=1/goa.json")]
    assert json.loads(revised)["revised"] is True


def test_failed_run_leaves_the_manifest_untouched_so_the_retry_starts_over(s3, source):
    broken = f"{PREFIX}/goa/2024/2.json"
    original = source.files.pop(broken)
    tree = source.tree() + [{"path": broken, "type": "blob", "sha": "f" * 40}]
    source.tree = lambda: tree  # the listing still names a file that can no longer be downloaded

    with pytest.raises(RuntimeError):
        land_dataset("map_transaction", SETTINGS, s3, session=source)
    assert read_manifest(s3, "test-bucket", MANIFEST_KEY) == {}

    del source.tree
    source.files[broken] = original
    result = land_dataset("map_transaction", SETTINGS, s3, session=source)
    assert result.files_landed == 3
    assert len(landed_keys(s3)) == 3


def test_empty_source_listing_fails_instead_of_passing_quietly(s3, source):
    source.files = {"README.md": b"# Pulse"}
    with pytest.raises(RuntimeError, match="No files found"):
        land_dataset("map_transaction", SETTINGS, s3, session=source)
