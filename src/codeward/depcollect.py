"""Shared dependency collection used by the package and license checks.

Diff-aware: in diff mode only declarations on newly-added lines are returned.
"""

from __future__ import annotations

from pathlib import Path

from .gitutil import DiffResult
from .parsers import Dependency, ecosystem_for, is_manifest, normalize_pypi, parse_manifest

_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}


def collect_dependencies(
    root: Path, diff: DiffResult | None, full_scan: bool
) -> list[Dependency]:
    manifests: set[str] = set()
    added_lines: dict[str, set[int]] = {}

    if full_scan or diff is None:
        for path in _walk_manifests(root):
            manifests.add(path)
    else:
        for f in diff.files:
            if is_manifest(f):
                manifests.add(f)
                added_lines[f] = {ln for ln, _ in diff.added.get(f, [])}

    seen: set[tuple[str, str]] = set()
    out: list[Dependency] = []
    for rel in sorted(manifests):
        if ecosystem_for(rel) is None:
            continue
        for dep in parse_manifest(root, rel):
            if not full_scan and diff is not None:
                if dep.line not in added_lines.get(rel, set()):
                    continue
            norm = normalize_pypi(dep.name) if dep.ecosystem == "pypi" else dep.name.lower()
            key = (dep.ecosystem, norm)
            if key in seen:
                continue
            seen.add(key)
            out.append(dep)
    return out


def _walk_manifests(root: Path) -> list[str]:
    out: list[str] = []
    for path in root.rglob("*"):
        if path.is_dir():
            continue
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        rel = str(path.relative_to(root))
        if is_manifest(rel):
            out.append(rel)
    return out
