"""Orchestrates the four checks into a single ScanReport."""

from __future__ import annotations

import time
from pathlib import Path

from . import gitutil
from .checks import licenses, packages, secrets, smells
from .config import Config
from .gitutil import DiffResult
from .models import ScanReport
from .registry import Registry


def scan(
    root: Path,
    cfg: Config,
    *,
    mode: str = "staged",
    base: str | None = None,
    full_scan: bool = False,
) -> ScanReport:
    """Run all enabled checks.

    mode: git diff mode ("staged" | "working" | "range"). Ignored if full_scan.
    full_scan: scan the whole working tree instead of just the diff.
    """
    start = time.monotonic()
    report = ScanReport()

    diff: DiffResult | None = None
    is_repo = gitutil.is_git_repo(root)
    if not full_scan:
        if is_repo:
            try:
                diff = gitutil.diff(root, mode=mode, base=base)
            except gitutil.GitError as exc:
                report.checks_skipped["diff"] = str(exc)
                full_scan = True
        else:
            # not a git repo: fall back to scanning everything
            full_scan = True

    # Shared registry instance so Check 1 and Check 4a reuse the cache in-process.
    registry = Registry(timeout=cfg.registry_timeout, cache_ttl=cfg.cache_ttl_seconds)

    if cfg.enable_packages:
        report.extend(packages.run(root, cfg, diff, full_scan=full_scan, registry=registry))
        report.checks_run.append("packages")
    else:
        report.checks_skipped["packages"] = "disabled in config"

    if cfg.enable_secrets:
        report.extend(secrets.run(root, cfg, diff, full_scan=full_scan))
        report.checks_run.append("secrets")
    else:
        report.checks_skipped["secrets"] = "disabled in config"

    if cfg.enable_licenses:
        report.extend(licenses.run(root, cfg, diff, full_scan=full_scan, registry=registry))
        report.checks_run.append("licenses")
    else:
        report.checks_skipped["licenses"] = "disabled in config"

    if cfg.enable_smells:
        findings, skip_reason = smells.run(root, cfg, diff, full_scan=full_scan)
        report.extend(findings)
        report.checks_run.append("smells")
        if skip_reason:
            report.checks_skipped["smells-llm"] = skip_reason
    else:
        report.checks_skipped["smells"] = "disabled (enable_smells=false)"

    report.scanned_files = _count_files(diff, full_scan, root)
    report.duration_ms = int((time.monotonic() - start) * 1000)
    return report


def _count_files(diff: DiffResult | None, full_scan: bool, root: Path) -> int:
    if diff is not None and not full_scan:
        return len(diff.files)
    try:
        return len(gitutil.list_tracked_files(root))
    except gitutil.GitError:
        return 0
