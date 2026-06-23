"""Human-friendly terminal output."""

from __future__ import annotations

import os
import sys

from .. import __author__
from ..models import Check, ScanReport, Severity

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_COLORS = {
    Severity.BLOCK: "\033[31m",  # red
    Severity.WARN: "\033[33m",  # yellow
    Severity.INFO: "\033[36m",  # cyan
}
_ICONS = {Severity.BLOCK: "✖", Severity.WARN: "▲", Severity.INFO: "ℹ"}
_CHECK_LABEL = {
    Check.PACKAGES: "Packages",
    Check.SECRETS: "Secrets",
    Check.SMELLS: "AI smells",
    Check.LICENSES: "Licenses",
}


def supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("CODEWARD_FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


def render(report: ScanReport, *, color: bool = True) -> str:
    use = color and supports_color()

    def c(text: str, code: str) -> str:
        return f"{code}{text}{_RESET}" if use else text

    lines: list[str] = []
    lines.append(c("CodeWard", _BOLD) + c("  safety net for AI-generated code", _DIM))
    lines.append(c(f"by {__author__}", _DIM))
    lines.append("")

    findings = report.sorted_findings()
    if not findings:
        lines.append(c("  ✓ No issues found.", "\033[32m"))
    else:
        last_sev = None
        for f in findings:
            if f.severity != last_sev:
                last_sev = f.severity
            color_code = _COLORS[f.severity]
            icon = _ICONS[f.severity]
            tag = c(f"{icon} {f.severity.label.upper()}", color_code)
            loc = c(f.location(), _DIM)
            check = c(f"[{_CHECK_LABEL[f.check]}]", _DIM)
            lines.append(f"  {tag} {check} {f.title}")
            lines.append(f"      {loc}  {c(f.rule_id, _DIM)}")
            if f.detail:
                lines.append(f"      {f.detail}")
            if f.remediation:
                lines.append(f"      {c('→ ' + f.remediation, _DIM)}")
            lines.append("")

    counts = report.counts()
    summary = (
        c(f"{counts['block']} block", _COLORS[Severity.BLOCK] if counts["block"] else _DIM)
        + "  "
        + c(f"{counts['warn']} warn", _COLORS[Severity.WARN] if counts["warn"] else _DIM)
        + "  "
        + c(f"{counts['info']} info", _COLORS[Severity.INFO] if counts["info"] else _DIM)
    )
    lines.append(c("─" * 48, _DIM))
    lines.append(f"  {summary}")
    meta = f"  {report.scanned_files} files · {report.duration_ms} ms"
    if report.checks_skipped:
        skipped = ", ".join(report.checks_skipped.keys())
        meta += c(f" · skipped: {skipped}", _DIM)
    lines.append(c(meta, _DIM))
    return "\n".join(lines)
