"""The request scheme comes from X-Forwarded-Proto, but only from the trusted proxy."""

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse

from app.core.forwarded_proto import ForwardedProtoMiddleware
from app.main import app
from app.models.user import User
from app.routers.dependencies.auth import get_current_user

PROXY = "172.30.52.2"
HTTPS = [("X-Forwarded-Proto", "https")]


def _seen_by_app(headers, *, peer=PROXY, trusted_proxy=PROXY, url="http://localhost"):
    async def echo(scope, receive, send):
        request = Request(scope)
        seen = {"scheme": scope["scheme"], "client": scope["client"][0], "host": request.url.netloc}
        await JSONResponse(seen)(scope, receive, send)

    wrapped = ForwardedProtoMiddleware(echo, trusted_proxy=trusted_proxy)
    return TestClient(wrapped, base_url=url, client=(peer, 1)).get("/", headers=headers).json()


@pytest.mark.parametrize("peer", [PROXY, f"::ffff:{PROXY}"])
def test_trusted_proxy_sets_only_the_scheme(peer):
    headers = [*HTTPS, ("X-Forwarded-For", "1.1.1.1"), ("X-Real-IP", "1.1.1.1"), ("X-Forwarded-Host", "evil.test")]
    assert _seen_by_app(headers, peer=peer) == {"scheme": "https", "client": peer, "host": "localhost"}


def test_trusted_proxy_can_report_plain_http():
    assert _seen_by_app([("X-Forwarded-Proto", "http")], url="https://localhost")["scheme"] == "http"


@pytest.mark.parametrize("peer", ["172.30.52.3", "172.30.52.130", "127.0.0.1", "8.8.8.8", "testclient"])
def test_another_peer_cannot_choose_the_scheme(peer):
    assert _seen_by_app(HTTPS, peer=peer)["scheme"] == "http"
    assert _seen_by_app([("X-Forwarded-Proto", "http")], peer=peer, url="https://localhost")["scheme"] == "https"


@pytest.mark.parametrize("peer", [PROXY, "127.0.0.1", ""])
def test_empty_setting_trusts_nobody(peer):
    assert _seen_by_app(HTTPS, peer=peer, trusted_proxy="")["scheme"] == "http"


@pytest.mark.parametrize(
    "values",
    [(), ("https", "https"), ("https", "http"), ("https, http",), ("HTTPS",), ("wss",), ("javascript",), ("",)],
)
def test_proxy_must_send_exactly_one_known_scheme(values):
    assert _seen_by_app([("X-Forwarded-Proto", value) for value in values])["scheme"] == "http"


@pytest.fixture()
def proxied(client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch):
    """The real application with PROXY configured, as seen from a given peer."""
    entry = next(m for m in app.user_middleware if m.cls is ForwardedProtoMiddleware)
    monkeypatch.setitem(entry.kwargs, "trusted_proxy", PROXY)
    monkeypatch.setattr(app, "middleware_stack", None)  # rebuilt with the setting above

    user = User(email="proxied@example.com", full_name="Test User", is_active=True)
    db_session.add(user)
    db_session.commit()
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: user)

    def connect(peer: str) -> TestClient:
        return TestClient(app, base_url="http://localhost", client=(peer, 1), headers=dict(HTTPS))

    return connect


@pytest.mark.parametrize(("peer", "scheme"), [(PROXY, "https"), ("172.30.52.130", "http")])
def test_public_urls_use_the_scheme_the_proxy_reports(proxied, peer, scheme):
    http = proxied(peer)
    forged = {"X-Forwarded-Host": "evil.test"}

    feed = http.get("/api/calendar/feed", headers=forged)
    assert feed.status_code == 200
    assert feed.json()["feed_url"].startswith(f"{scheme}://localhost/api/calendar/feed/")

    created = http.post("/api/integrations/clients", json={"name": "Proxied"}, headers=forged)
    assert created.status_code == 200
    assert created.json()["token_url"] == f"{scheme}://localhost/api/integrations/clients/token"

    for path, target in [("/api/health/", "/api/health"), ("/mcp", "/mcp/")]:
        redirect = http.get(path, headers=forged, follow_redirects=False)
        assert redirect.status_code == 307
        assert redirect.headers["location"] == f"{scheme}://localhost{target}"


def test_redirects_inside_a_mounted_app_use_the_forwarded_scheme():
    mounted = FastAPI()

    @mounted.get("/item")
    def item():
        return {}

    outer = FastAPI()
    outer.mount("/sub", mounted)
    outer.add_middleware(ForwardedProtoMiddleware, trusted_proxy=PROXY)
    response = TestClient(outer, client=(PROXY, 1)).get("/sub/item/", headers=dict(HTTPS), follow_redirects=False)
    assert response.headers["location"] == "https://testserver/sub/item"
