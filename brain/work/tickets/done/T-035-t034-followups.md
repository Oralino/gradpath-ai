# T-035: T-034 review follow-ups
- **Type:** bug
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Three small follow-ups from the T-034 review:
1. Reject whitespace-padded `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET` in `check_live_settings`.
2. Disable the Ask, Analyse a job, and Plan form controls when a live server has no model features (`setup.notSetUp`).
3. Update outdated status and mode wording in `README.md` and `CLAUDE.md`.

## Cause
- `check_live_settings` (`backend/src/gradpath/api/main.py`) called `.strip()` on `github_client_id` and `github_client_secret` before checking them, while `api/auth.py` passes the raw unstripped values to GitHub OAuth, allowing padded values to pass startup and fail every sign-in.
- `Assistant.tsx`, `JobAnalysisView.tsx`, and `PlanView.tsx` hid the setup/submit row under `setup.notSetUp` while leaving the form inputs interactive (and `PlanView`'s `correctionsSection` outside the main form when a stored plan exists in `sessionStorage`).

## Decision
- **Startup validation (`main.py:check_live_settings`):** Remove `.strip()` from the `GITHUB_CLIENT_ID_SHAPE.fullmatch(...)` check, and reject empty `GITHUB_CLIENT_SECRET` or any value containing whitespace (`c.isspace()`, including leading/trailing/internal spaces, tabs, newlines, and Unicode whitespace) or ASCII control chars (`ord(c) < 33 or ord(c) == 127`). `Settings.signin_settings_given` continues to treat all-whitespace values as unset so blank env vars still leave sign-in off, while any padded non-empty value fails fast at startup without leaking values. Rejected: silently stripping in `auth.py` (masks misconfigured deploy secrets).
- **Disabled forms when `notSetUp`:** Wrap interactive form contents in `<fieldset disabled={setup.notSetUp} aria-describedby={setup.notSetUp ? "mode-note" : undefined} className="min-w-0 space-y-4">` in `Assistant.tsx`, `JobAnalysisView.tsx`, and both the main form and `correctionsSection` in `PlanView.tsx`, paired with `id="mode-note"` on `ModeNote.tsx`, `submit()`/`build()`/`addCorrection()` early-return guards, and muted disabled control styles in `buttonStyles.ts` + textareas. `<fieldset disabled>` disables all descendant form controls without dimming or disabling `<Link>` elements (`Edit profile`), preserving WCAG 2.2 AA contrast. Rejected: hiding the forms completely (loses preview context of what the screens accept).
- **Docs (`README.md`, `CLAUDE.md`, `DESIGN.md`):** Updated `README.md` status (Milestones 0–8 live, Milestone 9 local-model provider layer via browser relay, nonce-based CSP, PDF/DOCX resume upload, demo mode removed), Profile row (PDF/DOCX upload + paste), "Local mode on your Claude plan", `CLAUDE.md` ("the two modes"), and `DESIGN.md` ("Not set up (T-034, T-035)").

## Changes
- Branch: `fix/t-035-t034-followups`
- PR:
- Files touched: `backend/src/gradpath/api/main.py`, `backend/tests/test_rate_limits.py`, `frontend/components/Assistant.tsx`, `frontend/components/JobAnalysisView.tsx`, `frontend/components/PlanView.tsx`, `frontend/components/ModeNote.tsx`, `frontend/components/buttonStyles.ts`, `frontend/components/modes.test.tsx`, `brain/design/DESIGN.md`, `README.md`, `CLAUDE.md`, `brain/work/TASKS.md`, `brain/work/DONE.md`, `brain/work/tickets/done/T-035-t034-followups.md`.
- Commits (hash, message):
  - `b14a371` fix: reject padded GitHub OAuth settings, disable not-set-up forms, and update docs (T-035)

## Verification
- **Review (`code-reviewer`):** Reviewed full diff; flagged 1 medium (`README.md` "enforcing CSP" -> "nonce-based CSP" because `CSP_REPORT_ONLY` defaults to report-only in code) and 2 low (`PlanView.tsx` `correctionsSection` outside `<fieldset disabled>`, internal whitespace/control chars in `GITHUB_CLIENT_SECRET`). All 3 fixed and re-verified clean with 0 remaining findings.
- **Design (`design-advisor`):** Specified `<fieldset disabled>` styling, `aria-describedby="mode-note"`, AA contrast disabled styles, and updated `brain/design/DESIGN.md`.
- **Backend QA (after final edits):** `uv run ruff check .` passed; `uv run ruff format --check .` passed (125 files); `uv run pytest -q` passed (`1024 passed` in both `APP_MODE=local` and `APP_MODE=live`).
- **Frontend QA (after final edits):** `npm run lint` passed; `npm run typecheck` passed; `npm test` passed (`28` files, `480 passed`); `npx next build --webpack` passed (`8/8` routes; `npm run build` Turbopack worker panics inside this Windows host environment, covered by GitHub CI).
- **Mechanical scan:** 0 secrets, 0 tracked `.env` or `private/` files, 0 personal info, 0 debug logs, 0 AI attribution.
