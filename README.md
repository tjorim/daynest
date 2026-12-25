# Daynest

## What it is

Daynest is a personal web app for managing daily routines, chores, medication, and household planning across phone and laptop.

It combines a **today-focused checklist** with a **calendar overview**, and is designed to integrate later with **Home Assistant** and AI tooling via an MCP-compatible adapter.

### Why the name “Daynest”?

“Daynest” combines:

- **Day**: your daily flow (today view, routines, medication, chores)
- **Nest**: your home base, where household planning lives without becoming bloated

The name reflects the product goal: a calm place to organize everyday life at home.

### Goals

- Keep today clear and actionable.
- Avoid forgetting recurring chores.
- Track medication reliably.
- Work well on Android and desktop.
- Stay simple enough for one person to build and maintain.
- Support future integrations without redesigning core logic.

### Product principles

- Today screen is the default and primary interaction point.
- Calendar is an overview/planning layer, not the only workflow.
- Medication is modeled more strictly than standard tasks.
- Completing tasks should be frictionless.
- Recurrence should be powerful but understandable.
- Integrations should reuse core services instead of duplicating logic.
- Growth areas should be optional modules layered on top of planning, not required complexity for core daily use.

Frontend TanStack architecture and usage conventions are documented in
`frontend/docs/tanstack-architecture.md`.

### Roadmap

Completed phases:

1. ✅ Foundation: scaffold app, auth skeleton, migrations, recurrence/date utilities.
2. ✅ Routines + Today: recurring routine templates and daily task instances.
3. ✅ Chores: recurring/one-off chores, overdue and reschedule support.
4. ✅ Medication: plan + dose generation + history.
5. ✅ Calendar + planned items: month/day detail and unified daily read model.
6. ✅ Polish: PWA installability, caching, export/import.
7. ✅ Integrations: Home Assistant custom integration and MCP server.

Optional growth modules (not yet implemented — tracked as metadata hooks):

- Shopping lists
- Meal planning
- Recurring groceries/inventory hooks
- Shared calendar/planning linkage

### Optional growth modules (implemented as metadata, not separate silos)

Planned items can now carry optional `module_key` and link metadata so Daynest can grow into shopping,
meal planning, recurring grocery reminders, and shared calendar linkage without creating new mandatory workflows.

Current module keys:

- `shopping_list`
- `meal_planning`
- `recurring_grocery`
- `shared_calendar`

Optional linkage fields on planned items:

- `recurrence_hint` (simple reminder cadence hint)
- `linked_source` (e.g. external calendar/inventory source)
- `linked_ref` (external record/event identifier)

If these fields are omitted, planned items remain plain and simple.

### Why this direction

This architecture keeps Daynest calm, lightweight, and practical while preserving a clean path for future integrations and automation.

### Integration-ready API surface

Daynest now exposes thin integration adapters over the existing `TodayService` read models,
with integration keys and per-client rate limits:

- Integration client management (user bearer auth):
  - `POST /api/v1/integrations/clients` (returns one-time API key)
  - `GET /api/v1/integrations/clients`
- Home Assistant adapter (requires valid integration key or OIDC token):
  - `GET /api/v1/integrations/home-assistant/summary`
  - `GET /api/v1/integrations/home-assistant/entities`
  - `GET /api/v1/integrations/home-assistant/dashboard`
- MCP server (mounted at `/mcp`; requires valid integration key or OIDC token):
  - `GET /api/mcp/capabilities` (unauthenticated manifest of the live tools, resources and prompts;
    see `backend/docs/integrations/LOCAL_MCP_SERVER.md` for the contract)

The adapters intentionally avoid duplicate business logic and call shared services/repositories.

Integration contracts are explicitly versioned via the `X-Integration-Contract` response header:

- Home Assistant: `home-assistant; version=ha.v1`
- MCP: `mcp; version=mcp.v1`

Compatibility and schema evolution documentation:

- `backend/docs/integrations/COMPATIBILITY_POLICY.md`
- `backend/docs/integrations/SCHEMA_CHANGELOG.md`
- `backend/docs/integrations/HOME_ASSISTANT_CUSTOM_INTEGRATION_PLAN.md`

## Quick start

