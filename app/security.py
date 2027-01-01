"""Security headers, optional operator gate, CSRF check and friendly HTML error pages."""
from __future__ import annotations

import base64
import binascii
import secrets
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

# Templates use only /static/app.js and /static/style.css (no inline scripts, styles or handlers).
# form-action allows PayPal for the buyer-approval fallback redirect.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; "
       "form-action 'self' https://www.sandbox.paypal.com https://www.paypal.com")
HEADERS = {
    "Content-Security-Policy": CSP,
    "Strict-Transport-Security": "max-age=31536000",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC_PATHS = {"/healthz", "/webhooks/paypal"}


def _operator_valid(header: str, token: str) -> bool:
    """HTTP Basic uses a fixed username; compare the secret in constant time."""
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic" or len(value) > 4096:
        return False
    try:
        decoded = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error):
        return False
    username, sep, password = decoded.partition(b":")
    return bool(sep) and secrets.compare_digest(username, b"operator") and secrets.compare_digest(
        password, token.encode("utf-8"))


def _public_path(path: str) -> bool:
    return path in PUBLIC_PATHS or path.startswith("/static/") or path == "/mcp" or path.startswith("/mcp/")


def _origin_of(url: str) -> str | None:
    """Parse scheme+host for CSRF comparison. Malformed values (e.g. `https://[`) must not raise —
    treat them as no origin so same_origin rejects with 403 instead of leaking a 500."""
    try:
        p = urlsplit(url)
    except ValueError:
        return None
    return p.netloc.lower() if p.scheme in ("http", "https") and p.netloc else None


def same_origin(request: Request) -> bool:
    """Browsers send Origin on every cross-site (and same-site) form POST; an attacker page can't
    forge it. Requests with neither Origin nor Referer are not from a browser form (curl, scripts,
    tests) and so are not a CSRF vector; they are allowed. 'Origin: null' is rejected."""
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").lower()
    origin = request.headers.get("origin")
    if origin is not None:
        return _origin_of(origin) == host
    referer = request.headers.get("referer")
    if referer is not None:
        return _origin_of(referer) == host
    return True


def install_security(app, templates, csrf_exempt: tuple[str, ...] = (), operator_token: str = "") -> None:
    @app.middleware("http")
    async def security(request: Request, call_next):
        protected = bool(operator_token) and not _public_path(request.url.path)
        resp: Response
        if protected and not _operator_valid(request.headers.get("authorization", ""), operator_token):
            resp = JSONResponse({"detail": "operator credentials required"}, status_code=401,
                                headers={"WWW-Authenticate": 'Basic realm="TradeOS operator", charset="UTF-8"'})
        elif request.method in UNSAFE and request.url.path not in csrf_exempt and not same_origin(request):
            resp = HTMLResponse(page("Request blocked", "This action must be started from the TradeOS page "
                                     "itself (cross-site request refused)."), status_code=403)
        else:
            resp = await call_next(request)
        if protected:
            resp.headers["Cache-Control"] = "private, no-store"
        for k, v in HEADERS.items():
            resp.headers.setdefault(k, v)
        return resp

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        wants_html = "text/html" in request.headers.get("accept", "") and not request.url.path.startswith("/api/")
        if not wants_html:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
        title = "Page not found" if exc.status_code == 404 else f"Error {exc.status_code}"
        msg = ("That page or case doesn't exist (the shared demo may have been reset)."
               if exc.status_code == 404 else str(exc.detail))
        return HTMLResponse(page(title, msg), status_code=exc.status_code)


def page(title: str, message: str) -> str:
    from html import escape
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{escape(title)} · TradeOS</title>'
            f'<link rel="stylesheet" href="/static/style.css"></head><body>'
            f'<div class="demo-ribbon" role="status"><strong>HACKATHON DEMO</strong><span>PayPal Sandbox</span>'
            f'<span>No real money</span></div>'
            f'<header class="topbar"><div class="brand"><span class="logo">TradeOS</span>'
            f'<span class="tagline">Returns, policy checks and merchant approval</span></div>'
            f'<nav class="mainnav" aria-label="Pages"><a href="/inbox">Inbox</a><a href="/">Cases</a>'
            f'<a href="/queue">Queue</a><a href="/disputes">Disputes</a></nav></header>'
            f'<main class="error-page"><h1>{escape(title)}</h1><p>{escape(message)}</p>'
            f'<p><a class="btn" href="/">Back to the TradeOS dashboard</a></p></main></body></html>')
