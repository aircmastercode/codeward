"""Shared test fixtures.

Tests are offline by design: a FakeRegistry replaces network calls so the suite
is deterministic and fast.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from codeward.registry import PackageInfo  # noqa: E402


class FakeRegistry:
    """Drop-in replacement for Registry with canned answers."""

    def __init__(self, table: dict[tuple[str, str], PackageInfo] | None = None):
        self.table = table or {}
        self.calls: list[tuple[str, str]] = []

    def fetch(self, name: str, ecosystem: str) -> PackageInfo:
        self.calls.append((name, ecosystem))
        key = (name.lower(), ecosystem)
        if key in self.table:
            return self.table[key]
        # default: package does not exist (treat unknown as nonexistent)
        return PackageInfo(name=name, ecosystem=ecosystem, exists=False)


@pytest.fixture
def fake_registry():
    return FakeRegistry()


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    """A minimal initialized git repo in a temp dir."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    return tmp_path


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=True
    ).stdout
