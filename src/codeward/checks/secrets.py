"""Check 2 — leaked secrets.

Strategy from PLAN.md: wrap a proven OSS engine rather than reinvent detection.
If `gitleaks` (MIT) is on PATH we delegate to it. Otherwise we fall back to a
built-in, high-precision provider-pattern + entropy scanner over added lines so
CodeWard still works out of the box with zero extra installs.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path

from ..config import Config
from ..gitutil import DiffResult
from ..models import Check, Finding, Severity

# High-precision provider patterns. Kept conservative to protect the
# false-positive rate (the metric that makes-or-breaks a flagging tool).
_PATTERNS: list[tuple[str, str, re.Pattern]] = [
    ("aws-access-key", "AWS Access Key ID", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-pat", "GitHub Personal Access Token", re.compile(r"\bghp_[0-9A-Za-z]{36}\b")),
    ("github-oauth", "GitHub OAuth Token", re.compile(r"\bgho_[0-9A-Za-z]{36}\b")),
    ("github-fine-grained", "GitHub Fine-grained PAT", re.compile(r"\bgithub_pat_[0-9A-Za-z_]{82}\b")),
    ("slack-token", "Slack Token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,48}\b")),
    ("slack-webhook", "Slack Webhook", re.compile(r"https://hooks\.slack\.com/services/T[0-9A-Za-z/_+-]{40,}")),
    ("stripe-secret", "Stripe Secret Key", re.compile(r"\b(sk|rk)_(live|test)_[0-9A-Za-z]{20,}\b")),
    ("google-api-key", "Google API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("openai-key", "OpenAI API Key", re.compile(r"\bsk-(proj-)?[0-9A-Za-z_-]{20,}T3BlbkFJ[0-9A-Za-z_-]{20,}\b")),
    ("anthropic-key", "Anthropic API Key", re.compile(r"\bsk-ant-[0-9A-Za-z_-]{90,}\b")),
    ("twilio-key", "Twilio API Key", re.compile(r"\bSK[0-9a-fA-F]{32}\b")),
    ("sendgrid-key", "SendGrid API Key", re.compile(r"\bSG\.[0-9A-Za-z_-]{22}\.[0-9A-Za-z_-]{43}\b")),
    ("private-key", "Private Key block", re.compile(r"-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("npm-token", "npm Access Token", re.compile(r"\bnpm_[0-9A-Za-z]{36}\b")),
    ("jwt", "JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]

# Generic "secret-like assignment": KEY = "high entropy value".
_ASSIGN = re.compile(
    r"""(?ix)
    (?P<key>[A-Z0-9_]*(secret|token|password|passwd|api[_-]?key|access[_-]?key|private[_-]?key|auth)[A-Z0-9_]*)
    \s*[:=]\s*
    ['"]?(?P<val>[^\s'"]{12,})['"]?
    """
)

# Obvious placeholders we must never flag.
_PLACEHOLDER = re.compile(
    r"(?i)(your[_-]?|my[_-]?|example|placeholder|changeme|xxxx+|dummy|sample|<.*>|\.\.\.|test123|foobar|redacted|\*\*\*)"
)

# A real opaque credential is token-like: only base64/hex/url-safe chars, no
# parentheses, dots, or spaces. This excludes code expressions like
# `api_key = get_secret()` or `token = os.environ["X"]`, cutting false positives.
_TOKEN_LIKE = re.compile(r"^[A-Za-z0-9_+/=-]{12,}$")


def run(root: Path, cfg: Config, diff: DiffResult | None, *, full_scan: bool) -> list[Finding]:
    gitleaks = shutil.which("gitleaks")
    if gitleaks:
        try:
            return _run_gitleaks(gitleaks, root, full_scan, cfg)
        except _GitleaksUnavailable:
            pass  # fall back to built-in
    return _run_builtin(root, cfg, diff, full_scan)


# --- gitleaks delegation -------------------------------------------------


class _GitleaksUnavailable(RuntimeError):
    pass


def _run_gitleaks(binary: str, root: Path, full_scan: bool, cfg: Config) -> list[Finding]:
    # gitleaks v8: `git` scans history; `--staged` limits to the index.
    args = [binary, "git", str(root), "--report-format", "json", "--report-path", "-", "--no-banner"]
    if not full_scan:
        args.append("--staged")
    try:
        proc = subprocess.run(args, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise _GitleaksUnavailable(str(exc)) from exc
    # exit 1 = leaks found (expected), 0 = clean, others = error
    if proc.returncode not in (0, 1):
        raise _GitleaksUnavailable(proc.stderr.strip() or "gitleaks error")
    raw = proc.stdout.strip()
    if not raw:
        return []
    try:
        items = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _GitleaksUnavailable("could not parse gitleaks output") from exc
    findings: list[Finding] = []
    for it in items:
        rule = f"secrets/{it.get('RuleID', 'gitleaks')}"
        if rule in cfg.ignore_rules:
            continue
        secret = it.get("Secret", "")
        if _allowlisted(secret, cfg):
            continue
        findings.append(
            Finding(
                check=Check.SECRETS,
                rule_id=rule,
                severity=Severity.BLOCK,
                title=f"Possible secret: {it.get('Description', it.get('RuleID', 'secret'))}",
                detail=f"Detected by gitleaks rule '{it.get('RuleID')}'.",
                file=it.get("File"),
                line=it.get("StartLine"),
                evidence={"match": _mask(secret), "engine": "gitleaks"},
                remediation="Remove the secret, rotate it immediately, and use an env var or secret manager.",
            )
        )
    return findings


# --- built-in fallback ---------------------------------------------------


def _run_builtin(root: Path, cfg: Config, diff: DiffResult | None, full_scan: bool) -> list[Finding]:
    findings: list[Finding] = []
    for file, lineno, text in _iter_lines(root, diff, full_scan):
        findings.extend(_scan_line(file, lineno, text, cfg))
    return findings


def _iter_lines(root: Path, diff: DiffResult | None, full_scan: bool):
    if not full_scan and diff is not None:
        for file, lines in diff.added.items():
            if _skip_file(file):
                continue
            for lineno, text in lines:
                yield file, lineno, text
        return
    # full scan: walk tracked-ish files
    skip_dirs = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
    for path in root.rglob("*"):
        if path.is_dir() or any(p in skip_dirs for p in path.parts):
            continue
        rel = str(path.relative_to(root))
        if _skip_file(rel):
            continue
        try:
            if path.stat().st_size > 1_000_000:
                continue
            for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                yield rel, i, line
        except OSError:
            continue


def _skip_file(rel: str) -> bool:
    lowered = rel.lower()
    if lowered.endswith((".lock", ".min.js", ".map", ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".svg")):
        return True
    if "test" in lowered and "fixture" in lowered:
        return True
    return False


def _scan_line(file: str, lineno: int, text: str, cfg: Config) -> list[Finding]:
    if len(text) > 2000:
        return []
    out: list[Finding] = []
    for rule_id, desc, pattern in _PATTERNS:
        m = pattern.search(text)
        if not m:
            continue
        rule = f"secrets/{rule_id}"
        if rule in cfg.ignore_rules:
            continue
        match = m.group(0)
        if _allowlisted(match, cfg):
            continue
        out.append(
            Finding(
                check=Check.SECRETS,
                rule_id=rule,
                severity=Severity.BLOCK,
                title=f"Possible secret: {desc}",
                detail=f"A value matching a {desc} pattern was added.",
                file=file,
                line=lineno,
                evidence={"match": _mask(match), "engine": "builtin"},
                remediation="Remove the secret, rotate it immediately, and use an env var or secret manager.",
            )
        )
    if out:
        return out  # don't double-report a line already caught by a provider rule

    # generic high-entropy assignment
    am = _ASSIGN.search(text)
    if am:
        val = am.group("val")
        if (
            _TOKEN_LIKE.match(val)
            and not _PLACEHOLDER.search(val)
            and _shannon_entropy(val) >= 3.5
            and rule_not_ignored(cfg)
        ):
            if not _allowlisted(val, cfg):
                out.append(
                    Finding(
                        check=Check.SECRETS,
                        rule_id="secrets/generic-high-entropy",
                        severity=Severity.WARN,
                        title="Possible hardcoded secret (high entropy)",
                        detail=f"Assignment to '{am.group('key')}' looks like a hardcoded credential.",
                        file=file,
                        line=lineno,
                        evidence={"key": am.group("key"), "entropy": round(_shannon_entropy(val), 2)},
                        remediation="If this is a real secret, move it to an env var and rotate it.",
                    )
                )
    return out


def rule_not_ignored(cfg: Config) -> bool:
    return "secrets/generic-high-entropy" not in cfg.ignore_rules


def _allowlisted(value: str, cfg: Config) -> bool:
    for pat in cfg.allow_secrets:
        try:
            if re.search(pat, value):
                return True
        except re.error:
            if pat in value:
                return True
    return False


def _mask(secret: str) -> str:
    if len(secret) <= 8:
        return "***"
    return f"{secret[:4]}…{secret[-2:]} ({len(secret)} chars)"


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    counts: dict[str, int] = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())
