"""SPDX license categorization and a compatibility policy.

This is the deterministic, cheap half of provenance (PLAN.md Check 4a). It maps
SPDX identifiers to a small set of categories and encodes which dependency
categories are risky for a given project license.

CodeWard *surfaces* compatibility risk for human/legal review. It does not give
legal advice. License compatibility is genuinely nuanced; we err toward warning.
"""

from __future__ import annotations

import re

PERMISSIVE = "permissive"
WEAK_COPYLEFT = "weak-copyleft"
STRONG_COPYLEFT = "strong-copyleft"
NETWORK_COPYLEFT = "network-copyleft"
PROPRIETARY = "proprietary"
PUBLIC_DOMAIN = "public-domain"
UNKNOWN = "unknown"

# SPDX id (lowercased, normalized) -> category
_CATEGORY: dict[str, str] = {}


def _register(category: str, ids: list[str]) -> None:
    for i in ids:
        _CATEGORY[i.lower()] = category


_register(
    PERMISSIVE,
    [
        "mit", "mit-0", "bsd-2-clause", "bsd-3-clause", "bsd-3-clause-clear",
        "apache-2.0", "apache-1.1", "isc", "zlib", "x11", "ms-pl", "bsl-1.0",
        "python-2.0", "psf-2.0", "postgresql", "ncsa", "unlicense", "wtfpl",
        "0bsd", "afl-3.0", "ecl-2.0", "upl-1.0",
    ],
)
_register(PUBLIC_DOMAIN, ["cc0-1.0", "public-domain", "pddl-1.0"])
_register(
    WEAK_COPYLEFT,
    [
        "lgpl-2.0", "lgpl-2.0-only", "lgpl-2.0-or-later",
        "lgpl-2.1", "lgpl-2.1-only", "lgpl-2.1-or-later",
        "lgpl-3.0", "lgpl-3.0-only", "lgpl-3.0-or-later",
        "mpl-1.1", "mpl-2.0", "epl-1.0", "epl-2.0", "cddl-1.0", "cddl-1.1",
        "ms-rl", "osl-3.0", "eupl-1.1", "eupl-1.2",
    ],
)
_register(
    STRONG_COPYLEFT,
    [
        "gpl-2.0", "gpl-2.0-only", "gpl-2.0-or-later",
        "gpl-3.0", "gpl-3.0-only", "gpl-3.0-or-later",
        "gpl", "gplv2", "gplv3",
    ],
)
_register(
    NETWORK_COPYLEFT,
    [
        "agpl-3.0", "agpl-3.0-only", "agpl-3.0-or-later", "agpl", "agplv3",
        "sspl-1.0", "osl-3.0-network",
    ],
)
_register(PROPRIETARY, ["proprietary", "commercial", "nonfree", "unlicensed"])

# Free-text license strings → SPDX-ish normalization hints.
_TEXT_HINTS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)\bagpl"), "agpl-3.0"),
    (re.compile(r"(?i)\bsspl"), "sspl-1.0"),
    (re.compile(r"(?i)\blgpl"), "lgpl-3.0"),
    (re.compile(r"(?i)\bgnu general public|gpl(v|\s)?[23]?|gplv[23]"), "gpl-3.0"),
    (re.compile(r"(?i)\bmozilla public|mpl"), "mpl-2.0"),
    (re.compile(r"(?i)\bapache"), "apache-2.0"),
    (re.compile(r"(?i)\bmit\b"), "mit"),
    (re.compile(r"(?i)\bbsd"), "bsd-3-clause"),
    (re.compile(r"(?i)\bisc\b"), "isc"),
    (re.compile(r"(?i)\bunlicense"), "unlicense"),
    (re.compile(r"(?i)\bproprietary|all rights reserved|commercial"), "proprietary"),
]

_RANK = {
    PUBLIC_DOMAIN: 0,
    PERMISSIVE: 1,
    WEAK_COPYLEFT: 2,
    STRONG_COPYLEFT: 3,
    NETWORK_COPYLEFT: 4,
    PROPRIETARY: 5,
    UNKNOWN: 1,
}


def normalize(spdx: str | None) -> str | None:
    if not spdx:
        return None
    s = spdx.strip()
    if not s:
        return None
    # take the first id from compound expressions like "MIT OR Apache-2.0"
    s = re.split(r"\s+(?:or|and)\s+|[/,]", s, flags=re.IGNORECASE)[0].strip()
    s = s.strip("()")
    key = s.lower().replace(" ", "-")
    if key in _CATEGORY:
        return key
    for pattern, canonical in _TEXT_HINTS:
        if pattern.search(spdx):
            return canonical
    return None


def categorize(spdx: str | None) -> str:
    norm = normalize(spdx)
    if norm is None:
        return UNKNOWN
    return _CATEGORY.get(norm, UNKNOWN)


def is_compatible(project_cat: str, dep_cat: str) -> tuple[bool, str]:
    """Return (compatible, severity_hint).

    severity_hint in {"ok", "info", "warn", "block"}. Conservative: a stronger
    copyleft dependency than the project's own license is the classic risk.
    """
    if dep_cat in (PERMISSIVE, PUBLIC_DOMAIN):
        return True, "ok"
    if dep_cat == UNKNOWN:
        return True, "info"  # can't tell; surface for review, don't block

    proj_rank = _RANK.get(project_cat, 1)
    dep_rank = _RANK.get(dep_cat, 1)

    # Pulling network-copyleft (AGPL/SSPL) into anything not already AGPL is the
    # highest-impact contamination risk for SaaS/proprietary code.
    if dep_cat == NETWORK_COPYLEFT and project_cat != NETWORK_COPYLEFT:
        return False, "block"
    if dep_cat == STRONG_COPYLEFT and project_cat in (PERMISSIVE, PUBLIC_DOMAIN, PROPRIETARY, UNKNOWN):
        return False, "block"
    if dep_cat == WEAK_COPYLEFT and project_cat in (PERMISSIVE, PUBLIC_DOMAIN, PROPRIETARY):
        # LGPL/MPL into permissive: usually OK if dynamically linked / unmodified,
        # but worth a heads-up.
        return False, "warn"
    if dep_rank > proj_rank:
        return False, "warn"
    return True, "ok"
