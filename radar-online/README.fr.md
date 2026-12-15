🇫🇷 Version française | [🇬🇧 English version](README.md)

---

# radar-online

Service hébergé d'[Engineering-Radar](../README.fr.md) qui publie des rapports
expurgés : le score global et les scores par catégorie d'un dépôt, ses
tendances et un badge, sans aucun finding. Décisions dans
l'[ADR 0014](../docs/adr/0014-radar-online-public-reports.md), conception dans
[radar-online design](../docs/radar-online-design.md) (en anglais).

**Statut :** modèle de données en place (FEAT-037) : utilisateurs, clés d'API
hachées, jetons d'action à usage unique, dépôts et rapports publiés, plus le
contrat de payload partagé `radar_core.publication` ; les comptes sont créés
par une commande admin (FEAT-050), les rapports sont envoyés par
`POST /api/reports` (FEAT-042) et relus par l'API publique et le badge
(FEAT-043). La publication locale, le dashboard online et le déploiement sont
les prochaines tâches de la
[section 9 de la roadmap](../docs/roadmap.fr.md).

## Organisation

- `src/radar_online/` : application FastAPI (`main.py`), configuration, session
  de base de données, `models/` (ses propres tables uniquement, jamais les
  données d'audit de radar-core), `tokens.py` (clés et jetons aléatoires,
  stockés sous forme de hachages SHA-256), `accounts.py` et `cli.py` (la
  commande admin `radar-online`), `auth.py` (vérification de la clé d'API),
  `email.py` et `email_templates.py` (envoi SMTP et e-mail texte de chaque flux
  de compte), `registration.py` (émission et consommation des jetons à usage
  unique) et `routers/` (les endpoints de l'API).
- `alembic/` : les migrations propres à radar-online, sur sa propre base SQLite.
- `tests/` : chaque test tourne sur un fichier SQLite jetable et migré.

Toutes les routes, le schéma OpenAPI (`/api/openapi.json`) et la documentation
(`/api/docs`) sont sous `/api`, puisque le dashboard online est servi sur le
même hôte.

## Configuration

- `RADAR_ONLINE_DATABASE_URL` (obligatoire) : l'URL SQLite, jamais supposée.
- Optionnelles, comme pour radar-api : `SENTRY_DSN`, `SENTRY_ENVIRONMENT`,
  `RADAR_LOG_LEVEL`, `RADAR_LOG_FORMAT` (voir
  l'[exploitation](../docs/operations.fr.md)).
- E-mails : `SMTP_HOST` et `MAIL_FROM` (obligatoires pour envoyer), `SMTP_PORT`
  (587 par défaut : STARTTLS ; 465 : TLS implicite ; tout autre port : en clair,
  comme Maildev sur 1025), `SMTP_USERNAME` et `SMTP_PASSWORD` (connexion sautée
  s'ils sont vides), `RADAR_ONLINE_ADMIN_EMAIL` (reçoit les demandes à
  valider), `RADAR_ONLINE_PUBLIC_URL` (base des liens envoyés par e-mail, par
  exemple `https://radar.marvinlerouge.dev`). En local, Docker Compose les fait pointer vers Maildev, dont
  l'interface web est sur http://localhost:1081. Vérifier l'envoi avec
  `radar-online send-test-email <adresse>`.

## Développement

Depuis la racine du dépôt :

    set -a && source .env && set +a
    uv run --package radar-online alembic -c radar-online/alembic.ini upgrade head
    uv run --package radar-online uvicorn radar_online.main:app --reload --port 8010

Tests :

    uv run --package radar-online pytest radar-online/tests --cov=radar_online

## Créer un compte

Tant que l'inscription par email n'existe pas, l'admin crée chaque compte,
actif d'emblée, avec sa première clé d'API :

    uv run --package radar-online radar-online create-account \
        --email ada@example.com --display-name "Ada" --slug ada

Sous Docker : `docker compose exec radar-online radar-online create-account ...`.
La clé est affichée une seule fois et seul son hachage est stocké : la
transmettre à son propriétaire sans la conserver ailleurs. Le slug est l'espace
de noms public (1 à 64 lettres minuscules, chiffres ou tirets) ; l'email et le
slug doivent être libres.

## Inscription

`POST /api/registrations` avec `email`, `display_name`, `slug`, un `message`
optionnel (une ligne, 1000 caractères au plus) et `website`, un pot de miel que
le formulaire cache. La réponse est 202 « Check your email » dès que la demande
est acceptée, et aussi quand le pot de miel est rempli, que l'adresse est déjà
utilisée ou qu'un e-mail de confirmation est parti vers cette adresse dans
l'heure : rien n'est alors stocké ni envoyé, l'endpoint ne dit donc jamais si
une adresse a un compte. Un slug déjà pris reçoit une 409 (les slugs sont
publics de toute façon), des informations invalides une 422, plus de 5
demandes par heure depuis une même IP une 429 avec `Retry-After`.
L'utilisateur est créé en `PENDING_EMAIL` et reçoit un lien de confirmation
(`/confirm-email?token=...`, 48 heures) ; si l'e-mail ne peut pas partir, rien
n'est stocké et la réponse est une 503. Une demande non confirmée dont le lien
a expiré peut être refaite ; une demande refusée, non.

`POST /api/registrations/confirm` avec `{"token": ...}` (dans le corps, jamais
dans l'URL) passe l'utilisateur en `PENDING_APPROVAL` et envoie à
`RADAR_ONLINE_ADMIN_EMAIL` la demande avec un lien de validation
(`/review?token=...`, 7 jours). Tout jeton inconnu, expiré, déjà utilisé ou
d'un autre usage reçoit la même 400.

`POST /api/reviews/lookup` avec `{"token": ...}` (le jeton du lien de
validation) renvoie la demande (nom affiché, e-mail, slug, message, date) et
laisse le lien utilisable. `POST /api/reviews/decision` avec `{"token": ...,
"decision": "accept" | "refuse"}` l'utilise une fois : accepter passe
l'utilisateur en `ACTIVE` et lui envoie un lien d'affichage de la clé
(`/reveal-key?token=...`, 24 heures ; la clé elle-même est créée par cette
page, FEAT-041), refuser le passe en `REJECTED` et lui envoie un court
message. Les deux répondent la même 400 pour tout mauvais jeton ou un
utilisateur qui n'attend plus de validation, et 503 (décision annulée) quand
l'e-mail échoue.

La page `/register` ne doit pas être annoncée avant la livraison de
l'affichage de la clé (FEAT-041) : d'ici là, un utilisateur accepté ne peut
pas obtenir sa clé.

## Envoyer un rapport

`POST /api/reports` avec l'en-tête `X-API-Key` et, en corps JSON, un payload de
publication v1 (`radar_core.publication`, champs inconnus refusés) de 64 Kio au
plus. Le dépôt est créé au premier envoi, dans l'espace de noms du propriétaire
de la clé ; renvoyer un commit déjà publié remplace son rapport (200), sinon le
rapport est ajouté (201). La réponse donne le chemin de la page publique, par
exemple `{"report_path": "/u/ada/summit-stats"}`. Une clé absente, inconnue ou
révoquée, ou un compte inactif, reçoit une 401. Chaque compte peut envoyer 20
rapports par heure ; au-delà, la réponse est une 429 avec `Retry-After`
(secondes).

## API publique en lecture

Sans authentification ; seuls les comptes actifs sont visibles et aucun email
n'est jamais renvoyé. Chaque réponse porte `Cache-Control: public, max-age=300`.

| Chemin | Réponse |
|---|---|
| `GET /api/users/{user}` | profil et ses dépôts, avec la dernière note globale de chacun |
| `GET /api/users/{user}/repositories/{repo}/report` | rapport du commit scoré le plus récent (le payload v1 stocké) |
| `GET /api/users/{user}/repositories/{repo}/history` | un point par commit, du plus ancien au plus récent : note globale et notes par catégorie |
| `GET /api/users/{user}/repositories/{repo}/badge` | JSON d'endpoint shields.io |

Un utilisateur inconnu ou inactif, ou un dépôt inconnu, reçoit une 404, sauf
pour le badge : il répond toujours 200, gris « not published », pour qu'une
image de README ne casse jamais. Dans un README :

    ![quality](https://img.shields.io/endpoint?url=https://radar.marvinlerouge.dev/api/users/ada/repositories/summit-stats/badge)

## Docker

    scripts/rebuild.sh radar-online

En local, Traefik l'expose sur `radar-online.marvinlerouge.local/api`, avec sa
base dans `<RADAR_PROJECT_PATH>/radar-online.db` (le bind mount partagé
`radar-data`). Le conteneur ne migre pas au démarrage : lancer d'abord la
commande Alembic ci-dessus. Le déploiement hébergé sur `radar.marvinlerouge.dev`
est décrit dans l'[exploitation](../docs/operations.fr.md#déployer-radar-online).

## Sauvegardes

    uv run --package radar-online radar-online backup <dossier> [--keep 14]

Écrit `radar-online-<horodatage UTC>.db`, une copie cohérente faite avec l'API
de sauvegarde à chaud de SQLite (sûre pendant que le service écrit, sans besoin
du binaire `sqlite3`), et ne garde que les 14 copies les plus récentes du
dossier. Sous Docker : `docker compose exec radar-online radar-online backup
/data/backups`. À lancer chaque jour vers un dossier hors du conteneur (cron
sur le serveur, voir l'[exploitation](../docs/operations.fr.md#déployer-radar-online)).
