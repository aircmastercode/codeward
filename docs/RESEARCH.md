# CodeWard — Feasibility & Competitive Validation

_Companion to [PLAN.md](../PLAN.md). This document records what was independently
verified while building the MVP (2026-06-21), what's genuinely novel, and where
the strategy had to be sharpened by reality. Re-verify figures before public use._

---

## 1. Is it practically possible? (verified, not assumed)

Every load-bearing technical assumption was checked against live systems:

| Assumption | Verification | Result |
| --- | --- | --- |
| Real packages resolve on the registry | `GET pypi.org/pypi/requests/json` | **200 OK** |
| Hallucinated packages 404 | `GET pypi.org/pypi/<fake>/json` | **404** |
| Same for npm | `GET registry.npmjs.org/express` vs fake | **200 / 404** |
| Age/reputation signals are available | PyPI JSON exposes `releases` (163 for `requests`), classifiers (license), `project_urls`; npm `time.created` + `dist-tags` | **Yes** |
| Download stats are free | `api.npmjs.org/downloads/point/last-month/express` → 439M | **Yes** |
| `codeward` name is free | PyPI **404**, npm **404** | **Available** |

**Conclusion:** Check 1 (package hallucination) and Check 4a (license
compatibility) are buildable from free, public, unauthenticated endpoints. The
MVP in this repo proves it end-to-end: a staged scan flags a nonexistent
package, a known-hallucination corpus hit, an AWS key, and an AGPL-into-MIT
license conflict in **~30 ms** (warm cache).

---

## 2. Does it solve a real pain?

Yes — and the pain is growing (full citations in PLAN.md §2). The short version:

- AI now writes most code, but ~45% of AI-generated code carries a known
  vuln (Veracode), secrets leak at ~2× the human rate, and ~5–20% of
  AI-recommended packages are hallucinated (USENIX '25; 2026 replication).
- Attackers register the invented names ("slopsquatting") and wait for the next
  AI to suggest them.
- License/provenance contamination is a latent, six-figure risk almost no
  individual developer audits for.

The buyer (indie dev / small team) feels all four at the same trigger: a commit.

---

## 3. Does anything already do this? (the honest competitive picture)

**Yes for the headline feature — and that's the most important finding.** Since
the plan was written, a cluster of single-purpose hallucinated-package checkers
has appeared:

| Tool | Scope | Notes |
| --- | --- | --- |
| **Socket.dev** (`socket-cli`) | Supply-chain SCA, typosquat/malware, install gating | Best-funded; org-priced; **no** secrets/license-provenance/AI-smell review. Has an MCP server for AI assistants. |
| **0xToxSec/slopcheck** | Hallucinated pkgs across PyPI/npm/crates/Go/RubyGems/Maven | Closest to our **Check 1 alone** — existence, age, downloads, AI-name patterns, typosquats, `--fix`. New, small. |
| **mattschaller/slopcheck** | Hallucinated npm names in **docs/config** | Scans markdown/READMEs, not manifests. ~8★. |
| **slop-scan / slopgate / dep-hallucinator** | Hallucination existence checks / CI gates | Single-purpose. |
| **GitGuardian / Gitleaks / TruffleHog** | Secrets only | Gitleaks (MIT) is the *engine* CodeWard wraps. |
| **ScanCode / FOSSA / Black Duck** | License compliance | Toolkits or enterprise suites; not a 2-min indie install. |

### What this changes about the strategy
**Check 1 is commoditizing.** Multiple free OSS tools now do "does this package
exist." Shipping *only* Check 1 would be a weekend clone with no moat. The
validated wedge is therefore **not** any single check — it is:

1. **The 4-in-1 combination** (packages + secrets + license + AI-smell) in one
   `codeward scan`, one config, one report (SARIF/JSON/terminal). No competitor
   bundles all four for the individual dev.
2. **The under-served halves** the security vendors ignore: **license/provenance
   risk** and **intent-level AI-smell review**.
3. **Per-repo provenance history** (paid/cloud) — an accruing audit trail a
   day-one competitor cannot retroactively have.
4. **Trust/low-false-positive reputation** + **distribution** (Homebrew,
   pre-commit, GitHub Marketplace, pipx).

This is exactly the moat argument in PLAN.md §6, now reinforced by evidence that
the easy half is already being cloned.

---

## 4. How people react to these tools (and how we win love)

Signals from the existing tools and their framing:

- Developers clearly **want** slopsquatting protection — multiple tools sprang
  up in months, and Socket built an MCP server so AI assistants check packages
  inline. Demand is validated.
- The recurring complaint about security tooling is **noise** (false positives)
  and **friction** (heavy setup, enterprise pricing). slopcheck explicitly
  positions itself as the *fast, narrow* alternative to "evaluate packages that
  already exist."

**So CodeWard wins love by:**
- **Near-zero false positives** as the #1 product metric (conservative
  block/warn/info tiers, easy inline allowlist, placeholder filtering in
  secrets, "unknown ≠ hallucinated" handling).
- **Two-minute install, zero config**, runs in `<5 s`, **no runtime
  dependencies** (a supply-chain tool that isn't itself a supply-chain risk).
- **Privacy:** the free local CLI never uploads source code.
- **Actionable output:** every finding says *why* and *what to do* (e.g. "did you
  mean `requests`?").

---

## 5. What's genuinely unique here

- **Only tool combining all four AI-specific checks** for the solo/indie segment.
- **License/provenance angle** that package-checkers and secret-scanners skip
  entirely.
- **Diff-aware by default** — scores only what the AI *just added*, which keeps
  it fast and quiet on existing code.
- **Curated known-hallucination corpus** seeded from the research literature,
  designed to grow via model-probing (the compounding data moat).

---

## 6. Risks surfaced during the build

- **Check 1 alone is not defensible** (see §3) → never market CodeWard as a
  hallucination checker; market the safety net.
- **Registry rate limits / outages** → on-disk cache + "unverified ≠ block"
  handling already implemented so a network blip never produces a false BLOCK.
- **License calls are nuanced** → CodeWard surfaces risk for human/legal review,
  never asserts legal conclusions (UPL safety).
- **AGPL contamination in our own stack** → wrap **MIT Gitleaks**; the built-in
  fallback scanner is original code; no AGPL TruffleHog bundled.

---

## 7. Verdict

Practically possible: **yes (verified)**. Solves real, growing pain: **yes**.
Unique: **yes, as a combination** — the individual headline check is already
being cloned, which makes the integrated product and the provenance/license moat
the thing to build and defend. The MVP in this repo is the cheap probe PLAN.md
calls for: ship it, measure installs and false-positive rate, then build the
paid/cloud layer.
