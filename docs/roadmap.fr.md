🇫🇷 Version française | [🇬🇧 English version](roadmap.md)

---

# Feuille de route

Miroir publié et versionné de la feuille de route de développement du
projet. Le tracker de travail non versionné (mis à jour plus fréquemment
pendant le développement actif) se trouve dans
`docs/work-in-progress/TODO.md`.

Suit l'avancement section par section. Les cases sont mises à jour quand
chaque tâche se termine (cochée quand sa PR est mergée sur `main`).

## Section 1 - Architecture du système d'audit

- [x] DOCS-001 - Concevoir l'architecture du système d'audit et produire `docs/system-design.md` ainsi que les fiches de décision d'architecture
  - Inspecter l'environnement local disponible
  - Identifier les dépôts potentiellement concernés (lecture seule, aucune modification de contenu)
  - Identifier les stacks utilisées
  - Analyser les contraintes du projet
  - Proposer l'architecture globale du système
  - Proposer la structure de données
  - Proposer la taxonomie initiale
  - Proposer le système de scoring
  - Proposer le système de confiance
  - Proposer la stratégie de versioning de la méthodologie
  - Proposer la stratégie de roadmap
  - Proposer l'architecture du dashboard
  - Proposer la liste des outils candidats
  - Identifier les points nécessitant une décision humaine
  - Produire `docs/system-design.md`
  - Produire les fiches de décision d'architecture (`docs/adr/`)
  - Revue humaine des décisions ouvertes, bloquante pour la Section 2 jusqu'à résolution

## Section 2 - Découverte et sélection de la chaîne d'outils

- [x] DOCS-002 - Évaluer et documenter la chaîne d'outils finale (`docs/toolchain.md`)
  - Évaluer les outils candidats par langage/domaine (sécurité, Python, JS/TS, PHP, architecture/dépendances, conteneurs, Git/CI)
  - Valider la disponibilité locale et la licence des outils retenus
  - Documenter la chaîne d'outils finale et les alternatives rejetées (`docs/toolchain.md`)

## Section 3 - Définition finale des catégories, règles, critères, scoring

- [x] DOCS-003 - Geler le Quality Framework v1.0 (`docs/quality-framework.md`)
  - Finaliser la taxonomie (catégories + ajustements justifiés)
  - Définir des critères mesurables par catégorie (objectif, preuve, outils, niveaux, poids, dépendances, confiance, faux positifs)
  - Définir le modèle de scoring hiérarchique (critère -> catégorie -> global)
  - Définir les pénalités critiques, la gestion du N/A, la gestion des données manquantes
  - Geler le **Quality Framework v1.0** (`docs/quality-framework.md`)

## Section 4 - Calibration sur un dépôt pilote

- [x] DOCS-004 - Réaliser les audits de calibration pilotes et corriger le framework en conséquence
  - Sélectionner le dépôt pilote (voir `docs/pilot-audit-geochallenge-tracker.fr.md`)
  - Réaliser un audit complet dessus (passe manuelle)
  - Revoir la pertinence des critères, faux positifs/négatifs, poids, effort
  - Réaliser un second audit pilote sur un dépôt structurellement différent (Laravel/PHP + Vue/JS, voir `docs/pilot-audit-summit-stats.fr.md`) pour vérifier la cohérence inter-dépôts
  - Corriger le framework en fonction des constats
  - Confirmer le Quality Framework v1.0 comme référence pour le premier audit global

## Section 5 - Implémentation du système

