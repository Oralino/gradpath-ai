# T-031: support local models (Ollama, llama.cpp) in resume import
Extends the model provider layer ([T-029](../done/T-029-llm-provider-layer.md)) so "Fill from a resume" on the Profile page supports local models via the browser relay.

- **Type:** feature
- **Status:** done
- **Opened:** 2026-11-30 · **Closed:** 2026-11-30
- **GitHub Issue:** none

## Summary
In T-029 (Decision 16), resume extraction on the Profile page was kept Claude-only because local-model
testing had focused on the main workflow. This left Profile's "Fill from a resume" locked behind an
Anthropic API key even when a visitor had already set up Ollama or llama.cpp. This ticket reverses that
limitation, adding `kind="resume"` to the browser relay so resume extraction works with Claude,
Ollama, and llama.cpp.

## Decision
Owner decision (2026-11-30):
- **Support local providers on Resume Import:** Visitors can extract a profile from resume text using
  their active provider choice (Claude API, Ollama, or llama.cpp).
- **Backend relay route:**
  - `POST /api/relay/runs` accepts `ResumeStart` with `kind: Literal["resume"]` and `request: ResumeRequest`
    (`model_config = ConfigDict(extra="forbid")`).
  - Added `"resume"` to `RunKind` in `workflows/runs.py` and `resume: ResumeImport | None` to `RelayRunStatus`.
  - In `build_work(...)`, executes `import_resume(body.request.resume_text, fast)`.
  - Charged under `"model"` rate limit (not `"workflow"`), requires GitHub sign-in (`relay_access`),
    `one_per_owner=True`, and `limits.RELAY` concurrency cap.
  - Privacy (always-hard): resume text is scrubbed of contact details, never logged, never traced, and
    never echoed in validation errors or status errors.
- **Frontend integration:**
  - `ResumeImport.tsx` adopts the standard provider setup flow (`ProviderSetup` / `useProviderRoute`)
    matching Ask, Job, and Plan.
  - When Claude is active, continues direct call to `POST /api/profile/from-resume`.
  - When a local model (Ollama / llama.cpp) is active, initiates relay run with `kind: "resume"`.
  - Clears textarea on successful extraction; preserves replace confirmation if existing profile fields have data.
  - Updates `SignInNotice.tsx` copy so it no longer instructs users to add an Anthropic API key unconditionally.

## Changes
- Branch: `feat/t-031-resume-providers`
- PR:
- Files touched:
  - Backend:
    - `backend/src/gradpath/api/relay.py`
    - `backend/src/gradpath/workflows/runs.py`
    - `backend/tests/test_api_relay.py`
  - Frontend:
    - `frontend/lib/types.ts`
    - `frontend/lib/useRelayRun.ts`
    - `frontend/lib/useProviderRoute.ts`
    - `frontend/components/ResumeImport.tsx`
    - `frontend/components/SignInNotice.tsx`
    - `frontend/components/ProviderSetup.tsx`
    - `frontend/components/RelayRunView.tsx`
    - `frontend/components/RelayScreens.test.tsx`
    - `frontend/lib/useRelayRun.test.tsx`
    - `frontend/components/LivePanel.test.tsx`
  - Docs:
    - `brain/design/DESIGN.md`
    - `brain/engineering/ARCHITECTURE.md`
    - `brain/engineering/SECURITY.md`
    - `brain/work/tickets/done/T-029-llm-provider-layer.md`
    - `brain/work/tickets/done/T-031-resume-local-providers.md`
    - `brain/work/TASKS.md`
    - `brain/work/DONE.md`
- Commits (hash, message):

## Verification
- Backend checks:
  - `pytest -q`: 1016 passed, 1 skipped (+5 tests); 1041 passed, 1 skipped after T-032
  - `ruff check .`: clean (all checks passed)
  - `ruff format --check .`: clean (127 files already formatted)
- Frontend checks:
  - `npm run lint`: 0 errors, 0 warnings
  - `npm run typecheck`: clean (0 errors)
  - `npm test`: 28 files passed, 470 passed (+5 tests); 479 passed after T-032
  - `npm run build`: succeeded (8/8 static pages, `○ /icon.svg`, `ƒ Proxy (Middleware)`)
- Privacy verification:
  - Confirmed resume text is scrubbed of contact details by `import_resume`, never logged, never traced (`tracing_context(enabled=False)`), never stored in browser storage (`localStorage`/`sessionStorage`/cookies), and never echoed in 422 validation errors or `RelayRunStatus.error`. All allowlist checks in `test_app_logging.py` pass.
