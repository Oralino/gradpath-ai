"""Live mode with no settings (T-034, demo mode removed): the API starts with no keys at all, says
what is set up in /api/health, and every route that needs a missing piece answers 503."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from gradpath.api import auth, deps, live
from gradpath.api import main as main_module
from gradpath.api.main import REDIRECT_VARS, check_live_settings, create_app
from gradpath.config import Settings

STRONG = "s" * 40


@pytest.fixture(autouse=True)
def _no_settings_in_the_environment(monkeypatch):
    """ "No settings" means none: environment variables beat `_env_file=None`, and a shell inside a
    Claude Code session can export ANTHROPIC_BASE_URL, which live mode refuses."""
    names = (
        *REDIRECT_VARS,
        *(f.upper() for f in Settings.model_fields),
    )
    for name in names:
        monkeypatch.delenv(name, raising=False)


def bare() -> Settings:
    return Settings(_env_file=None)


def use(monkeypatch, s: Settings) -> None:
    for module in (deps, live, auth, main_module):
        monkeypatch.setattr(module, "get_settings", lambda: s)


# --- settings ---------------------------------------------------------------------------------


def test_the_default_is_live_on_visitor_keys_with_sign_in_off():
    s = bare()
    assert (s.app_mode, s.llm_provider) == ("live", "anthropic_api")
    assert s.signin_settings_given is False and s.signin_enabled is False


def test_an_old_demo_setting_is_refused():
    with pytest.raises(ValueError, match="app_mode"):
        Settings(_env_file=None, app_mode="demo")


def test_blank_sign_in_values_count_as_unset():
    s = Settings(_env_file=None, github_client_id="  ", session_secret=SecretStr(" "))
    assert s.signin_settings_given is False


def test_local_mode_never_has_sign_in():
    s = Settings(
        _env_file=None,
        app_mode="local",
        github_client_id="Iv1.abcdef12",
        github_client_secret=SecretStr("x"),
        session_secret=SecretStr(STRONG),
        public_site_url="https://site.example",
    )
    assert s.signin_enabled is False


# --- startup checks ---------------------------------------------------------------------------


def test_live_with_nothing_set_starts():
    check_live_settings(bare())


def test_live_with_part_of_sign_in_set_refuses_to_start():
    """A half-configured deploy is a mistake, not a choice: all four or none."""
    with pytest.raises(RuntimeError, match="GITHUB_CLIENT_SECRET"):
        check_live_settings(Settings(_env_file=None, github_client_id="Iv1.abcdef12"))
    with pytest.raises(RuntimeError, match="GITHUB_CLIENT_ID"):
        check_live_settings(Settings(_env_file=None, session_secret=SecretStr(STRONG)))


def test_live_still_refuses_server_keys_and_other_providers(monkeypatch):
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        check_live_settings(Settings(_env_file=None, anthropic_api_key=SecretStr("sk-ant-x")))
    with pytest.raises(RuntimeError, match="LLM_PROVIDER"):
        check_live_settings(Settings(_env_file=None, llm_provider="claude_code"))
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://elsewhere.example.com")
    with pytest.raises(RuntimeError, match="ANTHROPIC_BASE_URL"):
        check_live_settings(bare())


def test_the_api_starts_with_no_settings_and_says_what_is_off(monkeypatch):
    """The same start as CI's no-keys container check, through the real lifespan."""
    use(monkeypatch, bare())
    with TestClient(create_app()) as c:
        health = c.get("/api/health").json()
    assert health["status"] == "ok"
    assert (health["app_mode"], health["llm_provider"]) == ("live", "anthropic_api")
    assert health["signin_enabled"] is False
    assert health["models_enabled"] is False
    assert health["search_enabled"] is False


# --- routes -----------------------------------------------------------------------------------


@pytest.fixture
def unset_client(monkeypatch) -> TestClient:
    use(monkeypatch, bare())
    return TestClient(create_app(use_lifespan=False))


def test_model_routes_answer_signin_unavailable(unset_client):
    resp = unset_client.post("/api/chat", json={"question": "What is an index?"})
    assert resp.status_code == 503
    assert resp.json() == {"detail": deps.SIGNIN_UNAVAILABLE, "code": "signin_unavailable"}


def test_relay_routes_answer_signin_unavailable(unset_client):
    resp = unset_client.post("/api/relay/runs", json={"kind": "ask", "question": "What?"})
    assert (resp.status_code, resp.json()["code"]) == (503, "signin_unavailable")


def test_the_key_check_answers_signin_unavailable(unset_client):
    resp = unset_client.post("/api/live/check")
    assert (resp.status_code, resp.json()["code"]) == (503, "signin_unavailable")


def test_sign_in_routes_are_off(unset_client):
    resp = unset_client.get("/api/auth/github/login", follow_redirects=False)
    assert (resp.status_code, resp.json()["code"]) == (404, "auth_off")


def test_a_closed_knowledge_base_answers_retrieval_unavailable(monkeypatch):
    """Local mode (model routes open) whose retrieval is missing: 503, not a crash."""
    use(monkeypatch, Settings(_env_file=None, app_mode="local"))
    app = create_app(use_lifespan=False)
    app.state.retrieval = None
    app.dependency_overrides[deps.get_answer_model] = object
    resp = TestClient(app).post("/api/chat", json={"question": "What is an index?"})
    assert resp.status_code == 503
    assert resp.json() == {"detail": deps.RETRIEVAL_UNAVAILABLE, "code": "retrieval_unavailable"}


@pytest.mark.parametrize(
    ("mode", "signin", "kb", "models"),
    [
        ("local", False, True, True),
        ("local", False, False, False),
        ("live", False, True, False),
        ("live", True, False, False),
        ("live", True, True, True),
    ],
)
def test_health_says_whether_models_can_work(monkeypatch, mode, signin, kb, models):
    extra = {}
    if signin:
        extra = {
            "github_client_id": "Iv1.abcdef12",
            "github_client_secret": SecretStr("client-secret"),
            "session_secret": SecretStr(STRONG),
            "public_site_url": "https://site.example",
        }
    use(monkeypatch, Settings(_env_file=None, app_mode=mode, **extra))
    app = create_app(use_lifespan=False)
    app.state.retrieval = object() if kb else None
    health = TestClient(app).get("/api/health").json()
    assert (health["signin_enabled"], health["models_enabled"]) == (signin, models)
