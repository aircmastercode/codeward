"""Configuration loading for CodeWard.

Config is optional — every value has a sensible default so `codeward scan`
works with zero config. When present, config is read from (first wins):
  1. an explicit path passed on the CLI
  2. ./.codeward.toml
  3. the [tool.codeward] table in ./pyproject.toml
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .models import Severity


@dataclass
class Config:
    # Which checks to run.
    enable_packages: bool = True
    enable_secrets: bool = True
    enable_licenses: bool = True
    enable_smells: bool = False  # opt-in: needs an LLM key

    # Check 1 — package risk tuning.
    typo_distance: int = 2  # max Levenshtein distance to flag a near-name
    new_package_days: int = 30  # "recently published" threshold
    low_download_threshold: int = 100  # monthly downloads considered "low"
    # Package names the user has explicitly vetted (never flagged).
    allow_packages: list[str] = field(default_factory=list)

    # Check 2 — secrets.
    # Inline allowlist of regexes for known false positives.
    allow_secrets: list[str] = field(default_factory=list)

    # Check 4a — licenses. The project's own license (SPDX id). Auto-detected
    # when possible; override here.
    project_license: str | None = None
    # Extra dependency licenses to treat as allowed regardless of policy.
    allow_licenses: list[str] = field(default_factory=list)

    # Check 3 — AI smells (LLM-as-judge). BYO key.
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key_env: str = "CODEWARD_LLM_API_KEY"
    llm_max_hunks: int = 40  # cost guard

    # Reporting.
    # Build fails when any finding is at or above this severity.
    fail_on: Severity = Severity.BLOCK
    # Rule ids to silence entirely (e.g. "secrets/generic-api-key").
    ignore_rules: list[str] = field(default_factory=list)

    # Networking.
    registry_timeout: float = 6.0
    cache_ttl_seconds: int = 86_400  # 24h registry cache

    @classmethod
    def load(cls, root: Path, explicit: Path | None = None) -> Config:
        data: dict = {}
        if explicit is not None:
            data = _read_toml(explicit).get("tool", {}).get("codeward", _read_toml(explicit))
        else:
            dotfile = root / ".codeward.toml"
            pyproject = root / "pyproject.toml"
            if dotfile.exists():
                data = _read_toml(dotfile)
            elif pyproject.exists():
                data = _read_toml(pyproject).get("tool", {}).get("codeward", {})
        return cls.from_dict(data or {})

    @classmethod
    def from_dict(cls, data: dict) -> Config:
        cfg = cls()
        for key, value in data.items():
            key = key.replace("-", "_")
            if not hasattr(cfg, key):
                continue
            if key == "fail_on" and isinstance(value, str):
                value = Severity.from_str(value)
            setattr(cfg, key, value)
        return cfg


def _read_toml(path: Path) -> dict:
    try:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
