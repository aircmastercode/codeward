"""Parse dependency manifests into a normalized list of declared packages.

We record the line number of each declaration so the scanner can intersect
with the git diff and only flag *newly added* dependencies.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

PYPI = "pypi"
NPM = "npm"

MANIFEST_GLOBS = {
    "requirements.txt": PYPI,
    "requirements-dev.txt": PYPI,
    "pyproject.toml": PYPI,
    "Pipfile": PYPI,
    "package.json": NPM,
}


@dataclass(frozen=True)
class Dependency:
    name: str
    ecosystem: str
    version: str | None
    file: str
    line: int


def is_manifest(path: str) -> bool:
    name = Path(path).name
    if name in MANIFEST_GLOBS:
        return True
    return bool(re.match(r"requirements.*\.txt$", name))


def ecosystem_for(path: str) -> str | None:
    name = Path(path).name
    if name in MANIFEST_GLOBS:
        return MANIFEST_GLOBS[name]
    if re.match(r"requirements.*\.txt$", name):
        return PYPI
    return None


def parse_manifest(root: Path, rel_path: str) -> list[Dependency]:
    name = Path(rel_path).name
    full = root / rel_path
    if not full.exists():
        return []
    text = full.read_text(encoding="utf-8", errors="replace")
    if name == "package.json":
        return _parse_package_json(text, rel_path)
    if name == "pyproject.toml":
        return _parse_pyproject(text, rel_path)
    if name == "Pipfile":
        return _parse_pipfile(text, rel_path)
    return _parse_requirements(text, rel_path)


# --- PyPI ---------------------------------------------------------------

_REQ_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(.*)$")
# normalize per PEP 503
_NORMALIZE = re.compile(r"[-_.]+")


def normalize_pypi(name: str) -> str:
    return _NORMALIZE.sub("-", name).lower()


def _parse_requirements(text: str, rel_path: str) -> list[Dependency]:
    deps: list[Dependency] = []
    for i, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue  # comments, -r includes, -e editable, options
        if line.startswith(("git+", "http://", "https://", ".", "/")):
            continue  # VCS / URL / local installs: not registry names
        # strip environment markers and extras
        spec = line.split(";", 1)[0].split("#", 1)[0].strip()
        spec = re.sub(r"\[.*?\]", "", spec)
        m = _REQ_NAME.match(spec)
        if not m:
            continue
        pkg = m.group(1)
        version = _extract_version(m.group(2))
        deps.append(Dependency(pkg, PYPI, version, rel_path, i))
    return deps


def _extract_version(rest: str) -> str | None:
    m = re.search(r"==\s*([0-9][^,;\s]*)", rest)
    return m.group(1) if m else None


def _parse_pyproject(text: str, rel_path: str) -> list[Dependency]:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return []
    specs: list[str] = []
    project = data.get("project", {})
    specs.extend(project.get("dependencies", []) or [])
    for group in (project.get("optional-dependencies", {}) or {}).values():
        specs.extend(group or [])
    # poetry
    poetry = data.get("tool", {}).get("poetry", {})
    for key in ("dependencies", "dev-dependencies"):
        for pkg in (poetry.get(key, {}) or {}):
            if pkg.lower() != "python":
                specs.append(pkg)
    deps: list[Dependency] = []
    lines = text.splitlines()
    for spec in specs:
        m = _REQ_NAME.match(re.sub(r"\[.*?\]", "", spec.split(";")[0]))
        if not m:
            continue
        pkg = m.group(1)
        line = _find_line(lines, pkg)
        deps.append(Dependency(pkg, PYPI, _extract_version(spec), rel_path, line))
    return deps


def _parse_pipfile(text: str, rel_path: str) -> list[Dependency]:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return []
    deps: list[Dependency] = []
    lines = text.splitlines()
    for section in ("packages", "dev-packages"):
        for pkg in (data.get(section, {}) or {}):
            deps.append(Dependency(pkg, PYPI, None, rel_path, _find_line(lines, pkg)))
    return deps


# --- npm ----------------------------------------------------------------


def _parse_package_json(text: str, rel_path: str) -> list[Dependency]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    deps: list[Dependency] = []
    lines = text.splitlines()
    for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
        block = data.get(section, {})
        if not isinstance(block, dict):
            continue
        for pkg, version in block.items():
            ver = version if isinstance(version, str) else None
            deps.append(Dependency(pkg, NPM, ver, rel_path, _find_line(lines, pkg)))
    return deps


def _find_line(lines: list[str], pkg: str) -> int:
    needle_quoted = f'"{pkg}"'
    for i, line in enumerate(lines, start=1):
        if needle_quoted in line:
            return i
    for i, line in enumerate(lines, start=1):
        if re.search(rf"(^|[\s\"']){re.escape(pkg)}([\s\"'=<>~^]|$)", line):
            return i
    return 1
