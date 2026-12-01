"""FastAPI application. Run from `backend/`: uv run uvicorn gradpath.api.main:app --reload"""

import functools
import json
import logging
import os
import re
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import date
from typing import Any

import anthropic
import pydantic
import voyageai.error
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from uvicorn.logging import DefaultFormatter

from gradpath.api.assist import router as assist_router
from gradpath.api.auth import router as auth_router
from gradpath.api.career import router as career_router
from gradpath.api.chat import router as chat_router
from gradpath.api.debug import router as debug_router
from gradpath.api.jobs import router as jobs_router
from gradpath.api.live import router as live_router
from gradpath.api.profile import extract_router as profile_extract_router
from gradpath.api.profile import router as profile_router
from gradpath.api.ratelimit import PROXY_SECRET_HEADER, from_site
from gradpath.api.relay import router as relay_router
from gradpath.api.runs import router as runs_router
from gradpath.api.search import router as search_router
from gradpath.config import REPO_ROOT, Settings, get_settings
from gradpath.ingestion.embed import WindowFull
from gradpath.ingestion.index_info import read_index_info
from gradpath.profiles import MAX_UPLOAD_BYTES
from gradpath.providers import ClaudeCodeError
from gradpath.retrieval import RetrievalService, get_retrieval_service
from gradpath.retrieval.budget import DailyBudgetSpent, TotalBudgetSpent
from gradpath.tracing import configure_tracing, flush

log = logging.getLogger(__name__)

LLM_DOWN = "The language model is unavailable. Try again later."
LLM_INVALID = "The language model returned an invalid response. Try again."
SEARCH_LIMITED = "Search is rate limited on the free tier. Try again in a minute."
SEARCH_DOWN = "Search is unavailable. Try again later."
BUDGET_DAILY = "Search has reached today's limit on this server. Try again tomorrow."
BUDGET_TOTAL = "Search is paused on this server."
WORKFLOW_LIMIT = "The preparation workflow stopped at its step limit. Try again."
KEY_REFUSED = "Anthropic refused this API key. Check the key, then try again."
KEY_LIMITED = "Your Anthropic key is at its rate limit. Wait a minute, then try again."
# Loggers that could print request details at DEBUG; capped in live mode (visitor keys).
QUIET_IN_LIVE = ("anthropic", "httpx", "httpcore")
REDIRECT_VARS = ("ANTHROPIC_BASE_URL", "ANTHROPIC_API_URL")
MIN_SESSION_SECRET_CHARS = 32
GITHUB_CLIENT_ID_SHAPE = re.compile(r"[A-Za-z0-9._-]{8,64}")
# PUBLIC_SITE_URL: an https origin (no path, query or trailing slash), or a localhost origin over
# http for testing live mode on the owner's PC.
SITE_SHAPE = re.compile(
    r"https://[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?|http://(localhost|127\.0\.0\.1)(:[0-9]{1,5})?"
)


def _strong_secret(value: str) -> bool:
    """32+ printable ASCII characters, no spaces: the shape `check_live_settings` asks of
    SESSION_SECRET and PROXY_SHARED_SECRET (Render's Generate button makes such a value)."""
    return len(value) >= MIN_SESSION_SECRET_CHARS and all(33 <= ord(c) <= 126 for c in value)


