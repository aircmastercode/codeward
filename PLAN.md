# CodeWard — Master Plan

> A safety net for AI‑generated code. One CLI + pre‑commit hook + GitHub Action that
> catches the four things AI coding assistants (Cursor, Copilot, Claude Code, Windsurf)
> specifically get wrong: **hallucinated packages, leaked secrets, AI‑specific security
> smells, and license/provenance contamination** — before they reach `main`.

_Last updated: 2026‑06‑20. This is a living document. Numbers cited are from 2025–2026
sources (see [References](#15-references)); re‑verify before quoting publicly._

---

## 1. The one‑line pitch

**"CodeWard catches the packages your AI just made up, the secrets it just leaked, the
auth checks it forgot, and the GPL code it silently copied — on every commit, for the
price of a coffee a month."**

This single product merges the two ideas that were on the table:

1. **The "vibe‑coding safety net"** — hallucinated/risky packages + leaked secrets +
   AI‑specific code smells.
2. **AI Code Provenance & License‑Risk Tracker** — snippet provenance + copyleft/license
   contamination detection.

They are **one product, not two businesses**: same buyer (an individual dev or small team
shipping AI‑generated code), same trigger event (a commit / PR), same distribution channel
(CLI → pre‑commit → GitHub Action → IDE extension), same data moat. Shipping them together
makes the product stickier and much harder for a single‑feature clone to displace.

---

## 2. Why now — the validated, growing pain

AI assistance is now the default way code gets written, and the failure modes are
measurable and accelerating.

### 2.1 Adoption is near‑total, trust is not
- ~84% of developers have adopted AI‑assisted "vibe coding"; only ~29% trust the output.
- Veracode's Spring 2026 testing: syntax‑correctness of AI code is now **95%+**, but the
  **security pass rate has been stuck at ~55% for two years** — i.e. **~45% of AI‑generated
  code introduces a known (OWASP/CWE) vulnerability** when no security guidance is given.
- Independent assessments put critical‑vuln rates even higher: one 2026 forensic report
  found **92% of AI‑generated codebases contained ≥1 critical vulnerability**, averaging
  **8.3 exploitable findings** each.

### 2.2 Secrets leak at 2× the human rate
- AI‑assisted commits expose secrets at **3.2%** vs **1.5%** for human‑only commits.
- Public GitHub saw a **34% YoY jump** in hardcoded credentials in 2025 (largest on record).
- 72–78% of AI‑built apps in some studies stored secrets in plaintext / committed `.env`.

### 2.3 AI‑attributed CVEs are surging
- Georgia Tech's **Vibe Security Radar**: CVEs attributable to AI coding tools grew from
  **6 (Jan 2026) → 15 (Feb) → 35 (Mar)** — a ~6× jump in two months — with **74 confirmed**
  to date and researchers estimating the **true count is 5–10× higher** (≈400–700 cases),
  because most AI tools leave no commit metadata.

### 2.4 Slopsquatting / hallucinated packages
- USENIX Security '25 ("We Have a Package for You!"): across **576,000 code samples / 16
  models**, **19.7%** of recommended packages were hallucinated — **205,474 unique** fake
  names. Open‑source models ~21.7%, commercial ~5.2%.
- Hallucinations are **repeatable** (58% recur across runs; 43% every time) → an
  attacker‑exploitable, **model‑agnostic** attack surface. 38% are conflations of two real
  packages, 13% typos, ~51% pure fabrications.
- A **2026 replication** ("The Range Shrinks, the Threat Remains") on frontier models
  (Claude Sonnet/Haiku 4.x, GPT‑5.4‑mini, Gemini 2.5 Pro, DeepSeek V3.2) found rates
  compressed to **4.62%–6.10%** — lower, but **not retired**: 5 models invented **127
  identical** package names, **53 of which remain registrable by an attacker** today.
  Hallucinated dependencies appeared in **34% of AI‑generated Node.js projects** in one audit.

### 2.5 License / provenance contamination (the under‑served, defensible half)
- AI assistants were trained on huge volumes of public code (GPL, AGPL, MIT, Apache…),
  **without preserving attribution**, and emit no SPDX header telling you whether an output
  is novel or a near‑verbatim reproduction of a specific file.
- Reported real‑world cost: a Fortune‑500 dev scaffolded a payments module with Copilot;
  3 months later legal found **40 lines were near‑verbatim GPL** → a **six‑figure rewrite**.
- **Doe v. GitHub** (filed 2022) is still live: copyright + DMCA §1202(b) claims were
  dismissed (output not "identical"), but **breach of open‑source license** and **breach of
  contract** claims **survive**, and a §1202(b) **interlocutory appeal is before the 9th
  Circuit** (No. 24‑7700) as of mid‑2026. The legal question — does "substantially similar"
  count, or only "identical"? — is **unsettled**.
- EU pressure: a December 9, 2026 deadline is pushing teams to audit AI code provenance.
- **Almost no individual developer audits for this.** It's invisible until the worst
  possible moment: a due‑diligence call before acquisition, an enterprise customer's legal
  review, or a funding round. That is exactly the kind of latent risk people pay a small
  recurring fee to make quietly disappear.

**Net:** the pain is real, quantified, growing, and hits nearly every dev using AI tools —
which by 2026 is most of them. The indie/small‑team segment is **under‑served**: incumbents
(Snyk, Socket, GitGuardian, Veracode, FOSSA, Black Duck) sell enterprise suites priced for
companies, not a $9–19/mo tool a solo dev installs in two minutes.

---

## 3. Target user & positioning

**Primary:** individual developers and 2–10 person teams who ship AI‑generated code and
live on GitHub / HN / Reddit (r/programming) / X. Indie hackers, solo SaaS founders,
agencies, and "vibe coders" preparing to take something to production, a customer, or a raise.

**Job to be done:** "Tell me, on every commit, whether my AI assistant just put something
dangerous, fake, or legally radioactive into my repo — without me having to think about it."

**Positioning vs. incumbents:** CodeWard is **not** an enterprise SCA/SAST platform. It is
the **two‑minute‑install safety net for the solo dev the big vendors ignore.** It does one
job — catch what *AI specifically* gets wrong — cheaply, locally, and with near‑zero config.

**Critical framing (keep us out of trouble):** CodeWard **surfaces risk for a human (or
lawyer) to review.** It does not give legal opinions and does not claim to guarantee
security. This is both legally safer (no unauthorized‑practice‑of‑law exposure) and more
honest — contamination genuinely depends on whether an output reproduces identifiable
fragments, which is not always clear‑cut.

---

## 4. The product — four checks, one run

Running `codeward scan` (locally, on commit, or in CI) produces one prioritized report
across four checks:

### Check 1 — Hallucinated / risky packages (slopsquatting guard)
For every **newly added** dependency (diff‑aware), score it:
- **Existence:** does it resolve on the real registry (PyPI/npm/crates/Go/etc.)? A name in
  code that doesn't exist on the registry = likely hallucination → **block**.
- **Age & reputation:** first‑publish date, total downloads, version count, maintainer
  history. Newly published + near a popular name + low downloads = high risk.
- **Confusion/typo patterns:** Levenshtein ≤2 to a top‑N package, homoglyphs,
  keyboard‑adjacency, and conflation patterns (the documented hallucination signatures).
- **Known‑hallucination match:** check against **our curated corpus** of names that LLMs
  are observed to invent (the moat — see §6).

Registry signals are cheaply available: `GET pypi.org/pypi/<pkg>/json`,
`GET registry.npmjs.org/<pkg>`, download stats endpoints. Scoring follows the
well‑documented weighted model (edit distance, recency, download ratio, author mismatch).

### Check 2 — Leaked secrets
**Wrap a proven OSS scanner — do not build detection from scratch.**
- **Engine: Gitleaks (MIT license).** MIT is commercial‑friendly and safe to embed/redistribute.
  Fast, regex+entropy, native pre‑commit & SARIF, huge ruleset. (TruffleHog is more powerful
  with live verification but is **AGPL‑3.0** → avoid bundling it into a proprietary product;
  offer it only as an optional, user‑invoked external integration if at all.)
- Scan the diff on commit and full history on first run; entropy + provider rules; suppress
  false positives via inline allowlist. Optionally offer opt‑in live‑validation later.

### Check 3 — AI‑specific code smells (LLM‑as‑judge)
The differentiated review layer. A focused LLM pass over **changed hunks only** that flags
the "almost‑but‑not‑quite‑right" patterns researchers keep describing — and that pure SAST
misses because they're about *intent*, not syntax:
- missing error handling on generated functions / silent‑failure (`except: pass`) patterns;
- auth / access‑control gaps and broken business logic (the #1 critical class in agentic‑codegen studies);
- input‑validation / injection gaps (XSS, SQLi, log injection — where models score worst);
- over‑engineered / duplicated abstractions (code duplication is up ~48%, refactoring down ~60%).
- **Cost control:** only changed hunks, cheap/distilled model by default, deterministic
  pre‑filters (regex/AST) before the LLM, aggressive caching by hunk hash. This keeps the
  per‑scan cost near zero and protects margins (see §11).

### Check 4 — License & provenance risk (the defensible half)
- **Dependency license compatibility:** resolve every dependency's SPDX license and evaluate
  it against the project's declared license using a **maintained compatibility ruleset**
  (e.g. "AGPL/GPL pulled into a proprietary/MIT project" → flag). Powered by
  **ScanCode Toolkit** (Apache‑2.0, the gold‑standard OSS detection engine) for license/SPDX
  detection.
- **Snippet provenance:** embed changed functions/snippets and do approximate‑nearest‑neighbor
  similarity search against a corpus of public code with known licenses. A high‑similarity
  hit against a copyleft‑licensed source = "this may be a reproduction; review." Built on
  permissively/known‑licensed corpora (e.g. BigCode **The Stack v2** carries SPDX provenance
  per file; combined with our own curated index) and a clone‑detection pipeline
  (CodeBERT/code embeddings + FAISS, à la the published DB‑SSCD / CloneHunter approaches).
- **Provenance history per repo:** record when each dependency/snippet was introduced, by
  which tool, and whether it was flagged or cleared → an **exportable provenance report**.
  This audit trail is genuinely valuable at exit/funding/enterprise‑procurement time, and a
  competitor starting today has **zero history** for your existing customers (a real
  switching cost, not a feature).

**Output:** a single ranked list (block / warn / info), SARIF for CI, a clean terminal
summary, and — on paid tiers — a shareable web report + the provenance export.

---

## 5. Competitive landscape & the gap

| Player | What they do | Why they don't serve our user |
| --- | --- | --- |
| **Socket.dev** | Best‑in‑class malicious/typosquat package detection; raised $65M+. | Dependency‑supply‑chain only (no secrets/SAST/license‑provenance review); priced & sold to orgs (~$19–50/dev/mo, enterprise focus). |
| **Snyk** | Broad SCA + SAST + container + IaC; CVE database. | Reactive (known CVEs); enterprise platform; overwhelming for a solo dev; doesn't do AI‑smell or provenance review. |
| **GitGuardian / Gitleaks / TruffleHog** | Secret scanning. | Single‑purpose; Gitleaks/TruffleHog are the *engines* we wrap, not the product. |
| **Veracode / Black Duck / FOSSA** | Enterprise SAST / license compliance. | Heavy, expensive, legal/security‑team buyers; not a 2‑minute solo install. |
| **ScanCode / FOSSology / ORT** | OSS license detection engines. | Toolkits, not products; "policy UX is not the product." We build the product layer on top. |

**The gap CodeWard fills:** nobody packages **all four AI‑specific checks** into a single,
cheap, two‑minute‑install tool aimed at the **individual developer**, with a **provenance/
license** angle that the security vendors largely ignore. The combination is the wedge.

**Why this beats a "thin AI wrapper":** ~90% of thin wrappers fail (25–35% margins) because
the model commoditizes the value. CodeWard's moat is **not** "we call an LLM" — it's the
accumulated, curated data assets in §6.

---

## 6. The moat — why it's hard to copy even after someone sees it

"Impossible to copy" doesn't exist in software. What *does* exist is a moat that takes time
to build **even after a competitor sees exactly what you did**. CodeWard has four compounding
data assets:

1. **Curated hallucinated‑package corpus + live registry monitoring.** We continuously run
   prompts across models, capture invented names, cross‑check registries, and track which
   hallucinated names get *registered by attackers* (slopsquats) over time. This dataset
   compounds and is the thing that makes Check 1 better than a weekend clone.
2. **AI‑specific vulnerability heuristics.** A growing, curated library of the
   "almost‑right" failure patterns, tuned against real flagged/cleared outcomes — not a
   generic prompt.
3. **License‑compatibility ruleset + provenance corpus + similarity index.** A maintained,
   finite‑but‑deep domain (SPDX compatibility) plus a curated, deduplicated, license‑tagged
   code index. Curatorial work that compounds over months.
4. **Per‑customer provenance history.** Every customer accrues an audit trail we hold and
   they increasingly depend on. New entrants start at zero history → switching cost.

Plus: **accuracy = trust = reputation.** Like a security vendor, the first mover who gets it
right and stays low‑noise earns a reputation moat; devs don't casually switch a flagging tool
they trust.

**Insulated from "the model just gets better."** Better models *reduce* hallucination
slightly but **don't eliminate** secrets, auth gaps, or license contamination — and as more
of the codebase becomes AI‑authored, provenance risk **grows**. Model improvement does not
erode our value; it expands the surface we cover.

---

## 7. Technical architecture & stack

```
                 ┌─────────────────────────────────────────────┐
 dev machine ──▶ │  codeward CLI  (single static binary)        │
 pre-commit  ──▶ │  ├─ diff parser (changed deps + hunks)       │
 GitHub Action ─▶│  ├─ Check 1: package risk (registry APIs)    │
                 │  ├─ Check 2: secrets  (embedded Gitleaks)    │
                 │  ├─ Check 3: AI smells (LLM-as-judge, cached) │
                 │  ├─ Check 4: license/provenance (ScanCode +  │
                 │  │            embeddings + ANN similarity)    │
                 │  └─ reporter (terminal / SARIF / JSON)        │
                 └───────────────┬─────────────────────────────┘
                                 │  (paid tiers, opt-in)
                 ┌───────────────▼─────────────────────────────┐
                 │  CodeWard Cloud (API)                        │
                 │  ├─ hallucinated-pkg corpus + registry watch │
                 │  ├─ license/provenance similarity service    │
                 │  ├─ LLM review proxy (cached, rate-limited)  │
                 │  ├─ per-repo provenance history (Postgres)   │
                 │  └─ web dashboard + report export            │
                 └─────────────────────────────────────────────┘
```

**Recommended stack (bias toward fast, cheap, single‑binary distribution):**
- **CLI core:** **Go** or **Rust** → single static binary, trivial install via Homebrew /
  `curl` / GitHub releases, fast cold start (matters for pre‑commit). Gitleaks is Go, which
  argues for **Go** so we can embed/vendor it directly.
- **ML/provenance service:** **Python** (your data/ML strength) — embeddings (CodeBERT or a
  code‑embedding model), **FAISS** for ANN, ScanCode Toolkit for license detection. Run as a
  cloud service; keep heavy compute off the dev machine.
- **LLM layer:** small/distilled model via API for Check 3; deterministic pre‑filters +
  per‑hunk caching to keep cost ~$0. Allow **bring‑your‑own‑key** for power users.
- **Cloud API:** Python (FastAPI) or Go; **Postgres** (provenance history + corpus metadata);
  object storage for reports; a vector store (FAISS/pgvector/Qdrant) for the similarity index.
- **Billing/licensing:** Lemon Squeezy or Stripe + a license‑key service (Keygen.sh) to gate
  paid CLI features; GitHub Marketplace webhooks for the Action.
- **Distribution:** Homebrew tap, `pipx`/`npx` shim, `pre-commit` hook, GitHub Action,
  later VS Code/Cursor extension.

**Privacy stance (a selling point):** the **free local CLI never uploads source code** —
all four checks can run locally (registry lookups + embedded Gitleaks + local rules + BYO‑key
LLM). Cloud features are strictly opt‑in. "Your code never leaves your machine on the free
tier" is a trust differentiator worth advertising.

---

## 8. MVP spec — what ships first

**MVP = the free local CLI. Goal: validate that devs actually install and keep it.**

Ship order inside the MVP (each is independently demoable on HN/PH):
1. **Check 1 (package hallucination)** — highest "wow," cheapest to build, best headline
   ("catches the packages your AI made up"). Python + npm first. **Ship this in week 1–2.**
2. **Check 2 (secrets)** — embed Gitleaks; near‑free to add. Week 2.
3. **Pre‑commit hook + GitHub Action** wrappers + SARIF output. Week 3.
4. **Check 4a (dependency license compatibility)** via ScanCode — the cheap, deterministic
   half of provenance. Week 4–5.
5. **Check 3 (AI smells, BYO‑key)** — opt‑in LLM review of changed hunks. Week 5–6.

**Explicitly deferred to post‑validation (paid/cloud):** snippet‑level provenance similarity
(Check 4b), hosted LLM review, dashboard, provenance history/export, team features.

**MVP acceptance bar:** `brew install codeward && codeward scan` runs in <5s on a typical
repo, zero config, low false‑positive rate on Check 1/2, clear actionable output.

---

## 9. Build roadmap

| Phase | Weeks | Deliverable | Success signal |
| --- | --- | --- | --- |
| **0. Validate** | 0–1 | Landing page + "catches the packages your AI made up" demo GIF; waitlist. | 200+ waitlist / strong HN/Reddit comments before heavy build. |
| **1. Free CLI MVP** | 1–6 | Checks 1, 2, 4a + pre‑commit + GitHub Action + SARIF; Homebrew. | 500+ installs, GitHub stars, real bug reports. |
| **2. AI review** | 6–9 | Check 3 (BYO‑key) + curated AI‑smell heuristics v1; begin hallucination‑corpus pipeline. | Devs report it caught real issues; corpus growing. |
| **3. Cloud + paid** | 9–16 | Hosted LLM review, web report, provenance history, team dashboard; Stripe/Marketplace billing. | First paying customers; >$0 MRR. |
| **4. Provenance moat** | 16–24 | Snippet provenance similarity + exportable provenance report (paid add‑on). | Reports sold for raises/diligence; retention. |
| **5. IDE** | 24+ | VS Code / Cursor extension (inline, real‑time). | Daily‑active usage, lower churn. |

Realistic solo target: a **$3–10K/month** business within 12–24 months with relentless
developer‑channel marketing — not a guaranteed hit (70% of micro‑SaaS earn <$1K MRR; median
profitable ≈ $4.2K MRR). The unfair advantage: we can **validate cheaply** (ship the free CLI
in weeks, see if devs install it) before building the paid layer.

---

## 10. Go‑to‑market

- **Free CLI = the wedge.** Open‑source the core (or at least the CLI) for GitHub presence,
  stars, and word of mouth. This audience installs CLIs and shares them.
- **Launch copy writes itself:** *"I built a tool that catches the packages your AI assistant
  just made up."* Launch on **Product Hunt + Hacker News (Show HN)**, then r/programming,
  r/devops, X, and dev.to. Lead with a 15‑second terminal GIF of a blocked hallucinated
  package.
- **Content/SEO moat:** publish the hallucinated‑package data ("this week's most‑invented
  npm packages"), license‑risk explainers, and a public "Am I shipping fake packages?" web
  checker. Each is link‑bait that compounds.
- **Distribution surfaces:** Homebrew, `pre-commit` registry, **GitHub Marketplace** (150M+
  users), pipx/npx. Each is a discovery channel.
- **Bottom‑up to teams:** solo devs adopt the free CLI → invite teammates → upgrade for CI +
  dashboard + provenance reports.

---

## 11. Pricing & unit economics

**Tiers:**
- **Free (local CLI):** all four checks runnable locally, BYO LLM key, pre‑commit + Action.
  Source never leaves the machine. Drives adoption.
- **Pro — $12/mo (or $9 founder price):** hosted LLM review (no key needed), web reports,
  CI integration, historical trend reports, larger registry/similarity quotas.
- **Team — $19/user/mo:** team dashboard, shared policies, provenance history, SSO later.
- **High‑margin add‑on:** **one‑off "Provenance & License Risk Report"** (e.g. $99–$499) for
  indie founders prepping a raise, sale, or enterprise‑customer legal review. Pure‑margin
  artifact that uses assets we already maintain.

**Cost discipline (protect margins, avoid the wrapper trap):**
- Check 1/2/4a are essentially free (registry API calls + local engines).
- Check 3 is the only variable cost; controlled by changed‑hunks‑only scanning, deterministic
  pre‑filters, a cheap model, per‑hunk caching, and BYO‑key on free tier.
- Target infra at small scale: **~$85–200/month** (cloud API + DB + embeddings/similarity +
  cron monitors), well within solo‑run economics. Dev tools commonly run ~75%+ gross margin;
  the goal is to stay there by keeping LLM spend bounded.

---

## 12. Key risks & mitigations

| Risk | Mitigation |
| --- | --- |
| **False positives erode trust** (fatal for a flagging tool). | Conservative defaults; "block vs warn vs info" tiers; easy inline allowlist; tune Check 1/2 hard before launch; measure FP rate as a top metric. |
| **Big vendor adds the same feature** (Socket already well‑placed for hallucinations). | Win on *combination* (4 checks) + *segment* (solo/indie) + *price* + *license‑provenance* angle they ignore; build the data moat fast. |
| **LLM cost balloons / margin collapse** ("thin wrapper" failure mode). | Changed‑hunks‑only, caching, cheap model, BYO‑key, deterministic pre‑filters; never make Check 3 the only value. |
| **Legal exposure on license claims** (UPL). | Position strictly as "surface risk for human/lawyer review"; never assert legal conclusions; clear disclaimers. |
| **AGPL contamination in our own stack.** | Use **MIT Gitleaks** + **Apache‑2.0 ScanCode**; do **not** bundle AGPL TruffleHog into the proprietary product. |
| **Provenance corpus licensing / takedowns.** | Use corpora with clear provenance (The Stack v2 SPDX + honor opt‑outs) and our own permissively‑sourced index; store hashes/embeddings, not redistributed source. |
| **Most micro‑SaaS earn <$1K MRR.** | Validate before building the paid layer; the free CLI is a cheap probe; market relentlessly on dev channels. |

---

## 13. What makes this defensible *and* low‑risk (the user's two constraints)

- **Low‑risk:** built from proven OSS building blocks (registry APIs, MIT Gitleaks, Apache
  ScanCode, public embedding/ANN libraries) rather than inventing detection from scratch →
  cheap to build, cheap to run, cheap to validate.
- **Hard to copy:** the value is in **accumulated data** (hallucination corpus, registry
  monitoring, AI‑smell heuristics, license/provenance index, per‑customer provenance history)
  and **earned trust**, not in any single feature a competitor can re‑implement in a weekend.
- **Future‑proof:** better AI models *increase* the provenance/security surface rather than
  eliminating it.

---

## 14. Immediate next steps

1. **Lock the name/brand.** Working name **CodeWard** (`codeward` is free on npm + PyPI).
   Grab `codeward.dev`, GitHub org, npm/PyPI placeholders, X/HN handles. (Swap easily if you
   prefer another — it's a folder rename today.)
2. **Stand up the validation landing page** with the headline demo GIF + waitlist.
3. **Build Check 1 (package hallucination, Python+npm)** as the first shippable artifact.
4. **Wrap Gitleaks (Check 2)** and add the pre‑commit + GitHub Action.
5. **Show HN / Product Hunt** the free CLI; measure installs + FP rate; then build paid/cloud.

---

## 15. References

Stats and claims above are drawn from 2025–2026 public sources, including:
- USENIX Security '25 — "We Have a Package for You! A Comprehensive Analysis of Package
  Hallucinations by Code‑Generating LLMs" (576k samples, 16 models, 19.7% hallucination).
- "The Range Shrinks, the Threat Remains" (2026 frontier‑model replication; 4.62–6.10%; 127
  shared hallucinated names, 53 still registrable).
- Cloud Security Alliance / Lab Space research notes on AI‑generated‑code vulnerability debt,
  credential sprawl, and the AI‑attributed CVE surge (6→15→35 CVEs Jan–Mar 2026; 5–10× est.).
- Veracode "Spring 2026 GenAI Code Security Update" (95% syntax vs ~55% security pass rate).
- Sherlock Forensics "2026 AI Code Security Report" (92% critical, 8.3 findings, 34% Node
  projects with hallucinated deps, 78% plaintext secrets).
- Georgia Tech Vibe Security Radar (AI‑attributed CVE tracking).
- Doe v. GitHub / 9th Cir. No. 24‑7700 case trackers (Doe v. GitHub, DMCA §1202(b) appeal).
- BuildMVPFast / OpenChain / trustyourwebsite analyses of AI‑code license contamination.
- Tooling: Gitleaks (MIT), TruffleHog (AGPL‑3.0), ScanCode Toolkit (Apache‑2.0), BigCode
  "The Stack" v1/v2 (SPDX provenance, "Am I in The Stack"), Socket.dev, Snyk, FOSSA.
- Registry/typosquat methodology: PyPI JSON API, npm registry API, Levenshtein + recency +
  download‑ratio scoring; SpellBound (USENIX '20); ecosyste.ms.
- Micro‑SaaS economics: indie devtools roundups (70% <$1K MRR; median profitable ≈$4.2K MRR;
  CLI time‑to‑MVP 1–2 weeks; ~75%+ gross margins; ~$85–200/mo infra at small scale).

_Figures are point‑in‑time and should be re‑verified before public use._