- [x] FEAT-001 - Implémenter le modèle de données (Repository, Audit, MethodologyVersion, Category, Criterion, Finding, Score, Evidence, Recommendation, ImprovementTask, RoadmapItem, Snapshot, ToolResult)
- [ ] Implémenter l'orchestration des outils et la normalisation des résultats bruts
  - [x] FEAT-002 - Moteur d'orchestration central (`radar-audit`) : configuration de portfolio, découverte des sous-projets, exclusion des worktrees, protocole `ToolRunner` avec isolation des crashs, seeding de la taxonomie Quality Framework v1.0, résolution Repository/Audit, CLI Typer
  - [ ] Normalisation des résultats bruts par catégorie du Quality Framework (une tâche par catégorie)
    - [x] FEAT-003 - Catégorie 1 - Architecture & conception : dependency-cruiser + pydeps, présence DESIGN.md/ARCHITECTURE.md/ADR, taille des modules via radon + comptage statique de lignes
    - [x] FEAT-004 - Catégorie 2 - Qualité du code : taux de réussite du lint, taux de réussite du type-check, complexité cyclomatique, gate pre-commit, duplication de code
    - [x] FEAT-005 - Catégorie 3 - Tests & fiabilité : taux de réussite des tests unitaires, tests d'intégration, exécution des tests en CI, présence de tests E2E
    - [x] FEAT-006 - Catégorie 4 - Sécurité : vulnérabilités des dépendances (pip-audit/pnpm audit/Composer audit), secrets dans l'historique git (Gitleaks), findings SAST (Semgrep), vulnérabilités des images de conteneurs (Trivy), durcissement des Dockerfiles (Hadolint)
    - [x] FEAT-007 - Catégorie 5 - Maintenabilité : points chauds de complexité (réutilise les runners de complexité de la catégorie 2), code mort / exports inutilisés (Vulture, Knip, PHPMD unusedcode), documentation dans le code (docvet, phpdoc-checker ; JS/TS est en N/A permanent, aucun outil candidat)
    - [ ] DOCS-005 - Catégorie 6 - Performance : différée, non construite (son unique critère, la performance frontend via Lighthouse, est le premier du système à nécessiter que le dépôt audité fasse tourner son propre serveur ; décision enregistrée dans `docs/quality-framework.md` section 4.6, à revisiter après une session de conception dédiée à l'outillage d'exécution live)
    - [x] FEAT-013 - Catégorie 7 - DevOps/CI-CD : présence et santé de la CI (actionlint), parité d'environnement local/prod Traefik, durcissement de la construction des conteneurs (réutilise les preuves Hadolint), automatisation du déploiement
    - [x] FEAT-014 - Catégorie 8 - Documentation : complétude du README (correspondance heuristique d'en-têtes de section), documentation d'architecture (partage les preuves avec 1.2), documentation API (présence FastAPI/Laravel L5-Swagger, N/A sinon)
    - [x] FEAT-015 - Catégorie 9 - Observabilité / opérations : logging structuré (présence d'une lib de logging structuré), intégration de suivi d'erreurs (présence Sentry + vérification du DSN via variable d'environnement), endpoint de health-check (partage la logique N/A "service long-lived" avec 7.2/D11)
    - [ ] Catégories 10 à 15 (API/UX/qualité produit, Gestion des dépendances, Gestion de la configuration, Qualité des données, Expérience développeur, Dette technique) - planifiées en Section 11
- [x] Pipeline de reporting et de publication (voir `docs/work-in-progress/reporting-pipeline-notes.md` pour le détail, les dépendances et l'outillage)
  - [x] FEAT-008 - A. Étendre le contrat de rapport pour rendre les Findings et un modèle explicite à trois états par critère (noté / non applicable avec motif / pas encore audité), en réutilisant le champ `Score.na_reason` existant et le vocabulaire `FindingSeverity` plutôt que d'inventer de nouveaux statuts. Rendu des Evidence/Recommendations différé jusqu'à ce que ces tables aient un producteur (voir B)
  - [x] FEAT-009 - B. Alimenter les enregistrements `Recommendation` à partir des findings, pour que les axes d'amélioration soient des données stockées alimentant le rapport, et non seulement du texte de rapport
  - [x] FEAT-010 - C. Construire un `radar-api` minimal (FastAPI) : endpoints de lecture sur le modèle de données existant, plus des endpoints d'écriture étroits, réservés aux confirmations humaines ; c'est lui qui héberge toutes les données de rapport/finding/recommandation, jamais écrites dans les dépôts audités
  - [x] FEAT-011 - D. Ajouter un badge d'évaluation qualité (badge de type endpoint shields.io) que les dépôts audités peuvent lier depuis leur README, pointant vers la page de rapport hébergée par Radar
  - [x] FEAT-012 - E. Construire le `radar-dashboard` complet (SPA Vue 3 + Vite) : jauges de score en bandes de couleur plates et discrètes (réutilisant la palette à 5 niveaux de `FindingSeverity`, pas un dégradé continu) pour un rendu sérieux et non gadget ; critères N/A et pas encore audités affichés grisés avec le motif visible
  - [x] FEAT-016 - F. Ajouter un champ générique `Finding.magnitude` et un tri partagé sévérité-puis-magnitude (`radar_core.finding_ordering`), câblé à la fois dans le rapport CLI et l'endpoint de rapport `radar-api`, pour que les findings de même sévérité fassent apparaître le pire cas en premier

## Section 6 - Audit complet du portfolio

Pas encore décomposée en tâches ; ID de tâche attribué au démarrage de la planification de cette section.

- [ ] Exécuter l'audit sur tous les dépôts identifiés
- [ ] Générer les documents globaux (`executive-summary`, `portfolio-scorecard`, `cross-project-analysis`, etc.)
- [ ] Générer les documents par dépôt

## Section 7 - Construction du backlog et de la roadmap

Pas encore décomposée en tâches ; ID de tâche attribué au démarrage de la planification de cette section.

- [ ] Convertir les constats en tâches d'amélioration priorisées
- [ ] Calculer les indicateurs de ROI (impact/effort/réduction de risque, clairement marqués comme des estimations)
- [ ] Publier la roadmap vivante
- [x] FEAT-023 - Promouvoir les données `Finding`/`Recommendation` en lignes `ImprovementTask`/`RoadmapItem` pour que l'onglet roadmap du dashboard se peuple automatiquement : regroupement par `(criterion_id, file)` (contourné, un finding par tâche, pour la circularité de dépendances, la duplication de code, et tout finding sans fichier), `priority` calculée comme `pire_sévérité_du_groupe x fichiers_impactés / fichiers_à_corriger` (flottant, 1 décimale), upsert via une clé de groupe stable pour qu'un statut/effort estimé/date de clôture posé par un humain survive à un réaudit, de la même façon que `Finding.fingerprint` le fait déjà (FEAT-022). Se déclenche automatiquement à la fin de chaque `radar-audit score`
- [x] FEAT-024 - Ajouter un lien "Export as md" dans l'onglet roadmap du dashboard : télécharge `roadmap-corrections.md`, items triés par catégorie (H2) puis critère (H3), chacun rendu en checkbox (cochée si `DONE`) suivie de sa description, titre débarrassé de son préfixe redondant avec le nom du critère

## Section 8 - Suivi continu et réaudits

Pas encore décomposée en tâches ; ID de tâche attribué au démarrage de la planification de cette section.

- [ ] Réauditer après les travaux d'implémentation
- [ ] Détecter les constats résolus/nouveaux/régressés avec preuves
- [x] FEAT-022 - Faire persister les verdicts humains (`FALSE_POSITIVE`/`WONT_FIX`) entre réaudits via une empreinte stable par finding (critère + sévérité + fichier + un libellé normalisé et non volatile, hashé ; exclut délibérément le numéro de ligne et toute autre valeur qui change à chaque modification non liée -- voir `docs/work-in-progress/finding-fingerprint-design.md`), puisque les lignes `Finding` sont entièrement supprimées et recréées à chaque passage de `radar-audit score`
- [x] FEAT-025 - Ajouter un graphique d'évolution du risque pondéré dans l'onglet Trends du dashboard : par scoring run, les findings ouverts hors faux positifs empilés par sévérité, chacun pondéré géométriquement (CRITICAL x64, HIGH x16, MEDIUM x4, LOW x1, INFO x0, définis une seule fois dans `radar_core.enums.SEVERITY_RISK_WEIGHT`) pour montrer la priorisation des risques élevés ; servi par `score-history` (`risk`, `risk_index`)
- [x] FEAT-026 - Exclure les findings faux positifs de l'affichage du rapport et du calcul du score : les compteurs par sévérité les ignorent, chaque critère les liste dans une section repliée "Dismissed as false positive" où le verdict peut être annulé (côté score traité normaliseur par normaliseur dans FIX-023 ; les findings `WONT_FIX` comptent toujours)
- [x] FEAT-027 - Afficher en haut du rapport le risque pondéré du scoring run affiché, sous forme de barre pleine largeur découpée par sévérité au prorata de la valeur pondérée, avec pour chaque sévérité le nombre, le poids et la valeur pondérée en texte (barre bleue quand le risque vaut 0) ; même règle que la tendance FEAT-025, servi par l'endpoint du rapport (`risk`, `risk_index`)
- [x] FEAT-028 - Expliquer l'écart entre la barre de risque et les compteurs par sévérité : chaque sévérité de la légende indique ses findings `WONT_FIX` acceptés, hors du risque mais toujours dans la note (`wont_fix` sur chaque entrée de risque)
- [x] FEAT-029 - Ajouter des tests end-to-end Playwright au dashboard, lancés en CI : une base SQLite jetable remplie par `scripts/seed_e2e_db.py` derrière un vrai `radar-api`, couvrant la liste des dépôts, le rapport (barre de risque, compteurs par sévérité, findings écartés), Trends et un changement de verdict
- [x] FEAT-030 - Périmètre de l'audit : les tests et les migrations sortent des critères qui ne jugent que le code applicatif (complexité, points chauds, taille des modules, code mort, docstrings, duplication, type-checking) ; le lint garde les tests, la sécurité garde tout. Zones définies une seule fois dans `radar_audit/scope.py`, appliquées outil par outil ; le code mort analyse toujours les tests comme appelants et écarte leurs propres findings. Règle, justification et impact sur les notes dans `docs/quality-framework.fr.md` §3.6
- [x] FEAT-031 - Logs structurés avec structlog, configurés une seule fois dans `radar_core.observability` : JSON sur stderr (texte lisible dans un terminal), une ligne `request_handled` par requête API, événements du cycle de vie des audits et des outils corrélés par `audit_id` ; documenté dans `docs/operations.fr.md` (Logs) avec un guide optionnel Loki/Alloy/Grafana (`docs/guides/log-aggregation.fr.md`)
- [ ] Question ouverte : évaluer un recalcul de score par critère à la demande, éventuellement partiel -- c'est-à-dire une action "recalculer ce critère" que l'utilisateur peut déclencher dès qu'un ou plusieurs de ses findings ont un `human_verdict != UNREVIEWED` ou un `status != OPEN`, plutôt que d'exiger un réaudit complet pour que le score reflète un écartement. Étroitement lié au point ci-dessus sur l'exclusion du calcul de score (même complication par normaliseur), mais pensé comme une action explicite déclenchée par l'utilisateur plutôt qu'une exclusion automatique
- [x] REFACTOR-001 - Supprimer la duplication de code signalée par jscpd dans radar-audit, sans changement de comportement : les normaliseurs partagent `save_criterion_score`, `band_value`, `worst_of`, `score_pass_rate` et `add_tool_finding` (`normalizers/shared.py`) ; les runners partagent `run_timed`, `tool_output`, `raw_fallback`, le comptage de fichiers et les listes de dossiers ignorés (`runners/shared.py`) et un seul parseur JUnit (`runners/junit.py`). Les requêtes du rapport partagées avec radar-api et la duplication du dashboard restent pour des tâches ultérieures
- [x] REFACTOR-002 - Supprimer la duplication de code signalée par jscpd dans le dashboard, sans changement de rendu : un composable `useExpandedSet` pour les toggles de sévérité, un composant `ChartPointList` pour la liste accessible "View as list" des graphiques, des styles de toggles fusionnés dans le graphique des scores, et des classes globales `.page-title` / `.button-primary` dans `tokens.css`
- [x] CHORE-007 - Couvrir le dashboard dans le gate pre-commit (`eslint` + `oxlint`, `prettier`, `vue-tsc` via ses scripts npm) et en CI (lint et vérification du format ajoutés à côté du type-check) ; reformater une fois le dashboard avec prettier et corriger sa dernière erreur de lint ; `CONTRIBUTING.md` liste tous les hooks et contrôles de la CI
- [x] FEAT-032 - Note explicative sur un finding écarté : `Finding.verdict_note` optionnel (200 caractères), reporté d'un audit à l'autre avec le verdict et effacé quand le verdict est annulé, défini via `PATCH /findings/{id}/note` ; dans le dashboard, un champ "Why" sur les findings faux positifs ou non ouverts propose une courte liste fixe de raisons pendant la saisie (`<datalist>` natif), avec une aide en infobulle
- [x] FEAT-033 - Confirmer l'enregistrement d'une note de verdict : une coche apparaît à droite du champ "Why" une fois la note acceptée par l'API, et disparaît dès que le texte est de nouveau modifié ; annoncée "Saved" aux lecteurs d'écran via une région de statut
- [x] CHORE-008 - Durcir les Dockerfiles Python selon hadolint : `uv` figé à une version exacte (`uv==0.13.7`, celle que les images utilisaient déjà) et utilisateur d'exécution donné par son id numérique (`USER 1000`) dans `radar-api` et `radar-audit`
- [x] FIX-028 - L'exhaustivité du README ne reconnaissait les sections que par mot-clé exact ("usage" n'était jamais trouvé, donc 7 était le plafond en pratique) : les titres dans les blocs de code sont maintenant ignorés, les synonymes courants comptent ("Installation", "Quick start" pour installation et usage, "How it works"...), et une ligne qui renvoie vers une doc `.md` locale existante crédite les sections qu'elle nomme ; règle dans `docs/quality-framework.fr.md` (8.1)
- [x] FEAT-034 - Distinguer les critères implémentés : `Criterion.implemented`, synchronisé depuis le registre des normaliseurs de radar-audit à chaque `score` (initialisé par la migration à partir des scores passés), exposé sur les critères et les catégories (une catégorie est implémentée dès qu'un de ses critères l'est) par les endpoints du rapport et de l'historique ; le rapport affiche "Not implemented yet" à la place de la note, avec les critères prévus d'une catégorie non implémentée repliés, et Trends grise ces catégories avec une infobulle
- [x] FEAT-035 - Placer en dernier ce que radar-audit ne sait pas encore noter : les endpoints du rapport et de l'historique placent les catégories non implémentées après les autres, et les critères non implémentés en fin de catégorie, en gardant l'ordre de la taxonomie dans chaque groupe (le rapport et les boutons de Trends suivent)
- [x] FIX-029 - Le scoring, le nettoyage avant réaudit, le rapport et la promotion en roadmap plantaient avec "too many SQL variables" sur un run comptant plus de findings que le plafond de paramètres de SQLite (32766 ; Summit-Stats en compte environ 63 000) : chaque requête qui liait un paramètre par identifiant de finding utilise désormais une sous-requête (finding n°17 de la revue des rapports)
- [x] FEAT-036 - Paginer les findings des gros critères : le rapport envoie les 1000 premiers findings de chaque critère, triés en SQL, avec des compteurs calculés côté serveur pour les chips de sévérité et les findings écartés ; un lien "More" charge les 1000 suivants depuis un nouvel endpoint de findings par critère (Summit-Stats compte 28 510 findings de type checking)
- [x] FIX-030 - PHPStan analysait les fichiers ignorés par git, à commencer par son propre cache : 28 492 des 28 510 findings de type checking de Summit-Stats venaient de `storage/phpstan/cache` ; le runner exclut désormais tous les chemins ignorés par git (cache, `node_modules`, `bootstrap/cache`...) et donne des chemins de fichiers relatifs au dépôt, comme les autres runners
- [x] FIX-031 - Tous les runners ignorent les fichiers ignorés par git : phpdoc-checker analysait lui aussi le cache de PHPStan sur Summit-Stats (5 373 de ses 5 421 findings de documentation, avec `node_modules`) ; le plan d'audit liste désormais une seule fois les chemins ignorés par git et les passe à tous les runners, à la place de l'exclusion propre à PHPStan de FIX-030
- [x] DOCS-010 - Mettre la documentation à jour après un mois de changements : README racine et des paquets (nouveau README de radar-dashboard), docs d'architecture, exploitation (services, migrations, CI, limites de l'audit via Docker), guide développeur, CONTRIBUTING (jumeau français resynchronisé, liens cassés corrigés), contexte produit, et amendements datés dans la toolchain et le cadre qualité pour les outils candidats adoptés, FIX-023, FIX-031 et FEAT-034
- [x] DOCS-011 - Retirer les tirets cadratins et demi-cadratins de la doc Markdown (environ 1 425 réécrits selon le contexte dans 35 fichiers, doubles deux-points adoucis dans les docs destinées aux lecteurs) ; 9 restent dans des blocs de code qui recopient du code source qui les utilise encore, et le cadre qualité en français reçoit le paragraphe manquant sur le report de 6.1
- [x] CHORE-009 - Retirer les derniers tirets cadratins du code : quatre commentaires et quatre descriptions de la taxonomie (insérées une seule fois par version de méthodologie et non exposées par l'API, donc ni la base existante ni l'affichage ne changent), plus les blocs de code de la doc qui les recopient
- [x] FEAT-051 - Afficher la note globale du scoring run affiché sous forme de badge plus grand à côté du nom du dépôt dans le rapport (`global_score` ajouté à l'endpoint du rapport)
- [x] FEAT-052 - L'error tracking reconnaît Laravel et Vite : une clé PHP entre guillemets (`'dsn' => env(...)`), un DSN lu dans une variable comme `sentryDsn`, et les marqueurs `env()` et `import.meta.env` donnent désormais 10.0 (Summit-Stats était à 5.0)
- [x] FEAT-053 - Le structured logging reconnaît PHP : un `JsonFormatter` ou `LogstashFormatter` Monolog dans une config `logging.php`, ou défini comme valeur `LOG_*FORMATTER` dans un template `*.env.example`, donne 10.0 (`vendor/` ignoré ; Summit-Stats était à 4.0)
- [x] DOCS-016 - Planifier la refonte du critère 3.2 (Integration tests) après une analyse de GeoChallenge-Tracker et d'Engineering-Radar : le ratio global fondé sur les noms manquait les tests sur de vraies dépendances et était dilué par les tests frontend
- [x] FEAT-057 - Vulnérabilités d'image conteneur (4.4) : distinguer les CVE avec correctif disponible de celles qui n'en ont pas encore (`FixedVersion` et `Status` de Trivy, conservés dans `Finding.fix_available`) ; celles sans correctif plafonnent seulement le score à 8 ; la barre de risque hachure la part sans correctif amont et affiche ce qui est corrigeable maintenant, l'historique du risque ajoute une ligne pointillée « corrigeable maintenant » à partir du premier audit qui la suit ; jamais dans les rapports publics
- [x] FEAT-058 - Détection des workspaces : les membres qu'un workspace JS déclare (`packages:` de `pnpm-workspace.yaml`, `workspaces` dans `package.json`) deviennent des sous-projets à n'importe quelle profondeur, donc un monorepo pnpm comme HiveMind a son type-check, ses tests unitaires et son code mort mesurés par paquet ; l'E2E compte désormais une suite Playwright trouvée dans n'importe quel sous-projet JS (un workspace la garde à la racine)
- [x] FEAT-059 - Audits en série : `run` et `score` acceptent plusieurs dépôts, et la nouvelle commande `audit` lance le run de chaque dépôt donné puis le score de chacun dont le run a réussi (`--all` pour tout le portfolio) ; un dépôt en échec n'arrête plus les autres, une ligne de résumé par dépôt termine la sortie
- [x] FEAT-060 - Liste des dépôts triée par nom (sans tenir compte de la casse) dans l'API, pour que le dashboard affiche tout le portfolio par ordre alphabétique et non plus dans l'ordre d'insertion
- [x] FIX-037 - Tests d'intégration (3.2) : supprimer le faux positif (une chaîne `@pytest.mark.integration` dans un fichier comptée comme marqueur) et la dilution du ratio par les tests frontend, e2e et smoke : e2e et smoke écartés, ratio calculé sur les seuls sous-projets backend
- [x] FEAT-054 - Tests d'intégration (3.2) : classer un fichier de test comme intégration d'après la vraie dépendance qu'il atteint (une vraie base, un client HTTP sur l'application sans services mockés, `RefreshDatabase` et tests HTTP Laravel), pas seulement d'après son nom ou son dossier ; le signal qui a classé chaque fichier est gardé pour les findings
- [x] FEAT-055 - Tests d'intégration (3.2) : noter la part des groupes de routes de chaque API atteints par au moins un test d'intégration, avec un finding listant les groupes qu'aucun test d'intégration n'atteint (FastAPI, NestJS, Fastify, Laravel) ; les dépôts sans aucune API gardent la part des fichiers de test sur de vraies dépendances ; règle 3.2 du quality framework mise à jour
- [x] FEAT-056 - Abandonné (2026-12-23). Tests d'intégration (3.2) : vérifier que les tests d'intégration trouvés sont lancés par un job de CI et non sautés en silence. Tous les dépôts du portfolio les lancent déjà en CI, la vérification ne changerait donc aucune note, et des tests sautés à l'exécution (le `skipif` du GPX d'exemple de GeoChallenge-Tracker) ne se voient pas sans l'environnement de la CI ou ses logs
- [ ] Détecter les divergences entre roadmap et code
- [ ] Suivre les métriques internes du système (stabilité des scores, taux de faux positifs, reproductibilité)

## Section 9 - radar-online (rapports publics expurgés)

Publication hébergée et multi-utilisateur du score global et des scores par catégorie, avec rapport public, tendances et badge, sur `radar.marvinlerouge.dev`. Décisions dans l'[ADR 0014](adr/0014-radar-online-public-reports.md), conception dans [radar-online design](radar-online-design.md) (en anglais).

**Premier jalon : badge et rapport public en lecture seule.** Les comptes sont créés par une commande d'admin ; la publication, le rapport public et les tendances, le badge et le déploiement passent en premier.

- [x] DOCS-012 - Consigner les décisions de radar-online (ADR 0014) et sa conception : divulgation limitée au score global et aux scores par catégorie, envoi de serveur à serveur, un point de tendance par commit, scores auto-déclarés rangés par utilisateur, inscription sur demande validée par l'admin
- [x] CHORE-010 - Créer le paquet `radar-online` : FastAPI, SQLModel et Alembic sur sa propre base SQLite, Dockerfile (uid 1000, uv épinglé), service compose derrière Traefik, hooks pre-commit et jobs de CI
- [x] FEAT-037 - Schéma partagé du payload de publication (`radar_core.publication`, v1, champs inconnus refusés) et modèle de données de radar-online : `User`, `ApiKey` (hachée), `ActionToken` (haché, à usage unique, avec expiration), `PublishedRepository`, `PublishedReport` (unique par dépôt et par commit)
- [x] DOCS-014 - Réordonner la section 9 pour livrer d'abord le badge et le rapport public en lecture seule : comptes créés par une commande d'admin tant que d'autres utilisateurs n'ont pas besoin de l'inscription par e-mail
- [x] FEAT-050 - Commande d'admin qui crée un compte actif et sa première clé d'API (affichée une seule fois), pour pouvoir publier avant que l'inscription par e-mail existe
- [x] FEAT-042 - Envoi des rapports : `POST /api/reports` authentifié par clé d'API, validation stricte, dépôt créé au premier envoi, rapport remplacé si le commit est déjà publié
- [x] FEAT-043 - API publique de lecture et badge : profil, dernier rapport, historique (un point par commit), badge shields.io marqué auto-déclaré, en-têtes de cache
- [x] FEAT-045 - Construction et aperçu du payload en local : payload v1 construit depuis un scoring run (score global et scores par catégorie uniquement, test prouvant qu'aucun autre champ ne part), `GET /repositories/{id}/publish-preview` dans radar-api
- [x] FEAT-046 - Publication locale : `POST /repositories/{id}/publish` dans radar-api (de serveur à serveur, `RADAR_ONLINE_URL` et `RADAR_ONLINE_API_KEY` lus dans `.env`) et `radar-audit publish <repo>`
- [x] FEAT-047 - Bouton « Upload report » du dashboard : modale d'aperçu avec confirmation, lien vers la page publique en cas de succès, états d'erreur
- [x] FEAT-048 - Mode de build online du dashboard : routeur et client API dédiés, rapport limité aux jauges globale et par catégorie, tendances, mention auto-déclaré, sans roadmap, findings, verdicts ni réglages
- [x] CHORE-011 - Durcir radar-online : limites de débit, clés et jetons tenus hors des logs et de Sentry, sauvegarde quotidienne de la base SQLite
- [x] CHORE-012 - Déployer radar-online sur le VPS derrière Traefik (`radar.marvinlerouge.dev`, HTTPS) : compose de production (API et dashboard public, env_file uniquement), workflow de build GHCR et de déploiement SSH après la CI sur main, avec migrations et attente du healthcheck, modèle d'`app.env` serveur, script de sauvegarde quotidienne pour cron

**Second jalon : comptes en libre-service.** Inscription par e-mail avec validation par l'admin, régénération de clé, dépublication et suppression, pages publiques d'inscription et guide utilisateur.

- [x] FEAT-038 - Envoi des e-mails : SMTP via le relais Brevo en production (expéditeur Brevo vérifié, déplacé ici depuis CHORE-012), Maildev en local, modèles texte pour chaque flux
- [x] FEAT-039 - Demande d'inscription et confirmation de l'e-mail : endpoint de demande limité en débit avec champ piège, lien de confirmation menant à une page avec un bouton de confirmation explicite, puis notification de l'admin
- [x] FEAT-040 - Validation par l'admin : lien menant à une page avec des boutons accepter et refuser ; l'acceptation envoie un lien à usage unique pour afficher la clé, le refus envoie un court message
- [ ] FEAT-041 - Affichage et régénération de la clé d'API : première clé affichée une seule fois depuis le lien reçu ; demande de clé perdue par e-mail, page de régénération qui révoque les clés précédentes
- [ ] FEAT-044 - Dépublication et suppression de compte : supprimer un dépôt, un rapport ou tout le compte avec la clé d'API
- [ ] FEAT-049 - Pages publiques online : profil, formulaire d'inscription, confirmation de l'e-mail, validation par l'admin, affichage de la clé et clé perdue
- [ ] DOCS-013 - Guide utilisateur bilingue (inscription, publication, politique de divulgation, badge, API publique), mise à jour du README et de l'exploitation, lien du badge du README pointé vers la page publique

## Section 10 - Maintenance

- [x] CHORE-013 - Passer à Python 3.14 et aux dernières dépendances (sqlmodel 0.0.49, SQLAlchemy 2.1), images Docker natives uv, Dependabot
- [x] FIX-032 - Installer le navigateur Playwright en CI sans `--with-deps`, pour qu'une panne des miroirs Ubuntu ne fasse plus échouer le job e2e
- [x] CHORE-014 - Passer le dashboard à vitest 5 avec `@vitest/coverage-v8` 5, bloquer les majeures de typescript dans Dependabot tant que typescript-eslint ne les supporte pas
- [x] CI-001 - Scanner avec pip-audit en CI les dépendances Python verrouillées de tout le workspace uv, en bloquant sur toute vulnérabilité connue
- [x] CI-002 - Lancer npm audit sur le dashboard, ajouter un job agrégateur `CI status` pour le ruleset protect-main, et déclencher la CI sur la PR du bot changelog
- [x] FIX-033 - Lancer les outils d'audit avec un stdin vide, pour que `npx` n'attende plus sa question d'installation jusqu'au timeout de 60 s quand l'audit est lancé depuis un terminal
- [x] TEST-001 - Combler les fichiers sous 80% de couverture (runners radar-audit, utilitaires et branches radar-dashboard) avec des tests rapides de comportement
- [x] FIX-034 - Traiter un `clover.xml` Pest corrompu comme une couverture inconnue et une entrée d'avis npm/pnpm/yarn malformée comme un audit échoué, au lieu de faire planter le runner
- [x] FIX-035 - CI bloquée par une alerte critique sur cross-spawn (GHSA-ghv9-86vm-4v8m, injection de commande sous Windows) dans les dépendances de dev du dashboard : `npm audit fix` sans `--force` passe cross-spawn en 7.1.2 et minimatch en 11.0.10, dans le lockfile uniquement
- [x] FIX-036 - Publication refusée par Cloudflare (403, erreur 1010, affichée en 502 par radar-api) : le client de publication envoie désormais un User-Agent explicite `Engineering-Radar-publisher/<version>` au lieu de celui par défaut d'urllib
- [x] FIX-038 - L'automatisation du déploiement (7.4) était à 0 sur GeoChallenge-Tracker, HexaRot, Summit-Stats et Engineering-Radar : seuls quatre noms de workflow fixes étaient lus, et le `build-push-deploy.yml` du portfolio n'en faisait pas partie ; tous les workflows sont maintenant lus et le push vers un registre reste la preuve ; règle 7.4 du quality framework mise à jour
- [x] FIX-039 - Le code mort (5.2) signalait comme inutilisés les routes FastAPI, les gestionnaires d'exceptions, les validateurs Pydantic, `model_config` et les dunders sur GeoChallenge-Tracker (144 findings, dont 90 faux positifs) : le runner vulture ignore désormais les décorateurs câblés par le framework, par verbe (`@*.get`...), et ces noms
- [x] FIX-040 - Les CVE des images conteneur (4.4) scannaient l'image d'un autre dépôt pour un membre de workspace : `apps/api` de HiveMind retombait sur le nom `api` et trouvait l'image de Radar, `engineering-radar-radar-api` ; l'image vient maintenant du service compose local qui build depuis le dossier du sous-projet (son `image:` ou `<projet>-<service>`), et un sous-projet qu'aucun service ne build n'a pas d'image ; la devinette par nom reste pour les dépôts sans build compose
- [x] FIX-041 - La complexité cyclomatique (2.3) sautait sans le dire tous les fichiers TypeScript et Vue : la config ESLint propre à l'audit n'avait pas de parser pour eux, donc un dépôt tout en TS (HiveMind) n'avait aucune note de complexité ; la config lit maintenant les `.ts`/`.tsx` avec typescript-eslint et les `.vue` avec vue-eslint-parser, fournis par npx
- [x] FIX-042 - Le pre-commit gate (2.4) ne voyait pas un type-check lancé via un wrapper : `bash -c 'pnpm --filter web typecheck'` dans lint-staged était lu comme le hook `bash`, d'où un faux « aucun hook de type-check ne couvre le frontend » sur HiveMind et HexaRot ; les entrées husky et lefthook gardent maintenant la commande complète, et un script de package `typecheck` / `type-check` compte comme type-check
- [x] FIX-043 - Les tests unitaires (3.1) coupaient une vraie suite backend : vitest et Pest abandonnaient au bout de 120 s alors que la suite de l'API HiveMind dure environ 157 s, donc elle n'était jamais notée ; les deux attendent maintenant jusqu'à 900 s comme pytest, et un outil qui crashe ou dépasse son timeout enregistre le temps réellement passé au lieu de 0
- [x] FIX-044 - Les logs structurés (9.1) ne voyaient pas le pino intégré à Fastify : HiveMind logge en JSON via Fastify sans déclarer `pino`, et avait 4 ; un sous-projet qui dépend de `fastify` et dont le code active le logger (`logger` autre que `false`, ou `loggerInstance`) compte désormais, le logger désactivé par défaut non
- [x] FIX-045 - Le code mort (5.2) ignorait les backends Node et les bibliothèques de workspace : knip ne cherchait que des points d'entrée de frontend (`index.html`, `src/main.*`), donc `apps/api` et `packages/shared` de HiveMind n'étaient jamais analysés ; `src/index.*` et `src/server.*` comptent maintenant comme points d'entrée
- [x] FIX-046 - Les findings SAST (4.3) appliquaient des règles Express à une application Fastify : le `--config auto` de semgrep lit le `reply.send(...)` de Fastify comme le `res.send` d'Express, 17 faux positifs sur HiveMind ; les findings `javascript.express.*` sont maintenant écartés quand le package.json le plus proche du fichier ne déclare pas `express`
- [x] FIX-047 - Une suite de tests en timeout pouvait bloquer un audit bien au-delà de sa limite : seul le processus principal était tué, et ses workers (vitest, Pest, pytest-xdist) gardaient les sorties ouvertes ; les outils tournent maintenant dans leur propre groupe de processus, tué en entier au timeout
- [x] FIX-048 - Le critère type-check (2.2) écartait les résultats de TypeScript 7 : tsc 7 sort avec le code 2 sur une simple erreur de type là où tsc 6 sortait avec 1, et seuls 0 et 1 étaient retenus ; un code 2 de tsc compte maintenant s'il rapporte des erreurs de type, et reste écarté sinon (plantage comme TS5033)
- [ ] FEAT-061 - Le critère documentation d'API (8.3) reconnaît `@fastify/swagger` de Fastify (HiveMind est N/A aujourd'hui : seuls FastAPI et L5-Swagger sont connus)
- [ ] FEAT-062 - La documentation dans le code (5.3) mesure la couverture JSDoc/TSDoc des sous-projets JS/TS (N/A aujourd'hui : aucun outil pour JS/TS)
- [ ] CHORE-018 - Relire les premiers audits de Trello-Board-Init, JobFlow, Triton et Stamped pour repérer les faux positifs, critère par critère, comme pour HiveMind
- [ ] CHORE-019 - Ré-auditer CC-Beacon une fois que `web/` a un `package.json` (travail dans le dépôt CC-Beacon) et vérifier que le sous-projet `web` est découvert et noté
- [x] DOCS-017 - Noter le travail restant après la passe de couverture HiveMind sous forme de lignes de roadmap
- [x] REFACTOR-003 - Ramener à 10 ou moins les 9 fonctions de radar-audit au-delà d'une complexité cyclomatique de 10 (commande batch, recherche d'image Trivy, périmètre, découverte des workspaces, normaliseurs conteneur, déploiement et SAST), sans changement de comportement
- [x] REFACTOR-004 - Ramener à 10 ou moins les 2 fonctions de radar-dashboard au-delà d'une complexité cyclomatique de 10 (plugin d'étiquette du dernier point, libellé d'infobulle de l'historique de risque), sans changement de comportement
- [x] REFACTOR-005 - Ramener à 10 ou moins le handler de demande d'inscription de radar-online (complexité cyclomatique 17), sans changement de comportement : limite par IP, nettoyage des informations et libération du slug extraits
- [x] CHORE-020 - Dependabot attend 7 jours avant de proposer une version tout juste publiée (`cooldown` sur les entrées uv, npm, docker et github-actions), contre les versions malveillantes ou instables reprises le jour même ; les mises à jour de sécurité ne sont pas retardées
- [x] FEAT-063 - Les complexity hotspots (5.1) croisent complexité et churn git (fonctions à la fois complexes et souvent modifiées), pour que le 5.1 ne compte plus les mêmes fonctions que le 2.3 ; règle 5.1 du cadre de qualité mise à jour
- [x] FEAT-064 - Afficher les notes sur 100 partout où une personne les lit : `89/100` dans les badges public et local, `89` dans les jauges des rapports privé et public (global, catégories et critères, paliers 0/20/.../100), historique sur un axe 0-100. Les notes restent stockées, servies et publiées sur 10 (pas de migration, contrat de publication inchangé, tranches de couleur inchangées) ; conversion à l'affichage uniquement, via un message de badge commun et un formateur unique côté dashboard. Le pourcentage a été écarté : il se lit comme une proportion, à la façon de la couverture de tests
- [x] DOCS-019 - Ajout de FEAT-064 (notes affichées sur 100) à la roadmap
- [x] DOCS-020 - Fermeture de FEAT-056 (abandonné)
- [x] FEAT-065 - Le JSON du badge demande à shields.io de le garder 10 minutes en cache (`cacheSeconds: 600`, 300 par défaut), badges local et public
- [x] CHORE-021 - Propager le cooldown Dependabot de 7 jours (CHORE-020) à project-templates et aux 10 autres dépôts suivis, qui portaient tous le finding SAST `dependabot-missing-cooldown` (chacun sous son propre identifiant de tâche ; dans HexaRot, son CHORE-022)
- [x] DOCS-018 - Noter la revue de méthode du 5.1 et le déploiement du cooldown Dependabot sous forme de lignes de roadmap
- [x] FIX-049 - La parité reverse proxy (7.2) ignorait les verdicts humains : un service routé d'un seul côté et marqué faux positif (radar-api et son dashboard, outils locaux par conception selon l'ADR 0014) baissait toujours la note ; ces services sortent maintenant du ratio de parité, et N/A s'il n'en reste aucun
- [x] FIX-050 - Le code mort (5.2) signalait des noms qu'un framework utilise sans appel visible : les findings vulture sur les champs Pydantic/SQLModel (classes de base résolues à travers les classes du projet), les membres d'un `TypeDecorator` SQLAlchemy et les points d'entrée `[project.scripts]` sont écartés, avec le nombre par motif gardé dans la sortie de l'outil (Engineering-Radar : 44 findings écartés, radar-online 12 -> 1)
- [x] FIX-051 - Le code mort (5.2) analysait chaque membre d'un workspace uv isolément, si bien qu'un nom utilisé seulement par un package voisin était signalé mort : vulture lit maintenant aussi les autres membres de `[tool.uv.workspace]` et ne garde que les findings du membre audité (Engineering-Radar radar-core : 13 -> 4 findings, dont 2 déjà écartés)
- [x] CHORE-022 - Code mort (5.2) : ne plus exporter trois types de l'API du dashboard utilisés seulement dans leur propre fichier (`PublishedCategory`, `PublicName`, `RepositorySummary`)
- [ ] CHORE-023 - Traiter la première revue Dependabot de tout le portfolio (2026-12-23) : alertes runtime de HiveMind (mysql2 via prisma, semver, minimatch), contrôle d'audit de Stamped bloqué par une CVE pillow sans correctif, `glob`/`minimatch` de développement tirés par `js-beautify` et eslint dans GeoChallenge-Tracker, Stamped, Summit-Stats et Triton (HexaRot : son propre CHORE-023), même override dans project-templates
- [x] CHORE-016 - Ignorer les fichiers `*.log`, pour qu'un log d'audit local oublié ne marque plus chaque auto-audit comme modifié
- [x] CHORE-015 - Aligner le runtime Node du dashboard sur la 26 LTS (CI, engines, @types/node, @tsconfig/node26)
- [x] CI-003 - Passer les dernières GitHub Actions sur leur majeure actuelle (create-pull-request 8, pnpm/action-setup 6), workflow changelog sur Node 26, groupe Dependabot actions unique
- [x] CI-004 - Relever le seuil de couverture de 80 % à 85 % (seuils et docs)
- [x] CI-005 - Analyser les modifications indexées avec gitleaks dans le hook pre-commit
- [x] CI-006 - Les tests rapides de radar-audit tournent en parallèle (pytest-xdist, un worker par cœur du runner) : ce job retenait chaque pull request environ 8 minutes et demie
- [x] CI-007 - Jobs de CI filtrés par chemin : sur une pull request, chaque job ne tourne que si sa partie a changé (radar-core, le lockfile et le workflow relancent toutes les parties Python), donc un changement dans radar-api ou le dashboard n'attend plus la suite radar-audit ; un push sur main lance toujours tout
- [x] DOCS-015 - Rafraîchir la doc périmée : Node 26 dans le CONTRIBUTING, note sur l'inventaire Python dans le system design
- [x] CHORE-017 - Modèle de pull request standard et règle de titre de PR dans CONTRIBUTING
- [x] DOCS-024 - Aligner l'introduction du README sur les autres projets du portfolio (menu de langue, titre, accroche, badges de stack et de qualité, Concept)
- [x] DOCS-025 - Aligner les sections du README sur les autres projets du portfolio (noms, ordre, un pictogramme par section), ajouter Démarrage, Stack technique et Architecture, corriger la version de Node.js et le statut de radar-online
- [x] FIX-053 - CVE des images de conteneur (4.4) : retirer des trois images Python le `pip` inutilisé de l'image de base, son `setuptools` 70.3.0 embarqué portait leur seule CVE corrigeable (CVE-2025-47273)

