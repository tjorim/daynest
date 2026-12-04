import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastmcp.utilities.lifespan import combine_lifespans
from starlette.applications import Starlette
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.errors import (
    ApiException,
    handle_api_exception,
    handle_http_exception,
    handle_unhandled_exception,
    handle_validation_error,
)
from app.core.forwarded_proto import ForwardedProtoMiddleware
from app.core.observability import (
    configure_error_tracking,
    configure_logging,
    observability_middleware,
)
from app.core.request_limits import RateLimitHeadersMiddleware
from app.core.request_timing import RequestTimingMiddleware
from app.db.session import SessionLocal
from app.mcp.capabilities import CONTRACT_VERSION, tool_capability
from app.mcp_server import create_mcp_server
from app.middleware.rate_limit import RateLimitExceeded, handle_rate_limit_exceeded, limiter, rate_limit
from app.models.user import User
from app.routers.analytics import router as analytics_router
from app.routers.auth import close_http_client as close_auth_http_client
from app.routers.auth import router as auth_router
from app.routers.bulk import router as bulk_router
from app.routers.calendar import router as calendar_router
from app.routers.dependencies.events import get_event_bus
from app.routers.health import router as system_router
from app.routers.households import router as households_router
from app.routers.integrations.clients import router as integration_clients_router
from app.routers.integrations.home_assistant import router as home_assistant_router
from app.routers.integrations.pebble import router as pebble_router
from app.routers.meal_plans import router as meal_plans_router
from app.routers.medications import router as medications_router
from app.routers.push import router as push_router
from app.routers.search import router as search_router
from app.routers.shopping_lists import router as shopping_lists_router
from app.routers.templates import router as templates_router
from app.routers.today import router as today_router
from app.routers.users import router as users_router
from app.schemas.mcp import McpCapabilitiesResponse, McpPromptCapability, McpResourceCapability, McpToolCapability
from app.schemas.system import RootResponse
from app.services.event_bus import EventBus
from app.services.push_service import (
    close_http_client as close_push_http_client,
)
from app.services.push_service import (
    dispatch_medication_reminders,
    dispatch_missed_medications,
    dispatch_overdue_chores,
    pending_push_user_ids,
)

configure_logging()
configure_error_tracking()


class _MCPAwareCORSMiddleware:
    """CORS middleware that skips MCP transport and discovery paths.

    fastmcp handles CORS for its own OAuth .well-known routes; a second CORS
    layer on those paths causes 404s on preflight requests.
    """

    def __init__(self, app, **cors_kwargs) -> None:
        self._app = app
        self._cors = CORSMiddleware(app, **cors_kwargs)

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if scope.get("type") == "http" and (
            path.startswith("/mcp") or path.startswith("/.well-known/oauth-protected-resource/mcp")
        ):
            await self._app(scope, receive, send)
        else:
            await self._cors(scope, receive, send)


_mcp = create_mcp_server() if settings.feature_mcp else None
_mcp_app = _mcp.http_app(path="/", stateless_http=True) if _mcp is not None else None
logger = logging.getLogger(__name__)


def _dispatch_push_notifications() -> None:
    db = None
    try:
        db = SessionLocal()
        for user_id in pending_push_user_ids(db):
            try:
                dispatch_overdue_chores(db, user_id)
                dispatch_medication_reminders(db, user_id)
                dispatch_missed_medications(db, user_id)
            except Exception:
                # Defensive background boundary: one user's push failure must not
                # stop notification dispatch for other users.
                logger.exception("Push dispatch failed for user_id=%s", user_id)
    except Exception:
        # Defensive background boundary: keep the periodic push loop alive and
        # surface the failed iteration in logs.
        logger.exception("Push dispatch loop iteration failed")
    finally:
        if db is not None:
            db.close()


async def _push_dispatch_loop() -> None:
    while True:
        await asyncio.to_thread(_dispatch_push_notifications)
        await asyncio.sleep(300)


def _user_local_date(user: User, now: datetime) -> date:
    try:
        tz = ZoneInfo(user.timezone)
    except ZoneInfoNotFoundError:
        tz = UTC
    return now.astimezone(tz).date()


def _publish_today_rollovers(
    db,
    event_bus: EventBus,
    known_local_dates: dict[int, date],
    *,
    now: datetime | None = None,
) -> None:
    now = now or datetime.now(UTC)
    subscribed_user_ids = event_bus.subscribed_user_ids()
    for user_id in list(known_local_dates):
        if user_id not in subscribed_user_ids:
            known_local_dates.pop(user_id, None)

    if not subscribed_user_ids:
        return

    users = db.query(User).where(User.id.in_(subscribed_user_ids)).where(User.is_active.is_(True)).all()
    for user in users:
        local_date = _user_local_date(user, now)
        previous_date = known_local_dates.get(user.id)
        known_local_dates[user.id] = local_date
        if previous_date is not None and previous_date != local_date:
            event_bus.publish(user.id, {"type": "today_updated"})


async def _today_rollover_loop(event_bus: EventBus) -> None:
    known_local_dates: dict[int, date] = {}
    while True:
        await asyncio.to_thread(_run_today_rollover_iteration, event_bus, known_local_dates)
        await asyncio.sleep(60)


def _run_today_rollover_iteration(event_bus: EventBus, known_local_dates: dict[int, date]) -> None:
    db = None
    try:
        db = SessionLocal()
        _publish_today_rollovers(db, event_bus, known_local_dates)
    except Exception:
        # Defensive background boundary: rollover checks are periodic and should
        # recover on the next tick after an unexpected iteration failure.
        logger.exception("Today rollover event loop iteration failed")
    finally:
        if db is not None:
            db.close()


