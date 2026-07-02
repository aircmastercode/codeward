# CodeWard

[![CI](https://github.com/aircmastercode/codeward/actions/workflows/ci.yml/badge.svg)](https://github.com/aircmastercode/codeward/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/codeward.svg)](https://pypi.org/project/codeward/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)

**A safety net for AI‑generated code.**

🌐 **Website:** https://aircmastercode.github.io/codeward/ &nbsp;·&nbsp; 📦 **PyPI:** `pipx install codeward`

CodeWard is a lightweight CLI + pre‑commit hook + GitHub Action that runs on every commit
or PR and catches the four things AI coding assistants (Cursor, Copilot, Claude Code,
Windsurf) specifically get wrong:

1. **Hallucinated / risky packages** — flags dependencies your AI invented (slopsquatting),
   newly published, low‑reputation, or matching known typo/conflation patterns.
2. **Leaked secrets** — wraps a proven open‑source scanner to catch API keys, tokens, and
   credentials before they're committed.
3. **AI‑specific code smells** — an LLM‑as‑judge pass that flags the "almost‑but‑not‑quite‑right"
   patterns: missing error handling, silent failures, auth/input‑validation gaps,
   over‑engineered or duplicated abstractions.
4. **License & provenance risk** — flags copyleft/GPL contamination and AI‑reproduced
   snippets that could attach unwanted license obligations to your codebase, and keeps a
   per‑repo provenance audit trail.

> CodeWard **surfaces risk for you (or your lawyer) to review.** It does not provide legal
> opinions and does not guarantee security.

## Why

- ~45% of AI‑generated code introduces a known security vulnerability (Veracode, 2026).
- AI‑assisted commits leak secrets at ~2× the human rate (3.2% vs 1.5%).
- ~19.7% of LLM‑recommended packages are hallucinated (USENIX '25); attackers register the
  invented names and wait for your AI to suggest them again.
- AI assistants can reproduce GPL‑licensed code near‑verbatim with no attribution — a latent,
  expensive legal risk almost no individual developer audits for.

The security vendors (Snyk, Socket, GitGuardian, Veracode, FOSSA) build enterprise suites.
CodeWard is the **two‑minute‑install safety net for the individual developer they ignore.**

## Status

✅ **Working MVP.** The local CLI runs Checks 1, 2, and 4a today (package
hallucination, secrets, dependency-license compatibility), plus an opt-in Check 3
(AI code smells). It outputs terminal / JSON / SARIF and ships a pre-commit hook
and GitHub Action.

See **[PLAN.md](./PLAN.md)** for the full strategy, market research, roadmap, and
pricing; **[docs/RESEARCH.md](./docs/RESEARCH.md)** for the feasibility and
competitive validation done while building; and **[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)**
for how it works.

## Quick start

```bash
pipx install codeward          # (or: pip install codeward)

codeward scan                  # scan staged changes (pre-commit style)
codeward scan --all            # scan the whole working tree
codeward scan --range main     # scan main...HEAD (CI)
codeward install-hook          # add a git pre-commit hook
codeward check-package easy-requests --ecosystem pypi   # vet a single name
```

On the free tier, your source code never leaves your machine. CodeWard has **no
runtime dependencies** — a supply-chain tool shouldn't itself be a supply-chain
risk.

### Example output

```text
  ✖ BLOCK [Packages] pypi package 'reqeusts-http-helper': does not exist
      requirements.txt:3  packages/nonexistent
      does not exist on the registry — likely a hallucinated package
      → Did you mean 'requests'? Remove it or confirm it's intentional.

  ✖ BLOCK [Secrets] Possible secret: AWS Access Key ID
      app.py:2  secrets/aws-access-key
      → Remove the secret, rotate it immediately, use an env var or secret manager.
```

### Use as a pre-commit hook

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/codeward/codeward
    rev: v0.1.0
    hooks:
      - id: codeward
```

### Use in GitHub Actions

See [`examples/github-action-usage.yml`](./examples/github-action-usage.yml).

## Configuration

All optional — `codeward scan` works with zero config. To customize, add
`.codeward.toml` (or a `[tool.codeward]` table in `pyproject.toml`). See
[`examples/codeward.toml`](./examples/codeward.toml).

## Development

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

## Author

Created and maintained by **[Tanush Singhal](https://github.com/aircmastercode)**.

If you use, fork, or build on CodeWard, please keep the copyright notice and a
link back to this repository. Stars and credit are appreciated. ⭐

## License

Licensed under the **MIT License** © 2026 Tanush Singhal — see [LICENSE](./LICENSE).

Under MIT, anyone reusing or redistributing CodeWard (or substantial parts of it)
**must keep the copyright and license notice**, which is how attribution is
legally preserved. CodeWard embeds **Gitleaks (MIT)** and **ScanCode Toolkit
(Apache‑2.0)** and deliberately avoids bundling AGPL‑licensed components.
