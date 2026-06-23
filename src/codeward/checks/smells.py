"""Check 3 — AI-specific code smells (LLM-as-judge, opt-in).

Two layers, per PLAN.md §4:
  1. Deterministic pre-filters (regex/heuristics) over added hunks. Free, fast,
     low false-positive. These catch the concrete "almost-right" patterns.
  2. An optional LLM pass over the same hunks for intent-level issues
     (missing auth checks, broken business logic) that pure pattern-matching
     misses. Off unless an API key is configured (bring-your-own-key).

Cost control: changed hunks only, deterministic pre-filter first, a cheap model,
and a hard cap on hunks per scan.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from ..config import Config
from ..gitutil import DiffResult, Hunk
from ..models import Check, Finding, Severity

# (rule, severity, description, pattern, languages-substring-or-None)
_HEURISTICS: list[tuple[str, Severity, str, re.Pattern]] = [
    (
        "smells/silent-except",
        Severity.WARN,
        "Silent exception handler swallows errors",
        re.compile(r"except[^\n:]*:\s*pass\b|except\s*:\s*pass\b"),
    ),
    (
        "smells/empty-catch",
        Severity.WARN,
        "Empty catch block swallows errors",
        re.compile(r"catch\s*\([^)]*\)\s*\{\s*\}"),
    ),
    (
        "smells/tls-verify-disabled",
        Severity.BLOCK,
        "TLS certificate verification disabled",
        re.compile(r"verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true"),
    ),
    (
        "smells/shell-injection",
        Severity.BLOCK,
        "Shell command with shell=True (injection risk)",
        re.compile(r"subprocess\.(run|call|Popen|check_output)\([^)]*shell\s*=\s*True"),
    ),
    (
        "smells/eval-exec",
        Severity.WARN,
        "Use of eval/exec on dynamic input",
        re.compile(r"\b(eval|exec)\s*\(", re.IGNORECASE),
    ),
    (
        "smells/insecure-hash",
        Severity.WARN,
        "Weak hash (md5/sha1) — unsafe for passwords/signatures",
        re.compile(r"hashlib\.(md5|sha1)\s*\(|createHash\(['\"](md5|sha1)['\"]\)"),
    ),
    (
        "smells/pickle-load",
        Severity.WARN,
        "Deserializing with pickle/yaml.load (RCE risk on untrusted data)",
        re.compile(r"pickle\.loads?\(|yaml\.load\((?![^)]*Loader)"),
    ),
    (
        "smells/sql-fstring",
        Severity.BLOCK,
        "SQL built with string interpolation (SQL injection risk)",
        re.compile(
            r"(?i)(execute|query|cursor\.execute)\s*\(\s*f?['\"].*(select|insert|update|delete|drop)\b.*(\{|\%s?\s*\%|\+)",
        ),
    ),
    (
        "smells/innerhtml",
        Severity.WARN,
        "Assigning unsanitized value to innerHTML (XSS risk)",
        re.compile(r"\.innerHTML\s*=\s*[^'\"]*[+`$]"),
    ),
    (
        "smells/hardcoded-debug",
        Severity.INFO,
        "Debug mode left enabled",
        re.compile(r"debug\s*=\s*True|DEBUG\s*=\s*True|app\.run\([^)]*debug\s*=\s*True"),
    ),
]


def run(root: Path, cfg: Config, diff: DiffResult | None, *, full_scan: bool) -> tuple[list[Finding], str | None]:
    """Return (findings, skip_reason). skip_reason notes if the LLM layer was skipped."""
    if diff is None and not full_scan:
        return [], None
    hunks = _gather_hunks(root, diff, full_scan)
    findings: list[Finding] = []

    for hunk in hunks:
        findings.extend(_deterministic(hunk, cfg))

    skip_reason = None
    api_key = _api_key(cfg)
    if api_key:
        llm_findings, err = _llm_review(hunks[: cfg.llm_max_hunks], cfg, api_key)
        findings.extend(llm_findings)
        if err:
            skip_reason = f"LLM review error: {err}"
    else:
        skip_reason = (
            f"LLM review skipped (set {cfg.llm_api_key_env} to enable intent-level review)"
        )
    return findings, skip_reason


def _gather_hunks(root: Path, diff: DiffResult | None, full_scan: bool) -> list[Hunk]:
    if diff is not None and not full_scan:
        return [h for h in diff.hunks() if _scannable(h.file)]
    # full scan: treat each source file as one big hunk
    hunks: list[Hunk] = []
    skip_dirs = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
    for path in root.rglob("*"):
        if path.is_dir() or any(p in skip_dirs for p in path.parts):
            continue
        rel = str(path.relative_to(root))
        if not _scannable(rel):
            continue
        try:
            if path.stat().st_size > 200_000:
                continue
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        hunks.append(Hunk(file=rel, start_line=1, added_lines=lines))
    return hunks


_CODE_EXT = (".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rb", ".php", ".java", ".rs", ".c", ".cpp")


def _scannable(rel: str) -> bool:
    return rel.endswith(_CODE_EXT)


def _deterministic(hunk: Hunk, cfg: Config) -> list[Finding]:
    out: list[Finding] = []
    for offset, line in enumerate(hunk.added_lines):
        for rule, severity, desc, pattern in _HEURISTICS:
            if rule in cfg.ignore_rules:
                continue
            if pattern.search(line):
                out.append(
                    Finding(
                        check=Check.SMELLS,
                        rule_id=rule,
                        severity=severity,
                        title=desc,
                        detail=f"AI-generated code often ships this pattern: {desc.lower()}.",
                        file=hunk.file,
                        line=hunk.start_line + offset,
                        evidence={"snippet": line.strip()[:200], "engine": "heuristic"},
                        remediation=_REMEDIATION.get(rule, "Review and harden this code path."),
                    )
                )
    return out


_REMEDIATION = {
    "smells/silent-except": "Log or handle the exception; don't silently swallow it.",
    "smells/empty-catch": "Handle or rethrow the error instead of swallowing it.",
    "smells/tls-verify-disabled": "Never disable TLS verification in production.",
    "smells/shell-injection": "Avoid shell=True; pass args as a list and validate input.",
    "smells/sql-fstring": "Use parameterized queries, never string interpolation.",
    "smells/insecure-hash": "Use bcrypt/argon2 for passwords, SHA-256+ for integrity.",
    "smells/pickle-load": "Use a safe format (JSON) or yaml.safe_load for untrusted data.",
    "smells/innerhtml": "Sanitize input or use textContent to prevent XSS.",
}


# --- optional LLM layer --------------------------------------------------


def _api_key(cfg: Config) -> str | None:
    import os

    return os.environ.get(cfg.llm_api_key_env) or None


_SYSTEM_PROMPT = (
    "You are a security reviewer for AI-generated code. You will be given newly "
    "added code hunks. Identify ONLY high-confidence issues an AI assistant "
    "commonly introduces: missing authentication/authorization checks, broken "
    "access control, input-validation/injection gaps, and missing error handling "
    "with security impact. Do NOT report style, naming, or speculative issues. "
    "Respond with a JSON array; each item: "
    '{"file": str, "line": int, "severity": "warn"|"block", "title": str, '
    '"detail": str}. Return [] if nothing is clearly wrong.'
)


def _llm_review(hunks: list[Hunk], cfg: Config, api_key: str) -> tuple[list[Finding], str | None]:
    if not hunks:
        return [], None
    payload_hunks = [
        {"file": h.file, "start_line": h.start_line, "code": h.text[:4000]} for h in hunks
    ]
    body = json.dumps(
        {
            "model": cfg.llm_model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload_hunks)},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
    ).encode()
    req = urllib.request.Request(
        f"{cfg.llm_base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "codeward/0.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return [], str(exc)

    try:
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        items = parsed if isinstance(parsed, list) else parsed.get("findings", parsed.get("issues", []))
    except (KeyError, IndexError, json.JSONDecodeError, AttributeError):
        return [], "could not parse LLM response"

    out: list[Finding] = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        sev = Severity.BLOCK if str(it.get("severity")).lower() == "block" else Severity.WARN
        out.append(
            Finding(
                check=Check.SMELLS,
                rule_id="smells/llm-review",
                severity=sev,
                title=str(it.get("title", "AI code review finding"))[:200],
                detail=str(it.get("detail", ""))[:500],
                file=it.get("file"),
                line=_safe_int(it.get("line")),
                evidence={"engine": "llm", "model": cfg.llm_model},
                remediation="Review the flagged logic; this is an AI-assisted suggestion.",
            )
        )
    return out, None


def _safe_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