## Section 11 - Règles de notation v1.1 et nouveaux critères

Corriger d'abord les notes existantes, puis ajouter les critères manquants. Raisons et règles dans l'[ADR 0015](adr/0015-scoring-rules-v1-1.md). Les tâches sont listées dans l'ordre prévu ; le contenu de chaque nouvelle catégorie est arrêté au démarrage de sa tâche.

- [x] DOCS-021 - Consigner les règles de notation v1.1 (ADR 0015) et planifier cette section

**1. Corriger les notes existantes**

- [x] FEAT-066 - Conserver les verdicts humains et les statuts de la roadmap d'une version de méthodologie à l'autre (chaque critère garde une identité stable ; les tendances du dashboard suivent les catégories par leur nom)
- [x] FIX-052 - Les tâches d'amélioration sont identifiées par critère et fichier sans le dépôt, donc deux dépôts avec un finding au même endroit partagent une seule tâche et son statut de roadmap ; à corriger avant que CHORE-024 ne renote tout le portfolio
- [x] FEAT-067 - Créer le Quality Framework v1.1 avec sa première règle : note graduée par sévérité sur 2.3, 4.1, 4.2, 4.3, 4.4 et 4.5 : le pire élément fixe la fourchette, le nombre d'éléments à corriger y place la note
- [x] FEAT-068 - 7.3 renvoie à 4.5 et 8.2 renvoie à 1.2 : affichés dans le rapport, sans poids ni findings
- FEAT-063 (Section 10) - 5.1 croise la complexité avec le churn git
- [x] CHORE-024 - Réauditer et renoter le portfolio en v1.1 une fois les règles ci-dessus mergées, et consigner les notes avant/après
- [x] REFACTOR-006 - Ramener à 10 ou moins les 2 normalizers de radar-audit dont la complexité cyclomatique dépasse 10 (vulnérabilités des dépendances, complexity hotspots), comportement inchangé

