# uv comes from its own FROM stage, not `COPY --from=<image>`, so its version and digest sit on a
# FROM line that every Dockerfile updater (Renovate included) reads and bumps.
FROM ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 AS uv

FROM python:3.15-slim AS builder
ARG BUILD_VERSION=dev

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.15-slim

WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY . .

ARG APP_COMMIT=unknown
ENV APP_COMMIT=${APP_COMMIT}

ENV PATH="/app/.venv/bin:$PATH"

RUN groupadd --gid 1000 appgroup \
    && useradd --uid 1000 --gid appgroup --shell /bin/bash --no-create-home appuser \
    && chown -R appuser:appgroup /app

USER appuser

ARG BUILD_VERSION=dev
ENV BUILD_VERSION=${BUILD_VERSION}
ENV ENVIRONMENT=production

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"

# The app compares the socket peer with RATE_LIMIT_TRUSTED_PROXY_IP before it
# trusts a forwarded header, so Uvicorn must not replace the peer from one.
CMD ["uvicorn", "app.main:app", "--no-proxy-headers", "--host", "0.0.0.0", "--port", "8000"]
