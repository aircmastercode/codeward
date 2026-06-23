"""End-to-end scan over a real temp git repo, with network mocked out."""

from __future__ import annotations

import subprocess
from pathlib import Path

from codeward.config import Config
from codeward.models import Check, Severity
from codeward.registry import PackageInfo
from codeward.scanner import scan


def _commit_all(repo: Path) -> None:
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)


def test_scan_staged_catches_everything(git_repo: Path, monkeypatch):
    table = {
        ("requests", "pypi"): PackageInfo(
            "requests", "pypi", exists=True, first_release="2011-02-14",
            version_count=160, monthly_downloads=50_000_000,
            repo_url="https://github.com/psf/requests", license="Apache-2.0",
        ),
        ("totally-made-up-zzz", "pypi"): PackageInfo("totally-made-up-zzz", "pypi", exists=False),
        ("some-agpl-lib", "pypi"): PackageInfo(
            "some-agpl-lib", "pypi", exists=True, first_release="2020-01-01",
            version_count=10, monthly_downloads=5000, repo_url="https://x", license="AGPL-3.0",
        ),
    }

    class FakeRegistry:
        def fetch(self, name, eco):
            return table.get((name.lower(), eco), PackageInfo(name, eco, exists=False))

    # patch the Registry used inside the scanner module
    monkeypatch.setattr("codeward.scanner.Registry", lambda **kw: FakeRegistry())

    (git_repo / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nlicense = "MIT"\n'
        'dependencies = ["requests", "totally-made-up-zzz", "some-agpl-lib"]\n'
    )
    (git_repo / "app.py").write_text(
        'AWS = "AKIAIOSFODNN7EXAMPLE"\n'
    )
    _commit_all(git_repo)

    cfg = Config()
    report = scan(git_repo, cfg, mode="staged")

    rules = {f.rule_id for f in report.findings}
    assert "packages/nonexistent" in rules  # hallucinated package
    assert "secrets/aws-access-key" in rules  # leaked secret
    assert any(r.startswith("licenses/") for r in rules)  # AGPL into MIT
    assert report.max_severity() == Severity.BLOCK


def test_clean_repo_passes(git_repo: Path, monkeypatch):
    class FakeRegistry:
        def fetch(self, name, eco):
            return PackageInfo(
                name, eco, exists=True, first_release="2015-01-01",
                version_count=50, monthly_downloads=1_000_000,
                repo_url="https://x", license="MIT",
            )

    monkeypatch.setattr("codeward.scanner.Registry", lambda **kw: FakeRegistry())

    (git_repo / "requirements.txt").write_text("requests==2.31.0\n")
    (git_repo / "main.py").write_text("def add(a, b):\n    return a + b\n")
    _commit_all(git_repo)

    report = scan(git_repo, Config(), mode="staged")
    assert report.findings == []
    assert report.max_severity() is None


def test_diff_aware_only_flags_added(git_repo: Path, monkeypatch):
    class FakeRegistry:
        def fetch(self, name, eco):
            return PackageInfo(name, eco, exists=name.lower() == "requests")

    monkeypatch.setattr("codeward.scanner.Registry", lambda **kw: FakeRegistry())

    # commit a baseline with an existing package already present
    req = git_repo / "requirements.txt"
    req.write_text("requests==2.31.0\n")
    subprocess.run(["git", "add", "-A"], cwd=git_repo, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=git_repo, check=True)

    # now stage a newly-added hallucinated package
    req.write_text("requests==2.31.0\nmade-up-pkg\n")
    subprocess.run(["git", "add", "-A"], cwd=git_repo, check=True)

    report = scan(git_repo, Config(), mode="staged")
    flagged = {f.evidence.get("name") for f in report.findings if f.check == Check.PACKAGES}
    assert "made-up-pkg" in flagged
    assert "requests" not in flagged  # unchanged line not re-flagged
