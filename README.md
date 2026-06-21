# CodeWard

**A safety net for AI‑generated code.**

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

🚧 Early planning / pre‑MVP. See **[PLAN.md](./PLAN.md)** for the full strategy, market
research, MVP spec, architecture, roadmap, pricing, and references.

## Planned quick start (MVP)

```bash
brew install codeward      # or: pipx install codeward
codeward scan              # scan the current diff
codeward install-hook      # add the pre-commit hook
```

On the free tier, your source code never leaves your machine.

## License

TBD. Note: CodeWard intends to embed **Gitleaks (MIT)** and **ScanCode Toolkit (Apache‑2.0)**;
it deliberately avoids bundling AGPL‑licensed components into the proprietary product.