def check_live_settings(settings: Settings) -> None:
    """Refuse to start live mode unless every model call must use the visitor's key (the
    provider is the Anthropic API, no server key is set: owner rule, no key the owner pays for)
    and nothing redirects those keys. GitHub sign-in (T-026: client id and secret, a 32+ character
    session secret, an https site URL) is all or nothing (T-034): none set starts with sign-in off,
    so every model route answers 503; any set needs all four valid. A set PROXY_SHARED_SECRET must
    be strong in every mode (T-020 step 4: a weak one would let callers pick their rate-limit
    bucket). Called by `lifespan`; the message names settings, never values."""
    proxy = settings.proxy_shared_secret
    if proxy is not None and not _strong_secret(proxy.get_secret_value()):
        raise RuntimeError(
            f"PROXY_SHARED_SECRET, when set, needs {MIN_SESSION_SECRET_CHARS}+ printable ASCII "
            "characters"
        )
    if settings.app_mode != "live":
        return
    if settings.llm_provider != "anthropic_api":
        raise RuntimeError("APP_MODE=live needs LLM_PROVIDER=anthropic_api (visitor keys)")
    if settings.anthropic_api_key is not None:
        raise RuntimeError("APP_MODE=live must not have ANTHROPIC_API_KEY set on the server")
    # The Anthropic SDK and langchain_anthropic read these from the process environment: set on
    # the server, they would send every visitor's key to another host.
    for name in REDIRECT_VARS:
        if os.environ.get(name, "").strip():
            raise RuntimeError(
                f"APP_MODE=live must not have {name} set (it redirects visitor keys)"
            )
    for name in QUIET_IN_LIVE:
        logging.getLogger(name).setLevel(logging.WARNING)
    if not settings.signin_settings_given:
        log.warning("live mode without GitHub sign-in settings: model routes are off")
        return
    if not GITHUB_CLIENT_ID_SHAPE.fullmatch(settings.github_client_id or ""):
        raise RuntimeError("APP_MODE=live needs GITHUB_CLIENT_ID (the GitHub OAuth App's id)")
    client_secret = settings.github_client_secret
    raw_client_secret = "" if client_secret is None else client_secret.get_secret_value()
    if not raw_client_secret or any(
        c.isspace() or ord(c) < 33 or ord(c) == 127 for c in raw_client_secret
    ):
        raise RuntimeError("APP_MODE=live needs GITHUB_CLIENT_SECRET (the OAuth App's secret)")
    secret = "" if settings.session_secret is None else settings.session_secret.get_secret_value()
    if not _strong_secret(secret):
        raise RuntimeError(
            f"APP_MODE=live needs SESSION_SECRET of {MIN_SESSION_SECRET_CHARS}+ printable ASCII "
            "characters"
        )
    if not SITE_SHAPE.fullmatch(settings.public_site_url or ""):
        raise RuntimeError(
            "APP_MODE=live needs PUBLIC_SITE_URL: the site's https origin, no trailing slash"
        )


class Health(BaseModel):
    status: str
    llm_provider: str
    app_mode: str
    sources_as_of: date | None = None
    sources_newest: date | None = None
    search_enabled: bool = False  # source search works on this server (T-018 step 9)
    # T-034: GitHub sign-in is set up (live only), and the model routes can work here (the
    # knowledge base is open, and in live mode sign-in is set up too).
    signin_enabled: bool = False
    models_enabled: bool = False


# A loc part we echo back as is: a plain field name (or an index). Anything else could be text the
# client chose, such as an unknown field named after a secret. Note: no request model has a
# dict field today; if one is added, its keys are client text that this pattern would echo when
# they look like identifiers (mask loc parts that aren't model field names then).
SAFE_LOC = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
UNKNOWN_FIELD = "(unknown field)"


def safe_validation_errors(errors: Sequence[Any]) -> list[dict[str, Any]]:
    """FastAPI's 422 errors without what the client sent (T-018 step 6, found in T-017): only
    `loc`, `msg` and `type` stay, `input` and `ctx` (which can quote the rejected value, e.g. a key
    pasted into the wrong field) are dropped, and `loc` keeps only field names and indexes. The
    frontend reads `loc` alone (`lib/api.ts` fieldPaths). Called by `_validation_handler`."""
    cleaned = []
    for error in errors:
        loc = list(error.get("loc", ()))
        if error.get("type") == "extra_forbidden" and loc:
            loc[-1] = UNKNOWN_FIELD  # the name of an unknown field is client text
        safe = [
            part if isinstance(part, int) or part == UNKNOWN_FIELD
            or (isinstance(part, str) and SAFE_LOC.fullmatch(part)) else "?"
            for part in loc
        ]  # fmt: skip
        cleaned.append(
            {
                "loc": safe,
                "msg": str(error.get("msg", ""))[:200],
                "type": str(error.get("type", "")),
            }
        )
    return cleaned


async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """422 for a request that failed validation, with `safe_validation_errors` as its detail.
    Logged by count only (the errors themselves can carry the client's text)."""
    errors = exc.errors()
    log.info("validation failed on %s (%d errors)", request.url.path, len(errors))
    return JSONResponse(
        {"detail": safe_validation_errors(errors), "code": "validation"}, status_code=422
    )


