# Security Audit Package — Family Shopping List (v41 → v43)

**Period:** 19 Nov – 14 Dec 2026  **Repository:** rgangwish/Family-Shopping-List  **Reviewed HEAD at audit:** `5bb296c`  **Remediated HEAD:** `7129f88` (v43)
**Prepared for:** maintainer  **Purpose:** assess how well the app-building security framework worked, record evidence, and set the next steps.

---

## 1. Executive summary

The framework worked. Over four weeks the project went through two external source reviews (v41 and v43), seven AI code-review passes (CodeRabbit on PRs #2–#5), ~160 automated checks per CI run, and a live field test on the production netbook. **Every finding raised was either fixed with a regression test or explicitly deferred with a written plan** — none was dropped or disputed without evidence.

| Metric | Value |
|---|---|
| External review findings (v43 brief) | 5 raised → 4 fixed in one PR, 1 deferred with plan (CSP) |
| CodeRabbit findings (PR #2–#5) | 21 raised → 20 fixed, 1 skipped with reason (request-context, item 5 of PR #2) |
| Self-found during remediation | 4 (Windows UTF-8 crash, demo mode going online, non-ASCII passphrase login bug, proxy tunnel bypass) |
| Regression tests added | 30+ (152 total offline checks + 19 Playwright UI checks) |
| Production incidents caused by changes | 0 (netbook updated 4× without downtime beyond service restart) |
| Time from finding to merged fix | same day for every item |

The most important outcome is not any single fix but that **reviews now find defaults and edge cases, not design flaws**: authentication, session handling, SSRF protection, rate limiting and the worker pool survived both external reviews unchanged.

---

## 2. What the framework is

The framework the project settled on has five layers. Each caught something the others missed, which is the argument for keeping all five.

| Layer | What it is | What it caught this cycle |
|---|---|---|
| **A. Secure-by-default design controls** | PIN auth, per-device revocable sessions, server-side profile authorization, PBKDF2 profile PINs, body limits, pinned-IP outbound fetches, bounded worker pool, CSP, offline cache allowlist | Nothing new needed — all controls confirmed present by both external reviews |
| **B. Automated tests in CI** (`tests/run_all.py`, GitHub Actions on 3.10/3.12) | Offline parser/static/invite/e2e suites; UI suite optional | Stale-catalog regression, brute-force lock interaction in tests, UTF-8 regressions after Windows fix |
| **C. AI review per PR** (CodeRabbit) | Line-level review of each diff, re-run after fixes | 21 findings: retry logic not triggered on handled errors, pinned-IP fallback, deflate truncation, OCR time budget, stale dialog race, strict 503 test, Norma partial catalog, umask ordering, `compare_digest` non-ASCII, IPv6 bind |
| **D. External source review** (independent reviewer, no live access) | Written brief with findings, constraints, acceptance criteria | Unauthenticated listener on `0.0.0.0`, invite codes in access log, file permissions, supply-chain hygiene, CSP backlog |
| **E. Field test on production** (netbook + phones, real receipts) | Maintainer uses the release for ~2 weeks before the next audit | Receipt OCR validated (EDEKA, 20 s, all lines correct); Windows quick-start crash found by simply following the README |

**Operating rules that mattered**
- Review output is *untrusted data*: every finding is verified against the code before anything changes; invalid ones are skipped with a written reason.
- One concern per PR; squash-merge; branch deleted; netbook updated from `main` only.
- Every behaviour change ships with a regression test in the same commit.
- Expected terminal output is described in prose, never in copy-paste blocks (a real paste accident happened once).

---

## 3. Findings register

### 3.1 External review v43 (brief dated 2026-12-12)

| # | Finding | Severity (reviewer) | Verified | Resolution | Evidence |
|---|---|---|---|---|---|
| 1 | Server binds `0.0.0.0` with empty `APP_PIN`; installer accepts empty PIN; docs show `1234` | Highest | Yes | Loopback-only without PIN; `BIND` override; installer 4–32 chars, loop on bad input; docs rewritten incl. trust boundary; Docker example with generated PIN on `127.0.0.1` | `core.bind_address`, `tests/test_parsers.py` (7 checks incl. real-bash installer loop) |
| 2 | `/join/<code>` written to access log | High | Yes | `redact_log_line` → `/join/[redacted]`; covers query strings | e2e: fake code never appears, ordinary paths still logged |
| 3 | Data files/logs world-readable under default umask; no `UMask` in unit | Medium | Yes | `UMask=0077` in unit; `os.umask(0o077)` at top of `core.py` (before import-time writes); installer tightens existing data | e2e + unit permission checks (POSIX only); netbook verified `UMask=0077`, dir `750` |
| 4 | Floating base tag, `.git` in build context, no SBOM/scan, CI actions by tag | Medium | Yes | Digest-pinned base, Dependabot (docker + actions), `.dockerignore` hardened, `permissions: contents: read`, `image-scan` job (SPDX SBOM + Trivy HIGH/CRITICAL, SHA-pinned actions) | CI run on `main` after merge |
| 5 | CSP allows `unsafe-inline` | Low (defense in depth) | Yes | **Deferred** to its own PR; staged plan exists (~155 inline handlers, ~80 inline styles) | `docs/RELEASE_v41.md` backlog |

### 3.2 AI review findings fixed in this cycle (summary)

PR #2 (v42 receipt scan): 10 findings → 10 fixed (refresh return value, pinned-IP fallback list, proxy CONNECT, deflate EOF, OCR job budget, 600 s client poll, dialog identity race, store/date input binding, strict 503 admission test, deterministic session-expiry test).
PR #3: 3 → 3 fixed (recipe import ignores environment proxies entirely; busy source counts as failed refresh; Norma partial week never replaces a good catalog). Follow-up 2 → 2 fixed (attempted-page denominator; partial catalog stays an error).
PR #5 (v43): 5 → 5 fixed (IPv6 bind, umask before import-time writes, Docker PIN echo, UTF-8 PIN compare, backup export doc).

### 3.3 Self-found during remediation

| Item | How found | Fix |
|---|---|---|
| Windows: demo crashed on 🏠 emoji (cp1252 default encoding) | Following the README on a Windows PC | UTF-8 on all demo/log writes |
| Demo mode performed live network calls | Console output of that same run | `DEMO` implies offline before the opener is installed; fake weekly catalog seeded |
| Non-ASCII passphrase → `hmac.compare_digest` TypeError → 500 on login | CodeRabbit flagged the changelog claim; verified live | Compare UTF-8 bytes in both login handlers |
| Proxy tunnel path would let the proxy resolve the recipe host (bypassing pinning) | CodeRabbit on PR #3 — introduced by my own PR #2 fix | Removed proxy support from the recipe opener |

The last row is worth highlighting: **a fix for one review finding introduced a new weakness that the next review caught.** This is exactly the case for re-running review after every change rather than once per release.

---

## 4. Assessment against the framework's goals

| Goal | Result | Grade |
|---|---|---|
| No finding is lost | 100 % tracked to fix or written deferral | ✅ Met |
| Fixes don't regress | 0 production incidents; every fix has a test; full suite green on every merge | ✅ Met |
| Reviews converge | External v43 brief found **defaults/config**, not auth/authz/injection — v41 controls held | ✅ Met |
| Changes are reviewable | PRs #2–#5 small enough for line-level AI review; squash history readable | ✅ Met |
| Reproducible release | Zip → PR → CI → squash → `install.sh` on netbook; same path every time | ✅ Met, but manual (see 5.2) |
| UI behaviour verified in CI | Playwright suite exists but CI doesn't install Chromium | ⚠️ Partial |
| Defence in depth complete | CSP still `unsafe-inline` | ⚠️ Open |
| Threat model written down | Exists only implicitly (README trust-boundary paragraph, SECURITY.md) | ⚠️ Gap |

**Overall: the framework is effective and should be kept as is.** The weaknesses are in coverage (browser tests, CSP) and documentation (threat model), not in the process.

---

## 5. Recommendations

### 5.1 Do next (low effort, closes known gaps)
1. **Dependabot scope** — add an ignore rule so the Docker ecosystem only refreshes the `3.12-slim` digest, not major/minor Python jumps (it already proposed 3.15). Merge the two action bumps it opened (`setup-python@7`, `upload-artifact@7`).
2. **Run the Playwright suite in CI** on the 3.12 job (`pip install playwright && playwright install --with-deps chromium`). Cost ≈ +2 min per run; closes the "browser-dependent behaviour not verified" caveat both reviewers noted.
3. **Rotate outstanding invites once** — belt-and-braces for the pre-v43 log exposure, even though the log was never shared.

### 5.2 Do within the next release cycle
4. **CSP without `unsafe-inline`** — the only open external finding. Staged approach already agreed: move inline handlers to `addEventListener` in `app.js` in batches by screen, hash the remaining inline styles, run the full UI suite after each batch, ship when the browser suite passes with the strict header.
5. **Write the threat model down** (one page in `SECURITY.md`): assets (household data, PIN, sessions, invite codes, backups), trust zones (localhost / LAN / tailnet / funnel guests), what each control protects against, what is explicitly out of scope (physical access to the netbook, compromised phone). Reviewers then audit against your model instead of guessing it.
6. **Release automation** — replace the zip → `Copy-Item` round-trip with a direct commit path (e.g. the agent's workspace pushed to a branch, or a `make release` script). Two of this cycle's mishaps (corrupted commit from PowerShell `Get-Content`, commit landing on `main`) came from the manual copy step.

### 5.3 Keep doing
7. External review every 2–3 releases with the same brief structure (constraints → findings → acceptance criteria → expected response). The v43 brief was effective precisely because it demanded verification before changes and tests with every fix.
8. AI review on every PR, including follow-up commits, and treat its output as untrusted until verified.
9. Field test on real hardware before and after each audit; the netbook caught performance (20 s OCR on i686) and the Windows walk-through caught a crash no test suite had.

---

## 6. Deployment state at close

- **Production (netbook):** v43, `UMask=0077`, data dir `750 einkauf`, `[PIN protected]`, Tailscale HTTPS 200, tesseract 5.3.0.
- **Repository:** `main` = `7129f88`; PRs #2–#5 merged (squash), #1 and #4 closed as superseded; feature branches deleted; Dependabot active.
- **Open items:** CSP PR (5.2 #4), Dependabot ignore rule (5.1 #1), Playwright in CI (5.1 #2), threat-model page (5.2 #5).
- **Next audit:** after the receipt-scan field test (~2 weeks); scope should add the CSP change and the Windows start scripts, which no reviewer has examined yet.
