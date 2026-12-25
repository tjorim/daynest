# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The app (frontend, Android,
HACS integration) and `python-daynest`, the PyPI client library, use [CalVer](https://calver.org/) —
`YYYY.M.MICRO`, a counter that resets each month. Library releases up to 0.1.12 followed
[Semantic Versioning](https://semver.org/spec/v2.0.0.html) (#673). The maintainer steps for cutting a
release are in `AGENTS.md`.

Entries under `### Internal` (backend, infrastructure, CI, dependencies) are left out of what the apps
show their users. Start a bullet with a scope such as `**Android:**` to limit it to one client or area;
the allowed scopes are listed in `release.config.json`, and `node scripts/release.mjs check` validates
`[Unreleased]`.

## [Unreleased]

### Fixed

- A planned item with the `urgent` priority (created through the API) no longer makes Today and the planned-item lists fail to load: the app's own copy of the response shape did not know that priority.
- Statistics no longer offers a "3 Months" period: the server only has week, month and year, so choosing it always failed.

### Internal

- Git ignores the cache folder of the translation compiler.
- Unit tests compile the translations to a directory of their own, so running them no longer breaks a type check, build or browser test in the same checkout.
- Remove tests that could not fail, repeated another test or used Android classes that no longer exist.
- CI runs the backend tests on PostgreSQL, the production database, instead of in-memory SQLite. `TEST_DATABASE_URL` does the same locally.
- Browser tests get a port of their own per checkout and always start their own server, so a local run no longer tests the app of another worktree.
- A pull request that changes `python-daynest` now also runs the Home Assistant tests, and a new test checks every call the integration makes against the real client.
- Cap the browser test job at 30 minutes and stop a pull request run after three failures, so an app that fails to load no longer occupies a runner for hours.
- CI takes the backend's Python from `actions/setup-python`, so a new Python patch release no longer depends on the pinned uv knowing it.
- CI runs `python-daynest` on the interpreter each job is named after: the 3.15 job had been testing on the version in `python-daynest/.python-version`.
- Write Paraglide messages as real files in both the dev server and the build, so a Vite build running beside the dev server no longer breaks it.
- `RATE_LIMIT_TRUSTED_PROXY_IP` ignores surrounding whitespace instead of refusing to start, and a blank value trusts no proxy, matching Worktime and Bordertax.
- Behind the proxy, the calendar feed URL, the integration token URL and slash redirects use `https`: the request scheme comes from `X-Forwarded-Proto`, only when the request comes from the proxy address in `RATE_LIMIT_TRUSTED_PROXY_IP` (#1547).
- Rate limits take the client address from `X-Real-IP` only when the request comes from the proxy address in `RATE_LIMIT_TRUSTED_PROXY_IP`, instead of from any private peer, and the backend image runs Uvicorn with `--no-proxy-headers`. Deployments behind a proxy must set the variable, or all visitors share the proxy's limit (#1546).
- The Home Assistant job in CI keeps its own cache of compiled dependencies. It used to pick up another job's cache and compile them again on almost every run.
- Pin `@vitest/coverage-v8` exactly like the other apps, so it stays on the same version as `vitest`.
- Update `sentry-sdk` to v3: `send_default_pii=False` became a `data_collection` setting that keeps the previous restrictions, and the removed `fastapi` extra is dropped.
- **Android:** CI runs the checks and the debug build in one Gradle invocation, with parallel tasks and the build cache.
- Refuse to start when the retired `MCP_BASE_URL` is set (environment or `.env`) without `MCP_RESOURCE_URL`, or when `MCP_RESOURCE_URL` is set without `OIDC_AUDIENCE`, matching Worktime, Champagnefestival and Travel. `env/dev.env` now sets `OIDC_AUDIENCE=daynest`.
- Bind MCP OAuth access tokens and discovery to the canonical public MCP URL, with a separate audience for the REST API. Reconnect OAuth clients after the Keycloak cutover.
- Keep generated API schema files out of CodeRabbit reviews so large API changes stay under its file limit. Reviews remain on request only.
- Give every API error one body shape (Part of #1492, additive): an unhandled exception answers `{"detail": "Internal server error", "code": "internal_error"}` with `X-Request-ID` instead of plain text, framework errors (unknown route, wrong method) keep their `detail` and gain a `code` (`not_found`, `method_not_allowed`, `unauthorized`, `forbidden`, `bad_request`, else `http_<status>`), and 422 validation errors keep the `detail` list but drop the submitted `input` and `ctx` and gain `code: "validation_error"`. Documented in `backend/docs/api-errors.md`; the generated API types are unchanged.
- Add the shared quality baseline (Part of #1492): the error contract is tested on the assembled app and the privacy headers of the API have tests; `GET /api/health` also names both probe paths (`liveness_endpoint`, `readiness_endpoint`, which now carry the real `/api` paths) and readiness works on the SQLite development database; a caller's `X-Request-ID` is only reused when it is a short token and the access log line names the route template instead of the raw path (calendar feed tokens), in the log layout shared with the other apps; backend (`pytest --cov`, floor 88%) and frontend (`vitest --coverage`, thresholds from 42% to 49%, plus the existing 80% floor for the Today actions and sections) coverage floors in CI; `.editorconfig`, a working `.gitattributes` and a tighter backend `.dockerignore`; hatchling is pinned, the generated MSW worker is no longer tracked and the CodeQL workflows give way to GitHub's default setup.
- Lay the backend out like the other apps: `app/api/routes` is now `app/routers`, `app/api/dependencies` is `app/routers/dependencies`, and `request_limits.py` moved into `app/core/`. Documented in `docs/ARCHITECTURE.md`; no behaviour change.
- Document the frontend source layout shared by the four apps in `docs/ARCHITECTURE.md` and move the two global stylesheets into `src/styles/`.
- Align the tooling, CI and docs with the other apps: `tsconfig.json` is now a solution file for `tsconfig.app.json` and `tsconfig.node.json`, Vitest has its own `vitest.config.ts` (the Redact plugin no longer needs a `VITEST` guard in `vite.config.ts`), and oxlint/oxfmt use the shared ignore list and rules. The frontend gains `test:watch`, `ui:diff`, `ui:record` and `@types/node`; the backend `pyproject.toml` gets the hatch build config, `[tool.ty]`, pytest `testpaths`/`filterwarnings`, the ruff `isort` first-party setting and fastapi 0.162.5. Every other shared dependency version was already the highest in use. CI folds the E2E job into `frontend-ci.yml` (`Frontend / E2E Tests (Chromium)`), uses `Backend / Checks` plus `Backend / Migrations`, and runs the message-parity check. `AGENTS.md`, `CLAUDE.md`, `README.md` and `backend/README.md` follow the shared section skeleton.
- The frontend reads the backend's API as the types generated from its OpenAPI document instead of hand-written zod schemas, interfaces and mappers in `src/lib/api/`, and no longer re-checks each response against a second copy of its shape at runtime. The backend's response models are the single source of truth: `frontend/openapi.json` is a committed snapshot written by `uv run python -m app.openapi_export` (a backend test fails when it is stale), a pinned Orval writes one type per schema into `frontend/src/api-schema/` (`pnpm api:generate`; `pnpm typecheck` fails when the generated files are stale), and `frontend/src/api-types.ts` names them for the screens. `zod` stays for the router search params, the medication form and the offline queue (#1458).
- Give every JSON route a named response model (health, metrics, meta, root, the Home Assistant summary, the MCP capability manifest and the user data export and import were anonymous objects), describe the iCalendar and event-stream routes as `text/calendar` and `text/event-stream` instead of an empty JSON schema, and list a response field that has a default (`priority`, `tags`, `is_active`, …) as required because it is always sent. The two Home Assistant planned-item request bodies no longer share a schema name with the `/planned-items` ones, and the meal-plan update schema no longer accepts `null` for `name` and `week_start`, which the route already rejected. Backend tests fail when a JSON route has no response model, a response model skips the `ResponseModel` base, or two schemas share a name. Wire payloads are unchanged (#1458).
- Type every successful frontend fixture (MSW handlers, fetch doubles, browser specs) with the generated records, guarded by `pnpm fixtures:check` and compile-time negative probes, and type-check tests and e2e specs with the app (#1458).
- Remove `.github/dependabot.yml`: Renovate (shared `tjorim/renovate-config` preset) is the only dependency updater now. Dependabot security alerts stay on.
- `release.mjs` now also keeps the `python-daynest` entry in `custom_components/uv.lock` equal to `VERSION`, and that lock is synced to 2026.11.2 (it still said 0.1.11 after the CalVer switch).
- Lint the backend and `python-daynest` with the same ruff rule set as the other apps (`E, F, I, UP, B, C4, SIM`); five exception re-raises now say `from None` and one `if`/`else` became a conditional expression. `UP042` stays off because the `(str, Enum)` classes would print differently as `StrEnum`. The frontend gains a `typecheck` script like the other apps.
- Check the formatting of workflows, scripts and the root JSON files in CI (`pnpm format:repo:check`), as the other apps do; the files it flagged were reformatted.
- Align the release workflow with the shared job graph used by every app: `validate`, `library-checks`, `publish-library`, `package-hacs`, `build-android`, `draft`. Release assets travel as `release-*` artifacts and the library tests run before the PyPI approval instead of after it.

## [2026.11.2] - 2026-11-10

### Internal
- Version `python-daynest` with the app's CalVer instead of its own SemVer: `release.mjs` now keeps
  `python-daynest/pyproject.toml`, its `uv.lock` entry and the Home Assistant `python-daynest==` pin in
  step with `VERSION`, and the release workflow no longer cross-checks them separately.
- Report the built source commit alongside the app version in the health response; VPS builds receive the full commit from the shared deployment tooling (tjorim/apps#345).
- Make the Home Assistant OIDC client ID configurable through `OIDC_HOME_ASSISTANT_CLIENT_ID`,
  defaulting to `home-assistant` (#1407).
- Hardened python-daynest OIDC discovery: reject unsafe or mismatched endpoint URLs and stop following
  redirects, while preserving loopback development support. Bumped the library and Home Assistant pin
  to 0.1.12 (#1406).

## [2026.11.1] - 2026-11-10

### Added
- **Backend:** `uv run python -m app.db.dev_schema` builds the local SQLite database (`backend/dev.db`, the default
  with `ENVIRONMENT=dev`) from the models, so a dev instance needs no container. Until now that default had no
  tables, because the Alembic migrations target PostgreSQL. `--reset` rebuilds it after a model change.
- **Backend:** every API response carries `Server-Timing: app;dur=…, db;desc="N queries";dur=…`
  (visible in the browser devtools Network tab), and a request slower than 300 ms is logged as a
  warning with its method, route template (never the raw path), status, duration and query count
  (apps#246). Queries are counted through SQLAlchemy engine events, so N+1 patterns stand out. The
  same `request_timing.py` module is shared with Travel, Worktime and Champagnefestival.

### Changed
- **Breaking for local development:** the backend now requires Python 3.15
  (`requires-python >=3.15`, Ruff `py315`), and its image and CI run it (#995). It is run from
  source and never installed as a library, so it keeps no older minimum; the `python-daynest`
  library and the Home Assistant integration keep their own minimums. Pydantic moves to 2.14.1
  so pydantic-core ships a 3.15 wheel, and the image's uv is pinned to 0.13.5 instead of
  `latest`. The image healthcheck now probes `/api/health` (the old path returned 404).
  `backend/docs/PROFILING.md` describes a local workflow for the standard-library sampling
  profiler on slow routes and MCP calls.
- **MCP:** FastMCP 4.1.3 (with MCP SDK 2.3.0), starting from the lock of the grouped Dependabot
  bump (#1052; #994). 4.1.2 applies component authorization after transforms, so tools hidden
  behind `search_tools`/`call_tool` are authorized the same way as listed ones, and 4.1.3 requires
  certifi 2026.10.19 after the eMudhra CA compromise. The mount is stateless and keeps no MCP sessions or protocol tasks, so
  `MultiAuth`'s source-qualified client IDs need no migration; principals resolve from token
  claims, and a new test drives a Keycloak-style JWT and an integration key over stateless HTTP.
- **Frontend:** the Today page's first load is about 11% smaller (198 → 176 KB gzipped; apps#247).
  The quick-add form and its form library load shortly after the page settles, so they are still
  cached for offline use, and the completion confetti loads when it fires.
- **API/Frontend:** error responses now carry a stable `code` (and optional `params`) next to the
  English `detail`, and the interface shows a translated message for the code, or the translated
  operation fallback when the code is unknown, instead of echoing `error.message` (#990).
- **MCP:** the server instructions now explain the `search_tools` → `call_tool` flow, so agents
  know most tools are hidden until discovered.
- **Backend:** dropped the `fastmcp` prerelease workaround (`prerelease = "explicit"` and the
  `fastmcp-slim>=4.0.0a1` constraint) from the uv config now that fastmcp 4.0.10 is stable.
  Resolved package versions are unchanged.
- **MCP (breaking):** `GET /api/mcp/capabilities` and the tool-search results no longer include
  the flat `required_auth` / `required_tier` keys; read `access.auth` / `access.tier` instead
  (tjorim/apps#229).
- **MCP:** `GET /api/mcp/capabilities` now follows the shared capability contract v1
  (tjorim/apps#229): adds `contract_version`, and per tool `requires_confirmation` and an
  `access` object mirroring the legacy `required_auth` / `required_tier` keys, which are
  deprecated and will be removed after one release. Write tools now also report an explicit
  `idempotent_hint` derived from `docs/retry-safety.md`.

### Fixed
- **MCP:** a tool call whose arguments fail Pydantic validation inside the tool body
  (`set_meal_slot`, `update_shopping_list`) reports `Invalid arguments: field: message` and no
  longer echoes the caller's values to the client or the server log. A validation error from a
  stored or generated result now returns a correlation reference and logs field paths and error
  types only, kept apart from argument failures; direct calls and the `call_tool` proxy behave the
  same. Arguments of the wrong type and unknown tool names get the same treatment: `Invalid
  arguments for '<tool>': field: message` and `Unknown tool '<name>'` (pointing at `search_tools`),
  logged at warning level without the traceback that previously carried the values (#994).
- **Backend:** each log line from the API is printed once. Importing the MCP module configured
  the root logger as well, so every `app.*` line appeared a second time in `docker logs`; only the
  stdio entry point (`python -m app.mcp_server`) does that now.
- **Docs:** the README pointed at a non-existent `/api/v1/mcp/*` adapter; it now lists the live
  `GET /api/mcp/capabilities` endpoint (#914).

### Security
- **HA integration:** sign-in endpoints read from the backend are now validated (plain HTTPS, one shared host; HTTP only on loopback), redirects are not followed, and the client ID comes from `GET /api/integrations/home-assistant/oidc-config` (falling back to the generic endpoint for older backends). Entries without valid stored endpoints ask for reauthentication instead of using `{daynest origin}/realms/daynest/...` URLs, which pointed at a Keycloak that is not on the Daynest origin; reauthentication now aborts with "cannot connect" instead of using them.

## [2026.8.2] - 2026-08-01

### Fixed
- **Android:** authentication now uses the dedicated `daynest-android` OIDC client, whose
  allowed redirect URI matches the app's native scheme (#722).

## [2026.8.1] - 2026-08-01

### Fixed
- **Web:** rejected or unlinked accounts now surface an actionable explanation instead of
  looping through sign-in, and sign-in exposes a pending state that prevents duplicate
  authorization requests (#708).
- **Android:** interactive sign-out waits for the Keycloak end-session activity to return
  before clearing local state, so a cancelled or incomplete provider logout is never
  reported as already complete (#708).
- **Pebble:** pairing authentication failures can be retried from inside the configuration
  webview, and watch-side authorization and offline-state recovery are more explicit (#708).
- **HACS:** the dashboard card build is pinned to the TypeScript compiler API supported by
  Rollup and now runs under its declared Node 24 toolchain in both CI and the release workflow.
- **HACS tests:** the Home Assistant test stack is updated for PyJWT 2.13 and Pillow 12.3,
  allowing Dependabot security updates to resolve without conflicting transitive pins.

## [2026.7.3] - 2026-07-28

### Added
- **Pebble:** authenticated in-app pairing now rotates a dedicated, narrowly scoped credential
  without exposing the user's Keycloak tokens to the watch. Emulator, offline-state, token
  rotation, and live HTTP coverage exercise the complete phone-to-watch path (#705).

### Fixed
- **MCP:** dedicated Keycloak service-account tokens are accepted alongside interactive user
  tokens, allowing machine-to-machine clients to use the production authorization model.
- **Pebble:** account changes, delayed responses, repeated actions, expired cached state, and
  reconnect refreshes can no longer leak or replay stale data across credentials (#705).

## [2026.7.2] - 2026-07-24

### Added
- **Pebble:** a companion watchapp for Pebble Time 2, built with Alloy (`pebble/`) — a today
  glance showing due/overdue counts and the first due items, with UP to refresh, SELECT to
  complete and DOWN to skip the first due item, and a `device.keyValue` cache so the last
  dashboard stays readable offline. It talks to a dedicated, narrowly scoped backend router
  (`/api/integrations/pebble/...`, `pebble:read`/`pebble:write`) and pairs through an
  authenticated Daynest configuration page opened from the stock Pebble app (#676, #678).

### Fixed
- **Pebble:** the Alloy package did not build — a trailing comma in `src/pkjs/index.js`'s
  argument list is a hard `SyntaxError` for the SDK's ES2015-era PKJS bundler. The watchapp
  also died at startup with a blank screen once it did build, because Piu resolves fonts
  against PebbleOS's built-in table and the requested `OpenSans-Regular-15` does not exist
  there; it now uses `14px Gothic`. Both are covered by `pebble/scripts/validate.mjs` (#704).
- **Pebble:** the pairing token is relayed through `moddableProxy.sendAppMessage()` rather
  than `Pebble.sendAppMessage()`, so it queues behind in-flight `fetch()` proxy traffic
  instead of competing with it for PKJS's small outbound message budget (#704).

### Removed
- **Android:** the Wear OS companion module (`:wear`) has been removed — tile, complication,
  and quick-action due list activity all deleted, along with its DI modules, local Room cache,
  and CI checks. Superseded by the Pebble (Alloy) companion app above (#676).

## [2026.7.1] - 2026-07-22

### Changed
- **Versioning:** app version switched from SemVer to CalVer (`YYYY.MM.MICRO`); `python-daynest`
  stays on independent SemVer. `VERSION` (repo root) is now the single source of truth, synced
  to `frontend/package.json`, `dashboard/package.json`, and `manifest.json` via
  `scripts/sync-version.sh`; Android's `versionName`/`versionCode` are derived from it at build
  time (#673).

## [0.1.11] - 2026-07-22

### Fixed
- **Android:** several Retrofit API clients — including OIDC discovery, which blocked sign-in entirely — were still calling the `/api/v1/...` paths removed when the backend's API prefix was simplified to `/api/...` in v0.1.9. Selecting a server and signing in now works again; the same stale prefix was also fixed in the Wear OS module's Today APIs.

## [0.1.10] - 2026-07-22

### Added
- **Backend:** growth-module migration CI now validates shopping lists, recurring groceries, meal planning, and calendar subscription schema after upgrading to Alembic head.
- **MCP:** `GET /api/mcp/capabilities` advertises the mounted MCP server, tools, resources, and prompts, including growth-module shopping and meal planning tools.
- **Backend:** per-client-IP rate limiting on every public REST API route (health probes exempt), configurable via `RATE_LIMIT_ENABLED`/`RATE_LIMIT_DEFAULT` (#670).

## [0.1.9] - 2026-05-31

### Added
- **Frontend:** Bootstrap Icons as the standard icon set; notification preferences in Settings;
  i18n foundation (EN/NL) with Playwright E2E pipeline; recurring planned items UX with RRULE
  form controls, recurrence indicators, and scoped delete; nullable `time_of_day` and
  `duration_minutes` on planned items
- **Backend:** on-demand recurring planned item materialisation via `recurrence_series`;
  medication improvements and planned-item extensions; observability contract extended to
  integration surfaces
- **MCP:** server version stamped from `BUILD_VERSION`; `delete_planned_item_series` tool
  for bulk series removal; RRULE, history limit, and `medication_plan_id` filter exposed
- **Wear OS:** initial companion app with tile, complication, and quick-action support in a
  dedicated `:wear` Gradle module
- **Android:** Material You theme and template management screens; offline sync queue,
  notification plumbing, biometric resume gate, and system calendar sync
- **Household:** shared mode for multi-user chore sharing across a household

### Changed
- API prefix simplified from `/api/v1/...` to `/api/...` — update any direct API integrations

### Fixed
- MCP: `required_scopes=[]` set on `KeycloakAuthProvider` to fix scope validation errors
- Today SSE stream contract hardened and fully documented
- Frontend template API paths corrected after backend route reorganisation
- Home Assistant: CVEs patched in `zeroconf` and `uv` dependencies

## [0.1.8] - 2026-05-23

### Added
- **Frontend:** dark mode, timezone selector, stats page, search overlay, streak badges,
  drag-to-reschedule on the calendar view
- **Backend:** user settings, bulk mutations, priority/tags, RRULE recurrence,
  template REST paths, export/import, full-text search, and streak tracking
- **Backend:** on-demand recurring planned item materialisation via `recurrence_series`
- **Backend:** Today SSE stream and push notification infrastructure
- **MCP:** server migrated to standalone `fastmcp`; version stamped from `BUILD_VERSION`;
  new tools for series deletion, RRULE filtering, and full medication plan CRUD
- **Home Assistant:** typed calendars and derived entities, coordinator-driven event bus,
  writable settings, multi-view Lovelace card UX, and to-do entity with write support
- **Wear OS:** initial companion app with tile, complication, and quick-action support
  in a dedicated `:wear` Gradle module
- **Android:** offline sync queue, notification plumbing, biometric resume gate,
  system calendar sync, and Material You + template management screens
- **python-daynest:** complete typed CRUD and calendar API, SSE subscription helper,
  and client-side TTL caching

## [0.1.7] - 2026-05-23

### Fixed
- Correct entity IDs and `CalendarEntityDescription` for the HA Lovelace card
- Separate third-party and first-party imports in `calendar.py`

## [0.1.6] - 2026-05-20

### Fixed
- Register Daynest Lovelace card as a frontend resource so it loads in the HA dashboard

## [0.1.5] - 2026-05-20

### Added
- Single-URL OIDC discovery: all clients can now resolve the issuer, auth, and token
  endpoints from a single server URL via `GET /api/auth/oidc-config`
- Android: OIDC config fetch errors now include HTTP status and response body before
  JSON parsing fails
- Backend: OIDC discovery URLs validated with Pydantic `HttpUrl`

## [0.1.4] - 2026-05-20

### Added
- `GET /api/auth/oidc-config` endpoint so the HA integration can discover the Daynest
  OIDC issuer and auth/token endpoints without hardcoding them in the config flow

## [0.1.3] - 2026-05-20

### Added
- Home Assistant config flow migrated to browser-based OAuth PKCE redirect flow,
  replacing the previous manual client-credentials setup
- Re-authentication support: expired or revoked sessions prompt sign-in again
  without removing the integration
- Entry migration v4 → v5 to backfill OAuth redirect fields for existing installs
- Lovelace card re-fetches tasks on `last_updated` attribute changes,
  not only on `last_changed` state changes

### Fixed
- Token endpoint now issues short-lived JWTs instead of echoing the long-lived
  client secret as the access token

## [0.1.2] - 2026-05-20

### Added
- Revoke and rotate actions for integration clients in the Settings page
- API key rotation support for integration clients
- Home Assistant integration migrated to Keycloak client credentials flow
- MCP scopes split into `mcp:read` and `mcp:write`

### Fixed
- OAuth session client type annotations and response rendering

## [0.1.1] - 2026-05-20

### Fixed
- HACS zip was double-nested under `custom_components/daynest/`; archive now extracts
  to the correct location for HACS installation

## [0.1.0] - 2026-05-20

### Added
- Initial release: React/Vite frontend, FastAPI backend, Docker Compose setup
- HACS-compatible Home Assistant custom integration with Lovelace dashboard card
- `python-daynest` Python async client library, published to PyPI
- Android app with Keycloak OIDC authentication, MCP parity screens, and release APK workflow
- MCP server with Keycloak OIDC auth and medication plan CRUD tools
- Tag-driven GitHub Release workflow publishing HACS zip, Android APK, and python-daynest to PyPI

[Unreleased]: https://github.com/tjorim/daynest/compare/v2026.11.2...HEAD
[2026.11.2]: https://github.com/tjorim/daynest/compare/v2026.11.1...v2026.11.2
[2026.11.1]: https://github.com/tjorim/daynest/compare/v2026.8.2...v2026.11.1
[2026.8.2]: https://github.com/tjorim/daynest/compare/v2026.8.1...v2026.8.2
[2026.8.1]: https://github.com/tjorim/daynest/compare/v2026.7.3...v2026.8.1
[2026.7.3]: https://github.com/tjorim/daynest/compare/v0.1.11...v2026.7.3
[0.1.11]: https://github.com/tjorim/daynest/compare/v0.1.10...v0.1.11
[0.1.10]: https://github.com/tjorim/daynest/compare/v0.1.9...v0.1.10
[0.1.9]: https://github.com/tjorim/daynest/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/tjorim/daynest/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/tjorim/daynest/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/tjorim/daynest/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/tjorim/daynest/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/tjorim/daynest/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/tjorim/daynest/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/tjorim/daynest/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/tjorim/daynest/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/tjorim/daynest/releases/tag/v0.1.0