@functools.cache
def error_codes() -> dict[str, str]:
    """Every fixed error message the API sends, mapped to a stable machine-readable code, so the
    frontend can tell signed-out from bad-key from rate-limited without matching text (T-018
    step 9). Used by the error handlers; a test checks every raised detail has a code."""
    from gradpath.api import (
        auth,
        career,
        deps,
        limits,
        live,
        profile,
        ratelimit,
        relay,
        runs,
        search,
    )
    from gradpath.profiles import extract

    return {
        deps.MODEL_ROUTES_OFF: "model_routes_off",
        deps.SIGNIN_UNAVAILABLE: "signin_unavailable",
        deps.RETRIEVAL_UNAVAILABLE: "retrieval_unavailable",
        auth.SIGNIN_NEEDED: "signin_required",
        auth.AUTH_OFF: "auth_off",
        deps.KEY_NEEDED: "key_required",
        ratelimit.LIMITED: "rate_limited",
        KEY_REFUSED: "key_refused",
        KEY_LIMITED: "key_rate_limited",
        search.SEARCH_OFF: "search_off",
        SEARCH_LIMITED: "search_rate_limited",
        SEARCH_DOWN: "search_unavailable",
        BUDGET_DAILY: "search_budget_daily",
        BUDGET_TOTAL: "search_budget_spent",
        LLM_DOWN: "llm_unavailable",
        LLM_INVALID: "llm_invalid",
        WORKFLOW_LIMIT: "workflow_limit",
        limits.BUSY: "busy",
        career.BUSY: "busy",
        runs.NOT_FOUND: "run_not_found",
        relay.RELAY_BUSY: "busy",
        relay.OWNER_BUSY: "relay_owner_busy",
        relay.PROMPT_GONE: "relay_prompt_gone",
        live.LIVE_OFF: "live_off",
        profile.FILE_TOO_LARGE: "too_large",
        profile.MISSING_FILE: "missing_file",
        extract.UNSUPPORTED_FILE: "unsupported_file",
        extract.ENCRYPTED_PDF: "encrypted_pdf",
        extract.TOO_MANY_PAGES: "too_many_pages",
        extract.DOCX_TOO_LARGE: "docx_too_large",
        extract.UNREADABLE_FILE: "unreadable_file",
        extract.NO_TEXT_FOUND: "no_text_found",
        "Not Found": "not_found",
        "Method Not Allowed": "method_not_allowed",
        "Internal Server Error": "server_error",
    }


async def _http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Every HTTPException as {"detail", "code"}; details are fixed text (no client input)."""
    detail = exc.detail if isinstance(exc.detail, str) else "Error"
    body = {"detail": detail, "code": error_codes().get(detail, "error")}
    return JSONResponse(body, status_code=exc.status_code, headers=exc.headers)


def _error_handler(status: int, detail: str):
    """Handler that logs the exception server-side and returns a fixed message.

    Used by `create_app`; the response never carries exception text, keys or prompts.
    """

    async def handler(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, pydantic.ValidationError):
            # Its message quotes the model's reply, which can echo posting or profile text.
            log.error(
                "%s on %s (%d errors)", type(exc).__name__, request.url.path, exc.error_count()
            )
        elif isinstance(exc, (ClaudeCodeError, anthropic.APIError, voyageai.error.VoyageError)):
            # Their messages can carry model or SDK text, which can quote a resume, a profile
            # (T-014) or a search query (T-018): log the type only, no message or traceback.
            log.error("%s on %s", type(exc).__name__, request.url.path)
        else:
            log.error("%s on %s", type(exc).__name__, request.url.path, exc_info=exc)
        return JSONResponse(
            {"detail": detail, "code": error_codes().get(detail, "error")}, status_code=status
        )

    return handler


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Check the live settings, load the index info, and open the retrieval service once per
    process.

    Live mode starts with no keys at all (T-034): without a Voyage key or Qdrant server retrieval
    stays closed, and the routes that need it answer 503 (`deps.get_retrieval`).
    Qdrant's local (file) mode allows one open client per folder, so routes share this one
    instead of creating their own.
    Tests set `app.state` themselves and skip this. Tracing is decided here, once per process.
    """
    settings = get_settings()
    check_live_settings(settings)
    configure_tracing(settings)
    if getattr(app.state, "index_info", None) is None:
        app.state.index_info = read_index_info(REPO_ROOT / settings.index_info_path)
    if getattr(app.state, "retrieval", None) is None:
        app.state.retrieval = open_retrieval(settings)
    try:
        yield
    finally:
        try:
            retrieval = getattr(app.state, "retrieval", None)
            if retrieval is not None:
                retrieval.store.client.close()
        finally:
            flush()


