"""Registry clients for PyPI and npm.

Pure stdlib (urllib) + a small on-disk JSON cache so repeated scans and
pre-commit runs stay fast and friendly to the public registries.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from .parsers import NPM, PYPI

USER_AGENT = "codeward/0.1 (+https://github.com/codeward/codeward)"


@dataclass
class PackageInfo:
    name: str
    ecosystem: str
    exists: bool
    first_release: str | None = None  # ISO date
    latest_version: str | None = None
    version_count: int = 0
    monthly_downloads: int | None = None
    repo_url: str | None = None
    license: str | None = None
    # set when the lookup itself failed (network/timeout) — distinct from
    # a confirmed 404 (exists=False). Callers must not treat error as
    # "hallucinated".
    error: str | None = None

    def age_days(self, now: datetime | None = None) -> int | None:
        if not self.first_release:
            return None
        now = now or datetime.now(UTC)
        try:
            dt = datetime.fromisoformat(self.first_release.replace("Z", "+00:00"))
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return (now - dt).days


class _Cache:
    def __init__(self, ttl: int) -> None:
        self.ttl = ttl
        self.dir = _cache_dir()
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode()).hexdigest()[:24]
        return self.dir / f"{digest}.json"

    def get(self, key: str) -> dict | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return None
        if time.time() - payload.get("_ts", 0) > self.ttl:
            return None
        return payload.get("data")

    def set(self, key: str, data: dict) -> None:
        try:
            self._path(key).write_text(json.dumps({"_ts": time.time(), "data": data}))
        except OSError:
            pass


def _cache_dir() -> Path:
    import os

    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "codeward" / "registry"


class Registry:
    def __init__(self, timeout: float = 6.0, cache_ttl: int = 86_400) -> None:
        self.timeout = timeout
        self.cache = _Cache(cache_ttl)

    def fetch(self, name: str, ecosystem: str) -> PackageInfo:
        key = f"{ecosystem}:{name}"
        cached = self.cache.get(key)
        if cached is not None:
            return PackageInfo(**cached)
        info = self._fetch_live(name, ecosystem)
        # Only cache confident answers (avoid caching transient network errors).
        if info.error is None:
            self.cache.set(key, asdict(info))
        return info

    def _fetch_live(self, name: str, ecosystem: str) -> PackageInfo:
        if ecosystem == PYPI:
            return self._fetch_pypi(name)
        if ecosystem == NPM:
            return self._fetch_npm(name)
        return PackageInfo(name, ecosystem, exists=False, error="unsupported ecosystem")

    def _get_json(self, url: str) -> tuple[int, dict | None]:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return -1, None

    def _fetch_pypi(self, name: str) -> PackageInfo:
        status, data = self._get_json(f"https://pypi.org/pypi/{name}/json")
        if status == 404:
            return PackageInfo(name, PYPI, exists=False)
        if status != 200 or data is None:
            return PackageInfo(name, PYPI, exists=False, error=f"http {status}")
        info = data.get("info", {})
        releases = data.get("releases", {}) or {}
        first = _earliest_pypi_release(releases)
        return PackageInfo(
            name=name,
            ecosystem=PYPI,
            exists=True,
            first_release=first,
            latest_version=info.get("version"),
            version_count=len(releases),
            repo_url=_pypi_repo(info),
            license=_pypi_license(info),
        )

    def _fetch_npm(self, name: str) -> PackageInfo:
        status, data = self._get_json(f"https://registry.npmjs.org/{name}")
        if status == 404:
            return PackageInfo(name, NPM, exists=False)
        if status != 200 or data is None:
            return PackageInfo(name, NPM, exists=False, error=f"http {status}")
        times = data.get("time", {}) or {}
        first = times.get("created")
        versions = data.get("versions", {}) or {}
        latest = (data.get("dist-tags", {}) or {}).get("latest")
        repo = data.get("repository")
        repo_url = repo.get("url") if isinstance(repo, dict) else (repo if isinstance(repo, str) else None)
        downloads = self._npm_downloads(name)
        return PackageInfo(
            name=name,
            ecosystem=NPM,
            exists=True,
            first_release=_iso_date(first),
            latest_version=latest,
            version_count=len(versions),
            monthly_downloads=downloads,
            repo_url=repo_url,
            license=data.get("license") if isinstance(data.get("license"), str) else None,
        )

    def _npm_downloads(self, name: str) -> int | None:
        status, data = self._get_json(f"https://api.npmjs.org/downloads/point/last-month/{name}")
        if status == 200 and data is not None:
            value = data.get("downloads")
            return value if isinstance(value, int) else None
        return None


def _earliest_pypi_release(releases: dict) -> str | None:
    earliest: str | None = None
    for files in releases.values():
        for f in files or []:
            uploaded = f.get("upload_time_iso_8601") or f.get("upload_time")
            if uploaded and (earliest is None or uploaded < earliest):
                earliest = uploaded
    return _iso_date(earliest)


def _iso_date(value: str | None) -> str | None:
    if not value:
        return None
    return value.split("T")[0]


def _pypi_repo(info: dict) -> str | None:
    urls = info.get("project_urls") or {}
    for key, val in urls.items():
        if key.lower() in {"source", "repository", "code", "homepage", "github"}:
            return val
    return info.get("home_page") or None


def _pypi_license(info: dict) -> str | None:
    # PEP 639: modern packages carry an SPDX id in license_expression.
    expr = info.get("license_expression")
    if expr and isinstance(expr, str):
        return expr
    lic = info.get("license")
    if lic and isinstance(lic, str) and len(lic) < 64:
        return lic
    for cls in info.get("classifiers", []) or []:
        if cls.startswith("License :: OSI Approved ::"):
            return cls.split("::")[-1].strip()
    return lic if isinstance(lic, str) else None
