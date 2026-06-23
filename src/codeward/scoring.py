"""Risk scoring for package names.

Combines the documented slopsquatting signals into a single score and a
Severity. Kept deterministic and explainable — every point of score maps to a
named signal we can show the user.
"""

from __future__ import annotations

import functools
import re
from importlib import resources

from .models import Severity
from .registry import PackageInfo

# Common LLM hallucination name patterns: {popular}-{ai|gpt|helper|utils|...}
_AI_SUFFIXES = (
    "ai",
    "gpt",
    "llm",
    "helper",
    "helpers",
    "utils",
    "util",
    "tools",
    "toolkit",
    "wrapper",
    "client",
    "sdk",
    "easy",
    "simple",
    "fast",
    "pro",
    "plus",
)
_AI_PATTERN = re.compile(
    r"[-_](" + "|".join(_AI_SUFFIXES) + r")$|^(easy|simple|fast|auto|smart)[-_]",
    re.IGNORECASE,
)


@functools.lru_cache(maxsize=4)
def _top_names(ecosystem: str) -> frozenset[str]:
    fname = {"pypi": "top_pypi.txt", "npm": "top_npm.txt"}.get(ecosystem)
    if not fname:
        return frozenset()
    try:
        text = resources.files("codeward.data").joinpath(fname).read_text(encoding="utf-8")
    except (FileNotFoundError, ModuleNotFoundError):
        return frozenset()
    return frozenset(
        line.strip().lower() for line in text.splitlines() if line.strip() and not line.startswith("#")
    )


@functools.lru_cache(maxsize=1)
def _known_hallucinations() -> frozenset[str]:
    try:
        text = resources.files("codeward.data").joinpath("known_hallucinations.txt").read_text(
            encoding="utf-8"
        )
    except (FileNotFoundError, ModuleNotFoundError):
        return frozenset()
    return frozenset(
        line.strip().lower() for line in text.splitlines() if line.strip() and not line.startswith("#")
    )


def levenshtein(a: str, b: str, max_distance: int = 3) -> int:
    """Bounded Levenshtein distance. Returns max_distance+1 if it exceeds the cap."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > max_distance:
        return max_distance + 1
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        best = cur[0]
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            best = min(best, cur[j])
        if best > max_distance:
            return max_distance + 1
        prev = cur
    return prev[lb]


def nearest_known(name: str, ecosystem: str, max_distance: int) -> tuple[str, int] | None:
    """Find the closest popular package within max_distance (excluding exact match)."""
    name = name.lower()
    best: tuple[str, int] | None = None
    for top in _top_names(ecosystem):
        if top == name:
            return None  # the name *is* a popular package; not a typosquat
        d = levenshtein(name, top, max_distance)
        if d <= max_distance and (best is None or d < best[1]):
            best = (top, d)
    return best


def _looks_ai_generated(name: str) -> bool:
    return bool(_AI_PATTERN.search(name))


def score_package(
    info: PackageInfo,
    *,
    typo_distance: int = 2,
    new_days: int = 30,
    low_downloads: int = 100,
) -> tuple[Severity | None, list[str], dict]:
    """Return (severity, reasons, evidence). severity=None means clean.

    Signals are additive; the highest-confidence ones (does-not-exist,
    known-hallucination) short-circuit to BLOCK.
    """
    name = info.name
    reasons: list[str] = []
    evidence: dict = {"name": name, "ecosystem": info.ecosystem}

    # Network failure: we cannot conclude. Surface as INFO, never block.
    if info.error and not info.exists:
        return (
            Severity.INFO,
            [f"could not verify against registry ({info.error})"],
            {**evidence, "unverified": True},
        )

    near = nearest_known(name, info.ecosystem, typo_distance)
    if near:
        evidence["nearest_popular"] = {"name": near[0], "distance": near[1]}

    # --- Highest confidence: does not exist on the registry ---
    if not info.exists:
        reasons.append("does not exist on the registry — likely a hallucinated package")
        if near:
            reasons.append(f"looks like a typo of '{near[0]}' (edit distance {near[1]})")
        return Severity.BLOCK, reasons, evidence

    # --- Known invented name from our corpus ---
    if name.lower() in _known_hallucinations():
        reasons.append("matches a name LLMs are known to invent (CodeWard corpus)")
        return Severity.BLOCK, reasons, {**evidence, "known_hallucination": True}

    # --- Package exists: weigh reputation signals ---
    score = 0
    age = info.age_days()
    if age is not None:
        evidence["age_days"] = age
        if age <= new_days:
            score += 2
            reasons.append(f"published very recently ({age} days ago)")

    if info.monthly_downloads is not None:
        evidence["monthly_downloads"] = info.monthly_downloads
        if info.monthly_downloads < low_downloads:
            score += 2
            reasons.append(f"very low usage ({info.monthly_downloads} downloads/month)")

    if info.version_count <= 1:
        score += 1
        reasons.append("only a single published version")

    if not info.repo_url:
        score += 1
        reasons.append("no linked source repository")

    if near and near[1] <= typo_distance:
        # exists AND close to a very popular name = classic typosquat
        score += 3
        reasons.append(
            f"name is suspiciously close to popular '{near[0]}' (edit distance {near[1]})"
        )

    if _looks_ai_generated(name):
        score += 1
        reasons.append("name matches a common AI-invented naming pattern")

    evidence["risk_score"] = score
    if score >= 5:
        return Severity.BLOCK, reasons, evidence
    if score >= 3:
        return Severity.WARN, reasons, evidence
    if score >= 1:
        return Severity.INFO, reasons, evidence
    return None, [], evidence