def open_retrieval(settings: Settings) -> RetrievalService | None:
    """The retrieval service for this mode (called by `lifespan`). Local needs it, so a failure
    stops startup. Live (T-034) opens it only when it is configured: no VOYAGE_API_KEY or no
    QDRANT_URL leaves it closed, so the API still starts with no keys and the routes that need it
    answer 503. Configured but failing to open still stops startup: a wrong value or an outage
    should be loud, and the host restarts the service. SEARCH_ENABLED=false does not close it: it
    switches off public search only (`api/search.py`), and the model routes keep working."""
    if settings.app_mode == "local":
        return get_retrieval_service(settings)
    key = settings.voyage_api_key
    if key is None or not key.get_secret_value().strip():
        log.warning("live mode without VOYAGE_API_KEY: the knowledge base is off")
        return None
    if not (settings.qdrant_url or "").strip():
        log.warning("live mode without QDRANT_URL: the knowledge base is off")
        return None
    return get_retrieval_service(settings)


MAX_BODY_BYTES = 256 * 1024  # largest real body: ~12k profile + 20k posting, JSON-escaped
UPLOAD_BODY_BYTES = MAX_UPLOAD_BYTES + 64_000  # 2 MB resume upload + multipart framing
UPLOAD_PATH = "/api/profile/extract-text"
TOO_LARGE = b'{"detail":"The request is too large.","code":"too_large"}'


def _body_limit(scope) -> int:
    if scope.get("method") == "POST" and scope.get("path") == UPLOAD_PATH:
        return UPLOAD_BODY_BYTES
    return MAX_BODY_BYTES


