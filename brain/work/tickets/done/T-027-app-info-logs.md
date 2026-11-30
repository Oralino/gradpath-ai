# T-027: the API's own INFO log lines never reach the logs
Logging gap found while closing [T-026](../done/T-026-github-sign-in.md). How the API logs is in
`../../../engineering/ARCHITECTURE.md`; what must never be logged is in `../../../engineering/SECURITY.md`.

- **Type:** bug
- **Status:** done
- **Opened:** 2026-11-28 · **Closed:** 2026-11-30
- **GitHub Issue:** none

## Summary
On Render, after a successful real sign-in, a search of the whole log for `github sign-in` found
nothing, though `api/auth.py` logs `github sign-in: ok` at INFO. uvicorn's access lines and the
API's warnings do appear. So sign-in outcomes (ok, denied, too new, blocked, state mismatch) and any
other `gradpath.*` INFO line are invisible in production, which makes abuse or a broken sign-in
harder to see.

## Cause
Confirmed: nothing configured the `gradpath` logger. Uvicorn configures only its own loggers, and
`api/main.py` only capped third-party libraries in `QUIET_IN_LIVE`. `gradpath.*` loggers therefore
inherited the root logger's default WARNING level with no handler attached, so Python's last-resort
handler printed WARNING and above only. INFO lines like `github sign-in: ok` were dropped.

## Decision
Configure the `gradpath` logger at INFO via `_configure_app_logging()` called from `create_app()` in
`backend/src/gradpath/api/main.py`:
- Sets `gradpath` log level to INFO and attaches a single stderr handler with uvicorn's `DefaultFormatter`
  (`INFO:     gradpath.api.auth: github sign-in: ok`, no colors).
- Handler carries a marker attribute (`APP_LOG_HANDLER_MARK = "_gradpath_app_handler"`) so repeated `create_app()` calls
  (e.g. in test suites) reuse the existing handler rather than duplicating handlers or log lines.
- `propagate` remains `True` so pytest `caplog` (which attaches to root) continues capturing records.
  Under uvicorn in production, root has no handler, so lines are not duplicated.
- Third-party loggers and `QUIET_IN_LIVE` remain quiet.
- Always-hard privacy audit of all 15 `log.info` call sites across `backend/src/gradpath` confirmed
  0 sensitive leaks (only fixed strings, counts, status enums, and query-free URL paths).

## Changes
- Branch: `fix/t-027-csp-polish`
- PR:
- Files touched:
  - `backend/src/gradpath/api/main.py`: added `_configure_app_logging()` invoked inside `create_app()`.
  - `backend/tests/test_app_logging.py`: 7 tests verifying handler idempotence across multiple `create_app`
    calls, uvicorn format output, single-record delivery, caplog propagation, httpx isolation, allowlist
    pinning for all `log.info` call sites, and privacy assertions ensuring no sensitive keys/tokens/logins/bodies.
- Commits (hash, message):

## Verification
- Backend tests: `uv run pytest -q` → 1011 passed, 1 skipped
- Lint & formatting: `ruff check .` clean, `ruff format --check .` clean (127 files formatted)
- Privacy audit: Inspected all 15 `log.info` call sites in `backend/src/gradpath/`:
  - `auth.py`: 5 fixed strings (denied, bad state, too new, blocked, ok), no dynamic args.
  - `live.py`: fixed string "live check passed".
  - `main.py`: validation failure logs query-free `request.url.path` + error count; two fixed strings for search-off.
  - `demo/library.py`: integer recordings count.
  - `resume.py`: 4 extraction counts.
  - `tracing.py`: on/off status plus fixed reason string (never key).
  - `runs.py`: run kind, status, fallback reason enum, duration seconds.
  - `ingestion/index.py`: collection names (ingest CLI only).
  Result: 0 leaks, 0 sensitive fields.