**2. Compléter la sécurité**

- [x] FEAT-069 - Hygiène authN/authZ (4.6a) : routes HTTP sans contrôle d'accès visible (FastAPI, NestJS, Fastify, Express, Laravel) ; les rulesets authN/authZ de Semgrep, essayés d'abord, n'ont rien trouvé sur le contrôle d'accès
- [x] DOCS-022 - Concevoir les vérifications qui demandent une application lancée : elles mesurent celle qui est déployée, sur activation à chaque audit ([ADR 0016](adr/0016-deployed-application-checks.md)) ; une application locale donne des notes fausses
- [x] FEAT-070 - En-têtes de sécurité HTTP (4.6b), premier critère mesuré sur l'application déployée : 100 moins les pénalités de MDN HTTP Observatory, sur activation avec `--allow-live-checks`
- [x] FIX-055 - Une décision humaine sur un finding était perdue quand le même commit était noté à nouveau sans mesurer son critère (vérifications live désactivées, échec d'un outil) : le finding est maintenant gardé jusqu'à la prochaine mesure du critère
- [x] FIX-056 - Un verdict annulé pouvait revenir quand le même commit était audité à nouveau, repris d'un commit plus ancien : un audit n'efface plus de findings, le scoring suivant les remplace après avoir lu chaque décision humaine

**3. Gains rapides**

- [x] DOCS-023 - Revoir les poids des catégories : Sécurité et Tests gardent le leur, les catégories de moins de trois critères pèsent moins à partir de la v1.2 (ADR 0017)
- [ ] FEAT-071 - Catégorie 12 - Gestion de la configuration (12.1 renvoie à 4.2) - crée le Quality Framework v1.2 avec les poids de l'ADR 0017, puis le portfolio est réaudité
- [ ] FEAT-072 - Catégorie 15 - Dette technique (15.2 renvoie à 5.2)

**4. Données et dépendances**

- [ ] FEAT-073 - Catégorie 13 - Qualité des données
- [ ] FEAT-074 - Catégorie 11 - Gestion des dépendances (la fraîcheur demande l'accès aux registres, sur activation, de l'ADR 0012)

**5. Réutiliser l'application déployée**

- [ ] FEAT-075 - Catégorie 6 - Performance : performance frontend avec Lighthouse (lève le report de DOCS-005)
- [ ] FEAT-076 - Catégorie 10 - API / UX / qualité produit

**6. Critères restants**

- FEAT-062 (Section 10) - Couverture JSDoc/TSDoc (5.3)
- FEAT-061 (Section 10) - Documentation d'API avec Fastify (8.3)
- [ ] FEAT-077 - Qualité et pertinence des tests (3.5), fondée sur un jugement par LLM
- [ ] FEAT-078 - Catégorie 14 - Expérience développeur (14.2 renvoie à 7.2 pour la partie commune)
- [ ] FEAT-079 - Cohérence du style d'architecture (1.4), fondée sur un jugement par LLM