class BodySizeLimit:
    """Refuse request bodies over the route's limit with 413 before the app reads them (T-018
    step 7: FastAPI parses the body before any guard runs). Checks Content-Length first, then counts
    streamed bytes, buffering at most the limit. Only `POST /api/profile/extract-text` allows the
    2 MB resume upload cap; every other route keeps MAX_BODY_BYTES. Added by `create_app`."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        limit = _body_limit(scope)
        length = dict(scope.get("headers") or []).get(b"content-length")
        if length is not None and (not length.isdigit() or int(length) > limit):
            await self._refuse(send)
            return
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                break
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > limit:
                await self._refuse(send)
                return
        sent = False

        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    async def _refuse(send) -> None:
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json")]})  # fmt: skip
        await send({"type": "http.response.body", "body": TOO_LARGE})


CROSS_SITE = b'{"detail":"Cross-site requests are not accepted.","code":"cross_site"}'
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
SITE_ONLY = b'{"detail":"Use GradPath through its website.","code":"site_only"}'
# The one route a caller may reach without the site's secret: the host's health check calls the
# API directly (Render: /api/health), and it reveals nothing beyond the footer's facts.
OPEN_ROUTES = {("GET", "/api/health")}


# Browser protections on every API reply (T-020 step 5, SECURITY.md); the site sets the same three
# on its pages (frontend/next.config.ts). Its headers() can't reach replies the site forwards from
# here, so the API adds them itself; Vercel passes them through.
# Content-Security-Policy (T-030): API responses are JSON only, no inline scripts/styles. The
# frontend's CSP allows connect-src to localhost:* for local models; the API doesn't need that.
# Report-Only phase first (CSP_REPORT_ONLY=true by default).
SECURITY_HEADERS = [
    (b"x-frame-options", b"DENY"),
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
]

# CSP for API responses (JSON only): no scripts, styles, frames, objects. Connect-src is not
# needed because the API doesn't make external connections from the browser. The frontend's
# CSP handles the local model connections. This CSP is strict and applies to all API replies.
CSP_DIRECTIVES = "; ".join(
    [
        "default-src 'none'",
        "script-src 'none'",
        "style-src 'none'",
        "img-src 'none'",
        "font-src 'none'",
        "connect-src 'none'",
        "frame-src 'none'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ]
)

CSP_HEADERS = {b"content-security-policy", b"content-security-policy-report-only"}


def csp_header_key() -> bytes:
    """Header key: Content-Security-Policy-Report-Only during preview,
    Content-Security-Policy after.
    """
    return (
        b"content-security-policy"
        if os.environ.get("CSP_REPORT_ONLY", "true").lower() == "false"
        else b"content-security-policy-report-only"
    )


CSP_HEADER_KEY = csp_header_key()


class SecurityHeaders:
    """Add SECURITY_HEADERS and CSP to every HTTP response that doesn't already set them,
    including the guards' own 403/413 replies (added by `create_app` outermost). Raw ASGI,
    like the guards.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message) -> None:
            if message["type"] == "http.response.start":
                present = {k.lower() for k, _ in message.get("headers") or []}
                extra = [(k, v) for k, v in SECURITY_HEADERS if k not in present]
                # Add CSP header if not already present
                if not (present & CSP_HEADERS):
                    extra.append((csp_header_key(), CSP_DIRECTIVES.encode()))
                message = {**message, "headers": [*(message.get("headers") or []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class SiteOnly:
    """Once PROXY_SHARED_SECRET is set (the deployed site), refuse every request that did not come
    through the site's own server (403), except the health check: "origin cloaking", owner
    decision T-020 step 4. Callers who skip the site can't use the API, its docs or its debug
    page at all. Unset (local, CI, the Docker smoke test): no effect. Uses `ratelimit.from_site`
    (constant-time compare); added by `create_app` right inside `SecurityHeaders`, before
    anything reads the body.
    Only "http" scopes are checked: the app has no websocket routes, and lifespan must pass."""

    warned_mismatch = False

    def __init__(self, app) -> None:
        self.app = app

    @classmethod
    def _warn_mismatch(cls, scope) -> None:
        """A wrong secret header (not a missing one) usually means Render's and Vercel's values
        differ: the whole site is then refused. Logged once per process, never with a value."""
        if cls.warned_mismatch:
            return
        if any(k == PROXY_SECRET_HEADER.encode() for k, _ in scope.get("headers") or []):
            cls.warned_mismatch = True
            log.warning(
                "site only: a request carried a wrong site secret (Render and Vercel values "
                "differ, or a guess); refusing"
            )

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            settings = get_settings()
            secret = settings.proxy_shared_secret
            if (
                secret is not None
                and secret.get_secret_value()
                and (scope.get("method", ""), scope.get("path", "")) not in OPEN_ROUTES
                and not from_site(Request(scope), settings)
            ):
                self._warn_mismatch(scope)
                await send({"type": "http.response.start", "status": 403,
                            "headers": [(b"content-type", b"application/json"),
                                        (b"cache-control", b"no-store")]})  # fmt: skip
                await send({"type": "http.response.body", "body": SITE_ONLY})
                return
        await self.app(scope, receive, send)


def allowed_origins(settings: Settings) -> frozenset[str]:
    """The ALLOWED_ORIGINS setting as a set (trailing slashes and case don't matter)."""
    return frozenset(
        o.strip().rstrip("/").lower() for o in settings.allowed_origins.split(",") if o.strip()
    )


class RedactAuthQuery(logging.Filter):
    """Hides the query string of `/api/auth/` requests in uvicorn's access log (T-026): GitHub's
    callback carries the one-time `code` and `state` there, and the access log is what Render
    keeps. Installed on the "uvicorn.access" logger by `create_app`."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        # uvicorn's access record: (client_addr, method, full_path, http_version, status_code)
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            path = args[2]
            if path.startswith("/api/auth/") and "?" in path:
                record.args = (*args[:2], path.split("?", 1)[0] + "?[redacted]", *args[3:])
        return True


APP_LOG_HANDLER_MARK = "_gradpath_app_handler"


def _configure_app_logging() -> None:
    """Make `gradpath.*` INFO lines visible (T-027). Called by `create_app`.

    Uvicorn configures only its own loggers; with no handler or level for `gradpath`, Python's
    last-resort handler prints WARNING and above, so INFO lines (sign-in outcomes, run endings)
    never reached Render's logs. One marked stderr handler with uvicorn's line format is added
    once (repeated `create_app()` calls reuse it); propagation stays on so pytest's `caplog`
    (a root handler) still sees every record. Third-party loggers are not touched.
    """
    logger = logging.getLogger("gradpath")
    logger.setLevel(logging.INFO)
    if any(getattr(h, APP_LOG_HANDLER_MARK, False) for h in logger.handlers):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        DefaultFormatter("%(levelprefix)s %(name)s: %(message)s", use_colors=False)
    )
    setattr(handler, APP_LOG_HANDLER_MARK, True)
    logger.addHandler(handler)


def _redact_auth_queries() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, RedactAuthQuery) for f in access.filters):
        access.addFilter(RedactAuthQuery())


class OriginCheck:
    """Refuse a state-changing request whose Origin header names a site not in ALLOWED_ORIGINS
    (403), before anything reads it (T-018 step 8, guide 01: CORS is not CSRF protection, check
    Origin too). Browsers send Origin on every cross-site POST, including form posts; requests
    with no Origin (curl, server-to-server) pass. `null` (sandboxed or privacy-redirected pages) is
    refused. Added by `create_app`, right inside `SiteOnly`."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and scope.get("method", "") in UNSAFE_METHODS:
            origins = [v for k, v in scope.get("headers") or [] if k == b"origin"]
            if origins:
                # Browsers send exactly one; more than one is refused rather than guessed at.
                value = origins[0].decode("latin-1").strip().rstrip("/").lower()
                if len(origins) > 1 or value not in allowed_origins(get_settings()):
                    await send({"type": "http.response.start", "status": 403,
                                "headers": [(b"content-type", b"application/json")]})  # fmt: skip
                    await send({"type": "http.response.body", "body": CROSS_SITE})
                    return
        await self.app(scope, receive, send)


def create_app(*, use_lifespan: bool = True) -> FastAPI:
    """Build the app; tests pass `use_lifespan=False` and provide their own dependencies."""
    app = FastAPI(
        title="GradPath AI",
        version="0.1.0",
        summary="Adaptive RAG + agentic career preparation for new-grad engineers.",
        lifespan=lifespan if use_lifespan else None,
    )
    _configure_app_logging()
    _redact_auth_queries()
    app.add_middleware(BodySizeLimit)
    app.add_middleware(OriginCheck)
    app.add_middleware(SiteOnly)
    app.add_middleware(SecurityHeaders)  # added last = runs first
    # Deliberately no CORSMiddleware: cross-origin browser reads stay blocked (T-018 step 8).
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_handler)
    # Subclasses are matched first (voyageai.error.RateLimitError before VoyageError).
    for exc_type, status, detail in [
        (ClaudeCodeError, 502, LLM_DOWN),
        (anthropic.APIError, 502, LLM_DOWN),
        # A visitor's key (live mode): refused or at its own limit. Matched before APIError by
        # class (Starlette picks the most specific handler).
        (anthropic.AuthenticationError, 401, KEY_REFUSED),
        (anthropic.PermissionDeniedError, 401, KEY_REFUSED),
        (anthropic.RateLimitError, 429, KEY_LIMITED),
        (voyageai.error.RateLimitError, 429, SEARCH_LIMITED),
        (WindowFull, 429, SEARCH_LIMITED),
        (voyageai.error.VoyageError, 503, SEARCH_DOWN),
        (DailyBudgetSpent, 503, BUDGET_DAILY),
        (TotalBudgetSpent, 503, BUDGET_TOTAL),
        (pydantic.ValidationError, 502, LLM_INVALID),
        (json.JSONDecodeError, 502, LLM_INVALID),
        # Anything not listed (a guard error, a missing service) gets FastAPI's default 500,
        # "Internal Server Error", which carries no exception text either.
        (GraphRecursionError, 500, WORKFLOW_LIMIT),
    ]:
        app.add_exception_handler(exc_type, _error_handler(status, detail))
    app.include_router(chat_router)
    app.include_router(jobs_router)
    app.include_router(career_router)
    app.include_router(assist_router)
    app.include_router(profile_router)
    app.include_router(profile_extract_router)
    app.include_router(runs_router)
    app.include_router(relay_router)
    app.include_router(search_router)
    app.include_router(live_router)
    app.include_router(auth_router)
    app.include_router(debug_router)

    @app.get("/api/health", tags=["meta"], response_model=Health)
    def health(request: Request) -> Health:
        """Liveness plus what the site shows: the sources date (null when unknown) and which
        features this server has set up (T-034), so the pages can say so before a request fails."""
        s = get_settings()
        info = getattr(request.app.state, "index_info", None)
        kb_open = getattr(request.app.state, "retrieval", None) is not None
        return Health(
            status="ok",
            llm_provider=s.llm_provider,
            app_mode=s.app_mode,
            sources_as_of=info.sources_as_of if info else None,
            sources_newest=info.sources_newest if info else None,
            search_enabled=kb_open and s.search_enabled,
            signin_enabled=s.signin_enabled,
            models_enabled=kb_open and (s.app_mode == "local" or s.signin_enabled),
        )

    return app


app = create_app()
