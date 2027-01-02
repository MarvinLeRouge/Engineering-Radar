[🇫🇷 Version française](roadmap.fr.md) | 🇬🇧 English version

---

# Roadmap

Published, versioned mirror of the project's development roadmap. The
working, non-versioned tracker (updated more frequently during active
development) lives at `docs/work-in-progress/TODO.md`.

Tracks progress section by section. Checkboxes are updated as each task
completes (ticked when its PR merges to `main`).

## Section 1 - Audit system architecture

- [x] DOCS-001 - Design the audit system architecture and produce `docs/system-design.md` plus architecture decision records
  - Inspect the available local environment
  - Identify potentially concerned repositories (read-only, no content changes)
  - Identify the stacks in use
  - Analyze project constraints
  - Propose the overall system architecture
  - Propose the data structure
  - Propose the initial taxonomy
  - Propose the scoring system
  - Propose the confidence system
  - Propose the methodology versioning strategy
  - Propose the roadmap strategy
  - Propose the dashboard architecture
  - Propose the candidate tool list
  - Identify points requiring a human decision
  - Produce `docs/system-design.md`
  - Produce architecture decision records (`docs/adr/`)
  - Human review of the open decisions, blocked Section 2 until resolved

## Section 2 - Toolchain discovery and selection

- [x] DOCS-002 - Evaluate and document the final toolchain (`docs/toolchain.md`)
  - Evaluate candidate tools per language/domain (security, Python, JS/TS, PHP, architecture/dependencies, containers, Git/CI)
  - Validate local availability and licensing of retained tools
  - Document the final toolchain and rejected alternatives (`docs/toolchain.md`)

## Section 3 - Final definition of categories, rules, criteria, scoring

- [x] DOCS-003 - Freeze Quality Framework v1.0 (`docs/quality-framework.md`)
  - Finalize the taxonomy (categories + justified adjustments)
  - Define measurable criteria per category (objective, evidence, tools, levels, weight, dependencies, confidence, false positives)
  - Define the hierarchical scoring model (criterion -> category -> global)
  - Define critical penalties, N/A handling, missing-data handling
  - Freeze **Quality Framework v1.0** (`docs/quality-framework.md`)

## Section 4 - Calibration on a pilot repository

- [x] DOCS-004 - Run pilot calibration audits and correct the framework accordingly
  - Select the pilot repository (see `docs/pilot-audit-geochallenge-tracker.md`)
  - Run a full audit against it (manual pass)
  - Review criteria relevance, false positives/negatives, weights, effort
  - Run a second pilot audit on a structurally different repository (Laravel/PHP + Vue/JS, see `docs/pilot-audit-summit-stats.md`) to check cross-repo consistency
  - Correct the framework based on findings
  - Confirm Quality Framework v1.0 as the reference for the first global audit

## Section 5 - System implementation

