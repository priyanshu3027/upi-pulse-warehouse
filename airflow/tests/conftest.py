from __future__ import annotations

import io
import json

import pytest

from upi_pulse.source import git_blob_sha


class FakeS3:
    """The three S3 calls the landing code uses, backed by a dict."""

    class exceptions:  # noqa: N801 - mirrors the boto3 client attribute
        class NoSuchKey(Exception):  # noqa: N818 - boto3's name
            pass

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}
        self.put_calls: list[str] = []

    def put_object(self, Bucket: str, Key: str, Body: bytes, **_: object) -> None:  # noqa: N803
        self.objects[(Bucket, Key)] = Body
        self.put_calls.append(Key)

    def get_object(self, Bucket: str, Key: str) -> dict:  # noqa: N803
        if (Bucket, Key) not in self.objects:
            raise self.exceptions.NoSuchKey(Key)
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}


class FakeResponse:
    def __init__(self, content: bytes = b"", status_code: int = 200, headers: dict | None = None) -> None:
        self.content = content
        self.status_code = status_code
        self.headers = headers or {}

    def json(self) -> dict:
        return json.loads(self.content)

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSource:
    """Stands in for requests.Session and serves an in-memory copy of the source repository."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = dict(files)
        self.truncated = False
        self.downloads: list[str] = []
        self.tree_calls = 0

    def tree(self) -> list[dict]:
        entries = [{"path": "data", "type": "tree", "sha": "0" * 40}]
        entries += [{"path": path, "type": "blob", "sha": git_blob_sha(body)} for path, body in self.files.items()]
        return entries

    def get(self, url: str, **_: object) -> FakeResponse:
        if "/git/trees/" in url:
            self.tree_calls += 1
            return FakeResponse(json.dumps({"tree": self.tree(), "truncated": self.truncated}).encode())
        for path, body in self.files.items():
            if url.endswith("/" + path.replace("&", "%26")):
                self.downloads.append(path)
                return FakeResponse(body)
        return FakeResponse(status_code=404)


@pytest.fixture
def s3() -> FakeS3:
    return FakeS3()


@pytest.fixture
def source() -> FakeSource:
    prefix = "data/map/transaction/hover/country/india/state"
    return FakeSource(
        {
            f"{prefix}/goa/2024/1.json": b'{"data": {"hoverDataList": []}, "q": 1}',
            f"{prefix}/goa/2024/2.json": b'{"data": {"hoverDataList": []}, "q": 2}',
            f"{prefix}/jammu-&-kashmir/2024/2.json": b'{"data": {"hoverDataList": []}, "q": 2, "s": "jk"}',
            # Files the map_transaction dataset must ignore:
            "data/map/transaction/hover/country/india/2024/2.json": b"{}",
            "data/map/user/hover/country/india/state/goa/2024/2.json": b'{"data": {"hoverData": {}}}',
            "README.md": b"# Pulse",
        }
    )
