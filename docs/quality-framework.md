[🇫🇷 Version française](quality-framework.fr.md) | 🇬🇧 English version

---

# Quality Framework v1.2

> Status: **v1.0 frozen, 2026-08-26; v1.1 scoring rules since 2026-12-24, v1.2 category weights since 2027-01-02 (§6).** Reviewed point-by-point (taxonomy, scoring archetypes, weights, critical penalties, N/A/missing-data handling, per-category criteria, toolchain gaps) directly with the developer, the same review discipline applied to `open-decisions.md` for Phase 0. This is the reference methodology for Phase 3 (pilot calibration) and beyond, per the versioning rules in §6.
>
> Builds on `docs/system-design.md` (data model §5, confidence system §8, versioning strategy §9, carried forward unchanged, not repeated here) and `docs/toolchain.md` (validated + candidate tools, Phase 1/Phase 2). Supersedes `system-design.md`§6-7 as the authoritative taxonomy/scoring reference.

---

## 1. Final taxonomy

The 15 categories from `system-design.md`§6 are kept as-is (D8 default: no merge/split without pilot evidence).

```text
1. Architecture & design            9. Observability / operations
2. Code quality                    10. API / UX / product quality
3. Testing & reliability           11. Dependency management
4. Security                        12. Configuration management
5. Maintainability                 13. Data quality
6. Performance                     14. Developer experience
7. DevOps / CI-CD                  15. Technical debt
8. Documentation
```

Three criteria are already frozen from Phase 0 review and are **not redefined below**, see `system-design.md`§6 for their full definition, cited here only by reference:

- **D11**: category 7, "Reverse proxy / local-prod environment parity (Traefik)"
- **D12**: category 2, "Pre-commit quality gate (lint / format / type-check hooks)"
- **D13**: category 10, "Graphic/visual design quality"

Deferred scope flags, unchanged, still not resolved now (D8 default applies: Phase 3 pilot data decides, not a desk decision):
- Category 9 (Observability): narrowed scope for a solo-developer profile, per §4.9 below.
- Category 10 (API/UX/product quality): split candidate ("API contract quality" vs. narrower "UX/Visual/product quality"), still provisional.
- Category 13 (Data quality): narrowed scope for a solo-developer profile, per §4.13 below.

---

## 2. Criterion scoring archetypes

Every criterion below is tagged with one of three archetypes, so the catalog doesn't need to re-derive scoring mechanics per criterion; only the archetype-A criteria need bespoke level conditions.

| Archetype | Scale | When used | Precedent |
|---|---|---|---|
| **A: Anchored** | 0/2/4/6/8/10, each level tied to an explicit evidence-based condition | Judgment-style or tiered-severity criteria | `system-design.md`§7 base rule |
| **B: Coverage** | `score = (covered / applicable) × 10`, computed, not hand-set | Percentage/ratio tool output (lint pass rate, type-check pass rate, test coverage, matrix coverage) | D12's `IN_PROGRESS` formula, generalized |
| **C: Adoption** | 4-state `DONE`(10) / `IN_PROGRESS`(computed or 5) / `TODO`(0) / `N/A`(excluded) | "Is this practice in place" criteria, not a quality gradient | D11, D12 |

All three feed the same weighted-average aggregation (§3). Archetype C's `N/A` and archetype A/B's own N/A conditions both use the identical N/A handling rule (§3), no separate mechanism.

**Graduated severity score (v1.1; 2.3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6a)**: a form of archetype A. The worst item sets the highest score (LOW 8, MEDIUM 6, HIGH 4, CRITICAL 2), and the number `n` of items to fix lowers it by less than 2 points: `score = highest - 2 × (n - 1) / (n + 3)`. No item gives 10. Reasons and units counted: [ADR 0015](adr/0015-scoring-rules-v1-1.md).

---

## 3. Global scoring model

Finalizes the placeholders left open in `system-design.md`§7.

Every score in this document is on 0 to 10, as computed, stored and published. The dashboard, the public report, the badges, the Markdown report and the CLI show it out of 100, rounded half up (`8.9` reads `89`, the badge `89/100`); the color bands are unchanged.

### 3.1 Weights

