"""Check 1 — hallucinated / risky packages (slopsquatting guard).

Diff-aware: by default only *newly added* dependencies are scored, which is the
whole point — flag what the AI just put in your manifest.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import Config
from ..depcollect import collect_dependencies
from ..gitutil import DiffResult
from ..models import Check, Finding
from ..parsers import Dependency
from ..registry import Registry
from ..scoring import score_package


def run(
    root: Path,
    cfg: Config,
    diff: DiffResult | None,
    *,
    full_scan: bool,
    registry: Registry | None = None,
) -> list[Finding]:
    deps = collect_dependencies(root, diff, full_scan)
    deps = _apply_allowlist(deps, cfg)
    if not deps:
        return []

    registry = registry or Registry(timeout=cfg.registry_timeout, cache_ttl=cfg.cache_ttl_seconds)
    findings: list[Finding] = []

    # Concurrent registry lookups keep pre-commit snappy.
    with ThreadPoolExecutor(max_workers=8) as pool:
        infos = list(pool.map(lambda d: (d, registry.fetch(d.name, d.ecosystem)), deps))

    for dep, info in infos:
        severity, reasons, evidence = score_package(
            info,
            typo_distance=cfg.typo_distance,
            new_days=cfg.new_package_days,
            low_downloads=cfg.low_download_threshold,
        )
        if severity is None:
            continue
        rule = "packages/nonexistent" if not info.exists else "packages/risky"
        if evidence.get("known_hallucination"):
            rule = "packages/known-hallucination"
        if rule in cfg.ignore_rules:
            continue
        findings.append(
            Finding(
                check=Check.PACKAGES,
                rule_id=rule,
                severity=severity,
                title=f"{dep.ecosystem} package '{dep.name}': "
                + ("does not exist" if not info.exists else "risky"),
                detail="; ".join(reasons),
                file=dep.file,
                line=dep.line,
                evidence=evidence,
                remediation=_remediation(dep, info, evidence),
            )
        )
    return findings


def _apply_allowlist(deps: list[Dependency], cfg: Config) -> list[Dependency]:
    allow = {a.lower() for a in cfg.allow_packages}
    return [d for d in deps if d.name.lower() not in allow]


def _remediation(dep: Dependency, info, evidence: dict) -> str:
    if not info.exists:
        near = evidence.get("nearest_popular")
        if near:
            return (
                f"This package isn't on the registry. Did you mean '{near['name']}'? "
                f"Remove '{dep.name}' or confirm it's intentional."
            )
        return (
            f"'{dep.name}' was not found on the registry — your AI assistant likely "
            "invented it. Remove it or replace with a real package."
        )
    return (
        f"Verify '{dep.name}' is the package you intend to use, then add it to "
        "allow_packages in .codeward.toml to silence this."
    )
