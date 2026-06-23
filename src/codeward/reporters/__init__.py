"""Output formats: terminal (human), json, sarif (CI)."""

from __future__ import annotations

from ..models import ScanReport
from . import json_report, sarif, terminal


def render(report: ScanReport, fmt: str, *, color: bool = True) -> str:
    if fmt == "json":
        return json_report.render(report)
    if fmt == "sarif":
        return sarif.render(report)
    return terminal.render(report, color=color)
