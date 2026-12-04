# REST rate limiting

The FastAPI global `rate_limit` dependency enforces `RATE_LIMIT_DEFAULT`
(default `200/minute`) after routing, including routes registered through
`include_router`. It uses the public `limits` API with process-local memory and
fixed windows, as the previous slowapi configuration did. Multiple workers have
independent counters; restarting a worker resets its counters.

Buckets are keyed by client IP and the full route template, including its router
prefix. Different path parameter values and HTTP methods share a template's
bucket. Different templates and client IPs have independent buckets; see
[Client address](#client-address) for how the IP is determined.

Only `/api/health/liveness` and `/api/health/readiness` are exempt (with `/api`
replaced by the configured `API_PREFIX`). Other REST operations, including
`/api/health`, metadata and REST MCP capability routes, are limited. Rejected
requests return status 429 with `{"error": "Rate limit exceeded: ..."}`,
`Retry-After` and `X-RateLimit-*` headers, and pass through normal request logging
and request ID middleware. `RATE_LIMIT_ENABLED=false` disables enforcement.

The mounted `/mcp` ASGI app does **not** execute FastAPI's REST dependencies and
is explicitly outside this per-IP limit. It retains its own authentication and
per-integration-client limits; public OAuth discovery is not REST-rate-limited.
OpenAPI/docs endpoints, unmatched paths and CORS preflight likewise do not execute
REST operation dependencies.

## Client address

`RATE_LIMIT_TRUSTED_PROXY_IP` names the reverse proxy in front of the API. A
request's `X-Real-IP` header is used only when the socket peer is exactly that
address (an IPv4-mapped IPv6 form counts as its IPv4 address) and the request
carries exactly one well-formed IP address in it. Every other request, including
one from another container on a private network, is keyed on the socket peer.
IPv6 addresses share a /64 bucket and IPv4-mapped addresses share the IPv4 bucket.

The setting is empty by default, which trusts no header. Surrounding whitespace
is ignored, so a blank value counts as empty. Any other value that is not a
private IP address (public, loopback, unspecified, scoped or malformed) stops
startup. Behind a proxy, give the proxy a fixed address, set the variable to it
and have it overwrite `X-Real-IP` with the client address. While the setting is
empty or does not match, all visitors behind the proxy share its bucket.

Run Uvicorn with `--no-proxy-headers`, as the backend image does. Otherwise
Uvicorn may replace the socket peer from `X-Forwarded-For` for the addresses it
trusts (`127.0.0.1` unless `FORWARDED_ALLOW_IPS` says otherwise) before the
application compares it.

## Request scheme

The same proxy also decides the request scheme, whether or not rate limiting is
enabled: its `X-Forwarded-Proto` header is applied when it occurs exactly once
with the value `http` or `https`. This covers slash redirects, the mounted `/mcp`
app and the absolute URLs from `request.url_for` (the calendar feed URL and the
integration token URL). Other peers, and every peer while the setting is empty,
keep the scheme of their connection. The host always comes from the `Host`
header, so the proxy must pass it unchanged. OAuth and MCP metadata come from
`MCP_RESOURCE_URL` and do not depend on either header.

## Rollout

Included routes previously bypassed the default limit. Before deploying this
change, review access logs grouped by real client IP and route template, especially
shared NAT addresses, polling clients and integrations. Check the busiest minute
against the configured default. This checkout cannot establish production traffic
rates. If a staged rollout is needed, deploy with `RATE_LIMIT_ENABLED=false` while
collecting traffic, choose an appropriate `RATE_LIMIT_DEFAULT`, then enable it.
Disabling enforcement does not produce shadow-limit logs; use access logs for
that analysis. Monitor 429 rates and client reports when enabling enforcement.

## Request-limit contract

Rate limiting uses public FastAPI dependencies and the public `limits` API.
Full route templates include static router prefixes: methods and different IDs
share a bucket, while different prefixes and clients remain independent.
`Retry-After` and `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and
`X-RateLimit-Reset` survive explicit responses, authentication/validation errors
and streams. Multiple configured windows are supported; a rejection reports the
longest exhausted window. A 429 is not cacheable and is raised before the route
handler; it does not make an uncertain earlier write safe to retry. Reconcile
writes after a timeout rather than automatically replaying them.

Counters are fixed-window and process-local; the current Docker command starts
one worker. Restarting resets counters. Add shared storage before deploying
multiple workers or replicas; do not multiply the effective allowance silently.

Review access logs by client and route before rollout, particularly shared NATs
and polling clients. Keep existing thresholds and exemptions. Where enforcement
or bucket grouping changes, `RATE_LIMIT_ENABLED=false` can stage rollout while
traffic is measured; it is not a shadow-counting mode. Monitor 429 rates when
enabling enforcement. Mounted MCP applications retain their own policies.

Purpose-specific 429 responses retain their own backoff and quota headers. A
general allowance never overwrites a stricter endpoint policy or reports a
positive general balance as the cause of that rejection.

Body admission runs after route selection but before the first body read, so
malformed JSON consumes the same allowance and an exhausted request is rejected
before decoding. The dependency covers bodyless requests; a per-request marker
prevents double charging. Mounted applications remain outside the REST policy.
