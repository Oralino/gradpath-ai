# T-036: Update cross-spawn for CVE-2026-137199
- **Type:** bug
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
GitHub Dependabot alert #1 (`GHSA-ghv9-86vm-4v8m` / `CVE-2026-137199`, critical) flagged `cross-spawn` `7.0.6` in `frontend/package-lock.json` for a Windows batch-file command injection vulnerability (patched in `7.1.0`). `cross-spawn` is a transitive dev dependency pulled in by `eslint` (`^7.0.6`).

## Cause
`frontend/package-lock.json` pinned `node_modules/cross-spawn` at `7.0.6`.

## Decision
Run `npm update cross-spawn` in `frontend/` so `frontend/package-lock.json` resolves `cross-spawn` to `7.1.2` (>= `7.1.0` patched release) while leaving `frontend/package.json` untouched (`eslint`'s `^7.0.6` range already permits `7.1.2`). Rejected: adding an npm `overrides` entry in `frontend/package.json` (unnecessary when `npm update` resolves cleanly inside the existing range).

## Changes
- Branch: `fix/t-036-cross-spawn-cve`
- PR:
- Files touched: `frontend/package-lock.json`, `brain/work/TASKS.md`, `brain/work/DONE.md`, `brain/work/tickets/done/T-036-cross-spawn-cve.md`

## Verification
- `git diff frontend/package.json`: empty; `git diff frontend/package-lock.json`: only `node_modules/cross-spawn` changed (`7.0.6` -> `7.1.2`).
- `npm audit` (from `frontend/`): `found 0 vulnerabilities`.
- `npm run lint`: clean.
- `npm run typecheck`: clean.
- `npm test`: `28` test files, `480 passed`.
- `npx next build --webpack`: `8/8` static/dynamic routes built cleanly.