Requirements: Node (version in `frontend/.node-version`) with pnpm (the `packageManager` field of `frontend/package.json`; see [docs/toolchain.md](docs/toolchain.md)), [uv](https://docs.astral.sh/uv/) for the backend, and Docker for the full local stack.

### Frontend only (mock mode)

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm dev:mock       # MSW answers every API call: no backend, database or Keycloak needed
```

See [frontend/README.md](frontend/README.md) for mock scenarios and the other frontend scripts.

### Backend without a container

With `ENVIRONMENT=dev` (the default) and no `DATABASE_URL`, the backend uses a SQLite file, `backend/dev.db`. Production runs on PostgreSQL and its migrations target it, so the SQLite database is built from the models instead:

```bash
cd backend
export DEV_AUTH_BYPASS_TOKEN=dev   # any string; send it as `Authorization: Bearer dev`
uv run python -m app.db.dev_schema           # create the tables
uv run uvicorn app.main:app --reload
```

`create_all` never alters an existing table, so after a model change run `uv run python -m app.db.dev_schema --reset` to rebuild the file. The test suite uses an in-memory SQLite database the same way.

### Full local stack

`docker-compose.yml` starts PostgreSQL and Keycloak for development (credentials are hardcoded dev defaults; never use them in production). Then run the backend ([backend/README.md](backend/README.md)) and `pnpm dev` in `frontend/`.

## Development commands

```bash
# Frontend (cd frontend)
pnpm dev            # dev server (pnpm dev:mock for mock mode)
pnpm typecheck      # paraglide:compile + api:check + fixtures:check + tsc -b --noEmit
pnpm lint
pnpm format:check   # `pnpm format` rewrites; format:repo(:check) covers .github, scripts and root JSON
pnpm test
pnpm build

# Backend (cd backend)
uv run uvicorn app.main:app --reload
uv run ruff check . && uv run ruff format --check . && uv run ty check .
uv run alembic upgrade head
```

The full command list is in [AGENTS.md](AGENTS.md#commands) and [backend/README.md](backend/README.md).

## Testing

```bash
(cd frontend && pnpm test)         # Vitest (tests/); pnpm test:e2e runs the Playwright specs in e2e/
(cd backend && uv run pytest)      # in-memory SQLite, no services required (CI: PostgreSQL)
```

CI runs the same checks plus the bundle budgets, locale audit, message parity and UI maintenance inventory; see "Continuous integration" below.

## Project layout

```text
frontend/    React web app: src/ (app, features, components, lib, mocks, ...), tests/ (Vitest), e2e/ (Playwright), messages/ (en, nl)
backend/     FastAPI service: app/ (api, core, db, models, schemas, services, repositories, mcp, middleware), alembic/, tests/, env/
android/     Native Android app (Kotlin, Jetpack Compose)
pebble/      Pebble watch companion
custom_components/  Home Assistant integration;  dashboard/  its Lovelace card
python-daynest/     PyPI client library
docs/        Contracts, decisions and maintenance guides;  scripts/  release tooling
```

### Tech stack

- Frontend: React, TypeScript, Vite, TanStack (Query/Router/Form/Table), Tailwind CSS, Base UI and Lucide, dayjs
- Native Android: Kotlin, Jetpack Compose, AndroidX
- Backend: FastAPI, SQLAlchemy/SQLModel, PostgreSQL, Alembic, Pydantic
- Hosting: Docker Compose on a VPS, Caddy reverse proxy

Frontend TanStack architecture and usage conventions are documented in
`frontend/docs/tanstack-architecture.md`.

## Deployment and release

Releases use CalVer (`YYYY.M.MICRO`) with the root `VERSION` file as the single source of truth; the maintainer steps are in the "Release" section of [AGENTS.md](AGENTS.md) and the history in [CHANGELOG.md](CHANGELOG.md). Hosting is Docker Compose on a VPS behind Caddy.

### Runtime hardening and environment-specific config

#### Environment files

Backend runtime configuration is split by environment:

- `backend/env/dev.env`
- `backend/env/staging.env`
- `backend/env/prod.env`

Select the backend env file at deploy time:

```bash
BACKEND_ENV_FILE=./backend/env/staging.env docker compose up -d
```

#### Managed secret injection

Do not store app/database secrets in env files. The stack reads them from container secret files:

- `JWT_SECRET_FILE` -> `/run/secrets/jwt_secret`
- `DB_PASSWORD_FILE` -> `/run/secrets/postgres_password`

Compose secret file locations are chosen at runtime:

```bash
JWT_SECRET_FILE_PATH=./secrets/staging/jwt_secret.txt \
POSTGRES_PASSWORD_FILE_PATH=./secrets/staging/postgres_password.txt \
BACKEND_ENV_FILE=./backend/env/staging.env \
docker compose up -d
```

#### CORS and trusted hosts

Configure these per environment via env files:

- `CORS_ORIGINS` (comma-separated)
- `TRUSTED_HOSTS` (comma-separated)

#### DB/network exposure by environment

- Base `docker-compose.yml` keeps Postgres internal-only (`expose` only).
- Local development can opt into host DB access by layering `docker-compose.dev.yml`:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

### Data loss prevention playbook

To reduce painful data loss, Daynest treats backup/recovery and data portability as first-class operational requirements.

#### 1) Postgres backup policy + restore drill

**Backup policy**

- **Nightly full logical backup** using `pg_dump -Fc` from the running Postgres service.
- **Retention:** keep daily backups for 14 days, weekly backups for 8 weeks, and monthly backups for 12 months.
- **Storage:** write to encrypted object storage (or equivalent off-host storage) plus a short-term local cache for fast restores.
- **Naming convention:** `daynest_<env>_<YYYYMMDD_HHMMSS>.dump`.
- **Ownership:** backup job runs from infra automation; failures page on-call and create an issue.

**Restore drill (required)**

- Run a **monthly restore drill** in a disposable environment using the latest nightly backup.
- Verify:
  1. Database can be restored without manual intervention or schema adjustments.
  2. API health endpoint and auth login work post-restore.
  3. Row-count sanity checks pass for critical tables (`users`, `routine_templates`, `task_instances`, `planned_items`, `medication_plans`, `medication_dose_instances`).
- Publish a short drill report with:
  - backup artifact used,
  - recovery time objective achieved (actual minutes),
  - data validation findings,
  - follow-up actions.

#### 2) Export/import compatibility contract + versioning

Daynest export files must be **self-describing** and versioned.

- Top-level required fields (current v1 schema, see `PlannedItemBackupFile` in `frontend/src/lib/api/today.ts`):
  - `exported_at`: ISO-8601 UTC timestamp
  - `source`: `"daynest"`
  - `schema_version`: `1` (integer literal)
  - `items`: array of planned-item objects
- Contract rules:
  - **Backward-compatible imports** within the same major export version.
  - Importers must ignore unknown additive fields.
  - Breaking export format changes require **major** version bump.
  - New optional fields require **minor** version bump.
  - Metadata-only/cosmetic corrections require **patch** bump.
- Import endpoint/process should support a `--dry-run`/validation mode that reports:
  - version compatibility,
  - unknown required fields,
  - foreign-key/reference integrity issues,
  - per-entity counts to be created/updated/skipped.

#### 3) Migration rollback guidelines

Alembic migrations should be written with safe rollback strategy in mind.

- Every revision must define both `upgrade()` and `downgrade()`.
- Favor **expand-and-contract** migration patterns for production:
  1. Additive schema changes first (new nullable columns/tables/indexes).
  2. Dual-write/read compatibility in app layer if needed.
  3. Backfill data in controlled batches.
  4. Flip reads/writes to new schema.
  5. Remove old columns/tables in a separate, subsequent release.
- For destructive operations, require:
  - explicit pre-migration backup confirmation,
  - rollback notes in PR description,
  - tested downgrade on staging snapshot before production apply.
- Never combine major schema reshaping and unrelated feature work in one migration revision.

#### 4) Seed/snapshot strategy for local + staging parity

Use both deterministic seeds and sanitized snapshots, each for a different purpose.

- **Deterministic seed data** (committed scripts):
  - minimal baseline users/templates/items for fast local setup,
  - stable IDs/names where possible to keep frontend/API tests predictable,
  - safe for CI and developer onboarding.
- **Sanitized staging snapshot** (scheduled refresh):
  - periodic import from production-like data with PII/token stripping,
  - preserves realistic relational shape, recurrence patterns, and historical ranges,
  - used for migration rehearsals, performance checks, and export/import validation.
- Operating rule:
  - local dev defaults to deterministic seed,
  - staging defaults to latest approved sanitized snapshot,
  - snapshot refresh procedure includes automatic smoke tests before marking usable.

### Operational visibility

The backend includes baseline observability primitives for production operations:

- Structured request logging with `request_id`, `user_id` (when available), route, status, and latency.
- Health split endpoints:
  - `GET /api/v1/health/liveness` (process alive)
  - `GET /api/v1/health/readiness` (dependency readiness via DB ping)
- Minimal JSON metrics at `GET /api/v1/metrics`:
  - total request count
  - total 5xx error count and error rate
  - request rate and latency stats
- Optional Sentry error tracking/tracing when `SENTRY_DSN` is set.

Related backend environment variables:

- `LOG_LEVEL` (default `INFO`)
- `SENTRY_DSN` (optional)
- `SENTRY_TRACES_SAMPLE_RATE` (default `0.0`)

## Contributing and docs

### Continuous integration

Everything runs from `.github/workflows/ci.yml` on pull requests and pushes to `main`. A `changes` job detects which components a pull request touches and each component job runs only when it is affected; the rest show as **Skipped**. Pushes to `main` run everything. Each component lives in its own reusable workflow:

| Job | Workflow | Checks |
|-----|----------|--------|
| Backend | `backend-ci.yml` | Ruff lint and format, `ty` type-check, pytest; `Backend / Migrations` applies Alembic migrations to head |
| Frontend | `frontend-ci.yml` | type-check, lint, format check, Vitest with coverage, production build, bundle budgets, locale audit, message parity, UI maintenance; `Frontend / E2E Tests (Chromium)` runs Playwright against the mocked frontend |
| Dashboard | `dashboard-ci.yml` | Lovelace card build |
| Python library | `daynest-lib-ci.yml` | Ruff, pyright, pytest for `python-daynest` |
| Home Assistant | `ha-ci.yml` | Ruff and pytest for `custom_components` |
| Android | `android.yml` | detekt, ktlint, Android lint, unit tests, debug APK |
| Pebble | `pebble.yml` | Pebble app build and emulator tests |
| CodeQL | GitHub default setup (repository settings) | Code scanning for Actions, Android, JavaScript and Python; no workflow files in the repository |

The `CI gate` job at the end passes only when every job passed or was skipped, so it is the one check to require in branch protection. Branch protection is not configured for this repository yet.

Release workflows (`release.yml`, `android-release.yml`) are triggered by tags or manually and are not part of `ci.yml`.

### Backend Python tooling

The backend uses Astral tooling throughout:

| Tool | Role |
|------|------|
| [uv](https://docs.astral.sh/uv/) | Environment and dependency management |
| [Ruff](https://docs.astral.sh/ruff/) | Linting and formatting |
| [ty](https://github.com/astral-sh/ty) | Type checking (replaces mypy) |

**Why ty over mypy?**

- Completes the all-Astral toolchain (uv + Ruff + ty).
- Significantly faster than mypy (10–100×), even on small codebases.
- No mypy-specific plugins are used in this project, so migration is clean.
- `ty` is in beta as of 0.0.x; false positives from incomplete third-party stubs
  (e.g. `anyio.to_thread`) are suppressed in `backend/pyproject.toml` (`[tool.ty]`).

Run type-checking locally:

```bash
cd backend
uv run ty check .
```

### Retry safety

See [docs/retry-safety.md](docs/retry-safety.md) for the write-operation inventory, retry/idempotency contracts across REST and integrations, and the checklist for new externally callable writes.

### UI maintenance

See [UI dependency and component maintenance](docs/ui-maintenance.md) for package updates, component provenance, upstream review commands and validation.

Toolchain versions and coordinated rollout: [Node and pnpm toolchain](docs/toolchain.md).

- [AGENTS.md](AGENTS.md): conventions, commands, API contract, release steps
- [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md)
