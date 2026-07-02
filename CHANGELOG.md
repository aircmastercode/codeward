# Changelog

All notable changes to CodeWard are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [0.1.0] — 2026-06-21
### Added
- Initial MVP of the `codeward` CLI (Python, zero runtime dependencies).
- **Check 1 — hallucinated / risky packages:** diff-aware detection for PyPI and
  npm (existence, age, downloads, typosquat distance, AI-name patterns, curated
  known-hallucination corpus).
- **Check 2 — leaked secrets:** high-precision provider patterns + entropy, with
  a Gitleaks wrapper when available and placeholder/allowlist filtering.
- **Check 3 — AI code smells:** deterministic security heuristics plus an opt-in,
  bring-your-own-key LLM review.
- **Check 4a — license compatibility:** SPDX categorization + a maintained policy
  (e.g. flags GPL/AGPL pulled into permissive/proprietary projects).
- Reporters: terminal, JSON, and SARIF 2.1.0.
- `codeward scan`, `codeward install-hook`, and `codeward check-package` commands.
- pre-commit hook definition and a GitHub Action.
- Landing page (`site/`) with a client-side package checker.
- Test suite (41 tests) and CI.

[Unreleased]: https://github.com/aircmastercode/codeward/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/aircmastercode/codeward/releases/tag/v0.1.0
