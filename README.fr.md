🇫🇷 Version française | [🇬🇧 English version](README.md)

---

# 📊 Engineering Radar

> *Suivi de la qualité et amélioration continue, fondés sur des preuves, pour un portfolio de dépôts : plus de 20 outils d'analyse reconnus, un référentiel de scoring versionné, des findings priorisés et des ré-audits qui prouvent les progrès réels.*

![Python](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3-4FC08D?logo=vuedotjs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
[![CI](https://github.com/MarvinLeRouge/Engineering-Radar/actions/workflows/ci.yml/badge.svg)](https://github.com/MarvinLeRouge/Engineering-Radar/actions/workflows/ci.yml)
[![Quality](https://img.shields.io/endpoint?url=https%3A%2F%2Fradar.marvinlerouge.dev%2Fapi%2Fusers%2Fmarvinlerouge%2Frepositories%2Fengineering-radar%2Fbadge)](https://radar.marvinlerouge.dev/u/marvinlerouge/engineering-radar)
[![License](https://img.shields.io/github/license/MarvinLeRouge/Engineering-Radar?cacheSeconds=3600)](LICENSE)

## 💡 Concept

**Engineering Radar** est une plateforme locale de pilotage de la qualité d'ingénierie conçue pour évaluer, comparer, prioriser et améliorer continuellement un ensemble de projets logiciels.

Le projet est conçu pour un développeur web fullstack travaillant sur plusieurs repositories et plusieurs stacks technologiques. Son objectif n'est pas de remplacer le jugement d'ingénierie par une note automatique, mais de combiner des analyses déterministes, une évaluation fondée sur des preuves, un référentiel de qualité versionné et une revue humaine au sein d'un système cohérent d'amélioration.

---

## 🎯 Fonctionnalités

### Disponibles

- Analyse de plusieurs repositories
- Référentiel de qualité et méthodologie de notation versionnés
- Findings fondés sur des preuves
- Intégration d'outils d'analyse statique et de sécurité
- Évaluation de l'architecture, de la qualité du code, de la maintenabilité, des tests, de la sécurité, de la CI/CD, de la documentation et de l'observabilité
- Backlog d'améliorations priorisé, alimenté automatiquement par les findings
- Onglet de roadmap vivante : statut des éléments, preuves de réalisation et export Markdown
- Historique du score et du risque pondéré par repository
- Dashboard local
- Verdicts humains sur les findings (faux positif, won't fix), avec une courte note, conservés d'un ré-audit à l'autre
- Auto-évaluation de Engineering Radar
- radar-online : rapports publics expurgés (score global et scores par catégorie uniquement), tendances et badge sur `radar.marvinlerouge.dev`, voir l'[ADR 0014](docs/adr/0014-radar-online-public-reports.md)

### Prévues

- Catégorie Performance (catégorie 6, différée : elle nécessite que le dépôt audité soit lancé)
- Catégories 10 à 15 : qualité API / UX / produit, gestion des dépendances, gestion de la configuration, qualité des données, developer experience, dette technique
- Analyse transversale des projets
- Tendances et snapshots historiques à l'échelle du portfolio
- Détection des findings résolus, nouveaux et en régression entre deux audits
- Comptes radar-online en libre-service : pages publiques d'inscription, récupération de clé API, dépublication et suppression de compte

---

## 🧱 Stack technique

| Couche | Technologie |
|---|---|
| Modèle de données | SQLite, SQLModel, Alembic |
| Moteur d'audit | Python 3.14, Typer, outils d'analyse externes lancés par `uvx`, `npx` et Docker (voir [Toolchain](docs/toolchain.fr.md)) |
| API | FastAPI, Uvicorn |
| Dashboard | Vue.js 3, TypeScript, Vite, Pinia, Chart.js |
| Observabilité | structlog, Sentry (optionnel) |
| Tests | pytest, Vitest, Playwright |
| Qualité du code | Ruff, mypy, ESLint, Oxlint, Prettier, pre-commit, gitleaks |
| Infrastructure | workspace uv, Docker Compose, Traefik, GitHub Actions |

---

## 🏗️ Architecture

| Composant | Rôle |
|---|---|
| `radar-core` | Modèle de données partagé et migrations, utilisés par tous les autres packages Python |
| `radar-audit` | CLI : lance les outils d'analyse sur un dépôt, puis transforme leurs résultats bruts en scores, findings et éléments de roadmap |
| `radar-api` | API qui fournit les résultats au dashboard et enregistre les verdicts humains |
| `radar-dashboard` | Dashboard web : rapport, roadmap et tendances de chaque dépôt |
| `radar-online` | Service hébergé qui publie les rapports expurgés, avec sa propre base |

Voir [docs/architecture.fr.md](docs/architecture.fr.md) pour la structure du projet et le détail de chaque composant.

---

## 🔭 Vision du projet

La gestion de plusieurs applications pose un problème difficile à résoudre repository par repository : les projets individuels peuvent progresser alors que le portfolio reste globalement hétérogène.

Engineering Radar vise à mettre en place une boucle continue :

```text
Repositories
     ↓
Analyse automatisée
     ↓
Preuves
     ↓
Évaluation de la qualité
     ↓
Priorisation
     ↓
Roadmap
     ↓
Implémentation
     ↓
Ré-audit
     ↺
```

Le système doit permettre de répondre notamment aux questions suivantes :

- Quel est l'état actuel de chaque repository ?
- Quel est l'état global du portfolio ?
- Quels problèmes sont communs à plusieurs projets ?
- Que faut-il corriger en priorité ?
- Quel est l'impact attendu par rapport à l'effort nécessaire ?
- La roadmap représente-t-elle encore l'état réel du code ?
- La qualité d'ingénierie progresse-t-elle réellement dans le temps ?

---

## 📐 Principes fondamentaux

### Les preuves avant la notation

Les notes doivent être appuyées autant que possible par des éléments observables. Les outils déterministes fournissent les mesures et les findings ; le jugement humain reste dans la boucle : un finding peut être marqué comme faux positif, les critères sont recalibrés au regard des faux positifs et faux négatifs observés, et tout critère reposant sur un jugement exige une confirmation humaine avant d'influer sur une note.

### Une méthodologie de qualité versionnée

Les catégories, critères, règles, pondérations, système de notation et modèle de confiance doivent être explicitement définis et versionnés.

Une note obtenue aujourd'hui doit rester réellement comparable avec une note obtenue ultérieurement. Les évolutions de la méthodologie doivent donc être tracées et ne doivent jamais modifier silencieusement les mesures historiques.

### Une vision à l'échelle du portfolio

L'objectif n'est pas de rendre techniquement identiques tous les repositories.

Le système doit identifier les principes d'ingénierie qui peuvent être homogénéisés tout en préservant les différences légitimes entre stacks, architectures et domaines fonctionnels.

### Une roadmap vivante

La roadmap n'est pas un simple document de planification statique. Elle doit refléter l'état réel des repositories, être mise à jour après les audits et les travaux d'implémentation, et maintenir une traçabilité entre findings, améliorations et validations.

### Local-first

Les repositories étant disponibles localement, le système doit privilégier l'analyse locale et éviter de transmettre inutilement du code source ou des secrets à des services externes.

### Réévaluation continue

Une amélioration n'est pas considérée comme terminée simplement parce que du code a été modifié. Le système doit pouvoir réévaluer les critères concernés et fournir des preuves que l'amélioration attendue a effectivement été obtenue.

---

## 🖥️ Environnement cible

Le système est initialement destiné à un développeur fullstack travaillant principalement avec des technologies telles que :

- Vue.js / Vue 3
- Python / FastAPI
- PHP / Laravel
- MongoDB et bases SQL
- Docker / Docker Compose
- Git / GitHub
- GitHub Actions

L'architecture doit rester consciente des spécificités des technologies utilisées sans rendre le modèle de qualité dépendant d'une stack particulière.

---

## 🛠️ Méthode de développement

Le projet sera développé par étapes explicites :

1. Définir l'architecture du système et la méthodologie de qualité.
2. Identifier et évaluer la toolchain d'analyse optimale.
3. Définir et versionner l'ensemble des catégories, critères, règles, pondérations et systèmes de notation.
4. Calibrer le framework sur un repository pilote.
5. Implémenter le moteur d'audit et le modèle de données.
6. Implémenter le dashboard local.
7. Auditer le portfolio.
8. Construire et maintenir la roadmap d'amélioration.
9. Ré-auditer régulièrement et mesurer les progrès réels.

La méthodologie doit être établie avant le premier audit complet du portfolio.

---

## 🚀 Démarrage

**Prérequis** : [uv](https://docs.astral.sh/uv/) (il installe Python 3.14 si besoin), Node.js 26 ou plus récent avec npm, Docker (certains outils d'analyse tournent dans un conteneur). Auditer un projet PHP demande aussi PHP et Composer.

Lister les dépôts à auditer dans `radar-audit/portfolio.yaml` (`repos_root` est leur dossier parent), puis :

```bash
git clone https://github.com/MarvinLeRouge/Engineering-Radar.git && cd Engineering-Radar
uv sync
npm ci --prefix radar-dashboard

export RADAR_DATABASE_URL="sqlite:///./radar.db"
uv run --package radar-core alembic -c radar-core/alembic.ini upgrade head   # crée la base

uv run radar-audit run some-repo --dry-run   # affiche les outils prévus, sans rien lancer
uv run radar-audit audit some-repo           # lance les outils, puis calcule les scores
```

Un audit lance aussi la suite de tests du dépôt audité, il peut donc durer plusieurs minutes.

Pour consulter les résultats, démarrer l'API et le dashboard dans deux terminaux, avec `RADAR_DATABASE_URL` défini dans le premier :

```bash
uv run --package radar-api uvicorn radar_api.main:app --reload   # http://localhost:8000
npm run dev --prefix radar-dashboard                             # http://localhost:5173
```

Enregistrer un verdict ou un statut depuis le dashboard demande aussi `RADAR_API_KEY`, à définir pour l'API et à saisir dans la page Settings du dashboard. Voir le [guide développeur](docs/guides/developer_guide.fr.md) pour les autres commandes, et [Opérations](docs/operations.fr.md) pour lancer les services avec Docker Compose.

---

## 🗺️ Feuille de route

**Implémentation du système en cours** (Section 5 de la roadmap), avec une partie des Sections 7 (backlog et roadmap) et 8 (suivi continu) déjà livrée.

Le modèle de données (`radar-core`) est stable et le moteur d'audit (`radar-audit`) est opérationnel. Il couvre actuellement 8 des 15 catégories du Quality Framework : 1 (Architecture & conception), 2 (Qualité du code), 3 (Tests & fiabilité), 4 (Sécurité), 5 (Maintenabilité), 7 (DevOps / CI-CD), 8 (Documentation) et 9 (Observabilité / opérations). La catégorie 6 (Performance) est différée, son unique critère nécessitant que le dépôt audité soit lancé ; les catégories 10 à 15 restent à faire.

Il implémente 31 critères répartis dans ces catégories. Chaque scoring produit des résultats par critère avec un état explicite (noté / non applicable / pas encore audité), des findings priorisés, des recommandations et des éléments de roadmap. Une API minimale (`radar-api`) les expose, avec un badge d'évaluation qualité, et le dashboard local (`radar-dashboard`) affiche le rapport, la roadmap et l'évolution du score et du risque de chaque repository.

Prochaines étapes : l'audit complet du portfolio, des indicateurs de ROI pour la roadmap, et la détection des findings résolus, nouveaux et en régression d'un ré-audit à l'autre. Voir [`docs/roadmap.fr.md`](docs/roadmap.fr.md) pour l'état détaillé et à jour.

---

## 📚 Documentation

- [Architecture](docs/architecture.fr.md) : vue d'ensemble, puis détail par composant (`radar-core`, `radar-audit`)
- [Quality Framework](docs/quality-framework.fr.md) : méthodologie versionnée (taxonomie, notation, modèle de confiance)
- [Toolchain](docs/toolchain.fr.md) : outils d'analyse évalués et sélectionnés par domaine
- [Roadmap](docs/roadmap.fr.md) : avancement section par section
- [Architecture Decision Records](docs/adr/) : décisions enregistrées individuellement
- [Guide développeur](docs/guides/developer_guide.fr.md) : installation locale, tests, pre-commit, CI
- [Contexte produit](docs/product-context.fr.md) : cadrage du problème et usage visé
- [Opérations](docs/operations.fr.md) : lancer les services et l'audit, données, logs, suivi des erreurs
- [Guide d'agrégation des logs](docs/guides/log-aggregation.fr.md) : installation optionnelle de Loki et Grafana pour les logs structurés
- README des packages : [`radar-core`](radar-core/README.fr.md), [`radar-audit`](radar-audit/README.fr.md), [`radar-api`](radar-api/README.fr.md), [`radar-dashboard`](radar-dashboard/README.fr.md), [`radar-online`](radar-online/README.fr.md)
- Langues : chaque guide existe en anglais et en français (`.fr.md`) ; les notes de conception et les ADR sont en anglais uniquement

---

## 🤝 Contribuer

Voir [CONTRIBUTING.fr.md](docs/i18n/fr/CONTRIBUTING.fr.md) pour l'installation, les tests, les conventions de branches et de commits, et le déroulé des pull requests.

---

## 📋 Licence

[MIT](LICENSE)
