# CodeWard Architecture (MVP)

The MVP is a dependency-free Python package distributed as a CLI. It is
intentionally small, fast, and offline-capable (the only network calls are
public registry lookups, which are cached).

## Why Python (and not Go yet)

PLAN.md §7 recommends Go for a single static binary and to embed Gitleaks. For
the **validation MVP** we chose Python because:

- The headline check (package hallucination) is pure HTTP + string logic.
- Python is the language of the planned ML/cloud layer (embeddings, FAISS,
  ScanCode) — one language for the solo maintainer.
- `pipx install codeward` is already in the plan as a distribution path.
- Cold start (~50–90 ms) is acceptable for pre-commit.

Gitleaks is **wrapped as an external binary** when present (not embedded), with
an original built-in fallback scanner so the tool works with zero extra installs.
The hot path can be ported to Go later without changing the UX. This decision is
reversible and documented here on purpose.

## Module map (`src/codeward/`)

```
cli.py            argparse entrypoint: scan / install-hook / check-package
scanner.py        orchestrates the four checks into one ScanReport
config.py         optional .codeward.toml / [tool.codeward] loader (sane defaults)
models.py         Severity, Check, Finding, ScanReport
gitutil.py        git diff parsing -> added lines / hunks (diff-aware scanning)
parsers.py        manifest parsers (requirements.txt, pyproject, Pipfile, package.json)
depcollect.py     shared "newly-added dependencies" collection (Checks 1 & 4a)
registry.py       PyPI/npm clients + on-disk JSON cache (stdlib urllib)
scoring.py        Levenshtein + typosquat + reputation -> Severity (explainable)
licenses_data.py  SPDX categorization + compatibility policy
checks/
  packages.py     Check 1 — hallucinated / risky packages
  secrets.py      Check 2 — secrets (gitleaks wrapper + built-in fallback)
  licenses.py     Check 4a — dependency license compatibility
  smells.py       Check 3 — AI smells (deterministic heuristics + optional LLM)
reporters/
  terminal.py     human output (color, severity-grouped)
  json_report.py  machine-readable JSON
  sarif.py        SARIF 2.1.0 for GitHub code scanning / CI
data/
  top_pypi.txt / top_npm.txt   typosquat targets
  known_hallucinations.txt     seed corpus of LLM-invented names
```

## Data flow

```
codeward scan --staged
  └─ scanner.scan()
       ├─ gitutil.diff()                  -> added lines per file (or full tree)
       ├─ Check1 packages.run()           -> registry.fetch() (threaded, cached) -> scoring
       ├─ Check2 secrets.run()            -> gitleaks | builtin over added lines
       ├─ Check4a licenses.run()          -> registry.fetch() -> licenses_data policy
       ├─ Check3 smells.run() [opt-in]    -> heuristics (+ LLM if key set)
       └─ reporters.render()              -> terminal | json | sarif
  exit 1 if max severity >= fail_on (default: block)
```

## Design invariants

- **Diff-aware by default.** Only newly-added deps/lines are scored, so the tool
  is fast and quiet on legacy code.
- **A network failure is never a BLOCK.** Unverifiable packages are INFO.
- **False positives are the enemy.** Conservative regexes, placeholder filtering,
  "unknown license ≠ violation", easy allowlists.
- **No runtime dependencies.** A supply-chain tool must not be a supply-chain risk.
- **Risk surfacing, not legal/security guarantees.** Especially for licenses.
