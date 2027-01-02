# 0016. Checks that need a running application use the deployed one

**Status:** Accepted
**Date:** 2027-01-02
**Deciders:** Jean Ceugniet
**Sources:** DOCS-022, trial of MDN HTTP Observatory 1.7.2 on 2027-01-02, [Quality Framework](../quality-framework.md) 4.6b

## Context

Every criterion scored so far reads files or runs tools inside the repository.
HTTP security headers (4.6b) and frontend performance (6.1) need an application
that answers requests. The roadmap planned to start with an application the
user already runs locally.

MDN HTTP Observatory was run from the audit machine on the home page of the
applications that could be reached:

| Application | Local | Deployed |
|---|---|---|
| GeoChallenge-Tracker | 10 (F) | 120 (A+) |
| HiveMind | 10 (F) | 50 (C) |
| Engineering-Radar | 10 (F) | 50 (C) |
| Summit-Stats | not running | 120 (A+) |
| CC-Beacon | no local compose file | 115 (A+) |
| HexaRot | not running | 50 (C) |

For Engineering-Radar the two columns are different applications: the private
dashboard runs locally, radar-online is deployed.

The three local applications get the same score whatever the project does. The
local Traefik serves plain HTTP, and the headers set by the production server
are missing locally. GeoChallenge-Tracker would be graded F while its users get
an A+. The deployed scores do tell projects apart: HexaRot, HiveMind and
Engineering-Radar send no `Content-Security-Policy`, `X-Frame-Options` or
`X-Content-Type-Options` on their home page.

## Decision

1. **Radar never starts an application.** It measures one that is already online.
2. **The address comes from the repository**: the literal `Host(...)` rule in
   `docker-compose.prod.yml`. Nothing to configure for the six applications above.
3. **Opt-in per run**, off by default, with its own flag, like the access
   planned in [0003](0003-github-api-network-access.md) and
   [0012](0012-registry-network-access-dependency-freshness.md).
4. **No readable address means N/A**: Stamped, JobFlow and Trello-Board-Init have
   no production compose file, and Triton uses `Host(${DOMAIN})`.
5. **Flag absent or site unreachable means not audited yet**, never a low score.

This covers 4.6b (FEAT-070). Frontend performance (FEAT-075) follows the same
rules unless its own trial shows a reason not to.

## Consequences

- The deployed version may differ from the audited commit. The evidence records
  the address and the date of the measurement, and the report shows both.
- A fix counts only once it is deployed.
- The host name comes from the audited repository, so it is checked as a plain
  host name before it reaches a command line.
- The scan runs on the audit machine and sends a few read requests to the site.
  The public MDN service is not used.
- Only the home page is measured, not the API routes.

## Alternatives

- **Use the application the user started locally:** rejected, the trial gives
  wrong scores, and the result would depend on what happens to be running.
- **Let Radar start the application:** rejected, same wrong scores, plus
  secrets, databases and ports to handle for each project.
- **Read the headers in the configuration files:** rejected, they are set in
  different places (nginx, Laravel middleware, Python, Traefik), and a file does
  not prove that the header reaches the user.
- **Ask for the address in a flag or a settings file:** rejected for now, an
  audit can cover several repositories and the address is already in each one.
