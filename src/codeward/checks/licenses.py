"""Check 4a — dependency license compatibility (the deterministic half of provenance).

For every newly-added dependency we resolve its SPDX license from the registry
and evaluate it against the project's own license using a maintained policy
(licenses_data.py). The expensive snippet-provenance similarity (Check 4b) is a
paid/cloud feature deferred per PLAN.md §8.
"""

from __future__ import annotations

import re
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import Config
from ..depcollect import collect_dependencies
from ..gitutil import DiffResult
from ..licenses_data import UNKNOWN, categorize, is_compatible, normalize
from ..models import Check, Finding, Severity
from ..registry import Registry

_SEV = {"info": Severity.INFO, "warn": Severity.WARN, "block": Severity.BLOCK}


def run(
    root: Path,
    cfg: Config,
    diff: DiffResult | None,
    *,
    full_scan: bool,
    registry: Registry | None = None,
) -> list[Finding]:
    deps = collect_dependencies(root, diff, full_scan)
    if not deps:
        return []

    project_license = cfg.project_license or detect_project_license(root)
    project_cat = categorize(project_license)
    allow = {a.lower() for a in cfg.allow_licenses}

    registry = registry or Registry(timeout=cfg.registry_timeout, cache_ttl=cfg.cache_ttl_seconds)
    with ThreadPoolExecutor(max_workers=8) as pool:
        infos = list(pool.map(lambda d: (d, registry.fetch(d.name, d.ecosystem)), deps))

    findings: list[Finding] = []
    for dep, info in infos:
        if not info.exists:
            continue  # nonexistent packages are Check 1's job
        dep_license = info.license
        norm = normalize(dep_license)
        if norm and norm in allow:
            continue
        dep_cat = categorize(dep_license)
        compatible, hint = is_compatible(project_cat, dep_cat)
        if compatible and hint == "ok":
            continue
        if hint == "info" and project_license is None:
            # Without a known project license we can't judge unknowns; stay quiet
            # unless the dep itself is clearly copyleft.
            continue
        severity = _SEV.get(hint, Severity.INFO)
        rule = f"licenses/{dep_cat}"
        if rule in cfg.ignore_rules:
            continue
        findings.append(
            Finding(
                check=Check.LICENSES,
                rule_id=rule,
                severity=severity,
                title=f"License risk: '{dep.name}' is {dep_license or 'unlicensed/unknown'}",
                detail=_detail(dep, dep_license, dep_cat, project_license, project_cat),
                file=dep.file,
                line=dep.line,
                evidence={
                    "dependency_license": dep_license,
                    "dependency_category": dep_cat,
                    "project_license": project_license,
                    "project_category": project_cat,
                },
                remediation=_remediation(dep, dep_cat, allow_hint=norm or dep_license),
            )
        )
    return findings


def _detail(dep, dep_license, dep_cat, project_license, project_cat) -> str:
    proj = project_license or "your project (license not detected)"
    if dep_cat == UNKNOWN:
        return (
            f"Could not confidently determine the license of '{dep.name}' "
            f"({dep_license!r}). Review whether it's compatible with {proj}."
        )
    return (
        f"'{dep.name}' is {dep_cat} ({dep_license}). Combining it with "
        f"{proj} ({project_cat}) may create license obligations — have a human "
        "review this before shipping."
    )


def _remediation(dep, dep_cat: str, allow_hint: str | None) -> str:
    base = (
        f"Confirm '{dep.name}'s license is acceptable for your distribution model. "
    )
    if allow_hint:
        base += f"If it is, add '{allow_hint}' to allow_licenses in .codeward.toml. "
    base += "This is risk surfacing, not legal advice."
    return base


def detect_project_license(root: Path) -> str | None:
    # 1. pyproject.toml
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            lic = data.get("project", {}).get("license")
            if isinstance(lic, str) and lic:
                return lic
            if isinstance(lic, dict) and lic.get("text"):
                return lic["text"]
            # PEP 639 classifiers
            for cls in data.get("project", {}).get("classifiers", []) or []:
                if cls.startswith("License :: OSI Approved ::"):
                    return cls.split("::")[-1].strip()
        except tomllib.TOMLDecodeError:
            pass
    # 2. package.json
    pkgjson = root / "package.json"
    if pkgjson.exists():
        import json

        try:
            data = json.loads(pkgjson.read_text(encoding="utf-8"))
            if isinstance(data.get("license"), str):
                return data["license"]
        except json.JSONDecodeError:
            pass
    # 3. LICENSE file (sniff the first lines)
    for fname in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING"):
        path = root / fname
        if path.exists():
            head = path.read_text(encoding="utf-8", errors="replace")[:400]
            guess = normalize(head)
            if guess:
                return guess
            m = re.search(r"(?i)(MIT|Apache|BSD|GPL|LGPL|AGPL|MPL|ISC) ?(License)?", head)
            if m:
                return m.group(0)
    return None
