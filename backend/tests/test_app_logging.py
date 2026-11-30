"""The `gradpath` logger writes INFO lines (T-027) and no INFO line can carry private data."""

import ast
import io
import logging
from pathlib import Path

import pytest

import gradpath
from gradpath.api.main import APP_LOG_HANDLER_MARK, create_app


@pytest.fixture
def clean_logger():
    """The `gradpath` logger as found, restored afterwards (create_app mutates it)."""
    logger = logging.getLogger("gradpath")
    handlers, level = list(logger.handlers), logger.level
    logger.handlers = [h for h in logger.handlers if not getattr(h, APP_LOG_HANDLER_MARK, False)]
    yield logger
    logger.handlers, logger.level = handlers, level


def marked(logger: logging.Logger) -> list[logging.Handler]:
    return [h for h in logger.handlers if getattr(h, APP_LOG_HANDLER_MARK, False)]


def test_repeated_app_creation_adds_one_handler(clean_logger):
    for _ in range(3):
        create_app(use_lifespan=False)
    assert len(marked(clean_logger)) == 1


def test_info_lines_reach_the_handler_in_uvicorns_format(clean_logger):
    create_app(use_lifespan=False)
    [handler] = marked(clean_logger)
    out = io.StringIO()
    handler.setStream(out)
    logging.getLogger("gradpath.api.auth").info("github sign-in: ok")
    assert out.getvalue() == "INFO:     gradpath.api.auth: github sign-in: ok\n"


def test_each_record_is_written_once(clean_logger):
    create_app(use_lifespan=False)
    create_app(use_lifespan=False)
    [handler] = marked(clean_logger)
    out = io.StringIO()
    handler.setStream(out)
    logging.getLogger("gradpath.api.live").info("live check passed")
    assert out.getvalue().count("live check passed") == 1


def test_records_still_propagate_to_caplog(clean_logger, caplog):
    create_app(use_lifespan=False)
    with caplog.at_level(logging.INFO):
        logging.getLogger("gradpath.api.auth").info("github sign-in: ok")
    assert "github sign-in: ok" in caplog.text


def test_third_party_loggers_are_left_alone(clean_logger):
    before = logging.getLogger("httpx").level
    create_app(use_lifespan=False)
    assert logging.getLogger("httpx").level == before
    assert not marked(logging.getLogger("httpx"))


# What each INFO call in the package may say. A new `log.info(...)` fails this test until its
# text is reviewed for keys, secrets, session data, prompt, resume or posting text, logins, ids,
# OAuth codes and state, then added here. Arguments are checked separately below.
ALLOWED_INFO = {
    "github sign-in: denied on GitHub",
    "github sign-in: missing or mismatched state",
    "github sign-in: refused, account too new",
    "github sign-in: refused, blocked user",
    "github sign-in: ok",
    "live check passed",
    "validation failed on %s (%d errors)",  # request path (no query) and a count
    "SEARCH_ENABLED=false: source search is off",
    "demo mode without VOYAGE_API_KEY: source search is off",
    "demo recordings loaded: %d",
    "migrating: deleting old real collection %s for the alias",  # ingest CLI, collection name
    "deleting orphan collection %s",  # ingest CLI, collection name
    "resume import: %d skills, %d projects, %d roles, %d notes",  # counts only
    "LangSmith tracing %s (%s)",  # on/off and the rule's fixed reason
    "%s run finished: %s, %s, %ds",  # kind, status, fallback reason, seconds
}


def info_calls() -> list[tuple[str, str, ast.Call]]:
    root = Path(gradpath.__file__).parent
    found = []
    for path in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "info"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in {"log", "logger"}
            ):
                text = ast.literal_eval(node.args[0])
                found.append((path.name, text, node))
    return found


def test_every_info_line_is_a_reviewed_one():
    calls = info_calls()
    assert calls, "the scan found no INFO calls: it is looking in the wrong place"
    assert {text for _, text, _ in calls} <= ALLOWED_INFO


def test_info_arguments_are_counts_paths_or_fixed_names():
    """No INFO call passes a body, header, cookie, query, key, login, id, code or exception."""
    risky = {"headers", "cookies", "body", "query_params", "query", "login", "key", "id", "code"}
    for file, text, call in info_calls():
        for arg in call.args[1:]:
            names = {n.id for n in ast.walk(arg) if isinstance(n, ast.Name)}
            attrs = {n.attr for n in ast.walk(arg) if isinstance(n, ast.Attribute)}
            assert not attrs & risky, (file, text)
            assert not names & {"exc", "profile", "user", "state", "text"}, (file, text)
