# T-030: Content-Security-Policy for the site
Security header left open in Milestone 8 ([T-020](../done/T-020-deploy.md) step 5). Threat rows:
`../../../engineering/SECURITY.md` (XSS, security misconfiguration).

- **Type:** change
- **Status:** done
- **Opened:** 2026-11-28 · **Closed:** 2026-11-29
- **GitHub Issue:** none

## Summary
Add a Content-Security-Policy so a browser refuses scripts, styles and connections the site never
meant to use. Today the pages and API send `X-Frame-Options`, `X-Content-Type-Options`,
`Referrer-Policy` and HSTS, but no CSP.

## Decision
Owner decision (2026-11-28): **design it after [T-029](T-029-llm-provider-layer.md)**, not before
the Milestone 8 merge. T-029 changes exactly what the policy must allow: browser calls to
`localhost:11434` (Ollama) and `localhost:1234` (LM Studio), model downloads from Hugging Face,
WebAssembly and WebGPU for transformers.js (since dropped, T-029 step 4: no Hugging Face or
WebAssembly needed; llama.cpp is on `localhost:9931`). A policy written now would be rewritten within weeks.
Risk while waiting is low: React escapes all text, no `dangerouslySetInnerHTML`, model and source
links pass `safeExternalUrl`, the theme script is already a static file (`public/theme-init.js`).
Rejected: a strict nonce policy now (Next.js inline scripts need per-request nonces, which make
every page render dynamically: slower, more of Vercel's free usage, and redone for T-029); a loose
`'unsafe-inline'` policy (little protection against script injection).

To settle when it is built: nonce-based vs hash-based script policy with Next.js, the
`connect-src` list for T-029 and a Report-Only phase.
Test on a Vercel preview before production.

## Changes
Implemented in Report-Only phase (CSP_REPORT_ONLY=true by default):

### Frontend
- Created `middleware.ts` with per-request CSP nonce generation
- Nonce-based CSP with `'strict-dynamic'` for Next.js hydration scripts
- `connect-src` includes `localhost:*`, `127.0.0.1:*`, `[::1]:*` for Ollama (11434), llama.cpp (9931)
- Middleware excludes static assets, API routes, theme-init.js
- Layout uses `next/script` with nonce for `theme-init.js`

### Backend
- Added strict CSP for JSON-only API responses (`default-src 'none'`, etc.)
- Headers added via `SecurityHeaders` middleware
- CSP header name controlled by `CSP_REPORT_ONLY` env var

- Branch: `feat/t-029-provider-layer`
- PR: #20 (merged into `main` at `6076780`, live on Render + Vercel)
- Files touched:
  - Frontend: `frontend/proxy.ts`, `frontend/proxy.test.ts`, `frontend/app/layout.tsx`
  - Backend: `backend/src/gradpath/api/middleware.py`, `backend/src/gradpath/api/main.py`, `backend/tests/test_api_csp.py`
- Commits (hash, message):
  - `61f07f2` feat(T-030): implement Content-Security-Policy with nonce-based frontend
  - `8d9ae0e` fix: merge CSP into proxy.ts, fix nonces, and add CSP tests (T-030)

## Verification
- Backend tests: `uv run pytest -q` → 996 passed, 1 skipped
- Frontend tests: `npm test` → 455 passed
- Lint: `npm run lint` → 0 errors, 1 warning (unused `_request` parameter in middleware)
- Typecheck: `npm run typecheck` → passes
- Live verification (2026-11-30): PR #20 merged into `main` (`6076780`) and deployed live on Render + Vercel. CSP Report-Only verified active with 0 violations; browser console warning for `http://[::1]:*` in `connect-src` flagged for cleanup on `fix/t-027-csp-polish`.