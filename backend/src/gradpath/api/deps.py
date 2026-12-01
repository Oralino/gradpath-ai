"""FastAPI dependencies: the shared retrieval service, the chat models, the visitor's key in
live mode, and the mode guard on routes that call models.

Routes depend on these functions (not on globals), so tests swap in fakes with
`app.dependency_overrides`.

Visitor keys (T-018 step 5, always-hard area): in live mode the key arrives in the
`X-Anthropic-Key` header on each request, is checked for shape only, and is passed straight into
the model clients. It is never stored, logged, traced or returned. A header is used rather than a
body field because FastAPI echoes rejected body values back in 422 responses.
"""

import hashlib
import hmac
import re
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import SecretStr

from gradpath.api.auth import SIGNIN_NEEDED, Session, read_session
from gradpath.config import Settings, get_settings
from gradpath.providers import get_chat_model
from gradpath.retrieval import RetrievalService

KEY_HEADER = "X-Anthropic-Key"
# Deny-by-default answer for a mode that is neither local nor live (settings allow only those two).
MODEL_ROUTES_OFF = "Model features are off on this server."
# T-034: live mode started without the GitHub sign-in settings or the knowledge base (503s).
SIGNIN_UNAVAILABLE = "Sign-in is not set up on this server yet."
RETRIEVAL_UNAVAILABLE = "The knowledge base is not set up on this server yet."
KEY_NEEDED = "Add your Anthropic API key to use live mode. It is sent with each request only."
# Shape only (no network call): Anthropic keys start with sk-ant-. Bounded so a huge header can't
# reach the model client; the character set keeps it a plain token.
KEY_SHAPE = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,200}")
# Per-process secret for run ownership tags: a run is tied to its starter's key without keeping
# the key, and a restart (which forgets all runs anyway) changes the secret.
_RUN_SECRET = secrets.token_bytes(32)


def visitor_key(request: Request) -> SecretStr | None:
    """The request's key in live mode, else None. Live needs sign-in set up on the server (503
    `signin_unavailable`, T-034), a GitHub sign-in (T-026: 401 `signin_required` without a valid
    session cookie) and then a well-formed key header (401), all before any model or retrieval is
    built. Local mode ignores all three: the owner's machine uses the server's own provider."""
    settings = get_settings()
    mode = settings.app_mode
    if mode == "local":
        return None
    if mode != "live":  # anything unexpected: deny by default
        raise HTTPException(status_code=403, detail=MODEL_ROUTES_OFF)
    require_signin_set_up(settings)
    require_session(request, settings)
    raw = request.headers.get(KEY_HEADER, "").strip()
    if not KEY_SHAPE.fullmatch(raw):
        raise HTTPException(status_code=401, detail=KEY_NEEDED)
    return SecretStr(raw)


def require_signin_set_up(settings: Settings) -> None:
    """503 `signin_unavailable` when live mode started without the GitHub sign-in settings
    (T-034): no visitor can sign in, so no model route can be used. Called by `visitor_key`,
    `relay_access` and `api/live.signed_in`, before the session check and any rate limit."""
    if not settings.signin_enabled:
        raise HTTPException(status_code=503, detail=SIGNIN_UNAVAILABLE)


def require_session(request: Request, settings: Settings) -> Session:
    """The signed-in GitHub user (T-026), or 401 `signin_required`. Stores the user's id on
    `request.state.github_id`, where `ratelimit.charge` adds per-user limits and `run_owner`
    binds runs. Called by `visitor_key` and `POST /api/live/check`."""
    session = read_session(request, settings)
    if session is None:
        raise HTTPException(status_code=401, detail=SIGNIN_NEEDED)
    request.state.github_id = session.github_id
    return session


VisitorKey = Annotated[SecretStr | None, Depends(visitor_key)]


def require_model_routes(key: VisitorKey) -> None:
    """Router-level guard on every route that calls a model (chat, jobs, career, runs, assist,
    profile): local passes, live needs sign-in set up, a session and a well-formed key
    (`visitor_key`).
    FastAPI resolves it before the route's other dependencies, so a refused request builds no
    model and touches no retrieval; `visitor_key` is cached per request, so it runs once."""


def relay_access(request: Request) -> None:
    """Guard on the browser relay routes (T-029 step 2): local passes, live needs a GitHub
    sign-in set up on the server (503) and a GitHub sign-in (401 `signin_required`; it also sets
    `request.state.github_id`), anything else is refused (403). No API key: the visitor's browser
    runs the model."""
    settings = get_settings()
    if settings.app_mode == "local":
        return
    if settings.app_mode != "live":
        raise HTTPException(status_code=403, detail=MODEL_ROUTES_OFF)
    require_signin_set_up(settings)
    require_session(request, settings)


def relay_owner(request: Request, _: Annotated[None, Depends(relay_access)]) -> str | None:
    """A tag tying a relay run to the signed-in GitHub user (HMAC with the per-process secret,
    a different message from `run_owner` so the two can't collide). None in local mode. Used
    for run access and the one-relay-run-per-user rule in `api/relay.py`."""
    github_id = getattr(request.state, "github_id", None)
    if github_id is None:
        return None
    message = f"relay|{github_id}".encode()
    return hmac.new(_RUN_SECRET, message, hashlib.sha256).hexdigest()


def run_owner(request: Request, key: VisitorKey) -> str | None:
    """A tag tying a background run to the GitHub user and key that started it (HMAC-SHA256 with
    a per-process secret; the key itself is not kept). None in local mode, where runs are not
    bound. Used by `api/runs.py` and `api/assist.py` (guide 02: an unguessable id alone isn't
    access control). `visitor_key` has already set `request.state.github_id` in live mode."""
    if key is None:
        return None
    github_id = getattr(request.state, "github_id", None)
    message = f"{github_id}|{key.get_secret_value()}".encode()
    return hmac.new(_RUN_SECRET, message, hashlib.sha256).hexdigest()


def get_retrieval(request: Request) -> RetrievalService:
    """The retrieval service opened once at startup (see `main.lifespan`), or 503
    `retrieval_unavailable` when live mode started without it (T-034: no Voyage key or Qdrant
    server). Resolved after the mode and sign-in guards, so callers learn about sign-in first."""
    retrieval = getattr(request.app.state, "retrieval", None)
    if retrieval is None:
        raise HTTPException(status_code=503, detail=RETRIEVAL_UNAVAILABLE)
    return retrieval


def get_answer_model(key: VisitorKey) -> BaseChatModel:
    """The "smart" tier model (Sonnet by default), on the visitor's key in live mode."""
    return get_chat_model("smart", api_key=key)


def get_extraction_model(key: VisitorKey) -> BaseChatModel:
    """The "fast" tier model (Haiku by default), on the visitor's key in live mode."""
    return get_chat_model("fast", api_key=key)