- [x] FEAT-001 - Implement the data model (Repository, Audit, MethodologyVersion, Category, Criterion, Finding, Score, Evidence, Recommendation, ImprovementTask, RoadmapItem, Snapshot, ToolResult)
- [ ] Implement tool orchestration and raw-result normalization
  - [x] FEAT-002 - Core orchestration engine (`radar-audit`): portfolio config, sub-project discovery, worktree exclusion, `ToolRunner` protocol with crash isolation, Quality Framework v1.0 taxonomy seeding, Repository/Audit resolution, Typer CLI
  - [ ] Raw-result normalization per Quality Framework category (one task per category)
    - [x] FEAT-003 - Category 1 - Architecture & design: dependency-cruiser + pydeps, DESIGN.md/ARCHITECTURE.md/ADR presence, radon + static LOC module size
    - [x] FEAT-004 - Category 2 - Code quality: lint pass rate, type-check pass rate, cyclomatic complexity, pre-commit gate, code duplication
    - [x] FEAT-005 - Category 3 - Testing & reliability: unit test pass rate, integration tests, CI test execution, E2E test presence
    - [x] FEAT-006 - Category 4 - Security: dependency vulnerabilities (pip-audit/pnpm audit/Composer audit), secrets in git history (Gitleaks), SAST findings (Semgrep), container image vulnerabilities (Trivy), Dockerfile hardening (Hadolint)
    - [x] FEAT-007 - Category 5 - Maintainability: complexity hotspots (reuses the category 2 complexity runners), dead code / unused exports (Vulture, Knip, PHPMD unusedcode), documentation-in-code (docvet, phpdoc-checker; JS/TS is a permanent N/A, no candidate tool)
    - [ ] DOCS-005 - Category 6 - Performance: deferred, not built (its one criterion, Lighthouse-based frontend performance, is the first in the system requiring the audited repo's own running server; decision recorded in `docs/quality-framework.md` section 4.6, revisit after a dedicated live-execution-tooling design session)
    - [x] FEAT-013 - Category 7 - DevOps/CI-CD: CI presence & health (actionlint), Traefik local/prod environment parity, container build hardening (reuses Hadolint evidence), deployment automation
    - [x] FEAT-014 - Category 8 - Documentation: README completeness (heuristic section-header match), Architecture documentation (shares evidence with 1.2), API documentation (FastAPI/Laravel L5-Swagger presence, N/A otherwise)
    - [x] FEAT-015 - Category 9 - Observability / operations: Structured logging (structured-logging library presence), Error tracking integration (Sentry presence + env-sourced DSN check), Health-check endpoint (shares the long-lived-service N/A logic with 7.2/D11)
    - [ ] Categories 10-15 (API/UX/product quality, Dependency management, Configuration management, Data quality, Developer experience, Technical debt) - planned in Section 11
- [x] Reporting and publication pipeline (see `docs/work-in-progress/reporting-pipeline-notes.md` for the detailed breakdown, dependencies, and tooling)
  - [x] FEAT-008 - A. Extend the report contract to render Findings and an explicit three-state model per criterion (scored / not applicable with reason / not yet audited), reusing the existing `Score.na_reason` field and `FindingSeverity` vocabulary rather than inventing new statuses. Evidence/Recommendation rendering deferred until those tables have a producer (see B)
  - [x] FEAT-009 - B. Populate `Recommendation` records from findings, so improvement axes are stored data feeding the report, not just report prose
  - [x] FEAT-010 - C. Build a minimal `radar-api` (FastAPI): read endpoints over the existing data model, plus narrow human-confirmed-only write endpoints; this is what hosts all report/finding/recommendation data, never written into audited repos
  - [x] FEAT-011 - D. Add a quality-assessment badge (shields.io-style endpoint badge) that audited repos can link from their README, pointing at the radar-hosted report page
  - [x] FEAT-012 - E. Build the full `radar-dashboard` (Vue 3 + Vite SPA): score gauges as discrete flat-color bands (reusing the `FindingSeverity` 5-tier palette, not a continuous gradient) for a professional, non-gimmicky look; N/A and not-yet-audited criteria rendered grayed out with the reason surfaced
  - [x] FEAT-016 - F. Add a generic `Finding.magnitude` field and a shared severity-then-magnitude sort (`radar_core.finding_ordering`), wired into both the CLI report and the `radar-api` report endpoint, so findings of equal severity surface the worst offender first

## Section 6 - Full portfolio audit

Not yet decomposed into tasks; task IDs assigned when planning starts for this section.

- [ ] Run the audit across all identified repositories
- [ ] Generate global documents (`executive-summary`, `portfolio-scorecard`, `cross-project-analysis`, etc.)
- [ ] Generate per-repository documents

## Section 7 - Backlog and roadmap construction

Not yet decomposed into tasks; task IDs assigned when planning starts for this section.

- [ ] Convert findings into prioritized improvement tasks
- [ ] Compute ROI indicators (impact/effort/risk reduction, clearly marked as estimates)
- [ ] Publish the living roadmap
- [x] FEAT-023 - Promote `Finding`/`Recommendation` data into `ImprovementTask`/`RoadmapItem` rows so the dashboard's roadmap tab is populated automatically: grouped by `(criterion_id, file)` (bypassed, one finding per task, for dependency circularity, code duplication, and any finding with no file), `priority` computed as `worst_severity_in_group x files_impacted / files_to_fix` (float, 1 decimal), upserted by a stable group key so a human-set status/estimated_effort/done_at survives a re-audit the same way `Finding.fingerprint` already does (FEAT-022). Runs automatically at the end of every `radar-audit score`
- [x] FEAT-024 - Add an "Export as md" link to the dashboard's roadmap tab: downloads `roadmap-corrections.md`, items sorted by category (H2) then criterion (H3), each rendered as a checkbox (checked when `DONE`) followed by its description, title stripped of its redundant criterion-name prefix

## Section 8 - Continuous tracking and re-audits

Not yet decomposed into tasks; task IDs assigned when planning starts for this section.

- [ ] Re-audit after implementation work
- [ ] Detect resolved/new/regressed findings with evidence
- [x] FEAT-022 - Persist human verdicts (`FALSE_POSITIVE`/`WONT_FIX`) across re-audits via a stable per-finding fingerprint (criterion + severity + file + a normalized, non-volatile label, hashed; deliberately excludes the line number and any other value that changes on unrelated edits -- see `docs/work-in-progress/finding-fingerprint-design.md`), since `Finding` rows are fully deleted and recreated on every `radar-audit score` pass
- [x] FEAT-025 - Add a weighted risk history chart to the dashboard's Trends tab: per scoring run, open non-false-positive findings stacked by severity, each weighted geometrically (CRITICAL x64, HIGH x16, MEDIUM x4, LOW x1, INFO x0, defined once in `radar_core.enums.SEVERITY_RISK_WEIGHT`) so the trend shows high-severity risk being prioritized; served by `score-history` (`risk`, `risk_index`)
- [x] FEAT-026 - Exclude false-positive findings from the report display and from score computation: severity counts leave them out, each criterion lists them in a collapsed "Dismissed as false positive" section where the verdict can be reverted (score side done per normalizer in FIX-023; `WONT_FIX` findings still count)
- [x] FEAT-027 - Show the weighted risk of the displayed scoring run at the top of the report as a full-width bar, one segment per severity sized by its weighted value, with each severity's count, weight and weighted value as text (blue bar when the risk is 0); same rule as the FEAT-025 trend, served by the report endpoint (`risk`, `risk_index`)
- [x] FEAT-028 - Explain the gap between the risk bar and the severity counts: each severity in the risk bar legend notes its accepted `WONT_FIX` findings, out of the risk but still in the score (`wont_fix` on each risk entry)
- [x] FEAT-029 - Add Playwright end-to-end tests to the dashboard, run in CI: a throwaway seeded SQLite database (`scripts/seed_e2e_db.py`) behind a real `radar-api`, covering the repository list, the report (risk bar, severity counts, dismissed findings), Trends and a verdict change
- [x] FEAT-030 - Audit scope: tests and migrations leave the criteria that judge application code only (complexity, hotspots, module size, dead code, docstrings, duplication, type-checking); lint keeps tests, security keeps everything. Zones defined once in `radar_audit/scope.py`, applied per tool; dead code still analyzes tests as callers and drops their own findings. Rule, rationale and score impact in `docs/quality-framework.md` §3.6
- [x] FEAT-031 - Structured logging with structlog, configured once in `radar_core.observability`: JSON on stderr (readable text in a terminal), one `request_handled` line per API request, audit and tool lifecycle events correlated by `audit_id`; documented in `docs/operations.md` (Logging) with an optional Loki/Alloy/Grafana guide (`docs/guides/log-aggregation.md`)
- [ ] Open question: evaluate an on-demand, possibly partial per-criterion score recalculation -- i.e. a "recalculate this criterion" action a user can trigger once one or more of its findings has `human_verdict != UNREVIEWED` or `status != OPEN`, instead of requiring a full re-audit for the score to reflect a dismissal. Closely related to the score-exclusion bullet above (same per-normalizer banding complication) but framed as an explicit user-triggered action rather than an automatic exclusion
- [x] REFACTOR-001 - Remove the code duplication jscpd reports in radar-audit, behavior unchanged: normalizers share `save_criterion_score`, `band_value`, `worst_of`, `score_pass_rate` and `add_tool_finding` (`normalizers/shared.py`); runners share `run_timed`, `tool_output`, `raw_fallback`, file counting and skip lists (`runners/shared.py`) and one JUnit parser (`runners/junit.py`). Report queries shared with radar-api and dashboard duplication left for later tasks
- [x] REFACTOR-002 - Remove the code duplication jscpd reports in the dashboard, rendering unchanged: a `useExpandedSet` composable for the severity toggles, a `ChartPointList` component for the charts' accessible "View as list", merged toggle styles in the score chart, and global `.page-title` / `.button-primary` classes in `tokens.css`
- [x] CHORE-007 - Cover the dashboard in the pre-commit gate (`eslint` + `oxlint`, `prettier`, `vue-tsc` through its npm scripts) and in CI (lint and format check added next to the type-check); reformat the dashboard once with prettier and fix its last lint error; `CONTRIBUTING.md` lists every hook and CI check
- [x] FEAT-032 - Explanatory note on a dismissed finding: optional `Finding.verdict_note` (200 characters), carried across re-audits with the verdict and dropped when the verdict is reverted, set through `PATCH /findings/{id}/note`; in the dashboard, a "Why" field on false-positive or non-open findings suggests a short fixed list of reasons as you type (native `<datalist>`), with an info hint
- [x] FEAT-033 - Confirm a saved verdict note: a check mark appears right of the "Why" field once the API accepts the note, and goes away as soon as the text is edited again; announced as "Saved" to screen readers through a status region
- [x] CHORE-008 - Harden the Python Dockerfiles for hadolint: `uv` pinned to an exact version (`uv==0.13.7`, the version the images already ran) and the runtime user given by numeric id (`USER 1000`) in `radar-api` and `radar-audit`
- [x] FIX-028 - README completeness detected common section names only by exact keyword ("usage" was never found, so 7 was the practical ceiling): headers inside code blocks are now ignored, common synonyms count ("Installation", "Quick start" for setup and usage, "How it works"...), and a line linking to an existing local `.md` doc credits the sections it names; rule in `docs/quality-framework.md` (8.1)
- [x] FEAT-034 - Tell implemented criteria apart: `Criterion.implemented`, synced from radar-audit's normalizer registry on every `score` (backfilled from past scores by the migration), exposed on criteria and categories (a category is implemented when one of its criteria is) by the report and score-history endpoints; the report shows "Not implemented yet" instead of a score, with the planned criteria of an unimplemented category collapsed, and Trends greys out those categories with a tooltip
- [x] FEAT-035 - List what radar-audit cannot score yet last: the report and score-history endpoints put unimplemented categories after the implemented ones, and unimplemented criteria at the end of their category, keeping the taxonomy order within each group (report and Trends buttons follow)
- [x] FIX-029 - Scoring, re-audit cleanup, report and roadmap promotion crashed with "too many SQL variables" on a run with more findings than SQLite's bound-parameter cap (32766; Summit-Stats has about 63,000): every query that bound one parameter per finding id now uses a subquery instead (report-review finding #17)
- [x] FEAT-036 - Page the findings of large criteria: the report sends the first 1000 findings of each criterion, sorted in SQL, with server-side counts for the severity chips and dismissed findings; a "More" link loads the next 1000 from a new criterion findings endpoint (Summit-Stats has 28,510 type-checking findings)
- [x] FIX-030 - PHPStan analysed files git ignores, its own cache first: 28,492 of the 28,510 Summit-Stats type-checking findings came from `storage/phpstan/cache`; the runner now excludes every git-ignored path (cache, `node_modules`, `bootstrap/cache`...) and reports file paths relative to the repository, like the other runners
- [x] FIX-031 - Every runner skips git-ignored files: phpdoc-checker also analysed PHPStan's cache on Summit-Stats (5,373 of its 5,421 documentation findings, with `node_modules`); the audit plan now lists git-ignored paths once and passes them to every runner, replacing the PHPStan-only exclusion of FIX-030
- [x] DOCS-010 - Refresh the documentation after a month of changes: root and package READMEs (new radar-dashboard README), architecture docs, operations (services, migrations, CI, Docker audit limits), developer guide, CONTRIBUTING (French twin resynced, broken links fixed), product context, and dated amendments in the toolchain and quality framework for adopted candidate tools, FIX-023, FIX-031 and FEAT-034
- [x] DOCS-011 - Remove em and en dashes from the Markdown docs (about 1,425 rewritten in context across 35 files, double colons smoothed in the user-facing ones); 9 left inside code blocks that quote source code still using them, and the French quality framework gets its missing 6.1 deferral paragraph
- [x] CHORE-009 - Remove the last em dashes from code: four comments and four taxonomy descriptions (seeded once per methodology version, not exposed by the API, so the live database and display are unchanged), plus the doc code blocks quoting them
- [x] FEAT-051 - Show the global score of the displayed scoring run as a larger badge next to the repository name in the report (`global_score` added to the report endpoint)
- [x] FEAT-052 - Error tracking recognizes Laravel and Vite: a quoted PHP key (`'dsn' => env(...)`), a DSN read into a variable such as `sentryDsn`, and the `env()` and `import.meta.env` markers now score 10.0 (Summit-Stats scored 5.0)
- [x] FEAT-053 - Structured logging recognizes PHP: a Monolog `JsonFormatter` or `LogstashFormatter` in a `logging.php` config, or set as a `LOG_*FORMATTER` value in a `*.env.example` template, scores 10.0 (`vendor/` ignored; Summit-Stats scored 4.0)
- [x] DOCS-016 - Plan the rework of criterion 3.2 (Integration tests) after an analysis of GeoChallenge-Tracker and Engineering-Radar: the repo-wide name-based ratio missed real-dependency tests and was diluted by frontend tests
- [x] FEAT-057 - Container image vulnerabilities (4.4): tell CVEs with an available fix from those with none yet (Trivy `FixedVersion` and `Status`, kept on `Finding.fix_available`); unfixed ones only cap the score at 8; the risk bar hatches the part with no upstream fix and shows what is fixable now, the risk history adds a dashed "fixable now" line from the first audit that tracks it; never in public reports
- [x] FEAT-058 - Workspace discovery: the members a JS workspace declares (`pnpm-workspace.yaml` `packages:`, `workspaces` in `package.json`) become sub-projects at any depth, so a pnpm monorepo like HiveMind gets its type-check, unit tests and dead code measured per package; E2E now counts a Playwright suite found in any JS sub-project (a workspace keeps it at the root)
- [x] FEAT-059 - Batch audits: `run` and `score` take several repositories, and the new `audit` command runs every given repository then scores each one whose run succeeded (`--all` for the whole portfolio); a failing repository no longer stops the others, a summary line per repository ends the output
- [x] FEAT-060 - Repository list sorted by name (case-insensitive) in the API, so the dashboard lists a full portfolio alphabetically instead of in insertion order
- [x] FIX-037 - Integration tests (3.2): stop the false positive (a `@pytest.mark.integration` string in a file counted as a marker) and the dilution of the ratio by frontend, e2e and smoke test files: e2e and smoke left out, ratio computed over backend subprojects only
- [x] FEAT-054 - Integration tests (3.2): classify a test file as integration from the real dependency it reaches (a real database, an HTTP client on the app without mocked services, Laravel `RefreshDatabase` and HTTP tests), not only from its name or folder; the signal that classified each file is kept for findings
- [x] FEAT-055 - Integration tests (3.2): score the share of each API's route groups reached by at least one integration test, with a finding listing the groups no integration test reaches (FastAPI, NestJS, Fastify, Laravel); repos without any API keep the share of real-dependency test files; quality framework rule 3.2 updated
- [x] FEAT-056 - Won't do (2026-12-23). Integration tests (3.2): check that the integration tests found are run by a CI job and not silently skipped. Every portfolio repo already runs them in CI, so the check would change no score, and tests skipped at run time (GeoChallenge-Tracker's sample-GPX `skipif`) cannot be seen without the CI environment or its logs
- [ ] Detect roadmap <-> code divergence
- [ ] Track system self-metrics (score stability, false-positive rate, reproducibility)

