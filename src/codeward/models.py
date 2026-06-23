"""Shared data models for findings and reports."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any


class Severity(enum.IntEnum):
    """Ordered severity. Higher value = more serious.

    INFO  : worth knowing, never fails a build on its own.
    WARN  : likely a problem; review before shipping.
    BLOCK : strong signal of a real, dangerous issue; fail by default.
    """

    INFO = 10
    WARN = 20
    BLOCK = 30

    @property
    def label(self) -> str:
        return {Severity.INFO: "info", Severity.WARN: "warn", Severity.BLOCK: "block"}[self]

    @classmethod
    def from_str(cls, value: str) -> Severity:
        return {"info": cls.INFO, "warn": cls.WARN, "block": cls.BLOCK}[value.strip().lower()]

    # SARIF maps our three levels onto its level vocabulary.
    @property
    def sarif_level(self) -> str:
        return {Severity.INFO: "note", Severity.WARN: "warning", Severity.BLOCK: "error"}[self]


class Check(enum.Enum):
    PACKAGES = "packages"
    SECRETS = "secrets"
    SMELLS = "smells"
    LICENSES = "licenses"


@dataclass
class Finding:
    """A single issue surfaced by a check."""

    check: Check
    rule_id: str
    severity: Severity
    title: str
    detail: str
    file: str | None = None
    line: int | None = None
    # Free-form, machine-readable context (scores, signals, suggestions).
    evidence: dict[str, Any] = field(default_factory=dict)
    remediation: str | None = None

    def location(self) -> str:
        if self.file and self.line:
            return f"{self.file}:{self.line}"
        if self.file:
            return self.file
        return "-"

    def to_dict(self) -> dict[str, Any]:
        return {
            "check": self.check.value,
            "rule_id": self.rule_id,
            "severity": self.severity.label,
            "title": self.title,
            "detail": self.detail,
            "file": self.file,
            "line": self.line,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


@dataclass
class ScanReport:
    """Aggregated result of a scan."""

    findings: list[Finding] = field(default_factory=list)
    # Checks that ran vs. were skipped (e.g. gitleaks not installed).
    checks_run: list[str] = field(default_factory=list)
    checks_skipped: dict[str, str] = field(default_factory=dict)
    scanned_files: int = 0
    duration_ms: int = 0

    def add(self, finding: Finding) -> None:
        self.findings.append(finding)

    def extend(self, findings: list[Finding]) -> None:
        self.findings.extend(findings)

    def sorted_findings(self) -> list[Finding]:
        # Most severe first; stable within a severity by check then file.
        return sorted(
            self.findings,
            key=lambda f: (-f.severity.value, f.check.value, f.file or "", f.line or 0),
        )

    def counts(self) -> dict[str, int]:
        out = {"block": 0, "warn": 0, "info": 0}
        for f in self.findings:
            out[f.severity.label] += 1
        return out

    def max_severity(self) -> Severity | None:
        if not self.findings:
            return None
        return max(f.severity for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "summary": self.counts(),
            "checks_run": self.checks_run,
            "checks_skipped": self.checks_skipped,
            "scanned_files": self.scanned_files,
            "duration_ms": self.duration_ms,
            "findings": [f.to_dict() for f in self.sorted_findings()],
        }
