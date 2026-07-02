// CodeWard landing page — copy buttons + client-side package heuristic checker.
// The heuristics mirror the CLI's scoring (typosquat + known-hallucination +
// AI-name pattern). The real CLI additionally verifies existence live against
// PyPI/npm and checks age/downloads.

// ---- copy buttons ----
document.querySelectorAll(".copy").forEach((btn) => {
  btn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(btn.dataset.copy);
      const old = btn.textContent;
      btn.textContent = "Copied!";
      setTimeout(() => (btn.textContent = old), 1400);
    } catch { /* clipboard blocked; ignore */ }
  });
});

// ---- example chips ----
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.getElementById("pkg").value = chip.dataset.fill;
    document.getElementById("eco").value = chip.dataset.eco || "pypi";
    runCheck();
  });
});

// ---- seed data (small mirror of the bundled corpus) ----
const TOP = {
  pypi: ["requests","urllib3","numpy","pandas","scipy","flask","django","fastapi","sqlalchemy",
    "pydantic","httpx","aiohttp","boto3","click","rich","pyyaml","jinja2","cryptography","pytest",
    "beautifulsoup4","selenium","pillow","tensorflow","torch","transformers","openai","langchain","tqdm"],
  npm: ["react","react-dom","vue","angular","express","lodash","axios","next","webpack","vite","typescript",
    "eslint","jest","chalk","commander","dotenv","cors","jsonwebtoken","uuid","zod","tailwindcss","prisma",
    "mongoose","socket.io","three","redux","react-router-dom"],
};
const KNOWN_HALLUC = new Set([
  "easy-requests","flask-gpt-helper","fast-pandas","numpy-utils-ai","openai-helper","langchain-utils",
  "simple-http-client","pandas-ai-tools","quick-flask","gpt-tokenizer-py","smart-dataframe",
  "react-ai-utils","express-jwt-helper","axios-helper","vue-gpt-components","easy-axios","fast-express",
  "simple-mongoose","zod-helper-utils","redux-easy-toolkit","openai-node-helper","react-query-helper",
]);
const AI_PATTERN = /[-_](ai|gpt|llm|helper|helpers|utils|util|tools|toolkit|wrapper|client|sdk|easy|simple|fast|pro|plus)$|^(easy|simple|fast|auto|smart)[-_]/i;

function levenshtein(a, b) {
  const m = a.length, n = b.length;
  if (Math.abs(m - n) > 3) return 99;
  const dp = Array.from({ length: m + 1 }, (_, i) => [i, ...Array(n).fill(0)]);
  for (let j = 0; j <= n; j++) dp[0][j] = j;
  for (let i = 1; i <= m; i++)
    for (let j = 1; j <= n; j++)
      dp[i][j] = Math.min(dp[i-1][j]+1, dp[i][j-1]+1, dp[i-1][j-1] + (a[i-1]===b[j-1]?0:1));
  return dp[m][n];
}

function nearest(name, eco) {
  let best = null;
  for (const t of TOP[eco]) {
    if (t === name) return null;
    const d = levenshtein(name, t);
    if (d <= 2 && (!best || d < best.d)) best = { name: t, d };
  }
  return best;
}

// Optional live existence check (npm allows CORS; PyPI may not — fail gracefully).
async function existsLive(name, eco) {
  const url = eco === "npm"
    ? `https://registry.npmjs.org/${encodeURIComponent(name)}`
    : `https://pypi.org/pypi/${encodeURIComponent(name)}/json`;
  try {
    const res = await fetch(url, { method: "GET" });
    if (res.status === 404) return false;
    if (res.ok) return true;
    return null;
  } catch { return null; } // CORS/network — unknown
}

function analyze(name, eco) {
  const reasons = [];
  let verdict = "ok";
  const near = nearest(name, eco);
  if (KNOWN_HALLUC.has(name)) {
    verdict = "block";
    reasons.push("Matches a name LLMs are known to invent (CodeWard corpus).");
  }
  if (near) {
    reasons.push(`Suspiciously close to popular <b>${near.name}</b> (edit distance ${near.d}).`);
    if (verdict !== "block") verdict = "warn";
  }
  if (AI_PATTERN.test(name)) {
    reasons.push("Name matches a common AI-invented naming pattern.");
    if (verdict === "ok") verdict = "warn";
  }
  if (TOP[eco].includes(name)) {
    return { verdict: "ok", reasons: ["This is a well-known, widely-used package."] };
  }
  return { verdict, reasons };
}

async function runCheck() {
  const name = document.getElementById("pkg").value.trim().toLowerCase();
  const eco = document.getElementById("eco").value;
  const box = document.getElementById("result");
  if (!name) { box.hidden = true; return; }

  box.hidden = false;
  box.className = "result";
  box.innerHTML = "Checking…";

  const analysis = analyze(name, eco);
  const live = await existsLive(name, eco);

  let verdict = analysis.verdict;
  const reasons = [...analysis.reasons];
  if (live === false) {
    verdict = "block";
    reasons.unshift("Does <b>not exist</b> on the registry — likely hallucinated.");
  } else if (live === true && verdict !== "block") {
    reasons.push("Exists on the registry (live check).");
  }

  const labels = { block: ["✖ BLOCK","vb-block","block"], warn: ["▲ REVIEW","vb-warn","warn"], ok: ["✓ LOOKS FINE","vb-ok","ok"] };
  const [label, vbClass, cls] = labels[verdict];
  box.className = "result " + cls;
  box.innerHTML =
    `<span class="verdict-badge ${vbClass}">${label}</span>` +
    `<h4>${eco} · ${escapeHtml(name)}</h4>` +
    (reasons.length ? `<ul>${reasons.map((r) => `<li>${r}</li>`).join("")}</ul>` : "<p>No risk signals found.</p>") +
    (live === null ? `<p class="tiny">Live registry check unavailable in-browser; the CLI verifies existence directly.</p>` : "");
}

function escapeHtml(s) { return s.replace(/[&<>"]/g, (c) => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;" }[c])); }

document.getElementById("check-btn").addEventListener("click", runCheck);
document.getElementById("pkg").addEventListener("keydown", (e) => { if (e.key === "Enter") runCheck(); });

// waitlist form is a placeholder until wired to a real endpoint
const wl = document.querySelector(".waitlist");
if (wl) wl.addEventListener("submit", () => {
  document.getElementById("waitlist-note").textContent =
    "Thanks! (Wire this form to Tally/Formspree/ConvertKit to actually collect emails.)";
});
