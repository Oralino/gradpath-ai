# T-034: remove demo mode and the recorded examples
- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Owner decision (2026-12-01): the recorded examples are no longer wanted on the website, and demo
mode (which only replays them) goes with them. The site must still load with no keys; Ask, Analyse
a job, Plan and resume import simply stay unavailable until a visitor signs in and connects an
Anthropic key or a local model (live), or the server has its keys (local).

## Decision
- `APP_MODE` is `local` or `live`; **the default is `live`** (owner, 2026-12-01): it always keeps the
  sign-in gate and tracing off, so a server started without settings can never run without a login.
  An old `APP_MODE=demo` now fails settings validation at startup.
- Live mode with no settings still starts (replaces demo's "no keys" start):
  - `LLM_PROVIDER` left unset in live means `anthropic_api` (visitor keys). An explicit other
    provider, a server `ANTHROPIC_API_KEY` or an `ANTHROPIC_BASE_URL`/`ANTHROPIC_API_URL` still stop
    startup, as before.
  - GitHub sign-in settings (client id, client secret, session secret, site URL): none set means
    sign-in is off and every model and relay route answers 503 `signin_unavailable`; any of them set
    means all four must be valid, or startup stops (a half-configured deploy is a mistake, not a
    choice).
  - Knowledge base: no `VOYAGE_API_KEY` or no `QDRANT_URL` means retrieval stays closed: search
    answers 503 `search_off`, model routes 503 `retrieval_unavailable`. With both set, a failure to
    open still stops startup (an outage or a wrong value should be loud; Render restarts the
    service). `SEARCH_ENABLED=false` still switches off public search only (review fix: the first
    version closed retrieval with it, which would have taken Ask and Plan down with the owner's
    emergency switch).
  - `/api/health` adds `signin_enabled` and `models_enabled` so the site can say what is set up.
- Removed: `demo_runs/`, `gradpath/demo/` (library and the record tool), `GET /api/demo*`, the
  `demo_mode` and `recording_not_found` codes, the frontend "Recorded examples" section, recording
  slots, demo badge and demo notes.
- Rejected: keeping demo mode for no-key servers only (owner chose full removal); refusing to start
  without `APP_MODE` (owner preferred a working default); defaulting to `local` (a forgotten setting
  on a server would drop the sign-in gate and allow tracing).

## Changes
- Branch: `feat/t-034-remove-demo-mode`
- PR: [#24](https://github.com/Oralino/gradpath-ai/pull/24)
- Files touched: backend `config.py`, `api/main.py`, `api/deps.py`, `api/live.py`, `api/auth.py`,
  `api/search.py`, comments in five more modules; deleted `api/demo.py`, `gradpath/demo/`,
  `demo_runs/`; tests (new `test_no_settings.py`, `test_mode_guard.py`; deleted `test_demo*.py`);
  frontend (32 files; deleted `RecordedExamples.tsx`, `useRecordings.ts`); `backend/Dockerfile`,
  `.dockerignore`, `.github/workflows/ci.yml`, `.env.example`; README, CLAUDE.md, REQUIREMENTS,
  ARCHITECTURE, SECURITY, WALKTHROUGH, MILESTONES, DESIGN.md.
- Commits (hash, message):
  - `6492a09` feat: remove demo mode and recorded examples; default to live mode that starts with nothing set up (T-034)
  - `3d1426f` docs: describe live-by-default modes and the removal of demo mode (T-034)
  - `50f9ebe` test: clear LLM_PROVIDER before the live start check so CI's fake provider can't refuse it (T-034)

## Verification
- Backend: 1018 passed with `APP_MODE=local` and with `APP_MODE=live` in the environment; ruff
  check and format clean. New tests: no-settings startup through the real lifespan, all-or-nothing
  sign-in, guard order on every model and relay route (503 not set up / 401 signed out), route
  inventory (moved from the deleted demo tests), health flags.
- Frontend: lint, typecheck, 476 tests, build (engineer run, lint/typecheck/tests re-run by the
  lead).
- Docker: image built from this tree and run with no settings: `/api/health` says live,
  `signin_enabled` / `models_enabled` / `search_enabled` false; `POST /api/chat` 503
  `signin_unavailable`; `/api/demo` 404. Site on localhost against it: "Live: not set up" badge and
  note on Ask/Plan, resume import note on Profile, no form can submit.
- Review: FreeLLMAPI (laguna-xs-2.1) 5 findings, all checked and dropped (misreadings of the
  design). code-reviewer: gate clean (no bypass); fixed the `SEARCH_ENABLED` regression and added
  a release check that the deployed health reports sign-in and models on. Left: a padded
  `GITHUB_CLIENT_ID` passes startup but fails sign-in (pre-existing, not from this change); the
  inert form on a not-set-up server is shown with the note above it (design choice).
- Secret and attribution scan of the diff: clean.

## Owner actions and notes
- Local `.env`: change `APP_MODE=demo` to `APP_MODE=local`. `demo` now fails validation, and a
  `.env` without `APP_MODE` makes the CLIs and evals run in live mode.
- Deploy: Render (API) before or with Vercel; a new frontend on the old API reads the missing
  `models_enabled` as false and shows "Live: not set up" until the API deploys.
- After the deploy: check `https://gradpath-ai-phi.vercel.app/api/health` shows `signin_enabled`
  and `models_enabled` true (new release check).
