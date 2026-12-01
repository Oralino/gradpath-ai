# T-039: no CSP on the local dev server
Ticket for turning the page Content-Security-Policy off under `npm run dev` only. Index:
[TASKS.md](../../TASKS.md); the CSP itself is [T-030](../done/T-030-content-security-policy.md), its
enforcing default [T-037](../done/T-037-security-audit-hardening.md); threat model in
[SECURITY.md](../../../engineering/SECURITY.md).

- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Since T-037 the page CSP in `frontend/proxy.ts` is enforced wherever `CSP_REPORT_ONLY` is not
"true", which includes the dev server. Next.js and React dev tooling break that policy: React uses
`eval()` in development (call-stack reconstruction) and the dev overlay / hot reload add inline
styles, so one page load logged ~70 console errors. That noise hides real violations and blocks dev
tools, while a dev server on the owner's PC protects no visitor. The owner asked to remove the CSP
on localhost only.

## Decision
- **Dev server only, detected by `NODE_ENV === "development"`.** Next.js sets `NODE_ENV` itself:
  `next dev` is "development", `next build` / `next start` and Vercel are "production". It is
  fixed when the server starts, so no request can switch the CSP off. Rejected: deciding by the
  request's `Host` header (`localhost`): a request header is a fragile basis for a security
  decision, and it would also drop the CSP from a local production build, the one place the policy
  can be tested before a deploy.
- **No CSP at all in dev (no header, no nonce), not report-only.** The owner chose removal.
  Report-only would still log every dev-tool violation as a warning, which is the noise this
  removes. `layout.tsx` already renders `theme-init.js` without a nonce when none is set.
- Production behaviour is unchanged: enforcing by default, `CSP_REPORT_ONLY=true` for report-only.
- The API's own CSP (`api/main.py`, JSON replies) is untouched: it causes no dev errors.

## Changes
- Branch: `fix/t-039-dev-server-csp`
- PR: [#29](https://github.com/Oralino/gradpath-ai/pull/29)
- Files touched: `frontend/proxy.ts` (`proxy`: early return in development), `frontend/proxy.test.ts`
  (dev vs production-on-localhost test); `SECURITY.md`, `ARCHITECTURE.md` (stale "no CSP yet" line
  replaced), `WALKTHROUGH.md` (stale `script-src 'self'` line replaced, decision added).
- Commits (hash, message):
  - `9b8b5cb` fix: send no page CSP from the local dev server (T-039)

## Verification
- Frontend: lint, typecheck, 481 tests passed. The new test: in development there is no CSP, no
  report-only, no request-side CSP and no nonce (also with `CSP_REPORT_ONLY=true`); a production
  build on `http://localhost:3000/` still enforces, with no report-only header.
- Browser (local dev server, `/profile`): the page response has no CSP header and the console has
  no CSP or `eval` errors (before: ~70 per page load).
- `code-reviewer`: no bugs. It confirmed in `node_modules/next/dist/build/define-env.js` that
  `next build` inlines `process.env.NODE_ENV` as "production" (a Vercel variable can't change it);
  only `experimental.allowDevelopmentBuild` or `next build --debug-prerender` would not, and
  neither is used. Its two notes (an extra report-only assertion, the comment caveat) are applied.
- Not done: a local `next build && next start` check (it would share `.next` with the running dev
  server). After deploy, check the live site still sends `Content-Security-Policy`.
