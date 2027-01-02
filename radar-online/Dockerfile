FROM python:3.14-slim

# The base image's pip is unused (uv installs everything) and vendors a vulnerable setuptools.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y --root-user-action=ignore pip

WORKDIR /workspace

# uv pinned to an exact release (FIX-014 floor: >=0.13.4), never :latest; bump it here on purpose.
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_CACHE=1 \
    PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
COPY radar-core ./radar-core
COPY radar-online ./radar-online

RUN uv sync --frozen --no-dev --package radar-online

# Drop root for the running process (semgrep dockerfile.security.missing-user).
# /data is this service's sqlite volume mount point: created with appuser
# ownership here so a fresh named volume inherits it on first creation; an
# already-existing volume from a prior root-run deployment needs a one-time
# `chown -R 1000:1000` on it before the first non-root deploy.
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /workspace /data
# Numeric id (appuser, created above with --uid 1000) so the host can resolve it.
USER 1000

EXPOSE 8000

# --no-access-log: the request-logging middleware writes one structured line per request,
# by route template, so a token in a path is never logged (uvicorn's would log it).
# Trusted proxies come from FORWARDED_ALLOW_IPS (app.env), never '*': see operations.md.
CMD ["uvicorn", "radar_online.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
