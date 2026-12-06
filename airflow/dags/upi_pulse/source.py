"""Reading the PhonePe Pulse repository on GitHub.

The repository is the "API": every state, year and quarter is one small JSON
file. One call to the Git Trees endpoint lists every file with its blob SHA,
which is what makes incremental extraction possible without downloading
anything that has not changed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from urllib.parse import quote

import requests

from upi_pulse.config import Dataset

GITHUB_API = "https://api.github.com"
RAW_HOST = "https://raw.githubusercontent.com"
REQUEST_TIMEOUT = 30

_STATE_FILE = re.compile(r"^(?P<state>[^/]+)/(?P<year>\d{4})/(?P<quarter>[1-4])\.json$")


class SourceError(RuntimeError):
    """The source repository returned something this pipeline cannot use."""


@dataclass(frozen=True)
class SourceFile:
    dataset: str
    path: str  # path inside the source repository
    blob_sha: str  # Git blob SHA: changes whenever the file's content changes
    state: str
    year: int
    quarter: int

    def landing_key(self, landing_prefix: str) -> str:
        """Object key in the landing bucket, partitioned the way it is queried."""
        return f"{landing_prefix}/{self.dataset}/year={self.year}/quarter={self.quarter}/{self.state}.json"


def parse_source_path(path: str, blob_sha: str, dataset: Dataset) -> SourceFile | None:
    """Return a SourceFile if ``path`` is one of ``dataset``'s state files, else None."""
    prefix = dataset.source_prefix + "/"
    if not path.startswith(prefix):
        return None
    match = _STATE_FILE.match(path[len(prefix) :])
    if match is None:
        return None
    return SourceFile(
        dataset=dataset.name,
        path=path,
        blob_sha=blob_sha,
        state=match["state"],
        year=int(match["year"]),
        quarter=int(match["quarter"]),
    )


def list_tree(session: requests.Session, repo: str, ref: str, token: str | None = None) -> list[dict]:
    """List every entry in the repository at ``ref`` with a single API call."""
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = session.get(
        f"{GITHUB_API}/repos/{repo}/git/trees/{quote(ref, safe='')}",
        params={"recursive": "1"},
        headers=headers,
        timeout=REQUEST_TIMEOUT,
    )
    if response.status_code in (403, 429) and response.headers.get("X-RateLimit-Remaining") == "0":
        raise SourceError("GitHub API rate limit reached; set GITHUB_TOKEN or retry after the limit resets")
    response.raise_for_status()
    body = response.json()
    if body.get("truncated"):
        # A truncated listing would silently skip files, which is worse than failing.
        raise SourceError(f"GitHub truncated the tree listing for {repo}@{ref}")
    return body["tree"]


def files_for_dataset(tree: list[dict], dataset: Dataset) -> list[SourceFile]:
    files = []
    for entry in tree:
        if entry.get("type") != "blob":
            continue
        source_file = parse_source_path(entry["path"], entry["sha"], dataset)
        if source_file is not None:
            files.append(source_file)
    return sorted(files, key=lambda f: (f.year, f.quarter, f.state))


def git_blob_sha(content: bytes) -> str:
    """The SHA-1 Git gives a file with this content."""
    return hashlib.sha1(b"blob %d\x00" % len(content) + content, usedforsecurity=False).hexdigest()


def download(session: requests.Session, repo: str, ref: str, source_file: SourceFile) -> bytes:
    """Download one file and check that it is the version the tree listing described.

    The listing and the download are separate requests. If the branch moves in
    between, the content no longer matches the listed SHA and the run fails
    instead of recording the wrong version in the manifest.
    """
    url = f"{RAW_HOST}/{repo}/{quote(ref, safe='')}/{quote(source_file.path)}"
    response = session.get(url, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    content = response.content
    actual = git_blob_sha(content)
    if actual != source_file.blob_sha:
        raise SourceError(
            f"{source_file.path}: downloaded content has SHA {actual}, the listing said {source_file.blob_sha}"
        )
    return content