## Section 9 - radar-online (public, sanitized reports)

Hosted, multi-user publication of the global and category scores, with public report, trends and badge, at `radar.marvinlerouge.dev`. Decisions in [ADR 0014](adr/0014-radar-online-public-reports.md), design in [radar-online design](radar-online-design.md).

**First milestone: badge and read-only public report.** Accounts are created by an admin command; publishing, the public report and trends, the badge and the deployment come first.

- [x] DOCS-012 - Record the radar-online decisions (ADR 0014) and design: disclosure limited to global and category scores, server-to-server upload, one trend point per commit, self-assessed scores namespaced per user, registration on request with admin approval
- [x] CHORE-010 - Scaffold the `radar-online` package: FastAPI, SQLModel and Alembic on its own SQLite database, Dockerfile (uid 1000, pinned uv), compose service behind Traefik, pre-commit and CI jobs
- [x] FEAT-037 - Shared publication payload schema (`radar_core.publication`, v1, unknown fields rejected) and the radar-online data model: `User`, `ApiKey` (hashed), `ActionToken` (hashed, single use, expiring), `PublishedRepository`, `PublishedReport` (unique per repository and commit)
- [x] DOCS-014 - Reorder Section 9 to ship the badge and the read-only public report first: accounts created by an admin command until other users need the email registration flow
- [x] FEAT-050 - Admin command creating an active account and its first API key (shown once), so publishing works before the email registration flow exists
- [x] FEAT-042 - Report upload: `POST /api/reports` authenticated by API key, strict validation, repository created on first upload, report replaced when the commit is already published
- [x] FEAT-043 - Public read API and badge: profile, latest report, history (one point per commit), shields.io badge marked self-assessed, cache headers
- [x] FEAT-045 - Local payload builder and preview: build the v1 payload from a scoring run (global and category scores only, test proving no other field leaves), `GET /repositories/{id}/publish-preview` in radar-api
- [x] FEAT-046 - Local publishing: `POST /repositories/{id}/publish` in radar-api (server to server, `RADAR_ONLINE_URL` and `RADAR_ONLINE_API_KEY` from `.env`) and `radar-audit publish <repo>`
- [x] FEAT-047 - Dashboard "Upload report" button: preview modal with confirmation, success link to the public page, error states
- [x] FEAT-048 - Dashboard online build mode: online router and API client, report with global and category gauges only, trends, self-assessed note, no roadmap, findings, verdicts or settings
- [x] CHORE-011 - Harden radar-online: rate limits, keys and tokens kept out of logs and Sentry, daily SQLite backup
- [x] CHORE-012 - Deploy radar-online on the VPS behind Traefik (`radar.marvinlerouge.dev`, HTTPS): production compose (API and public dashboard, env_file only), GHCR build and SSH deploy workflow after CI on main with migrations and a health wait, server `app.env` template, daily backup script for cron

