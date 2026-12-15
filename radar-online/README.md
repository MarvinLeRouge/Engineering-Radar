[🇫🇷 Version française](README.fr.md) | 🇬🇧 English version

---

# radar-online

Hosted service of [Engineering-Radar](../README.md) that publishes sanitized
reports: the global and category scores of a repository, its trends and a
badge, without any finding. Decisions in
[ADR 0014](../docs/adr/0014-radar-online-public-reports.md), design in
[radar-online design](../docs/radar-online-design.md).

**Status:** data model in place (FEAT-037): users, hashed API keys, single-use
action tokens, published repositories and reports, plus the shared payload
contract `radar_core.publication`; accounts are created by an admin command
(FEAT-050), reports are uploaded through `POST /api/reports` (FEAT-042) and
read back by the public API and badge (FEAT-043). Local publishing, the online
dashboard and the deployment are the next tasks of
[roadmap Section 9](../docs/roadmap.md).

## Layout

- `src/radar_online/`: FastAPI app (`main.py`), configuration, database session,
  `models/` (its own tables only, never radar-core's audit data), `tokens.py`
  (random keys and tokens, stored as SHA-256 hashes), `accounts.py` and
  `cli.py` (the `radar-online` admin command), `auth.py` (API key check),
  `email.py` and `email_templates.py` (SMTP sending and the plain-text email of
  each account flow), `registration.py` (issuing and consuming single-use
  tokens) and `routers/` (the API endpoints).
- `alembic/`: radar-online's own migrations, on its own SQLite database.
- `tests/`: each test runs on a throwaway, migrated SQLite file.

Every route, the OpenAPI schema (`/api/openapi.json`) and the docs (`/api/docs`)
live under `/api`, since the online dashboard is served on the same host.

## Configuration

- `RADAR_ONLINE_DATABASE_URL` (required): the SQLite URL, never assumed.
- Optional, as for radar-api: `SENTRY_DSN`, `SENTRY_ENVIRONMENT`,
  `RADAR_LOG_LEVEL`, `RADAR_LOG_FORMAT` (see [operations](../docs/operations.md)).
- Email: `SMTP_HOST` and `MAIL_FROM` (required to send), `SMTP_PORT` (default
  587: STARTTLS; 465: implicit TLS; any other port: plain, as Maildev on 1025),
  `SMTP_USERNAME` and `SMTP_PASSWORD` (login skipped when empty),
  `RADAR_ONLINE_ADMIN_EMAIL` (receives registration reviews),
  `RADAR_ONLINE_PUBLIC_URL` (base of the links in emails, e.g.
  `https://radar.marvinlerouge.dev`). Locally, Docker
  Compose points them at Maildev, whose web UI is on http://localhost:1081.
  Check delivery with `radar-online send-test-email <address>`.

## Development

From the repository root:

    set -a && source .env && set +a
    uv run --package radar-online alembic -c radar-online/alembic.ini upgrade head
    uv run --package radar-online uvicorn radar_online.main:app --reload --port 8010

Tests:

    uv run --package radar-online pytest radar-online/tests --cov=radar_online

## Create an account

Until the email registration flow exists, the admin creates each account,
active at once, with its first API key:

    uv run --package radar-online radar-online create-account \
        --email ada@example.com --display-name "Ada" --slug ada

In Docker: `docker compose exec radar-online radar-online create-account ...`.
The key is printed once and only its hash is stored: hand it to its owner and
do not keep it elsewhere. The slug is the public namespace (1 to 64 lowercase
letters, digits or hyphens); email and slug must be unused.

## Registration

`POST /api/registrations` with `email`, `display_name`, `slug`, an optional
`message` (one line, at most 1000 characters) and `website`, a honeypot the
form hides. The answer is 202 "Check your email" whenever the request is
accepted, and also when the honeypot is filled, the email address is already
used or a confirmation email went to that address in the last hour: then
nothing is stored or sent, so the endpoint never tells whether an address has
an account. A taken slug gets a 409 (slugs are public anyway), invalid details
a 422, more than 5 requests per hour from one IP a 429 with `Retry-After`. The
user is created `PENDING_EMAIL` and emailed a confirmation link
(`/confirm-email?token=...`, 48 hours); if the email cannot be sent, nothing is
stored and the answer is a 503. An unconfirmed request whose link expired can
be made again; a refused one cannot.

`POST /api/registrations/confirm` with `{"token": ...}` (in the body, never the
URL) marks the user `PENDING_APPROVAL` and emails `RADAR_ONLINE_ADMIN_EMAIL` the
request with a review link (`/review?token=...`, 7 days). Any unknown, expired,
already used or misdirected token gets the same 400.

`POST /api/reviews/lookup` with `{"token": ...}` (the review link's token)
returns the request (display name, email, slug, message, date) and leaves the
link usable. `POST /api/reviews/decision` with `{"token": ..., "decision":
"accept" | "refuse"}` uses it once: accept makes the user `ACTIVE` and emails
them a key reveal link (`/reveal-key?token=...`, 24 hours; the key itself is
created by that page, FEAT-041), refuse makes them `REJECTED` and emails a
short notice. Both answer the same 400 for any bad token or a user no longer
waiting for review, and 503 (decision rolled back) when the email fails.

The `/register` page must not be announced before key reveal (FEAT-041)
ships: until then an accepted user cannot get their key.

## Upload a report

`POST /api/reports` with the header `X-API-Key` and a v1 publication payload
(`radar_core.publication`, unknown fields rejected) as the JSON body, at most
64 KiB. The repository is created on the first upload under the key owner's
namespace; uploading a commit already published replaces its report (200),
otherwise the report is added (201). The answer gives the public page path,
e.g. `{"report_path": "/u/ada/summit-stats"}`. A missing, unknown or revoked
key, or an account that is not active, gets a 401. Each account may upload 20
reports per hour; beyond that the answer is a 429 with `Retry-After` (seconds).

## Public read API

No authentication; only active accounts are visible and no email is ever sent
back. Every answer carries `Cache-Control: public, max-age=300`.

| Path | Answer |
|---|---|
| `GET /api/users/{user}` | profile and its repositories, with the latest global score of each |
| `GET /api/users/{user}/repositories/{repo}/report` | report of the most recently scored commit (the stored v1 payload) |
| `GET /api/users/{user}/repositories/{repo}/history` | one point per commit, oldest first: global and category scores |
| `GET /api/users/{user}/repositories/{repo}/badge` | shields.io endpoint JSON |

An unknown or inactive user, or an unknown repository, gets a 404, except for
the badge: it always answers 200, grey "not published", so a README image never
breaks. In a README:

    ![quality](https://img.shields.io/endpoint?url=https://radar.marvinlerouge.dev/api/users/ada/repositories/summit-stats/badge)

## Docker

    scripts/rebuild.sh radar-online

Locally, Traefik exposes it at `radar-online.marvinlerouge.local/api`, with its
database at `<RADAR_PROJECT_PATH>/radar-online.db` (the shared `radar-data`
bind mount). The container does not migrate on start: run the Alembic command
above first. The hosted deployment at `radar.marvinlerouge.dev` is described
in [operations](../docs/operations.md#deploying-radar-online).

## Backups

    uv run --package radar-online radar-online backup <folder> [--keep 14]

Writes `radar-online-<UTC timestamp>.db`, a consistent copy made with SQLite's
online backup API (safe while the service writes, no `sqlite3` binary needed),
and keeps only the 14 most recent copies in the folder. In Docker:
`docker compose exec radar-online radar-online backup /data/backups`. Run it
daily into a folder outside the container (cron on the server, see
[operations](../docs/operations.md#deploying-radar-online)).
