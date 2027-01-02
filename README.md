[🇫🇷 Version française](README.fr.md) | 🇬🇧 English version

---

# 📊 Engineering Radar

> *Evidence-based quality tracking and continuous improvement for a portfolio of repositories: 20+ recognized analysis tools, a versioned scoring framework, prioritized findings, and re-audits that prove real progress.*

![Python](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3-4FC08D?logo=vuedotjs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
[![CI](https://github.com/MarvinLeRouge/Engineering-Radar/actions/workflows/ci.yml/badge.svg)](https://github.com/MarvinLeRouge/Engineering-Radar/actions/workflows/ci.yml)
[![Quality](https://img.shields.io/endpoint?url=https%3A%2F%2Fradar.marvinlerouge.dev%2Fapi%2Fusers%2Fmarvinlerouge%2Frepositories%2Fengineering-radar%2Fbadge)](https://radar.marvinlerouge.dev/u/marvinlerouge/engineering-radar)
[![License](https://img.shields.io/github/license/MarvinLeRouge/Engineering-Radar?cacheSeconds=3600)](LICENSE)

## 💡 Concept

**Engineering Radar** is a local-first engineering quality platform designed to assess, compare, prioritize, and continuously improve a portfolio of software projects.

The project is being designed for a fullstack web developer working across multiple repositories and technology stacks. Its purpose is not to replace engineering judgment with a generated score, but to combine deterministic analysis tools, evidence-based assessment, a versioned quality framework, and human review into a coherent improvement system.

---

## 🎯 Features

### Available

- Multi-repository analysis
- Versioned quality framework and scoring methodology
- Evidence-based findings
- Static analysis and security tooling integration
- Assessment of architecture, code quality, maintainability, testing, security, CI/CD, documentation and observability
- Prioritized improvement backlog, promoted automatically from findings
- Living roadmap tab: item status, done evidence and Markdown export
- Per-repository score and weighted risk history
- Local dashboard
- Human verdicts on findings (false positive, won't fix), with a short note, kept across re-audits
- Self-audit of Engineering Radar itself
- radar-online: public, sanitized reports (global and category scores only), trends and badge at `radar.marvinlerouge.dev`, see [ADR 0014](docs/adr/0014-radar-online-public-reports.md)

### Planned

- Performance category (category 6, deferred: it needs the audited repository's own running server)
- Categories 10 to 15: API / UX / product quality, dependency management, configuration management, data quality, developer experience, technical debt
- Cross-project analysis
- Portfolio-level trends and historical snapshots
- Detection of resolved, new and regressed findings between audits
- radar-online self-service accounts: public registration pages, API key recovery, unpublishing and account deletion

---

## 🧱 Tech stack

| Layer | Technology |
|---|---|
| Data model | SQLite, SQLModel, Alembic |
| Audit engine | Python 3.14, Typer, external analysis tools run through `uvx`, `npx` and Docker (see [Toolchain](docs/toolchain.md)) |
| API | FastAPI, Uvicorn |
| Dashboard | Vue.js 3, TypeScript, Vite, Pinia, Chart.js |
| Observability | structlog, Sentry (optional) |
| Testing | pytest, Vitest, Playwright |
| Code quality | Ruff, mypy, ESLint, Oxlint, Prettier, pre-commit, gitleaks |
| Infrastructure | uv workspace, Docker Compose, Traefik, GitHub Actions |

---

## 🏗️ Architecture

| Component | Role |
|---|---|
| `radar-core` | Shared data model and migrations, used by every other Python package |
| `radar-audit` | CLI: runs the analysis tools on a repository, then turns their raw results into scores, findings and roadmap items |
| `radar-api` | API serving the results to the dashboard and recording human verdicts |
| `radar-dashboard` | Web dashboard: report, roadmap and trends of each repository |
| `radar-online` | Hosted service publishing the sanitized reports, with its own database |

See [docs/architecture.md](docs/architecture.md) for the project structure and the detail of each component.

---

## 🔭 Project vision

Managing several applications creates a problem that is difficult to solve repository by repository: individual projects can improve while the portfolio as a whole remains inconsistent.

Engineering Radar aims to provide a continuous loop:

```text
Repositories
     ↓
Automated analysis
     ↓
Evidence
     ↓
Quality assessment
     ↓
Prioritization
     ↓
Roadmap
     ↓
Implementation
     ↓
Re-audit
     ↺
```

The system should make it possible to answer:

- What is the current quality of each repository?
- What is the overall state of the portfolio?
- Which problems are shared by several projects?
- What should be fixed first?
- What is the expected impact versus effort?
- Is the roadmap still representative of the actual codebase?
- Is engineering quality genuinely improving over time?

---

## 📐 Core principles

### Evidence before scoring

Scores must be supported by observable evidence whenever possible. Deterministic tools provide the measurements and findings; human judgment stays in the loop: findings can be marked as false positives, criteria are recalibrated against observed false positives and false negatives, and any judgment-based criterion requires human confirmation before it affects a score.

### Versioned quality methodology

The categories, criteria, rules, weights, scoring model, and confidence model must be explicitly defined and versioned.

A score obtained today must remain meaningfully comparable with a score obtained later. Changes to the methodology must therefore be tracked and must never silently alter historical measurements.

### Portfolio-level thinking

The objective is not to make every repository technically identical.

The system should identify where engineering principles can be standardized while preserving legitimate differences between stacks, architectures, and domains.

### Roadmap as a living representation

The roadmap is not a static planning document. It must reflect the actual state of the repositories, be updated after audits and implementation work, and provide a traceable relationship between findings, improvements, and validation.

### Local-first

Repositories are available locally. The system should prioritize local analysis and avoid transmitting source code or secrets to external services unnecessarily.

### Continuous reassessment

An improvement is not considered complete merely because code was changed. The system should be able to re-audit the affected criteria and provide evidence that the expected improvement actually occurred.

---

## 🖥️ Target environment

The initial system is intended for a fullstack web developer working primarily with technologies such as:

- Vue.js / Vue 3
- Python / FastAPI
- PHP / Laravel
- MongoDB and SQL databases
- Docker / Docker Compose
- Git / GitHub
- GitHub Actions

The architecture should remain technology-aware without making the quality model dependent on a particular stack.

---

## 🛠️ Development approach

The project will be developed in explicit stages:

1. Define the system architecture and quality methodology.
2. Discover and evaluate the optimal analysis toolchain.
3. Define and version the complete categories, criteria, rules, weights, and scoring system.
4. Calibrate the framework against a pilot repository.
5. Implement the audit and data model.
6. Implement the local dashboard.
7. Audit the portfolio.
8. Build and maintain the improvement roadmap.
9. Re-audit continuously and measure actual progress.

The methodology must be established before the first full portfolio assessment.

---

## 🚀 Getting started

**Prerequisites**: [uv](https://docs.astral.sh/uv/) (it installs Python 3.14 if missing), Node.js 26 or later with npm, Docker (some analysis tools run in a container). Auditing a PHP project also needs PHP and Composer.

List the repositories to audit in `radar-audit/portfolio.yaml` (`repos_root` is their parent folder), then:

```bash
git clone https://github.com/MarvinLeRouge/Engineering-Radar.git && cd Engineering-Radar
uv sync
npm ci --prefix radar-dashboard

export RADAR_DATABASE_URL="sqlite:///./radar.db"
uv run --package radar-core alembic -c radar-core/alembic.ini upgrade head   # create the database

uv run radar-audit run some-repo --dry-run   # show the planned tools, run nothing
uv run radar-audit audit some-repo           # run the tools, then compute the scores
```

An audit also runs the test suite of the audited repository, so it can take several minutes.

To browse the results, start the API and the dashboard in two terminals, with `RADAR_DATABASE_URL` set in the first one:

```bash
uv run --package radar-api uvicorn radar_api.main:app --reload   # http://localhost:8000
npm run dev --prefix radar-dashboard                             # http://localhost:5173
```

Recording a verdict or a status from the dashboard also needs `RADAR_API_KEY`, set for the API and entered in the dashboard's Settings page. See the [developer guide](docs/guides/developer_guide.md) for the other commands, and [Operations](docs/operations.md) to run the services with Docker Compose.

---

## 🗺️ Roadmap

**System implementation in progress** (roadmap Section 5), with parts of Sections 7 (backlog and roadmap) and 8 (continuous tracking) already delivered.

The data model (`radar-core`) is stable and the audit engine (`radar-audit`) is operational. It currently covers 8 of the 15 Quality Framework categories: 1 (Architecture & design), 2 (Code quality), 3 (Testing & reliability), 4 (Security), 5 (Maintainability), 7 (DevOps / CI-CD), 8 (Documentation) and 9 (Observability / operations). Category 6 (Performance) is deferred, since its only criterion requires the audited repository's own running server; categories 10 to 15 are still to come.

It implements 32 criteria across these categories. Each scoring run produces per-criterion results with an explicit scored / not applicable / not yet audited state, prioritized findings, recommendations and roadmap items. A minimal API (`radar-api`) serves them, with a quality-assessment badge, and the local dashboard (`radar-dashboard`) shows the report, the roadmap and the score and risk trends of each repository.

Next steps: the full portfolio audit, ROI indicators for the roadmap, and detection of resolved, new and regressed findings across re-audits. See [`docs/roadmap.md`](docs/roadmap.md) for the detailed, up-to-date status.

---

## 📚 Documentation

- [Architecture](docs/architecture.md): overview, plus per-component detail (`radar-core`, `radar-audit`)
- [Quality Framework](docs/quality-framework.md): versioned methodology (taxonomy, scoring, confidence model)
- [Toolchain](docs/toolchain.md): analysis tools evaluated and selected per domain
- [Roadmap](docs/roadmap.md): section-by-section progress
- [Architecture Decision Records](docs/adr/): individually recorded decisions
- [Developer guide](docs/guides/developer_guide.md): local setup, tests, pre-commit, CI
- [Product context](docs/product-context.md): problem framing and intended use
- [Operations](docs/operations.md): running the services and the audit, data, logging, error tracking
- [Log aggregation guide](docs/guides/log-aggregation.md): optional Loki and Grafana setup for the structured logs
- Package READMEs: [`radar-core`](radar-core/README.md), [`radar-audit`](radar-audit/README.md), [`radar-api`](radar-api/README.md), [`radar-dashboard`](radar-dashboard/README.md), [`radar-online`](radar-online/README.md)
- Languages: every guide exists in English and in French (`.fr.md`); design notes and decision records are in English only

---

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the setup, the tests, the branch and commit conventions, and the pull request process.

---

## 📋 License

[MIT](LICENSE)
