🇫🇷 Version française | [🇬🇧 English version](quality-framework.md)

---

# Quality Framework v1.2

> Statut : **v1.0 gelée, 2026-08-26 ; règles de notation v1.1 depuis le 2026-12-24, poids des catégories v1.2 depuis le 2027-01-02 (§6).** Revu point par point (taxonomie, archétypes de scoring, poids, pénalités critiques, gestion N/A/données manquantes, critères par catégorie, lacunes d'outillage) directement avec le développeur, la même discipline de revue appliquée à `open-decisions.md` pour la Phase 0. C'est la méthodologie de référence pour la Phase 3 (calibration pilote) et au-delà, selon les règles de versioning du §6.
>
> S'appuie sur `docs/system-design.md` (modèle de données §5, système de confiance §8, stratégie de versioning §9, repris tels quels, non répétés ici) et `docs/toolchain.md` (outils validés + candidats, Phase 1/Phase 2). Remplace `system-design.md`§6-7 comme référence faisant autorité pour la taxonomie/le scoring.

---

## 1. Taxonomie finale

Les 15 catégories de `system-design.md`§6 sont conservées telles quelles (défaut D8 : pas de fusion/scission sans preuve issue du pilote).

```text
1. Architecture & conception          9. Observabilité / opérations
2. Qualité du code                   10. API / UX / qualité produit
3. Tests & fiabilité                 11. Gestion des dépendances
4. Sécurité                          12. Gestion de la configuration
5. Maintenabilité                    13. Qualité des données
6. Performance                       14. Expérience développeur
7. DevOps / CI-CD                    15. Dette technique
8. Documentation
```

Trois critères sont déjà gelés depuis la revue Phase 0 et **ne sont pas redéfinis ci-dessous**, voir `system-design.md`§6 pour leur définition complète, cités ici uniquement par référence :

- **D11** : catégorie 7, « Reverse proxy / parité environnement local-prod (Traefik) »
- **D12** : catégorie 2, « Gate de qualité pre-commit (hooks lint / format / type-check) »
- **D13** : catégorie 10, « Qualité de design graphique/visuel »

Signaux de périmètre différé, inchangés, toujours non résolus à ce stade (le défaut D8 s'applique, ce sont les données du pilote Phase 3 qui décident, pas une décision de bureau) :
- Catégorie 9 (Observabilité) : périmètre restreint pour un profil de développeur solo, voir §4.9 ci-dessous.
- Catégorie 10 (API/UX/qualité produit) : candidate à la scission (« qualité du contrat API » vs « UX/Visuel/qualité produit » plus étroite), toujours provisoire.
- Catégorie 13 (Qualité des données) : périmètre restreint pour un profil de développeur solo, voir §4.13 ci-dessous.

---

## 2. Archétypes de scoring des critères

Chaque critère ci-dessous est étiqueté avec l'un des trois archétypes, afin que le catalogue n'ait pas à redériver la mécanique de scoring pour chaque critère, seuls les critères d'archétype A ont besoin de conditions de niveau sur mesure.

| Archétype | Échelle | Quand l'utiliser | Précédent |
|---|---|---|---|
| **A : Ancré** | 0/2/4/6/8/10, chaque niveau lié à une condition explicite basée sur des preuves | Critères de type jugement ou à sévérité échelonnée | Règle de base `system-design.md`§7 |
| **B : Couverture** | `score = (couvert / applicable) × 10`, calculé, pas fixé à la main | Sortie d'outil en pourcentage/ratio (taux de réussite lint, taux de réussite type-check, couverture de tests, couverture de matrice) | Formule `IN_PROGRESS` de D12, généralisée |
| **C : Adoption** | 4 états `DONE`(10) / `IN_PROGRESS`(calculé ou 5) / `TODO`(0) / `N/A`(exclu) | Critères « cette pratique est-elle en place », pas un gradient de qualité | D11, D12 |

Les trois alimentent la même agrégation par moyenne pondérée (§3). Le `N/A` de l'archétype C et les propres conditions N/A des archétypes A/B utilisent tous la règle de gestion N/A identique (§3), pas de mécanisme séparé.

**Note graduée par sévérité (v1.1 ; 2.3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6a)** : une forme de l'archétype A. Le pire élément fixe la note maximale (LOW 8, MEDIUM 6, HIGH 4, CRITICAL 2), et le nombre `n` d'éléments à corriger l'abaisse de moins de 2 points : `note = maximum - 2 × (n - 1) / (n + 3)`. Aucun élément donne 10. Raisons et unités comptées : [ADR 0015](adr/0015-scoring-rules-v1-1.md).

---

## 3. Modèle de scoring global

Finalise les points laissés ouverts dans `system-design.md`§7.

Toutes les notes de ce document sont sur 0 à 10, telles que calculées, stockées et publiées. Le dashboard, le rapport public, les badges, le rapport Markdown et la CLI les affichent sur 100, arrondies au plus proche (`8.9` se lit `89`, le badge `89/100`) ; les tranches de couleur ne changent pas.

### 3.1 Poids

- **Poids des catégories :** délibérément non uniformes, décidés le 2026-08-26 (pas un ajustement dérivé du pilote Phase 3, un choix de priorité direct du développeur, le poids est intrinsèquement normatif, contrairement aux seuils de mesure qui ont besoin de preuves) :
  - **Sécurité : 10%**
  - **Tests & fiabilité : 10%**
  - **Les 13 autres catégories : 80/13 ≈ 6,15% chacune** (répartition égale du reste)
  - Total : 100%, par construction.
  - C'est toujours un défaut initial ouvert à révision, pas gelé pour toujours, en particulier le poids de la catégorie 10 (API/UX/qualité produit, portant actuellement le critère de design graphique à confiance MOYENNE/FAIBLE selon D13) est explicitement signalé pour une repondération future une fois qu'un critère fournissant des données véritablement quantifiables devient disponible (par exemple un signal outillé d'accessibilité/régression visuelle remplaçant ou complétant la couche interprétative actuelle). D'autres catégories pourront être revisitées de la même façon à mesure que les lacunes d'outillage se comblent (§5). Enregistré comme une montée de version MINEURE selon `system-design.md`§9, sauf si un ajustement futur dépasse la tolérance de montée MAJEURE de cette section.
- **Poids des critères au sein d'une catégorie :** égaux par défaut sauf mention explicite contraire dans une entrée du catalogue ci-dessous.
- **Petites catégories (à partir de la v1.2, voir §6) :** sous trois critères, le poids d'une catégorie est proportionnel à leur nombre : deux tiers (4,1) pour deux critères (8, 10, 12, 15), un tiers (2,05) pour un seul (6). Les critères qui ne font que renvoyer à un autre ne sont pas comptés. Sécurité et Tests gardent 10. La somme des poids ne fait alors plus 100 % : seules leurs proportions comptent. Raisons et effets : [ADR 0017](adr/0017-category-weights-v1-2.md).

### 3.2 Pénalités critiques (liste concrète)

Revues et confirmées telles quelles, le 2026-08-26. Un ensemble défini et versionné de conditions plafonne le score d'une catégorie indépendamment de sa moyenne pondérée. Les quatre sont ancrées dans des outils déjà validés dans `docs/toolchain.md`, aucun nouvel outillage n'est supposé.

| # | Condition | Preuve | Catégorie plafonnée | Plafond |
|---|---|---|---|---|
| P1 | ≥1 secret confirmé trouvé dans l'historique Git suivi | Gitleaks (mode historique git, voir `toolchain.md`§Sécurité) | Sécurité | ≤ 2 |
| - | **Pré-filtre ajouté lors de la calibration pilote Phase 3 (GeoChallenge-Tracker, 2026-08-26) :** un hit brut Gitleaks `generic-api-key` dans un chemin `tests?/`/`test_*`, sur une variable nommée `fake_*`/`mock_*`/`dummy_*`, est un motif fort de fixture de test (6/6 hits sur ce pilote correspondaient, tous faux positifs sur des lignes comme `fake_token = "eyJ..."`) : un tel hit est maintenu à `PENDING_CONFIRMATION` (selon le gate de confirmation humaine, `system-design.md`§8) plutôt que compté comme « secret confirmé » pour P1 par défaut. Ceci restreint ce qui compte comme « confirmé » pour cette pénalité spécifique ; cela ne change pas les constats propres de Gitleaks ni les preuves brutes du critère 4.2. | - | - |
| - | **Pré-filtre élargi lors de la seconde calibration pilote (Summit-Stats, 2026-08-27) :** la même classe de faux positifs est réapparue, mais sur un motif de fichier différent, un hit `generic-api-key` sur `.env.prod.example` (un fichier gabarit committé, correspondant à une valeur d'apparence plausible comme `BCRYPT_ROUNDS=12`, pas un vrai secret). Ceci confirme que le motif n'est pas spécifique au nommage de tokens de test. Le pré-filtre couvre désormais aussi un hit dont le chemin de fichier correspond à `.env.*.example`/`.env.*.template`/`.env.*.sample`, maintenu à `PENDING_CONFIRMATION` sur la même base que le motif de fixture de test ci-dessus. | - | - |
| P2 | ≥1 CVE de sévérité CRITIQUE avec une version corrective connue disponible et non appliquée | Trivy (fs/image) / pip-audit / `pnpm audit` / `composer audit` | Sécurité | ≤ 4 |
| P3 | Un workflow CI existe et exécute la suite de tests, mais ce job échoue sur la branche par défaut (pas simplement absent) | actionlint + statut du job de test dérivé de la CI | Tests & fiabilité | ≤ 4 |
| P4 | Un gate de qualité pre-commit/CI est configuré (D12 `DONE`/`IN_PROGRESS`) mais des erreurs du type exact qu'il est censé bloquer sont présentes, mergées sur la branche par défaut | Constats Ruff / ESLint / PHPStan croisés avec les preuves D12 | Qualité du code | ≤ 5 |

Une catégorie plafonnée enregistre quand même sa valeur de moyenne pondérée non plafonnée à côté du plafond, afin que l'écart lui-même soit visible (pas juste le chiffre final), même principe que la génération de `Finding` par cellule de D12.

### 3.3 Gestion du N/A

Inchangé par rapport à `system-design.md`§7, rendu explicite aux deux niveaux : un critère (ou une catégorie entière, par exemple Performance pour un profil sans service runtime, voir §4.6) marqué `N/A` est exclu de la moyenne pondérée de son parent, son poids redistribué parmi les membres applicables restants, et la raison de l'exclusion enregistrée. Un dépôt n'est jamais pénalisé pour un critère ou une catégorie qui ne s'applique manifestement pas à lui.

### 3.4 Gestion des données manquantes

Inchangé par rapport à `system-design.md`§7 : un critère qui n'a pas pu être évalué (outil en échec, aucune preuve disponible) est enregistré comme absent, pas défaulté à 0 ni à N/A, et la confiance de la catégorie est dégradée en conséquence (la règle d'agrégation au minimum du §8 s'applique toujours).

### 3.5 Fraîcheur des preuves

Ajouté lors de la seconde calibration pilote Phase 3 (Summit-Stats, 2026-08-27). Un critère dont la preuve *pourrait* être lue depuis un artefact committé (un `coverage.xml`, `coverage-summary.json` committé, ou tout autre fichier de rapport généré que le dépôt cible suit) doit plutôt être évalué depuis une **exécution en direct effectuée par l'audit lui-même**, jamais en lisant directement cet artefact, même quand il est présent et que ses chiffres semblent plausibles. Cas confirmé : le `coverage.xml` committé de Summit-Stats montrait 73,97% de couverture d'instructions, apparemment en dessous du gate CI à 80% du dépôt lui-même ; un run `pest --coverage` frais a produit 91,4%, le fichier committé n'avait simplement pas été régénéré depuis un point antérieur de l'historique du dépôt. Un artefact périmé est indiscernable d'un artefact frais par simple inspection, ce n'est donc pas un jugement au cas par cas, c'est une règle permanente pour toute preuve générée par un outil pouvant devenir périmée entre deux commits (les rapports de couverture aujourd'hui, la même logique s'appliquerait par exemple à un SBOM committé ou un instantané d'audit de dépendances committé si l'un ou l'autre est un jour utilisé comme preuve). Voir la section Python de `toolchain.md` pour le détail au niveau de l'outil.

### 3.6 Périmètre de l'audit : tests et migrations

Ajouté le 2026-11-04 (FEAT-030). Certains critères jugent uniquement le **code applicatif** ; d'autres jugent **tout ce qui est commité**, parce que le risque qu'ils mesurent existe partout où se trouve le code. L'audit applique cette règle outil par outil : les tests et les migrations sont retirés de ce que l'outil analyse (et non filtrés de ses résultats après coup), afin que les ratios du type « fichiers propres / fichiers analysés » soient calculés sur le bon ensemble de fichiers.

**Zones** (définies une seule fois, dans `radar-audit/src/radar_audit/scope.py`) :

| Zone | Dossiers (toute l'arborescence en dessous) | Fichiers ailleurs |
|---|---|---|
| Tests | `tests/`, `test/`, `__tests__/`, `e2e/` | `test_*.py`, `*_test.py`, `conftest.py`, `*.spec.*`, `*.test.*` |
| Migrations | `alembic/` (seulement s'il contient un dossier `versions/`, la structure d'Alembic), `migrations/` (Django, `database/migrations/` de Laravel, Flask-Migrate) | aucun |

**Par critère** :

| Critère | Outils | Tests | Migrations |
|---|---|---|---|
| 1.3 Distribution de la taille des modules | radon raw, comptage statique des lignes | exclus | exclues |
| 2.2 Passe de type-checking | mypy, tsc / vue-tsc, PHPStan | exclus | exclues |
| 2.3 Complexité cyclomatique, 5.1 Points chauds de complexité | radon cc, complexité ESLint, PHPMD (5.1 : plus l'historique git) | exclus | exclues |
| 2.5 Duplication de code | jscpd | exclus | exclues |
| 5.2 Code mort / exports inutilisés | vulture, knip | analysés, mais leurs propres findings sont écartés (voir plus bas) | exclues |
| 5.3 Documentation dans le code (docstrings) | docvet, phpdoc-checker | exclus | exclues |
| 2.1 Taux de passage du linter | Ruff, ESLint | **gardés** | exclues |
| Sécurité (secrets, SAST, vulnérabilités des dépendances et des images, durcissement des Dockerfile) | gitleaks, Semgrep, pip-audit, pnpm audit, composer audit, Trivy, Hadolint | **gardés** | **gardées** |
| Sécurité (contrôle d'accès des routes) | heuristique sur les routes | **exclus** | sans effet |
| Tests & fiabilité (unitaires, intégration, E2E) | pytest, Vitest, Pest, Playwright | mesurés sur les tests eux-mêmes | sans objet |

**Pourquoi** :
- **Les tests** ne sont pas du code livré. Une longue fonction de test paramétrée n'est pas de la complexité du produit, les fixtures sont censées se répéter, les helpers de test paraissent inutilisés à un outil de code mort, et la plupart des projets ne type-checkent que `src/` (c'est le cas du mypy en pre-commit de ce dépôt). Les tests restent dans le périmètre du lint (c'est du code maintenu) et de la sécurité : un vrai identifiant commité dans une fixture de test reste une fuite.
- **Le code mort fait exception** au principe « retiré de ce que l'outil analyse » : un outil de code mort doit voir les tests comme appelants, sinon le code utilisé seulement par les tests serait signalé comme mort. Les tests sont donc analysés, et seuls les findings situés dans des fichiers de test sont écartés (sur Engineering-Radar, les exclure de l'analyse faisait signaler par vulture une soixantaine de champs de modèles de `radar-core` comme inutilisés). C'est sans risque parce que le code mort se note sur un nombre d'éléments, pas sur un ratio de fichiers.
- **Les migrations** sont figées une fois appliquées : on ne les refactorise jamais, leurs variables `revision` / `down_revision` au niveau du module sont lues par Alembic et paraissent inutilisées à vulture, et un dossier nommé `alembic/` masque le paquet `alembic` installé aux yeux de mypy (`Module "alembic" has no attribute "op"`, un faux positif de l'audit lui-même, constaté sur ce dépôt). Elles restent dans le périmètre de la sécurité : une migration peut toujours contenir un secret ou une requête injectable.

**Impact sur les notes** : exclure ces zones retire des findings, donc les notes des critères ci-dessus montent à partir du premier audit lancé le 2026-11-04 ou après. Sur Engineering-Radar, les findings de type-checking sont passés de 2156 au seul nombre du code applicatif (voir la pull request FEAT-030 pour le tableau avant/après). Cette marche sur les courbes de tendance est un changement de règles, pas une amélioration du code : comparer des notes de part et d'autre de cette date en gardant cela en tête.

**Limites connues** : la détection se fait sur les noms, donc un module utilitaire nommé `test_*.py` ou un paquet applicatif nommé `test/` est traité comme des tests (`*.spec.*` / `*.test.*` ne visent que des fichiers de code, donc `openapi.spec.yaml` n'est pas concerné). Pint (lint PHP) n'a pas d'option d'exclusion en ligne de commande, les migrations Laravel sont donc toujours analysées par lui. La règle de type-checking ne lit pas la configuration propre à chaque projet (`files` de mypy, `include` du tsconfig) : un projet qui type-checke volontairement ses tests est jugé sans eux.

---

## 4. Catalogue des critères

Par catégorie : objectif, archétype, preuve/outil, note de poids, confiance de base, faux positifs / lacunes. Les critères déjà gelés (D11, D12, D13) sont cités, pas répétés.

### 4.1 Architecture & conception

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 1.1 | Direction / circularité des dépendances | A | dependency-cruiser (JS/TS), pydeps (Python), comptage de cycles. 0 cycle=10, 1-2=6, 3-5=4, >5=2 | HAUTE | FP : certains frameworks (ex. cross-refs du store Vuex) utilisent des motifs bidirectionnels intentionnels, maintenu au gate de confirmation (`system-design.md`§8) uniquement si cela pousserait le score vers sa bande supérieure |
| 1.2 | Documentation d'architecture présente | A | Présence de `DESIGN.md`/`ARCHITECTURE.md`/ADR et longueur non triviale | MOYENNE | Présence vérifiée, pas exactitude par rapport au code actuel |
| 1.3 | Distribution de la taille des modules | B | radon (proxy LOC/complexité Python) ; JS/PHP : aucun outil dédié validé pour l'instant, comptage LOC statique seulement | MOYENNE | Le LOC est un proxy faible de modularité ; outillage complet JS/PHP signalé comme lacune (§5) |
| 1.4 | Cohérence du style architectural | A | Couche de jugement LLM étroite, restreinte à « style unique dominant vs visiblement mixte », même discipline que le principe de tranche étroite de D13 | FAIBLE | Le gate de confirmation humaine s'applique dès que cela pousse vers la bande supérieure |

### 4.2 Qualité du code

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 2.1 | Taux de réussite propre du linter | B | Ruff / ESLint / PHPStan, constats vs fichiers scannés | HAUTE | S'exécute avec la propre config du dépôt, voir note `toolchain.md` sur ESLint |
| 2.2 | Réussite du type-checking | B | mypy / `tsc --noEmit` / PHPStan | HAUTE | |
| 2.3 | Complexité cyclomatique | A | radon (Python, validé). JS : règle ESLint `complexity`, config détenue par l'audit (candidat). PHP : ruleset PHPMD `codesize` (candidat). Note graduée (§2) : 11-20 au plus 8, 21-30 au plus 6, 31-40 au plus 4, 41 et plus au plus 2, abaissée par le nombre de fonctions au-dessus de 10 | HAUTE (Python) / MOYENNE-en-attente-de-smoke-test (candidats JS, PHP identifiés le 2026-08-26, pas encore validés) | Candidats ajoutés à `toolchain.md`, toujours une lacune jusqu'au smoke-test (§5). Adopté, voir l'amendement du 2026-11-06 (§6). |
| 2.4 | Gate de qualité pre-commit | C | Voir D11/D12, référencé de façon croisée, pas redéfini | - | |
| 2.5 | Duplication de code | A | jscpd (candidat, outil unique couvrant Python/JS-TS/PHP/Vue, MIT à confirmer, activement développé) | - | Lacune jusqu'au smoke-test (§5). Rejeté : PMD-CPD (nécessite un runtime JVM, aucun avantage sur jscpd ici). Adopté, voir l'amendement du 2026-11-06 (§6). |

### 4.3 Tests & fiabilité

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 3.1 | Tests unitaires présents & passants, avec couverture | B | pytest+coverage / Vitest / Pest, taux de réussite et % de couverture | HAUTE | |
| 3.2 | Tests d'intégration | A | Un fichier de test backend est un test d'intégration s'il est sous un chemin d'intégration, porte le marqueur pytest, ou atteint une vraie dépendance : une vraie base de données (engine, migrations, client Prisma/pg/TypeORM, traits de base de données Laravel) ou l'application via un client HTTP sans mocker son propre code (TestClient, supertest, Fastify inject, appels HTTP Laravel) ; les fixtures Python sont suivies à travers `conftest.py`. Avec des routes d'API (FastAPI, NestJS, Fastify/Express, Laravel), la note est la part des groupes de routes (premier segment du chemin) atteints par au moins un test d'intégration : 0 % = 0, jusqu'à 25 % = 4, 50 % = 6, 75 % = 8, au-delà = 10 ; le finding liste les groupes qu'aucun test d'intégration n'atteint. Sans routes d'API, la part des fichiers d'intégration parmi les fichiers de test backend : 0 % = 0, jusqu'à 10 % = 4, 25 % = 6, 50 % = 8, au-delà = 10. Les fichiers de test frontend et e2e/smoke sont écartés | MOYENNE | Lecture statique : un groupe compte comme atteint dès qu'un chemin de test contient son nom comme segment (un routeur monté sous un préfixe ailleurs est donc reconnu), les chemins construits uniquement à partir de variables ne sont pas vus, les groupes sont mis en commun entre sous-projets, les fixtures définies dans une classe ou un module helper ne sont pas suivies. Tranches des routes calées sur les 8 dépôts du portfolio qui ont une API |
| 3.3 | Tests E2E | C | Playwright présent & câblé dans la CI = `DONE` ; présent mais pas en CI = `IN_PROGRESS` ; absent = `TODO` pour les dépôts orientés web, `N/A` pour les dépôts sans UI | MOYENNE | Présence/câblage seulement, l'exécution n'est pas vérifiée dans le smoke test Phase 1 (`toolchain.md`) |
| 3.4 | La CI exécute la suite de tests | C | Dérivé d'actionlint : une étape de workflow invoque pytest/Vitest/Pest | HAUTE | |
| 3.5 | Qualité / pertinence des tests | A | Couche de jugement LLM étroite (assertions significatives vs tautologiques) | FAIBLE | Le gate de confirmation humaine s'applique à la bande supérieure |

### 4.4 Sécurité

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 4.1 | Vulnérabilités de dépendances (CVE) | A | pip-audit / `pnpm audit` / `composer audit`. Note graduée (§2) sur les paquets à mettre à jour, par sous-projet ; les vulnérabilités sans correctif plafonnent seulement le score à 8 | HAUTE | Alimente P2 (§3.2) |
| 4.2 | Secrets dans l'historique suivi | A | Gitleaks, mode historique git. Note graduée (§2) sur les secrets confirmés, toujours dans la fourchette CRITICAL ; des faux positifs probables seuls donnent 8 | HAUTE | Alimente P1 (§3.2) |
| 4.3 | Constats SAST | A | Semgrep. Note graduée (§2) sur chaque occurrence | HAUTE | Taux de FP suivi par règle via la boucle de feedback `human_verdict` de D14 |
| 4.4 | Vulnérabilités d'image conteneur | A | Scan d'image Trivy, HIGH/CRITICAL. Note graduée (§2) sur les paquets à mettre à jour, par image ; les vulnérabilités sans correctif amont plafonnent seulement le score à 8 et restent dans le risque pondéré, affichées à part comme non corrigeables maintenant | HAUTE | `N/A` si aucune image construite localement (précondition `toolchain.md`) |
| 4.5 | Durcissement du Dockerfile | A | Hadolint. Note graduée (§2) sur chaque constat | HAUTE | |
| 4.6a | Hygiène AuthN/AuthZ | A | Heuristique sur les routes (`route-auth-heuristic`) : routes HTTP FastAPI, NestJS, Fastify, Express et Laravel sans contrôle d'accès visible. Note graduée (§2) sur chaque route : HIGH pour une écriture, LOW pour une lecture ou un WebSocket | MOYENNE | Les routes de connexion, de santé, de documentation, la page d'accueil et les fichiers statiques sont écartés. Un dépôt qui ne protège rien reçoit un seul finding HIGH, puis `N/A` si ce finding est écarté. `N/A` sans route HTTP. Indique si un contrôle existe, pas s'il est correct |
| 4.6b | En-têtes de sécurité HTTP | A | mdn-http-observatory 1.7.2 sur la page d'accueil de l'application déployée : 100 moins les pénalités du scan, sans ses bonus, jamais sous 0 | MOYENNE | Un finding par test en échec : HIGH à partir de 40 points, MEDIUM à partir de 20, LOW en dessous ; un finding écarté rend ses points. Sur activation à chaque audit (`--allow-live-checks`). Adresse lue dans la règle `Host(...)` du fichier compose de production, `N/A` sans adresse lisible ; site injoignable ou option absente : pas encore audité ([ADR 0016](adr/0016-deployed-application-checks.md)). Seule la page d'accueil est mesurée, et la version déployée peut différer du commit audité |

### 4.5 Maintenabilité

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 5.1 | Points chauds de complexité | A | 2.3 demande si du code est trop complexe, 5.1 par où commencer : nombre de fonctions de complexité supérieure à 10 dont le fichier a été modifié par au moins 5 commits dans les 180 jours précédant le commit audité (merges exclus). 0 : 10, 1-2 : 8, 3-5 : 6, 6-10 : 4, 11 et plus : 2 ; compté par sous-projet et par outil, le pire fixe la note | HAUTE (Python) / MOYENNE-en-attente-de-smoke-test (candidats JS, PHP) | Non noté sans historique git exploitable (clone superficiel). Le churn est compté par fichier, et un fichier renommé repart de zéro. Adopté, voir l'amendement du 2026-11-06 (§6). |
| 5.2 | Code mort / exports inutilisés | A | knip (JS, validé). Python : vulture (candidat, MIT, activement maintenu). PHP : ruleset PHPMD `unusedcode` (candidat) | HAUTE (JS) / MOYENNE-en-attente-de-smoke-test (candidats Python, PHP identifiés le 2026-08-26, pas encore validés) | vulture rapporte une confiance par constat (60-100%) qui vaut la peine d'être remontée telle quelle ; toujours une lacune jusqu'au smoke-test (§5). Adopté, voir l'amendement du 2026-11-06 (§6). |
| 5.3 | Documentation dans le code (couverture docstring/commentaire) | B | Python : `docvet` (candidat, MIT, 2026) préféré à `interrogate` (plus ancien, maintenance disputée par un outil concurrent). PHP : `php-censor/phpdoc-checker` (candidat, BSD-2-Clause). JS/TS : aucun candidat trouvé, les outils de « couverture » existants y mesurent la couverture de type TS, pas la présence de commentaires | - | Python/PHP : lacune jusqu'au smoke-test (§5). JS/TS : véritable lacune ouverte, aucun outil identifié. Python/PHP adoptés, voir l'amendement du 2026-11-06 (§6). |

### 4.6 Performance : **partiellement résolue, backend/BDD explicitement hors périmètre**

Revu le 2026-08-26 : la performance frontend et la performance backend/BDD ne sont pas le même type de problème et sont traitées différemment, pas regroupées dans une seule catégorie différée.

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 6.1 | Performance frontend | A | Lighthouse, échelonné par score (90-100→10, 70-89→6-8, 50-69→4, <50→2/0) | MOYENNE | `N/A` pour les dépôts sans UI (même population que D13). Outil candidat, **pas encore smoke-testé**, ajouté à `docs/toolchain.md` comme candidat en attente d'une validation façon Phase 1, même statut que Playwright déjà (nécessite un serveur actif, une étape de build, un navigateur headless). Des doutes qui méritent d'être portés, pas glissés sous le tapis : (a) **reproductibilité**, les scores Lighthouse sont connus pour varier d'une exécution à l'autre selon la charge machine/les conditions réseau, ce qui va à l'encontre du principe de stabilité des scores déjà appliqué ailleurs (D7) ; ceci nécessite une mitigation explicite (par exemple moyenner N exécutions, ou un environnement fixe à ressources contraintes) avant que le critère puisse être fiable à confiance HAUTE ; (b) **exhaustivité**, le score de performance de Lighthouse couvre uniquement les métriques de chargement de page (LCP, TBT, CLS, etc.), pas la logique métier ni la performance d'interaction, donc un score élevé est un signal étroit, limité au temps de chargement, pas « ce frontend performe bien » au sens plein. |

**Implémentation de 6.1 reportée, 2026-09-30 : conservée comme objectif actif, pas exclue.** Au moment de l'incrément 2.6, le brainstorming a montré que 6.1 serait le premier critère de tout le système à exiger que le serveur du dépôt audité tourne réellement (build, service et navigateur headless), contrairement à tous les autres critères, qui relèvent de l'analyse statique pure. C'est une vraie question d'architecture (comment radar-audit peut lancer sans risque une étape de build et de service pour des stacks de dépôts hétérogènes et non fiables), qui mérite sa propre séance de conception plutôt qu'une improvisation dans un incrément de catégorie ordinaire. Décision : laisser 6.1 en `not_yet_audited` pour l'instant (c'est littéralement vrai, et ce n'est pas une exclusion déguisée) et y revenir dans un incrément futur, une fois que le mécanisme d'exécution en direct aura sa propre conception. C'est explicitement différent de l'exclusion de la performance backend/BDD ci-dessous, qui est permanente sauf événement déclencheur ; 6.1 reste dans le backlog.

**Performance backend / BDD : aucun critère défini en v1.0, pas `N/A`.** Discuté et décidé le 2026-08-26 : contrairement aux autres lacunes du §5 (où un outil manque simplement mais le critère lui-même est bien défini), la performance backend/BDD n'a pas de *définition* établie pour commencer, il n'existe pas de seuil absolu objectif (« assez rapide ») sans un SLA par projet, et aucun dépôt du périmètre n'en définit un. Le seul mécanisme plausible est un **détecteur de dérive/régression auto-référentiel** (stocker une référence min/max/médiane par dépôt au moment de l'audit, comparer les audits ultérieurs à celle-ci) plutôt qu'un score de qualité absolu 0-10, ceci réutilise l'entité `Snapshot` existante (`system-design.md`§5, déjà prévue pour « l'état au moment de l'audit, pour comparaison de tendance ») mais est architecturalement différent de tous les autres critères de ce framework :

- Il ne peut produire aucun signal lors du premier audit d'un dépôt (pas encore de référence à laquelle comparer).
- Il mesure la *stabilité relative à l'historique propre du dépôt*, pas la qualité absolue, un dépôt qui a toujours été lent apparaîtrait comme « stable », jamais comme « mauvais ».
- Il nécessite un protocole de benchmark reproductible (quelle requête, quelles conditions) qu'aucun outil validé dans `docs/toolchain.md` ne fournit actuellement.

Compte tenu de ces trois limitations structurelles, la performance backend/BDD est **exclue entièrement du Quality Framework v1.0, délibérément, pas différée comme une lacune d'outillage**. La revisiter ne vaut la peine que si/quand le développeur définit des cibles de performance concrètes par projet, à ce moment-là le mécanisme basé sur la dérive ci-dessus est un point de départ plausible, documenté ici comme une idée, pas construit.

### 4.7 DevOps / CI-CD

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 7.1 | Présence & santé de la CI | A | Workflow GH Actions présent + actionlint propre | HAUTE | |
| 7.2 | Reverse proxy / parité local-prod | C | Voir D11, référencé de façon croisée, pas redéfini | - | |
| 7.3 | Durcissement de la construction de conteneur | - | Renvoie à 4.5, qui note les mêmes constats Hadolint | - | Affiché `N/A` avec la raison : ni poids, ni score, ni finding propre |
| 7.4 | Automatisation du déploiement | C | Un workflow GitHub Actions, quel que soit son nom, avec une étape de push vers un registre (`docker/build-push-action` avec `push` activé, ou `docker push`) ; 5 quand un workflow construit une image ou porte un nom de déploiement, release ou push sans pousser ; `N/A` pour les dépôts sans service de longue durée (même logique N/A que D11) | MOYENNE | Présence seulement, aucune vérification runtime des déploiements réels (l'accès API GitHub de D6 pourrait plus tard vérifier l'historique d'exécution) |

### 4.8 Documentation

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 8.1 | Exhaustivité du README | A | Heuristique : présence des trois sections standards (installation, usage, aperçu d'architecture), chacune nommée par un titre avec un synonyme courant ("Installation", "Quick start" pour installation et usage, "How it works"...) ou par une ligne qui renvoie vers une doc `.md` locale existante et la nomme (un README qui pointe vers ses propres guides) ; les titres dans les blocs de code sont ignorés. 10 pour les trois, 7 pour une partie, 4 pour aucune, 0 sans README | MOYENNE | |
| 8.2 | Documentation d'architecture | - | Renvoie à 1.2, qui note le même document | - | Affiché `N/A` avec la raison : ni poids, ni score, ni finding propre |
| 8.3 | Documentation d'API | C | Schéma OpenAPI/Swagger présent & servi (auto-docs FastAPI, Laravel L5-Swagger) ; `N/A` pour les dépôts sans API | MOYENNE | |

### 4.9 Observabilité / opérations : périmètre restreint (selon le signal D8/§1)

Délibérément cadré pour un profil de développeur solo, pas une stack d'observabilité d'entreprise.

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 9.1 | Logging structuré | A | Heuristique : bibliothèque/formatter de logging structuré vs `print`/`console.log` nu | MOYENNE | Heuristique basée sur grep, aucun outil dédié validé |
| 9.2 | Intégration de suivi d'erreurs | C | SDK Sentry (ou équivalent) présent & configuré, exemple réel déjà observé sur Triton (`sentry-sdk` dans ses dépendances) lors du smoke test Phase 1 | MOYENNE | Présence ≠ correctement câblé (par exemple un DSN factice) |
| 9.3 | Endpoint de health-check | C | Route `/health`/`/healthz` présente ; `N/A` pour les dépôts sans service longue durée (même logique N/A que D11) | MOYENNE | |

### 4.10 API / UX / qualité produit : provisoire (candidate à la scission selon D8)

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 10.1 | Qualité de design graphique/visuel | A | Voir D13, référencé de façon croisée, pas redéfini | - | |
| 10.2 | Cohérence du contrat API | A | Spectral, ruleset intégré `spectral:oas` (candidat, Apache 2.0, activement maintenu) | - | Nécessite un fichier de spec OpenAPI exporté (précondition plus légère qu'un serveur actif, même classe que pytest, voir `toolchain.md`) ; lacune jusqu'au smoke-test (§5) |
| 10.3 | Accessibilité (WCAG) | - | Déjà partie de la couche factuelle de D13 | - | Pas un critère séparé, évite le double comptage |

### 4.11 Gestion des dépendances

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 11.1 | Fraîcheur des dépendances | B | `pip list --outdated` / `npm`&`pnpm outdated` / `composer outdated` (D15, `toolchain.md`) | HAUTE | Conditionné par l'opt-in d'accès registre de D15 ; `N/A` quand l'accès n'est pas accordé pour un run (jamais scoré silencieusement), et `N/A` pour les dépôts non pinnés sans fichier de lock selon le constat JobFlow dans `toolchain.md` |
| 11.2 | Conformité des licences | A | Python : `pip-licenses` (candidat, MIT, activement maintenu). JS : `license-checker-evergreen` (fork maintenu, candidat). PHP : `composer licenses --format=json` (natif, outil déjà validé, aucun nouveau risque) | - | Contrairement à 11.1, aucun appel réseau nécessaire (lit les métadonnées de paquets déjà installés/verrouillés), pas conditionné par D15. Python/JS : lacune jusqu'au smoke-test (§5) ; PHP : effectivement prêt, réutilise une commande déjà validée |
| 11.3 | Empreinte des dépendances | A | Comptage brut de dépendances relatif à la taille du dépôt | FAIBLE | Aucune référence établie pour l'instant, nécessite des données de calibration Phase 3 sur le portfolio lui-même avant que ce critère soit fiable |

### 4.12 Gestion de la configuration

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 12.1 | Secrets jamais codés en dur | - | Renvoie à 4.2, qui note la même preuve | - | Affiché `N/A` avec la raison : ni poids, ni note, ni finding propres |
| 12.2 | Séparation des environnements | A | Modèles de fichiers d'environnement versionnés. Dépôt avec un fichier compose de production : un modèle local (`.env.example`) et un de production (`app.env.example`, `secrets.env.example`, `.env.prod.example`) → 10, un seul → 5, aucun → 0. Autre dépôt : un modèle → 10, aucun → 0 | MOYENNE | Les modèles de test sont ignorés. `N/A` si aucune variable d'environnement n'est lue et qu'il n'y a aucun modèle |
| 12.3 | Validation de la config au démarrage | C | Lue dans le code source : un schéma (Pydantic Settings, zod, Joi, envalid) → 10, au moins une variable obligatoire contrôlée à la main → 5, aucun contrôle → 0 | MOYENNE | Les tests, les scripts de seed, la configuration de build et le frontend sont ignorés. `N/A` si aucune variable d'environnement n'est lue. La meilleure preuve du dépôt l'emporte : un service sans schéma peut être masqué par un autre |

### 4.13 Qualité des données : périmètre restreint (selon le signal D8/§1)

Délibérément cadré pour un profil de développeur solo, pas des critères de gouvernance de données d'entreprise.

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 13.1 | Versioning du schéma/des migrations | C | Répertoire de migrations avec fichiers séquentiels horodatés (Laravel, Alembic, Django) | HAUTE | Structurel, déterministe |
| 13.2 | Validation des entrées aux frontières | A | Heuristique : modèles Pydantic sur les routes FastAPI / classes `FormRequest` Laravel | MOYENNE | Aucun outil dédié validé (candidat : règles Semgrep personnalisées, pas encore construites) |
| 13.3 | Qualité des données/fixtures de test | C | Motif Faker/factory présent pour les tests vs littéraux codés en dur, exemple réel observé sur Summit-Stats (`fakerphp/faker`, répertoire factories) | MOYENNE | |

### 4.14 Expérience développeur

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 14.1 | Documentation d'onboarding | A | Présence de `CONTRIBUTING.md` / script d'installation, exemple réel sur Summit-Stats (script `"setup"` de `composer.json` chaînant install+migrate+build) | MOYENNE | |
| 14.2 | Reproductibilité du dev local | A | Partage la preuve avec 7.2 (D11) plus la présence d'un profil dev Docker Compose | MOYENNE | Référence croisée, pas pondéré deux fois |
| 14.3 | Standardisation des scripts/tâches | A | Scripts `package.json`/`composer.json` ou `Makefile` couvrant le cycle de vie courant (dev, test, lint, build) | HAUTE | Vérification de présence structurelle |

### 4.15 Dette technique

| # | Critère | Archétype | Preuve / outil | Confiance | Notes |
|---|---|---|---|---|---|
| 15.1 | Densité de TODO/FIXME | A | Comptage basé sur grep, normalisé par KLOC | HAUTE (comptage brut) / FAIBLE (classification de sévérité) | La densité elle-même est déterministe ; classifier un TODO donné comme dette réelle vs note légitime à venir nécessite une couche interprétative étroite, gardée séparée du signal brut à confiance HAUTE |
| 15.2 | Code mort/inatteignable | A | Partage la preuve avec 5.2 | HAUTE (JS) / MOYENNE-en-attente-de-smoke-test (candidats Python, PHP) | Référence croisée, pas pondéré deux fois |
| 15.3 | Actualité de la version framework/runtime | A | Version de moteur pinnée vs réellement en cours d'exécution, exemple réel déjà observé lors de la Phase 1 (`npm warn EBADENGINE` sur HexaRot/Summit-Stats, une discordance `engines` vs runtime installé remontée en effet de bord d'autres exécutions d'outils) | HAUTE | |

---

## 5. Lacunes ouvertes reportées (explicites, pas silencieuses)

Un dépôt ne doit jamais être pénalisé pour une lacune qui est la faute du système d'audit, pas la sienne. Les critères sans outil validé sont scorés `N/A` (pas 0, pas silencieusement ignorés) jusqu'à ce qu'une future passe d'outillage comble la lacune :

- **2.3 / 5.1 / 15.2** : détection de complexité cyclomatique et de code mort pour JS et PHP, plus code mort pour Python. Candidats identifiés le 2026-08-26 (règle ESLint `complexity` en config détenue par l'audit pour la complexité JS, PHPMD `codesize`/`unusedcode` pour la complexité+code mort PHP, vulture pour le code mort Python, tous ajoutés à `toolchain.md`), mais aucun smoke-testé pour l'instant, donc toujours compté comme une lacune jusqu'à validation.
- **2.5** : détection de duplication de code. Candidat identifié le 2026-08-26 : jscpd (outil unique, Python/JS-TS/PHP/Vue), ajouté à `toolchain.md`, pas smoke-testé.
- **5.3** : couverture docstring/commentaire. Python (`docvet`, candidat) et PHP (`php-censor/phpdoc-checker`, candidat) identifiés le 2026-08-26, ajoutés à `toolchain.md`, pas smoke-testés. JS/TS n'a aucun candidat du tout, les outils de « couverture » existants y mesurent la couverture de type TS, une métrique différente, pas un substitut.
- **10.2** : linting de contrat API (OpenAPI). Candidat identifié le 2026-08-26 : Spectral (ruleset `spectral:oas`), ajouté à `toolchain.md`, pas smoke-testé.
- **11.2** : conformité des licences. Candidats identifiés le 2026-08-26 : `pip-licenses` (Python), `license-checker-evergreen` (JS), `composer licenses --format=json` (PHP, natif, déjà validé), ajoutés à `toolchain.md`. Python/JS pas smoke-testés ; PHP effectivement prêt (aucun nouvel outil impliqué).
- **6.1 (Performance frontend)** : Lighthouse est candidat, pas encore smoke-testé (nécessite une validation façon Phase 1 : installation éphémère, licence, exécution contre un dépôt du périmètre) ; porte aussi des doutes ouverts de reproductibilité/exhaustivité, voir §4.6.

**La performance backend/BDD n'est pas dans cette liste** : revue le 2026-08-26 et délibérément exclue de la v1.0 plutôt que traitée comme une lacune d'outillage, voir §4.6 pour la raison (aucune définition objective n'existe sans un SLA par projet qui n'est défini nulle part dans ce portfolio).

Ces lacunes, plus la liste des pénalités critiques (§3.2) et le schéma de pondération égale par défaut (§3.1), sont les parties de ce framework les plus susceptibles de bouger en premier une fois les données du pilote Phase 3 disponibles.

---

## 6. Versioning

Identifiant : **Quality Framework v1.0**, gelé le 2026-08-26, selon le format et les règles de montée de version de `system-design.md`§9. C'est le premier enregistrement `MethodologyVersion`. Tout changement après ce point (rééquilibrage de poids, comblement de lacune une fois un outil candidat smoke-testé, fusion/scission de taxonomie) est une montée de version selon ces règles, pas une édition silencieuse de ce document.

**Amendement du 2026-11-04 (FEAT-030)** : le §3.6 (périmètre de l'audit : tests et migrations) a été ajouté sans incrémenter l'enregistrement `MethodologyVersion`. Une nouvelle version crée de nouvelles lignes de critères, et l'empreinte d'un finding contient l'identifiant de son critère : un incrément ferait donc disparaître silencieusement tous les verdicts humains (won't fix, faux positif) au scoring suivant. La date d'amendement du §3.6 marque le changement à la place, jusqu'à ce que le versionnement de la méthodologie sache reporter les verdicts d'une version à l'autre.

**Amendement du 2026-11-06 (candidats adoptés)** : les outils candidats de 2.3, 2.5, 5.1, 5.2 et 5.3 sont désormais câblés et notés : ESLint `complexity` (config détenue par l'audit) et PHPMD `codesize` pour 2.3 et 5.1, jscpd pour 2.5, vulture et PHPMD `unusedcode` pour 5.2, docvet et phpdoc-checker pour 5.3 (voir l'amendement correspondant dans `toolchain.md`). Les lignes du §4 et les lacunes du §5 ci-dessus gardent leur formulation du gel. 15.2 n'est toujours pas noté, et la couverture docstring JS/TS reste une lacune ouverte.

**Amendement du 2026-11-05 (FIX-031)** : tout chemin ignoré par git est exclu de chaque runner, donc de chaque critère. Les fichiers générés, les dépendances installées et les caches ne sont pas le code du dépôt (phpdoc-checker analysait le cache de PHPStan et `node_modules` sur Summit-Stats). Les scores peuvent monter d'un cran au premier audit après ce changement, pour la même raison qu'au §3.6.

**Amendement du 2026-11-03 (FIX-023)** : un finding qu'un humain marque comme faux positif est écarté de tous les scores ; il reste enregistré pour que le verdict reste visible et réversible (voir l'[ADR 0011](adr/0011-human-verdict-false-positive-feedback.md)). Annuler le verdict fait de nouveau compter le finding. Les findings « won't fix » comptent toujours.

**Amendement du 2026-11-05 (FEAT-034)** : un critère sans normalizer dans radar-audit est marqué `implemented = false` à chaque scoring et affiché « pas encore implémenté » au lieu d'un score. Il n'entre dans aucune moyenne de catégorie ni globale (poids redistribués entre les critères notés, comme au §3.3), et il n'est pas traité comme une donnée manquante (§3.4). Une catégorie est implémentée dès qu'un de ses critères l'est.

**Version 1.1, 2026-12-24** : les règles de notation de 2.3, 4.1, 4.2, 4.3, 4.4, 4.5, 5.1, 7.3 et 8.2 changent, pour deux raisons : certaines preuves étaient comptées deux fois, et le nombre de findings n'avait aucun effet sur les notes fondées sur la sévérité. Les raisons, la formule et les effets attendus sont dans l'[ADR 0015](adr/0015-scoring-rules-v1-1.md). En vigueur depuis FEAT-067 : la note graduée par sévérité sur 2.3 et 4.1 à 4.5 ; depuis FEAT-068 : 7.3 renvoie à 4.5 et 8.2 à 1.2 ; depuis FEAT-063 : 5.1 croise la complexité avec le churn git. Le portfolio a été réaudité et renoté le 2026-12-29 (CHORE-024, notes avant/après dans l'ADR) : les audits antérieurs à FEAT-063 ne contiennent pas le churn, 5.1 y reste donc non noté. Contrairement aux amendements ci-dessus, ce changement incrémente l'enregistrement `MethodologyVersion` ; les verdicts humains sont conservés d'une version à l'autre depuis FEAT-066.

**Amendement du 2027-01-02 (FEAT-069)** : 4.6a est maintenant noté, en lisant les routes au lieu de lancer les rulesets registry de Semgrep. Essayés sur les 10 dépôts du portfolio, `p/security-audit` et `p/jwt` ont donné 8 findings, aucun sur le contrôle d'accès, dont 3 déjà comptés en 4.3. Pas de changement de version : un critère sans note en reçoit une, aucune règle existante ne change. Les notes de Sécurité peuvent bouger au premier audit qui suit ; les audits antérieurs n'ont aucune preuve sur les routes, donc 4.6a y reste sans note.

**Amendement du 2027-01-02 (FEAT-070)** : 4.6b est maintenant noté, sur l'application déployée et seulement si l'audit l'autorise. Il garde les pénalités de MDN HTTP Observatory au lieu de la note graduée du §2, qui ignorerait le poids de chaque en-tête. La version de l'outil est fixée, pour qu'une nouvelle version ne change pas les notes à elle seule. Pas de changement de version, pour la même raison que 4.6a. Un audit lancé sans l'option n'a pas de mesure : 4.6b redevient « pas encore audité » et la note de Sécurité peut bouger.

**Version 1.2, 2027-01-02** : le poids des catégories de moins de trois critères baisse (§3.1, DOCS-023), et la catégorie 12 est notée pour la première fois (FEAT-071) : 12.2 et 12.3 lisent les fichiers du dépôt, 12.1 renvoie à 4.2. C'est une version MINEURE : à mesures égales, les nouveaux poids ne déplacent aucune note globale du portfolio de plus de 2 points sur 100 (`system-design.md`§9). La première note de la catégorie 12 peut ajouter son propre saut, sur tout audit noté à partir de maintenant. Les verdicts humains sont conservés.