@asynccontextmanager
async def app_lifespan(app: Starlette):
    push_task: asyncio.Task | None = None
    rollover_task: asyncio.Task | None = None
    try:
        push_task = asyncio.create_task(_push_dispatch_loop())
        rollover_task = asyncio.create_task(_today_rollover_loop(get_event_bus()))
        yield
    finally:
        if push_task is not None:
            push_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await push_task
        if rollover_task is not None:
            rollover_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await rollover_task
        close_push_http_client()
        await close_auth_http_client()


lifespan = combine_lifespans(app_lifespan, _mcp_app.lifespan) if _mcp_app is not None else app_lifespan

app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan, dependencies=[Depends(rate_limit)])
app.add_middleware(RateLimitHeadersMiddleware, owner=app, check_before_body=rate_limit)
app.middleware("http")(observability_middleware)

if settings.trusted_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)

if settings.cors_origins:
    wildcard = "*" in settings.cors_origins
    # Wrap CORSMiddleware so it skips /mcp — fastmcp handles CORS for its own
    # OAuth .well-known routes and a second CORS layer causes 404s on those paths.
    app.add_middleware(
        _MCPAwareCORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=not wildcard,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Retry-After",
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "X-Request-ID",
        ],
    )

# The global dependency runs after routing, including for included routers.
# Mounted /mcp is separate: it retains its own authentication/integration limits.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, handle_rate_limit_exceeded)
app.add_exception_handler(ApiException, handle_api_exception)
app.add_exception_handler(StarletteHTTPException, handle_http_exception)
app.add_exception_handler(RequestValidationError, handle_validation_error)
app.add_exception_handler(Exception, handle_unhandled_exception)
# Outside routing and every middleware above, so redirects, mounted apps and url_for see the public scheme.
app.add_middleware(ForwardedProtoMiddleware, trusted_proxy=settings.rate_limit_trusted_proxy_ip)
# Outermost, so its timing covers everything below it (apps#246).
app.add_middleware(RequestTimingMiddleware)

app.include_router(system_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(users_router, prefix=settings.api_prefix)
app.include_router(analytics_router, prefix=settings.api_prefix)
app.include_router(households_router, prefix=f"{settings.api_prefix}/households")
app.include_router(shopping_lists_router, prefix=f"{settings.api_prefix}/shopping-lists")
app.include_router(meal_plans_router, prefix=f"{settings.api_prefix}/meal-plans")
app.include_router(integration_clients_router, prefix=settings.api_prefix)
app.include_router(home_assistant_router, prefix=settings.api_prefix)
app.include_router(pebble_router, prefix=settings.api_prefix)
app.include_router(today_router, prefix=settings.api_prefix)
app.include_router(medications_router, prefix=settings.api_prefix)
app.include_router(push_router, prefix=settings.api_prefix)
app.include_router(templates_router, prefix=f"{settings.api_prefix}/templates")
app.include_router(bulk_router, prefix=settings.api_prefix)
app.include_router(calendar_router, prefix=settings.api_prefix)
app.include_router(search_router, prefix=settings.api_prefix)
if _mcp_app is not None:
    app.mount("/mcp", _mcp_app)
    if _mcp is not None and _mcp.auth is not None:
        # RFC 9728 discovery is rooted at the public origin. Keep the mounted
        # routes too for deployments that forward discovery through /mcp.
        app.router.routes.extend(_mcp.auth.get_well_known_routes(mcp_path="/"))


@app.get(f"{settings.api_prefix}/mcp/capabilities", response_model=McpCapabilitiesResponse)
async def mcp_capabilities() -> McpCapabilitiesResponse:
    """Report MCP capabilities derived live from the running FastMCP server.

    Deliberately queries ``_mcp`` (the actual registration) rather than the
    hand-maintained MCP_TOOL_NAMES/MCP_RESOURCE_URIS/MCP_PROMPT_NAMES tuples,
    so this endpoint can never drift from what's really registered — those
    tuples remain as a documented contract, guarded by
    test_mcp_capability_tool_names_match_registered_tools (and its
    resource/prompt counterparts) in test_mcp_server.py.
    """

    enabled = _mcp_app is not None
    if not enabled or _mcp is None:
        return McpCapabilitiesResponse(
            contract_version=CONTRACT_VERSION,
            enabled=False,
            mount_path="/mcp",
            version=None,
            tools=[],
            resources=[],
            prompts=[],
        )

    tools = await _mcp.local_provider.list_tools()
    resource_templates = await _mcp.local_provider.list_resource_templates()
    resources = await _mcp.local_provider.list_resources()
    prompts = await _mcp.local_provider.list_prompts()
    return McpCapabilitiesResponse(
        contract_version=CONTRACT_VERSION,
        enabled=True,
        mount_path="/mcp",
        version=_mcp.version,
        tools=[McpToolCapability(**tool_capability(tool.name)) for tool in sorted(tools, key=lambda tool: tool.name)],
        resources=sorted(
            [McpResourceCapability(uri=template.uri_template) for template in resource_templates]
            + [McpResourceCapability(uri=str(resource.uri)) for resource in resources],
            key=lambda resource: resource.uri,
        ),
        prompts=[McpPromptCapability(name=prompt.name) for prompt in sorted(prompts, key=lambda prompt: prompt.name)],
    )


@app.get("/", response_model=RootResponse)
def root() -> RootResponse:
    return RootResponse(
        name=settings.app_name,
        message="API is running",
        liveness=f"{settings.api_prefix}/health/liveness",
        readiness=f"{settings.api_prefix}/health/readiness",
        metrics=f"{settings.api_prefix}/metrics",
        ha_summary=f"{settings.api_prefix}/integrations/home-assistant/summary",
        mcp="/mcp",
        mcp_capabilities=f"{settings.api_prefix}/mcp/capabilities",
    )
