"""The mode guard on every model route and the route inventory (T-018, moved here from the demo
tests by T-034): a new route fails until it is listed as open or guarded, and every guarded route
refuses in live mode before building a model or opening retrieval."""

import pytest
from conftest import plain
from fastapi import HTTPException, Request
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import SecretStr

from gradpath.api import deps, live
from gradpath.api import main as main_module
from gradpath.api.auth import SIGNIN_NEEDED
from gradpath.api.main import create_app
from gradpath.config import Settings

MODEL_ROUTES = [
    ("post", "/api/chat", "/api/chat"),
    ("post", "/api/jobs/analyze", "/api/jobs/analyze"),
    ("post", "/api/career/prepare", "/api/career/prepare"),
    ("post", "/api/career/runs", "/api/career/runs"),
    ("get", "/api/career/runs/{run_id}", "/api/career/runs/abc"),
    ("post", "/api/assist", "/api/assist"),
    ("post", "/api/profile/from-resume", "/api/profile/from-resume"),
    ("post", "/api/profile/extract-text", "/api/profile/extract-text"),
    # Browser relay (T-029): no key, but the same live sign-in gate.
    ("post", "/api/relay/runs", "/api/relay/runs"),
    ("get", "/api/relay/runs/{run_id}", "/api/relay/runs/abc"),
    ("post", "/api/relay/runs/{run_id}/replies", "/api/relay/runs/abc/replies"),
    ("delete", "/api/relay/runs/{run_id}", "/api/relay/runs/abc"),
]
OPEN_ROUTES = {
    ("get", "/api/health"),
    ("post", "/api/search"),  # no model call (T-018 step 4)
    ("post", "/api/live/check"),  # checks the sign-in and key itself (T-018 step 9, T-026)
}
HIDDEN_ROUTES = {
    ("get", "/api/auth/github/login"),
    ("get", "/api/auth/github/callback"),
    ("get", "/api/auth/me"),
    ("post", "/api/auth/logout"),
    ("get", "/api/debug/forwarded"),
}

SIGNIN = {
    "github_client_id": "Iv1.abcdef12",
    "github_client_secret": SecretStr("client-secret"),
    "session_secret": SecretStr("s" * 40),
    "public_site_url": "https://site.example",
}


def test_every_route_is_either_open_or_in_the_guard_test():
    """Route inventory: a new route fails here until it is listed, so it can't skip the guard
    test below (which proves each listed model route refuses in live mode without a sign-in)."""
    schema = create_app(use_lifespan=False).openapi()
    found = {(m, p) for p, ops in schema["paths"].items() for m in ops}
    assert found == OPEN_ROUTES | {(m, p) for m, p, _ in MODEL_ROUTES}


def _all_api_routes(routes) -> list[APIRoute]:
    found: list[APIRoute] = []
    for route in routes:
        if isinstance(route, APIRoute):
            found.append(route)
        elif hasattr(route, "original_router"):
            found.extend(_all_api_routes(route.original_router.routes))
        elif hasattr(route, "routes"):
            found.extend(_all_api_routes(route.routes))
    return found


def test_every_hidden_route_is_in_the_inventory():
    """Hidden-route inventory (`include_in_schema=False`): catches unreviewed hidden routes."""
    app = create_app(use_lifespan=False)
    hidden = {
        (m.lower(), r.path)
        for r in _all_api_routes(app.routes)
        if not r.include_in_schema
        for m in (r.methods or ())
    }
    assert hidden == HIDDEN_ROUTES


@pytest.mark.parametrize(
    ("signin", "status", "detail"),
    [(True, 401, SIGNIN_NEEDED), (False, 503, deps.SIGNIN_UNAVAILABLE)],
    ids=["signed-out", "sign-in-not-set-up"],
)
@pytest.mark.parametrize(("method", "template", "path"), MODEL_ROUTES)
def test_model_routes_are_refused_in_live_mode_without_a_sign_in(
    monkeypatch, signin, status, detail, method, template, path
):
    s = Settings(_env_file=None, app_mode="live", **(SIGNIN if signin else {}))
    monkeypatch.setattr(deps, "get_settings", lambda: s)
    monkeypatch.setattr(live, "get_settings", lambda: s)

    def must_not_run():
        raise AssertionError("a refused request must not build models or open retrieval")

    app = create_app(use_lifespan=False)
    for dep in (deps.get_retrieval, deps.get_answer_model, deps.get_extraction_model):
        app.dependency_overrides[dep] = must_not_run
    # An invalid body too: the guard answers before validation, so nothing is echoed back.
    resp = getattr(TestClient(app), method)(path, **({"json": {}} if method == "post" else {}))
    assert (resp.status_code, plain(resp.json())) == (status, {"detail": detail})


def test_the_default_mode_is_live(monkeypatch):
    """Deny by default rests on this (T-034): a server with no APP_MODE set keeps the sign-in
    gate and never traces."""
    monkeypatch.delenv("APP_MODE", raising=False)
    assert Settings(_env_file=None).app_mode == "live"


@pytest.mark.parametrize(
    ("mode", "extra", "status"),
    [
        ("staging", {}, 403),
        ("", {}, 403),
        ("demo", {}, 403),
        ("live", {}, 503),
        ("live", SIGNIN, 401),
    ],
)
def test_the_guard_fails_closed_for_anything_but_local(monkeypatch, mode, extra, status):
    """Even a mode value that validation would reject (an old, future or mistyped mode) is
    refused; live without sign-in set up, or without a session, is refused too."""
    s = Settings.model_construct(app_mode=mode, **extra)
    monkeypatch.setattr(deps, "get_settings", lambda: s)
    request = Request({"type": "http", "headers": []})
    with pytest.raises(HTTPException) as err:
        deps.visitor_key(request)
    assert err.value.status_code == status


def test_local_mode_still_opens_and_closes_retrieval(monkeypatch):
    s = Settings(_env_file=None, app_mode="local", langsmith_tracing=False)
    monkeypatch.setattr(main_module, "get_settings", lambda: s)
    closed = []

    class FakeRetrieval:
        def __init__(self, settings=None):
            self.settings = settings

        class store:  # noqa: N801  (mirrors RetrievalService.store.client)
            class client:  # noqa: N801
                @staticmethod
                def close():
                    closed.append(True)

    monkeypatch.setattr(main_module, "get_retrieval_service", FakeRetrieval)
    with TestClient(create_app()) as c:
        assert isinstance(c.app.state.retrieval, FakeRetrieval)
    assert closed == [True]