**Second milestone: self-service accounts.** Email registration with admin approval, key regeneration, unpublishing and deletion, the public registration pages and the user guide.

- [x] FEAT-038 - Email sending: SMTP through the Brevo relay in production (Brevo sender verified, moved here from CHORE-012), Maildev locally, text templates for every flow
- [x] FEAT-039 - Registration request and email confirmation: rate-limited request endpoint with honeypot, confirmation link leading to a page with an explicit confirm button, then admin notification
- [x] FEAT-040 - Admin review: review link leading to a page with accept and refuse buttons; acceptance emails a one-time key reveal link, refusal emails a short notice
- [ ] FEAT-041 - API key reveal and regeneration: first key shown once from the reveal link; lost-key request by email, regeneration page that revokes previous keys
- [ ] FEAT-044 - Unpublishing and account deletion: delete a repository, a report, or the whole account with the API key
- [ ] FEAT-049 - Online public pages: profile, registration form, email confirmation, admin review, key reveal and lost key
- [ ] DOCS-013 - Bilingual user guide (registering, publishing, disclosure policy, badge, public API), README and operations updates, README badge link pointed at the public page

## Section 10 - Maintenance

- [x] CHORE-013 - Move to Python 3.14 and the latest dependencies (sqlmodel 0.0.49, SQLAlchemy 2.1), uv-native Docker images, Dependabot
- [x] FIX-032 - Install the Playwright browser in CI without `--with-deps`, so an Ubuntu mirror outage no longer fails the e2e job
- [x] CHORE-014 - Move the dashboard to vitest 5 with `@vitest/coverage-v8` 5, hold typescript majors in Dependabot until typescript-eslint supports them
- [x] CI-001 - Scan the locked Python dependencies of the whole uv workspace with pip-audit in CI, blocking on any known vulnerability
- [x] CI-002 - Run npm audit on the dashboard, add a `CI status` aggregator job for the protect-main ruleset, and dispatch CI on the changelog bot PR
- [x] FIX-033 - Run audit tools with an empty stdin, so `npx` no longer waits on its install prompt until the 60 s timeout when the audit is started from a terminal
- [x] TEST-001 - Close the per-file coverage gaps below 80% (radar-audit runners, radar-dashboard utilities and branches) with fast behavior tests
- [x] FIX-034 - Treat a corrupt Pest `clover.xml` as unknown coverage and a malformed npm/pnpm/yarn advisory entry as a failed audit, instead of crashing the runner
- [x] FIX-035 - CI blocked by a critical cross-spawn advisory (GHSA-ghv9-86vm-4v8m, command injection on Windows) in the dashboard's dev dependencies: `npm audit fix` without `--force` moves cross-spawn to 7.1.2 and minimatch to 11.0.10 in the lockfile only
- [x] FIX-036 - Publishing refused by Cloudflare (403, error 1010, shown as 502 by radar-api): the publish client now sends an explicit `Engineering-Radar-publisher/<version>` User-Agent instead of urllib's default one
- [x] FIX-038 - Deployment automation (7.4) scored 0 on GeoChallenge-Tracker, HexaRot, Summit-Stats and Engineering-Radar: only four fixed workflow file names were read, and the portfolio's `build-push-deploy.yml` was not one of them; every workflow is now read and the registry push stays the evidence; quality framework rule 7.4 updated
- [x] FIX-039 - Dead code (5.2) flagged FastAPI routes, exception handlers, Pydantic validators, `model_config` and dunders as unused on GeoChallenge-Tracker (144 findings, 90 false positives): vulture runner now ignores framework-wired decorators by verb (`@*.get`...) and those names
- [x] FIX-040 - Container image CVEs (4.4) scanned another repository's image for a workspace member: HiveMind's `apps/api` fell back to the name `api` and matched Radar's own `engineering-radar-radar-api`; the image now comes from the local compose service that builds from the sub-project's directory (its `image:` or `<project>-<service>`), and a sub-project no service builds has no image; the name guess stays for repositories without a compose build
- [x] FIX-041 - Cyclomatic complexity (2.3) skipped every TypeScript and Vue file without a word: the audit-owned ESLint config had no parser for them, so a TS-only repository (HiveMind) got no complexity score; the config now parses `.ts`/`.tsx` with typescript-eslint and `.vue` with vue-eslint-parser, both brought by npx
- [x] FIX-042 - Pre-commit gate (2.4) missed a type-check run through a wrapper: lint-staged `bash -c 'pnpm --filter web typecheck'` was kept as the hook `bash`, so HiveMind and HexaRot got a false "no type-check hook covers frontend"; husky and lefthook entries now keep the full command, and a `typecheck` / `type-check` package script counts as a type-check
- [x] FIX-043 - Unit tests (3.1) cut a real backend suite short: vitest and Pest gave up after 120 s while HiveMind's API suite takes about 157 s, so it was never scored; both now wait up to 900 s like pytest, and a crashed or timed-out tool records the time it actually took instead of 0
- [x] FIX-044 - Structured logging (9.1) missed Fastify's built-in pino: HiveMind logs JSON through Fastify without declaring `pino`, and scored 4; a sub-project depending on `fastify` whose source enables the logger (`logger` other than `false`, or `loggerInstance`) now counts, the default disabled logger does not
- [x] FIX-045 - Dead code (5.2) skipped Node backends and workspace libraries: knip only looked for frontend entry points (`index.html`, `src/main.*`), so HiveMind's `apps/api` and `packages/shared` were never analyzed; `src/index.*` and `src/server.*` now count as entry points
- [x] FIX-046 - SAST findings (4.3) applied Express rules to a Fastify app: semgrep's `--config auto` reads Fastify's `reply.send(...)` as Express's `res.send`, 17 false positives on HiveMind; `javascript.express.*` findings are now dropped when the package.json nearest to the file does not declare `express`
- [x] FIX-047 - A timed-out test suite could hold an audit far past its timeout: only the runner's own process was killed, and its workers (vitest, Pest, pytest-xdist) kept the output pipes open; tools now run in their own process group, killed as a whole on timeout
- [x] FIX-048 - Type-check pass (2.2) dropped TypeScript 7 results: tsc 7 exits 2 on plain type errors where tsc 6 exited 1, and only 0 and 1 were usable; a tsc exit 2 now counts when it reports type errors, and stays dropped without any (a crash such as TS5033)
- [ ] FEAT-061 - API documentation (8.3) recognizes Fastify's `@fastify/swagger` (HiveMind scores N/A today: only FastAPI and L5-Swagger are known)
- [ ] FEAT-062 - Documentation-in-code (5.3) measures JSDoc/TSDoc coverage on JS/TS sub-projects (N/A today: no tool for JS/TS)
- [ ] CHORE-018 - Review the first audits of Trello-Board-Init, JobFlow, Triton and Stamped for false positives, criterion by criterion, as done for HiveMind
- [ ] CHORE-019 - Re-audit CC-Beacon once `web/` has a `package.json` (work in the CC-Beacon repository) and check the `web` sub-project is discovered and scored
- [x] DOCS-017 - Record the work left after the HiveMind coverage pass as roadmap lines
- [x] REFACTOR-003 - Bring the 9 radar-audit functions above cyclomatic complexity 10 (batch command, Trivy image lookup, scope, workspace discovery, container, deployment and SAST normalizers) down to 10 or less, behavior unchanged
- [x] REFACTOR-004 - Bring the 2 radar-dashboard functions above cyclomatic complexity 10 (last-point value label plugin, risk history tooltip label) down to 10 or less, behavior unchanged
- [x] REFACTOR-005 - Bring radar-online's registration request handler (cyclomatic complexity 17) down to 10 or less, behavior unchanged: IP limit, details cleaning and slug release extracted
- [x] CHORE-020 - Dependabot waits 7 days before proposing a newly published version (`cooldown` on the uv, npm, docker and github-actions entries), against malicious or unstable releases pulled in on day one; security updates are not delayed
- [x] FEAT-063 - Complexity hotspots (5.1) cross complexity with git churn (functions both complex and often changed), so 5.1 stops counting the same functions as 2.3; quality framework rule 5.1 updated
- [x] FEAT-064 - Show scores out of 100 everywhere a person reads them: `89/100` in the public and local badges, `89` in the gauges of the private and public reports (global, categories and criteria, anchors 0/20/.../100), score history on a 0-100 axis. Scores stay stored, served and published on 0 to 10 (no migration, publication contract unchanged, color bands unchanged); conversion at display only, through one shared badge message and one dashboard formatter. A percentage was set aside: it reads as a proportion, like test coverage
- [x] DOCS-019 - Add FEAT-064 (scores shown out of 100) to the roadmap
- [x] DOCS-020 - Close FEAT-056 as won't do
- [x] FEAT-065 - Badge JSON asks shields.io to cache it 10 minutes (`cacheSeconds: 600`, default 300), local and public badges
- [x] CHORE-021 - Spread the 7-day Dependabot cooldown (CHORE-020) to project-templates and the 10 other tracked repositories, which all carried the `dependabot-missing-cooldown` SAST finding (each under its own task ID; in HexaRot as its CHORE-022)
- [x] DOCS-018 - Record the 5.1 method review and the Dependabot cooldown rollout as roadmap lines
- [x] FIX-049 - Reverse proxy parity (7.2) ignored human verdicts: a service routed on one side only and marked false positive (radar-api and its dashboard, local tools by design per ADR 0014) still lowered the score; such services now leave the parity ratio, and N/A when none is left
- [x] FIX-050 - Dead code (5.2) flagged names a framework uses without a visible call: vulture findings on Pydantic/SQLModel fields (bases resolved through the project's own classes), SQLAlchemy `TypeDecorator` members and `[project.scripts]` entry points are dropped, with the count per reason kept in the tool output (Engineering-Radar: 44 findings dropped, radar-online 12 -> 1)
- [x] FIX-051 - Dead code (5.2) analyzed each uv workspace member alone, so a name used only by a sibling package was reported dead: vulture now also reads the other `[tool.uv.workspace]` members and keeps only the audited member's findings (Engineering-Radar radar-core: 13 -> 4 findings, 2 of them already dismissed)
- [x] CHORE-022 - Dead code (5.2): stop exporting three dashboard API types used only in their own file (`PublishedCategory`, `PublicName`, `RepositorySummary`)
- [ ] CHORE-023 - Clear the first portfolio-wide Dependabot sweep (2026-12-23): HiveMind runtime alerts (mysql2 via prisma, semver, minimatch), Stamped audit gate on a pillow CVE without a fix, dev-only `glob`/`minimatch` pulled by `js-beautify` and eslint in GeoChallenge-Tracker, Stamped, Summit-Stats and Triton (HexaRot: its own CHORE-023), same override in project-templates
- [x] CHORE-016 - Ignore `*.log` files, so a stray local audit log no longer marks every self-audit as dirty
- [x] CHORE-015 - Align the dashboard Node runtime on 26 LTS (CI, engines, @types/node, @tsconfig/node26)
- [x] CI-003 - Move the last GitHub Actions to their current major (create-pull-request 8, pnpm/action-setup 6), changelog workflow on Node 26, single Dependabot actions group
- [x] CI-004 - Raise the coverage floor from 80% to 85% (gates and docs)
- [x] CI-005 - Scan staged changes for secrets with gitleaks in the pre-commit hook
- [x] CI-006 - radar-audit fast tests run in parallel (pytest-xdist, one worker per runner core): the job held every pull request for about 8.5 minutes
- [x] CI-007 - Path-filtered CI jobs: on a pull request each job runs only when its part changed (radar-core, the lockfile and the workflow rerun every Python part), so a radar-api or dashboard change no longer waits for the radar-audit suite; pushes to main still run everything
- [x] DOCS-015 - Refresh stale docs: Node 26 in CONTRIBUTING, Python inventory note in the system design
- [x] CHORE-017 - Standard pull request template and PR title rule in CONTRIBUTING
- [x] DOCS-024 - Align the README introduction with the other portfolio projects (language menu, title, tagline, stack and quality badges, Concept)
- [x] DOCS-025 - Align the README sections with the other portfolio projects (names, order, one pictogram per section), add Getting started, Tech stack and Architecture, correct the Node.js version and the radar-online status
- [x] FIX-053 - Container image CVEs (4.4): remove the base image's unused `pip` from the three Python images, its vendored `setuptools` 70.3.0 carried their only fixable CVE (CVE-2025-47273)

## Section 11 - Scoring rules v1.1 and new criteria

Fix the existing scores first, then add the missing criteria. Reasons and rules in [ADR 0015](adr/0015-scoring-rules-v1-1.md). Tasks are listed in the planned order; the content of each new category is settled when its task starts.

- [x] DOCS-021 - Record the v1.1 scoring rules (ADR 0015) and plan this section

**1. Fix the existing scores**

- [x] FEAT-066 - Carry human verdicts and roadmap statuses across methodology versions (each criterion keeps a stable identity; dashboard trends follow categories by name)
- [x] FIX-052 - Improvement tasks are keyed by criterion and file without the repository, so two repositories with the same finding location share one task and its roadmap status; to fix before CHORE-024 re-scores the whole portfolio
- [x] FEAT-067 - Create Quality Framework v1.1 with its first rule: graduated severity score on 2.3, 4.1, 4.2, 4.3, 4.4 and 4.5: the worst item sets the range, the number of items to fix places the score in it
- [x] FEAT-068 - 7.3 refers to 4.5 and 8.2 refers to 1.2: shown in the report, without weight or findings
- FEAT-063 (Section 10) - 5.1 crosses complexity with git churn
- [x] CHORE-024 - Re-audit and re-score the portfolio under v1.1 once the rules above are merged, and record the before/after scores
- [x] REFACTOR-006 - Bring the 2 radar-audit normalizers above cyclomatic complexity 10 (dependency vulnerabilities, complexity hotspots) down to 10 or less, behavior unchanged

**2. Complete Security**

- [x] FEAT-069 - AuthN/authZ hygiene (4.6a): HTTP routes with no visible access check (FastAPI, NestJS, Fastify, Express, Laravel); Semgrep's authN/authZ rulesets were tried first and found nothing on access control
- [x] DOCS-022 - Design the checks that need a running application: they measure the deployed one, opt-in per run ([ADR 0016](adr/0016-deployed-application-checks.md)); a local application gives wrong scores
- [x] FEAT-070 - HTTP security headers (4.6b), first criterion measured on the deployed application: 100 minus the penalties of MDN HTTP Observatory, opt-in with `--allow-live-checks`
- [x] FIX-055 - A human decision on a finding was lost when the same commit was scored again without measuring its criterion (live checks off, tool failure): the finding is now kept until the criterion is measured again
- [x] FIX-056 - A reverted verdict could come back when the same commit was audited again, taken from an older commit: an audit no longer deletes findings, the next scoring replaces them after reading every human decision

**3. Quick wins**

- [x] DOCS-023 - Review category weights: Security and Testing keep theirs, categories with fewer than three criteria weigh less from v1.2 (ADR 0017)
- [ ] FEAT-071 - Category 12 - Configuration management (12.1 refers to 4.2) - creates Quality Framework v1.2 with the weights of ADR 0017, then the portfolio is audited again
- [ ] FEAT-072 - Category 15 - Technical debt (15.2 refers to 5.2)

**4. Data and dependencies**

- [ ] FEAT-073 - Category 13 - Data quality
- [ ] FEAT-074 - Category 11 - Dependency management (freshness needs the opt-in registry access of ADR 0012)

**5. Reuse the deployed application**

- [ ] FEAT-075 - Category 6 - Performance: frontend performance with Lighthouse (lifts the DOCS-005 deferral)
- [ ] FEAT-076 - Category 10 - API / UX / product quality

**6. Remaining criteria**

- FEAT-062 (Section 10) - JSDoc/TSDoc coverage (5.3)
- FEAT-061 (Section 10) - Fastify API documentation (8.3)
- [ ] FEAT-077 - Test quality / relevance (3.5), based on an LLM judgment
- [ ] FEAT-078 - Category 14 - Developer experience (14.2 refers to 7.2 for the shared part)
- [ ] FEAT-079 - Consistency of architectural style (1.4), based on an LLM judgment