- **Category weights:** deliberately non-uniform, decided 2026-08-26 (not a Phase 3 pilot-derived adjustment, a direct developer priority call, weight is inherently normative, unlike measurement thresholds which need evidence):
  - **Security: 10%**
  - **Testing & reliability: 10%**
  - **Remaining 13 categories: 80/13 ≈ 6.15% each** (equal split of what's left)
  - Total: 100%, by construction.
  - This is still an initial default open to revision, not frozen forever, in particular, category 10's weight (API/UX/product quality, currently carrying the graphic-design criterion at MEDIUM/LOW confidence per D13) is explicitly flagged for future reweighting once/if a criterion providing genuinely quantifiable data becomes available (e.g. a tooled accessibility/visual-regression signal replacing or supplementing the current interpretive layer). Other categories may be revisited the same way as tooling gaps close (§5). Recorded as a MINOR version bump per `system-design.md`§9 unless a future adjustment crosses that section's MAJOR-bump tolerance.
- **Criterion weights within a category:** equal by default unless a catalog entry below states otherwise explicitly.
- **Small categories (from v1.2, see §6):** below three criteria, a category's weight is proportional to their number: two thirds (4.1) for two criteria (8, 10, 12, 15), a third (2.05) for one (6). Criteria that only refer to another one are not counted. Security and Testing keep 10. The weights then no longer add up to 100%: only their proportions matter. Reasons and effects: [ADR 0017](adr/0017-category-weights-v1-2.md).

### 3.2 Critical penalties (concrete list)

Reviewed and confirmed as-is, 2026-08-26. A defined, versioned set of conditions caps a category's score regardless of its weighted average. All four are grounded in tools already validated in `docs/toolchain.md`, no new tooling assumed.

| # | Condition | Evidence | Capped category | Cap |
|---|---|---|---|---|
| P1 | ≥1 confirmed secret found in tracked Git history | Gitleaks (git-history mode, per `toolchain.md`§Security) | Security | ≤ 2 |
| - | **Pre-filter added at Phase 3 pilot calibration (GeoChallenge-Tracker, 2026-08-26):** a raw Gitleaks `generic-api-key` hit in a `tests?/`/`test_*` path, on a variable named `fake_*`/`mock_*`/`dummy_*`, is a strong test-fixture pattern (6/6 hits on this pilot matched it, all false positives on lines like `fake_token = "eyJ..."`): such a hit is held at `PENDING_CONFIRMATION` (per the human-confirmation gate, `system-design.md`§8) rather than counted as a "confirmed secret" for P1 by default. This narrows what counts as "confirmed" for the purpose of this specific penalty; it does not change Gitleaks' own findings or the 4.2 criterion's raw evidence. | - | - |
| - | **Pre-filter broadened at second pilot calibration (Summit-Stats, 2026-08-27):** the same false-positive class recurred, but on a different file pattern, a `generic-api-key` hit on `.env.prod.example` (a committed template file, matching a plausible-looking value like `BCRYPT_ROUNDS=12`, not a real secret). This confirms the pattern isn't specific to test-token naming. The pre-filter now also covers a hit whose file path matches `.env.*.example`/`.env.*.template`/`.env.*.sample`, held at `PENDING_CONFIRMATION` on the same basis as the test-fixture pattern above. | - | - |
| P2 | ≥1 CRITICAL-severity CVE with a known fix version available and not applied | Trivy (fs/image) / pip-audit / `pnpm audit` / `composer audit` | Security | ≤ 4 |
| P3 | A CI workflow exists and runs the test suite, but that job is failing on the default branch (not merely absent) | actionlint + CI-derived test-job status | Testing & reliability | ≤ 4 |
| P4 | A pre-commit/CI quality gate is configured (D12 `DONE`/`IN_PROGRESS`) but errors of the exact type it's meant to block are present merged into the default branch | Ruff / ESLint / PHPStan findings cross-referenced against D12 evidence | Code quality | ≤ 5 |

A capped category still records its uncapped weighted-average value alongside the cap, so the gap itself is visible (not just the final number), same principle as D12's per-cell `Finding` generation.

### 3.3 N/A handling

Unchanged from `system-design.md`§7, made explicit at both levels: a criterion (or an entire category, e.g. Performance for a profile with no runtime service, see §4.6) marked `N/A` is excluded from its parent's weighted average, its weight redistributed among the remaining applicable members, and the exclusion reason recorded. A repo is never penalized for a criterion or category that plainly does not apply to it.

### 3.4 Missing-data handling

Unchanged from `system-design.md`§7: a criterion that could not be evaluated (tool failed, no evidence available) is recorded as absent, not defaulted to 0 or to N/A, and the category's confidence is downgraded accordingly (§8 minimum-aggregation rule still applies).

### 3.5 Evidence freshness

Added at second Phase 3 pilot calibration (Summit-Stats, 2026-08-27). A criterion whose evidence *could* be read from a checked-in artifact (a committed `coverage.xml`, `coverage-summary.json`, or any other generated report file the target repo happens to track) must instead be evaluated from a **live run performed by the audit itself**, never from reading that artifact directly, even when it's present and its numbers look plausible. Confirmed case: Summit-Stats' committed `coverage.xml` showed 73.97% statement coverage, apparently below the repo's own 80% CI gate; a fresh `pest --coverage` run produced 91.4%, the committed file simply hadn't been regenerated since an earlier point in the repo's history. A stale artifact is indistinguishable from a fresh one by inspection alone, so this isn't a per-repo judgment call, it's a standing rule for any tool-generated evidence that can go stale between commits (coverage reports today; the same logic would apply to e.g. a committed SBOM or a committed dependency-audit snapshot if either is ever used as evidence). See `toolchain.md`'s Python section for the tool-level detail.

### 3.6 Audit scope: tests and migrations

Added 2026-11-04 (FEAT-030). Some criteria judge the **application code** only; others judge **everything committed**, because the risk they measure exists wherever the code lives. The audit applies this per tool: tests and migrations are removed from what the tool analyzes (not filtered out of its results afterwards), so ratios such as "clean files / analyzed files" are computed on the right set of files.

**Zones** (defined once, in `radar-audit/src/radar_audit/scope.py`):

| Zone | Directories (whole tree below) | Files anywhere else |
|---|---|---|
| Tests | `tests/`, `test/`, `__tests__/`, `e2e/` | `test_*.py`, `*_test.py`, `conftest.py`, `*.spec.*`, `*.test.*` |
| Migrations | `alembic/` (only when it holds a `versions/` directory, Alembic's layout), `migrations/` (Django, Laravel `database/migrations/`, Flask-Migrate) | none |

**Per criterion**:

| Criterion | Tools | Tests | Migrations |
|---|---|---|---|
| 1.3 Module size distribution | radon raw, static LOC count | excluded | excluded |
| 2.2 Type-checking pass | mypy, tsc / vue-tsc, PHPStan | excluded | excluded |
| 2.3 Cyclomatic complexity, 5.1 Complexity hotspots | radon cc, ESLint complexity, PHPMD (5.1: plus git history) | excluded | excluded |
| 2.5 Code duplication | jscpd | excluded | excluded |
| 5.2 Dead code / unused exports | vulture, knip | analyzed, but findings inside them are dropped (see below) | excluded |
| 5.3 Documentation-in-code (docstrings) | docvet, phpdoc-checker | excluded | excluded |
| 2.1 Linter clean pass rate | Ruff, ESLint | **kept** | excluded |
| Security (secrets, SAST, dependency and image vulnerabilities, Dockerfile hardening) | gitleaks, Semgrep, pip-audit, pnpm audit, composer audit, Trivy, Hadolint | **kept** | **kept** |
| Security (access control on routes) | route heuristic | **excluded** | no effect |
| Testing & reliability (unit, integration, E2E) | pytest, Vitest, Pest, Playwright | measured on the tests themselves | not applicable |

**Why**:
- **Tests** are not shipped code. A long parametrized test function is not product complexity, fixtures are expected to repeat each other, test helpers look unused to a dead-code tool, and most projects type-check `src/` only (this repository's own pre-commit mypy does). Tests stay in scope for lint (they are maintained code) and for security: a real credential committed in a test fixture is still a leak.
- **Dead code is the exception** to "removed from what the tool analyzes": a dead-code tool needs to see tests as callers, otherwise code used only by tests would be reported as dead. Tests are therefore analyzed, and only the findings located inside test files are dropped (on Engineering-Radar, excluding them outright made vulture report about 60 model fields of `radar-core` as unused). This is safe because dead code is scored on a count of items, not a ratio of files.
- **Migrations** are frozen once applied: they are never refactored, their module-level `revision` / `down_revision` variables are read by Alembic and look unused to vulture, and a directory named `alembic/` shadows the installed `alembic` package for mypy (`Module "alembic" has no attribute "op"`, a false positive of the audit itself, found on this repository). They stay in scope for security: a migration can still embed a secret or an injectable statement.

**Impact on scores**: excluding these zones removes findings, so scores of the criteria above rise from the first audit run on or after 2026-11-04. On Engineering-Radar, type-checking findings fell from 2156 to the application code's own count (see the FEAT-030 pull request for the before/after table). This step on the trend charts is a change of rules, not an improvement of the code: compare scores across that date with this in mind.

**Known limits**: matching is by name, so a helper module named `test_*.py` or an application package named `test/` is treated as tests (`*.spec.*` / `*.test.*` only match code files, so `openapi.spec.yaml` is not). Pint (PHP lint) has no command-line exclusion, so Laravel migrations are still linted by it. The type-checking rule does not read each project's own type-checker configuration (mypy `files`, tsconfig `include`); a project that deliberately type-checks its tests is judged without them.

---

## 4. Criteria catalog

Per category: objective, archetype, evidence/tool, weight note, confidence baseline, false positives / gaps. Criteria already frozen (D11, D12, D13) are cited, not repeated.

### 4.1 Architecture & design

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 1.1 | Dependency direction / circularity | A | dependency-cruiser (JS/TS), pydeps (Python), cycle count. 0 cycles=10, 1-2=6, 3-5=4, >5=2 | HIGH | FP: some frameworks (e.g. Vuex store cross-refs) use intentional bidirectional patterns, held at the confirmation gate (`system-design.md`§8) only if it would push the score to its top band |
| 1.2 | Architectural documentation present | A | `DESIGN.md`/`ARCHITECTURE.md`/ADR presence and non-trivial length | MEDIUM | Presence checked, not accuracy against current code |
| 1.3 | Module size distribution | B | radon (Python LOC/complexity proxy); JS/PHP: no dedicated tool validated yet, static LOC count only | MEDIUM | LOC is a weak modularity proxy; full JS/PHP tooling flagged as a gap (§5) |
| 1.4 | Consistency of architectural style | A | Narrow LLM-judgment layer, restricted to "single dominant style vs. visibly mixed", same discipline as D13's narrow-slice principle | LOW | Human-confirmation gate applies whenever this pushes to the top band |

### 4.2 Code quality

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 2.1 | Linter clean pass rate | B | Ruff / ESLint / PHPStan, findings vs. files scanned | HIGH | Runs against the repo's own config, per `toolchain.md` note on ESLint |
| 2.2 | Type-checking pass | B | mypy / `tsc --noEmit` / PHPStan | HIGH | |
| 2.3 | Cyclomatic complexity | A | radon (Python, validated). JS: ESLint `complexity` rule, audit-owned config (candidate). PHP: PHPMD `codesize` ruleset (candidate). Graduated score (§2): 11-20 at most 8, 21-30 at most 6, 31-40 at most 4, 41 and above at most 2, lowered by the number of functions above 10 | HIGH (Python) / MEDIUM-pending-smoke-test (JS, PHP candidates identified 2026-08-26, not yet validated) | Candidates added to `toolchain.md`, still gap until smoke-tested (§5). Adopted, see the 2026-11-06 amendment (§6). |
| 2.4 | Pre-commit quality gate | C | See D11/D12, cross-referenced, not redefined | - | |
| 2.5 | Code duplication | A | jscpd (candidate, single tool covering Python/JS-TS/PHP/Vue, MIT to confirm, actively developed) | - | Gap until smoke-tested (§5). Rejected: PMD-CPD (needs a JVM runtime, no advantage over jscpd here). Adopted, see the 2026-11-06 amendment (§6). |

### 4.3 Testing & reliability

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 3.1 | Unit tests present & passing, with coverage | B | pytest+coverage / Vitest / Pest, pass rate and coverage % | HIGH | |
| 3.2 | Integration tests | A | A backend test file is an integration test when it sits under an integration path, carries the pytest marker, or reaches a real dependency: a real database (engine, migrations, Prisma/pg/TypeORM client, Laravel database traits) or the app through an HTTP client without mocking its own code (TestClient, supertest, Fastify inject, Laravel HTTP calls); Python fixtures are followed through `conftest.py`. With API routes (FastAPI, NestJS, Fastify/Express, Laravel), the score is the share of route groups (first path segment) reached by at least one integration test: 0% = 0, up to 25% = 4, 50% = 6, 75% = 8, above = 10; the finding lists the groups no integration test reaches. Without API routes, the share of integration files among backend test files: 0% = 0, up to 10% = 4, 25% = 6, 50% = 8, above = 10. Frontend and e2e/smoke test files are left out | MEDIUM | Static reading: a group counts as reached when one test path holds its name as a segment (so routers mounted under a prefix elsewhere still match), paths built from variables only are not seen, groups are pooled across subprojects, fixtures in classes or helper modules are not followed. Route bands set on the 8 API repos of the portfolio |
| 3.3 | E2E tests | C | Playwright present & wired into CI = `DONE`; present but not in CI = `IN_PROGRESS`; absent = `TODO` for web-facing repos, `N/A` for non-UI repos | MEDIUM | Presence/wiring only, execution not verified in the Phase 1 smoke test (`toolchain.md`) |
| 3.4 | CI executes the test suite | C | actionlint-derived: a workflow step invokes pytest/Vitest/Pest | HIGH | |
| 3.5 | Test quality / relevance | A | Narrow LLM-judgment layer (meaningful vs. tautological assertions) | LOW | Human-confirmation gate applies at the top band |

### 4.4 Security

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 4.1 | Dependency vulnerabilities (CVE) | A | pip-audit / `pnpm audit` / `composer audit`. Graduated score (§2) on the packages to update, per sub-project; vulnerabilities with no fix yet only cap the score at 8 | HIGH | Feeds P2 (§3.2) |
| 4.2 | Secrets in tracked history | A | Gitleaks, git-history mode. Graduated score (§2) on confirmed secrets, always in the CRITICAL range; probable false positives alone give 8 | HIGH | Feeds P1 (§3.2) |
| 4.3 | SAST findings | A | Semgrep. Graduated score (§2) on each occurrence | HIGH | FP rate tracked per-rule via D14's `human_verdict` feedback loop |
| 4.4 | Container image vulnerabilities | A | Trivy image scan, HIGH/CRITICAL. Graduated score (§2) on the packages to update, per image; vulnerabilities with no upstream fix yet only cap the score at 8 and stay in the weighted risk, shown apart as not fixable now | HIGH | `N/A` if no locally built image (`toolchain.md` precondition) |
| 4.5 | Dockerfile hardening | A | Hadolint. Graduated score (§2) on each finding | HIGH | |
| 4.6a | AuthN/authZ hygiene | A | Route heuristic (`route-auth-heuristic`): HTTP routes of FastAPI, NestJS, Fastify, Express and Laravel with no visible access check. Graduated score (§2) on each route: HIGH for a write, LOW for a read or a WebSocket | MEDIUM | Sign-in, health, documentation, home page and static file routes are left out. A repository that protects nothing gets one HIGH finding, and `N/A` once it is dismissed. `N/A` without HTTP routes. Tells whether a check is there, not whether it is right |
| 4.6b | HTTP security headers | A | mdn-http-observatory 1.7.2 on the home page of the deployed application: 100 minus the penalties of the scan, its bonuses left out, never below 0 | MEDIUM | One finding per failed test: HIGH from 40 points, MEDIUM from 20, LOW below; a dismissed finding gives its points back. Opt-in per run (`--allow-live-checks`). Address read from the `Host(...)` rule of the production compose file, `N/A` without a readable one; site unreachable or option off: not audited yet ([ADR 0016](adr/0016-deployed-application-checks.md)). Only the home page is measured, and the deployed version may differ from the audited commit |

### 4.5 Maintainability

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 5.1 | Complexity hotspots | A | 2.3 asks whether code is too complex, 5.1 where to start: number of functions with a complexity above 10 whose file changed in at least 5 commits over the 180 days before the audited commit (merges excluded). 0: 10, 1-2: 8, 3-5: 6, 6-10: 4, 11 and above: 2; counted per sub-project and tool, the worst sets the score | HIGH (Python) / MEDIUM-pending-smoke-test (JS, PHP candidates) | Unscored without a usable git history (shallow clone). Churn is counted per file, and a renamed file starts again from zero. Adopted, see the 2026-11-06 amendment (§6). |
| 5.2 | Dead code / unused exports | A | knip (JS, validated). Python: vulture (candidate, MIT, actively maintained). PHP: PHPMD `unusedcode` ruleset (candidate) | HIGH (JS) / MEDIUM-pending-smoke-test (Python, PHP candidates identified 2026-08-26, not yet validated) | vulture reports a per-finding confidence (60-100%) worth surfacing as-is; still gap until smoke-tested (§5). Adopted, see the 2026-11-06 amendment (§6). |
| 5.3 | Documentation-in-code (docstring/comment coverage) | B | Python: `docvet` (candidate, MIT, 2026) preferred over `interrogate` (older, maintenance disputed by a competing tool). PHP: `php-censor/phpdoc-checker` (candidate, BSD-2-Clause). JS/TS: no candidate found, existing "coverage" tools there measure TS type coverage, not comment presence | - | Python/PHP: gap until smoke-tested (§5). JS/TS: genuine open gap, no tool identified. Python/PHP adopted, see the 2026-11-06 amendment (§6). |

### 4.6 Performance: **partially resolved, backend/DB explicitly out of scope**

Reviewed 2026-08-26: frontend and backend/DB performance are not the same kind of problem and are treated differently, not lumped into one deferred category.

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 6.1 | Frontend performance | A | Lighthouse, score-tiered (90-100→10, 70-89→6-8, 50-69→4, <50→2/0) | MEDIUM | `N/A` for repos with no UI (same population as D13). Candidate tool, **not yet smoke-tested**, added to `docs/toolchain.md` as a candidate pending Phase-1-style validation, same status Playwright already has (needs a running server, build step, headless browser). Doubts worth carrying forward, not glossed over: (a) **reproducibility**, Lighthouse scores are known to vary run-to-run depending on machine load/network conditions, which cuts against the score-stability principle already applied elsewhere (D7); this needs an explicit mitigation (e.g. averaging N runs, or a fixed resource-constrained environment) before the criterion can be trusted at HIGH confidence; (b) **completeness**, Lighthouse's performance score covers page-load metrics (LCP, TBT, CLS, etc.) only, not business-logic or interaction performance, so a high score is a narrow, load-time-only signal, not "this frontend performs well" in the full sense. |

**6.1 implementation deferred, 2026-09-30: kept as a live goal, not excluded.** When increment 2.6 came up, brainstorming surfaced that 6.1 would be the first criterion in the whole system requiring the audited repo's own server to actually run (build + serve + headless browser), unlike every other criterion, which is pure static analysis. That is a real architectural question (how radar-audit should safely spin up a build/serve step for heterogeneous, untrusted repo stacks) worth its own dedicated design session, not something to improvise inside a routine category increment. Decision: leave 6.1 as `not_yet_audited` for now (literally true, not a stand-in for exclusion) and revisit it in a future increment once the live-execution mechanism has its own design. This is explicitly different from the backend/DB performance exclusion below, which is permanent absent a triggering event; 6.1 stays on the backlog.

**Backend / DB performance: no criterion defined in v1.0, not `N/A`.** Discussed and decided 2026-08-26: unlike the other gaps in §5 (where a tool is simply missing but the criterion itself is well-defined), backend/DB performance has no agreed-upon *definition* to begin with, there is no objective absolute threshold ("fast enough") without a per-project SLA, and no in-scope repo defines one. The only mechanism that could plausibly work is a **self-referential drift/regression detector** (store a min/max/median baseline per repo at audit time, compare later audits against it) rather than an absolute 0-10 quality score, this reuses the existing `Snapshot` entity (`system-design.md`§5, already scoped for "state at audit time, for trend comparison") but is architecturally different from every other criterion in this framework:

- It cannot produce any signal on a repo's first audit (no baseline yet to compare against).
- It measures *stability relative to the repo's own history*, not absolute quality, a repo that has always been slow would read as "stable", never "bad".
- It requires a reproducible benchmark protocol (which request, which conditions) that no validated tool in `docs/toolchain.md` currently provides.

Given these three structural limitations, backend/DB performance is **excluded from Quality Framework v1.0 entirely, deliberately, not deferred as a tooling gap**. Revisiting it is only worth doing if/when the developer defines concrete, per-project performance targets, at that point the drift-based mechanism above is a plausible starting point, documented here as an idea, not built.

### 4.7 DevOps / CI-CD

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 7.1 | CI presence & health | A | GH Actions workflow present + actionlint clean | HIGH | |
| 7.2 | Reverse proxy / local-prod parity | C | See D11, cross-referenced, not redefined | - | |
| 7.3 | Container build hardening | - | Refers to 4.5, which scores the same Hadolint findings | - | Shown as `N/A` with the reason: no weight, score or finding of its own |
| 7.4 | Deployment automation | C | A GitHub Actions workflow, whatever its name, with a registry push step (`docker/build-push-action` with `push` enabled, or `docker push`); 5 when a workflow builds an image or is named for deploy, release or push without pushing; `N/A` for repos with no long-lived service (same N/A logic as D11) | MEDIUM | Presence only, no runtime verification of actual deploys (D6 GitHub API access could later verify run history) |

### 4.8 Documentation

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 8.1 | README completeness | A | Heuristic: three standard sections present (setup, usage, architecture overview), each named by a header with a common synonym ("Installation", "Quick start" for both setup and usage, "How it works"...) or by a line linking to an existing local `.md` doc that names it (a README pointing to its own guides); headers inside code blocks are ignored. 10 for all three, 7 for some, 4 for none, 0 without a README | MEDIUM | |
| 8.2 | Architecture documentation | - | Refers to 1.2, which scores the same document | - | Shown as `N/A` with the reason: no weight, score or finding of its own |
| 8.3 | API documentation | C | OpenAPI/Swagger schema present & served (FastAPI auto-docs, Laravel L5-Swagger); `N/A` for repos with no API | MEDIUM | |

### 4.9 Observability / operations: narrowed scope (per D8/§1 flag)

Deliberately scoped to a solo-developer profile, not an enterprise observability stack.

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 9.1 | Structured logging | A | Heuristic: structured logging library/formatter vs. bare `print`/`console.log` | MEDIUM | Grep-based heuristic, no dedicated tool validated |
| 9.2 | Error tracking integration | C | Sentry SDK (or equivalent) present & configured, real example already observed on Triton (`sentry-sdk` in its deps) during Phase 1 smoke testing | MEDIUM | Presence ≠ correctly wired (e.g. dummy DSN) |
| 9.3 | Health-check endpoint | C | `/health`/`/healthz` route present; `N/A` for repos with no long-lived service (same N/A logic as D11) | MEDIUM | |

### 4.10 API / UX / product quality: provisional (split candidate per D8)

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 10.1 | Graphic/visual design quality | A | See D13, cross-referenced, not redefined | - | |
| 10.2 | API contract consistency | A | Spectral, built-in `spectral:oas` ruleset (candidate, Apache 2.0, actively maintained) | - | Needs an exported OpenAPI spec file (lighter precondition than a running server, same class as pytest, see `toolchain.md`); gap until smoke-tested (§5) |
| 10.3 | Accessibility (WCAG) | - | Already part of D13's factual layer | - | Not a separate criterion, avoids double-counting |

### 4.11 Dependency management

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 11.1 | Dependency freshness | B | `pip list --outdated` / `npm`&`pnpm outdated` / `composer outdated` (D15, `toolchain.md`) | HIGH | Gated behind D15 opt-in registry access; `N/A` when access isn't granted for a run (never silently scored), and `N/A` for unpinned repos with no lock file per the JobFlow finding in `toolchain.md` |
| 11.2 | License compliance | A | Python: `pip-licenses` (candidate, MIT, actively maintained). JS: `license-checker-evergreen` (candidate, maintained fork). PHP: `composer licenses --format=json` (native, already-validated tool, no new risk) | - | Unlike 11.1, no network call needed (reads already-installed/locked package metadata), not gated behind D15. Python/JS: gap until smoke-tested (§5); PHP: effectively ready, reuses an already-validated command |
| 11.3 | Dependency footprint | A | Raw dependency count relative to repo size | LOW | No established baseline yet, needs Phase 3 calibration data across the portfolio itself before this criterion is trustworthy |

### 4.12 Configuration management

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 12.1 | Secrets never hardcoded | - | Refers to 4.2, which scores the same evidence | - | Shown as `N/A` with the reason: no weight, score or finding of its own |
| 12.2 | Environment separation | A | Committed environment file templates. Repository with a production compose file: a local one (`.env.example`) and a production one (`app.env.example`, `secrets.env.example`, `.env.prod.example`) → 10, only one → 5, none → 0. Any other repository: one template → 10, none → 0 | MEDIUM | Test templates are ignored. `N/A` if no environment variable is read and there is no template |
| 12.3 | Config validation at startup | C | Read in the source code: a schema (Pydantic Settings, zod, Joi, envalid) → 10, at least one required variable checked by hand → 5, no check → 0 | MEDIUM | Tests, seeding scripts, build configuration and the frontend are ignored. `N/A` if no environment variable is read. The best evidence of the repository wins, so a service without a schema can hide behind another one |

### 4.13 Data quality: narrowed scope (per D8/§1 flag)

Deliberately scoped to a solo-developer profile, not enterprise data-governance criteria.

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 13.1 | Schema/migration versioning | C | Migrations directory with sequential, timestamped files (Laravel, Alembic, Django) | HIGH | Structural, deterministic |
| 13.2 | Input validation at boundaries | A | Heuristic: Pydantic models on FastAPI routes / Laravel `FormRequest` classes | MEDIUM | No dedicated tool validated (candidate: Semgrep custom rules, not yet built) |
| 13.3 | Test data / fixtures quality | C | Faker/factory pattern present for tests vs. hardcoded literals, real example observed on Summit-Stats (`fakerphp/faker`, factories directory) | MEDIUM | |

### 4.14 Developer experience

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 14.1 | Onboarding documentation | A | `CONTRIBUTING.md` / setup script presence, real example on Summit-Stats (`composer.json` `"setup"` script chaining install+migrate+build) | MEDIUM | |
| 14.2 | Local dev reproducibility | A | Shares evidence with 7.2 (D11) plus Docker Compose dev-profile presence | MEDIUM | Cross-ref, not double-weighted |
| 14.3 | Script/task standardization | A | `package.json`/`composer.json` scripts or `Makefile` covering the common lifecycle (dev, test, lint, build) | HIGH | Structural presence check |

### 4.15 Technical debt

| # | Criterion | Archetype | Evidence / tool | Confidence | Notes |
|---|---|---|---|---|---|
| 15.1 | TODO/FIXME density | A | Grep-based count, normalized per KLOC | HIGH (raw count) / LOW (severity classification) | Density itself is deterministic; classifying a given TODO as real debt vs. legitimate forward-looking note needs a narrow interpretive layer, kept separate from the raw HIGH-confidence signal |
| 15.2 | Dead/unreachable code | A | Shares evidence with 5.2 | HIGH (JS) / MEDIUM-pending-smoke-test (Python, PHP candidates) | Cross-ref, not double-weighted |
| 15.3 | Framework/runtime version currency | A | Engine version pinned vs. actually running, real example already observed during Phase 1 (`npm warn EBADENGINE` on HexaRot/Summit-Stats, a `engines`-vs-installed-runtime mismatch surfaced as a side effect of other tool runs) | HIGH | |

---

## 5. Open gaps carried forward (explicit, not silent)

A repo must never be penalized for a gap that's the audit system's fault, not the repo's. Criteria without a validated tool are scored `N/A` (not 0, not skipped silently) until a future toolchain pass closes the gap:

- **2.3 / 5.1 / 15.2**: cyclomatic complexity and dead-code detection for JS and PHP, plus dead-code for Python. Candidates identified 2026-08-26 (ESLint `complexity` rule in audit-owned config for JS complexity, PHPMD `codesize`/`unusedcode` for PHP complexity+dead-code, vulture for Python dead-code, all added to `toolchain.md`), but none smoke-tested yet, so still counted as a gap until validated.
- **2.5**: code duplication detection. Candidate identified 2026-08-26: jscpd (single tool, Python/JS-TS/PHP/Vue), added to `toolchain.md`, not smoke-tested.
- **5.3**: docstring/comment coverage. Python (`docvet`, candidate) and PHP (`php-censor/phpdoc-checker`, candidate) identified 2026-08-26, added to `toolchain.md`, not smoke-tested. JS/TS has no candidate at all, existing "coverage" tools there measure TS type coverage, a different metric, not a substitute.
- **10.2**: API contract linting (OpenAPI). Candidate identified 2026-08-26: Spectral (`spectral:oas` ruleset), added to `toolchain.md`, not smoke-tested.
- **11.2**: license compliance. Candidates identified 2026-08-26: `pip-licenses` (Python), `license-checker-evergreen` (JS), `composer licenses --format=json` (PHP, native, already-validated), added to `toolchain.md`. Python/JS not smoke-tested; PHP effectively ready (no new tool involved).
- **6.1 (Frontend performance)**: Lighthouse is a candidate, not yet smoke-tested (needs Phase-1-style validation: ephemeral install, license, run against an in-scope repo); also carries open reproducibility/completeness doubts, see §4.6.

**Backend/DB performance is not in this list**: reviewed 2026-08-26 and deliberately excluded from v1.0 rather than treated as a tooling gap, see §4.6 for why (no objective definition exists without a per-project SLA that isn't defined anywhere in this portfolio).

These gaps, plus the critical-penalty list (§3.2) and the default equal-weighting scheme (§3.1), are the parts of this framework most likely to move first once Phase 3 pilot data comes in.

---

## 6. Versioning

Identifier: **Quality Framework v1.0**, frozen 2026-08-26, per the format and bump rules in `system-design.md`§9. This is the first `MethodologyVersion` record. Any change after this point (weight rebalancing, gap closure once a candidate tool is smoke-tested, taxonomy merge/split) is a version bump per those rules, not a silent edit of this document.

**Amendment 2026-11-04 (FEAT-030)**: §3.6 (audit scope: tests and migrations) was added without bumping the `MethodologyVersion` record. A new version creates new criterion rows, and a finding's fingerprint includes its criterion id, so a bump would silently drop every human verdict (won't fix, false positive) on the next scoring run. The amendment date in §3.6 marks the change instead, until methodology versioning can carry verdicts across versions.

**Amendment 2026-11-06 (adopted candidates)**: the candidate tools for 2.3, 2.5, 5.1, 5.2 and 5.3 are now wired and scored: ESLint `complexity` (audit-owned config) and PHPMD `codesize` for 2.3 and 5.1, jscpd for 2.5, vulture and PHPMD `unusedcode` for 5.2, docvet and phpdoc-checker for 5.3 (see the matching amendment in `toolchain.md`). The §4 rows and §5 gap entries above keep their freeze-time wording. 15.2 is still not scored, and JS/TS docstring coverage is still an open gap.

**Amendment 2026-11-05 (FIX-031)**: every git-ignored path is excluded from every runner, so from every criterion. Generated files, installed dependencies and caches are not the repository's code (phpdoc-checker had analysed PHPStan's cache and `node_modules` on Summit-Stats). Scores can step up on the first run after this change, for the same reason as §3.6.

**Amendment 2026-11-03 (FIX-023)**: a finding a human marks false positive is left out of every score; it is still recorded so the verdict stays visible and reversible (see [ADR 0011](adr/0011-human-verdict-false-positive-feedback.md)). Reverting the verdict makes the finding count again. "Won't fix" findings still count.

**Amendment 2026-11-05 (FEAT-034)**: a criterion with no normalizer in radar-audit is flagged `implemented = false` on each scoring run and reported as "not implemented yet" instead of a score. It enters no category or global average (weights are redistributed among scored criteria, as in §3.3), and it is not treated as missing data (§3.4). A category is implemented when at least one of its criteria is.

**Version 1.1, 2026-12-24**: the scoring rules of 2.3, 4.1, 4.2, 4.3, 4.4, 4.5, 5.1, 7.3 and 8.2 change, for two reasons: some evidence was counted twice, and the number of findings had no effect on severity-based scores. The reasons, the formula and the expected effects are in [ADR 0015](adr/0015-scoring-rules-v1-1.md). In force since FEAT-067: the graduated severity score on 2.3 and 4.1 to 4.5; since FEAT-068: 7.3 refers to 4.5 and 8.2 to 1.2; since FEAT-063: 5.1 crosses complexity with git churn. The portfolio was audited and scored again on 2026-12-29 (CHORE-024, before/after scores in the ADR): audits made before FEAT-063 hold no churn, so 5.1 stays unscored on them. Unlike the amendments above, this change bumps the `MethodologyVersion` record; human verdicts carry over between versions since FEAT-066.

**Amendment 2027-01-02 (FEAT-069)**: 4.6a is now scored, by reading the routes instead of running Semgrep's registry rulesets. Tried on the 10 portfolio repositories, `p/security-audit` and `p/jwt` gave 8 findings, none about access control, 3 of them already counted in 4.3. No version bump: a criterion that had no score gets one, no existing rule changes. Security scores can step on the first audit after this change; older audits hold no route evidence, so 4.6a stays unscored on them.

**Amendment 2027-01-02 (FEAT-070)**: 4.6b is now scored, on the deployed application and only when the audit allows it. It keeps the penalties of MDN HTTP Observatory instead of the graduated score of §2, which would ignore the weight of each header. The tool's version is pinned, so that a new release cannot change scores by itself. No version bump, for the same reason as 4.6a. An audit run without the option has no measurement, so 4.6b goes back to "not audited yet" and the Security score can step.

**Version 1.2, 2027-01-02**: the weight of categories with fewer than three criteria goes down (§3.1, DOCS-023), and category 12 is scored for the first time (FEAT-071): 12.2 and 12.3 read the repository's files, 12.1 refers to 4.2. It is a MINOR version: at equal measurements, the new weights move no global score of the portfolio by more than 2 points out of 100 (`system-design.md`§9). The first score of category 12 can add its own step, on any audit scored from now on. Human verdicts carry over.
