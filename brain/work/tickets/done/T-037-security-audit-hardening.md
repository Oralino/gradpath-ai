# T-037: Security audit hardening & SECURITY.md refresh
- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Apply the actionable Low, Info, and documentation-drift findings from the 2026-12-01 defensive security audit:
1. Add `Test Resume/` to `.gitignore`.
2. Enforce `ZIP_STORED`/`ZIP_DEFLATED` allowlist and stream-verify real decompressed DOCX ZIP bytes + CRC in `profiles/extract.py:_extract_docx` rather than trusting central-directory `file_size` headers alone.
3. Redact model-supplied `r.skill` and `invented` citation IDs from `log.warning` calls in `jobs/analyze.py` and `rag/answer.py` (log requirement index and count only).
4. Add a hidden-route inventory test in `tests/test_mode_guard.py` covering `include_in_schema=False` routes.
5. Flip CSP default to enforcing (`Content-Security-Policy`) unless `CSP_REPORT_ONLY=true` in both `backend/src/gradpath/api/main.py` and `frontend/proxy.ts` (and remove unused `CSP_HEADER_KEY`).
6. Update `backend/Dockerfile` line 42 comment and refresh stale statuses/checklist items in `brain/engineering/SECURITY.md`.

## Decision
- **DOCX compression allowlist + streaming check (`profiles/extract.py`):** In Python 3.13, `ZipExtFile` bounds `ZIP_DEFLATED` decompression by `max_length` and stops at `info.file_size` (catching spoofed smaller sizes via CRC mismatch), whereas `ZIP_LZMA`/`ZIP_BZIP2` call `decompress(data)` without `max_length`. Allowing only `ZIP_STORED`/`ZIP_DEFLATED` (standard OOXML/DOCX methods) and streaming every non-directory entry in 64 KB chunks (`DOCX_READ_CHUNK_BYTES = 65_536`) before `python-docx` runs guarantees real decompressed bytes + CRC are verified in bounded memory. Rejected: skipping `ZIP_DEFLATED` check or trusting `info.file_size` alone.
- **Fail-safe enforcing CSP default (`main.py`, `proxy.ts`):** New or misconfigured deployments without `CSP_REPORT_ONLY` set now enforce `Content-Security-Policy` by default; `CSP_REPORT_ONLY=true` opts into Report-Only preview. Rejected: keeping Report-Only as the default (a missing env var would silently disable enforcement).
- **Hidden-route inventory (`test_mode_guard.py`):** Because FastAPI `0.163` wraps `include_router(...)` in `_IncludedRouter` (`original_router.routes`), `_all_api_routes` walks nested routers recursively so all `include_in_schema=False` `APIRoute`s are checked against `HIDDEN_ROUTES`.
- **Log hygiene:** Replaced `%r` (`r.skill`) and `%s` (`invented`) with requirement index (`%d`) and count (`%d`).

## Changes
- Branch: `fix/t-037-security-audit-hardening`
- PR:
- Files touched: `.gitignore`, `backend/Dockerfile`, `backend/src/gradpath/api/main.py`, `backend/src/gradpath/jobs/analyze.py`, `backend/src/gradpath/profiles/extract.py`, `backend/src/gradpath/rag/answer.py`, `backend/tests/test_cross_site.py`, `backend/tests/test_mode_guard.py`, `backend/tests/test_proxy_secret.py`, `backend/tests/test_resume_extract.py`, `brain/engineering/SECURITY.md`, `frontend/proxy.ts`, `frontend/proxy.test.ts`, `brain/work/TASKS.md`, `brain/work/DONE.md`, `brain/work/tickets/done/T-037-security-audit-hardening.md`.
- Commits (hash, message):
  - `149922a` fix: harden DOCX zip checks, log hygiene, hidden route inventory, and enforcing CSP defaults (T-037)

## Verification
- **Review (`t037-reviewer`):** Reviewed full diff; confirmed all edits and 4 follow-up edits (`test_proxy_secret.py` CSP default assertions, removing unused `CSP_HEADER_KEY`, extra DOCX multi-file/directory/encrypted tests, `SECURITY.md` logging accuracy) clean with `0` remaining findings.
- **Backend QA (after final edits):** `uv run ruff check .` passed; `uv run ruff format --check .` passed (`125` files); `uv run pytest -q` passed (`1029 passed` in both `APP_MODE=local` and `APP_MODE=live`); `pip-audit` passed (`0` vulnerabilities).
- **Frontend QA (after final edits):** `npm run lint` passed; `npm run typecheck` passed; `npm test` passed (`28` files, `480 passed`); `npx next build --webpack` passed (`7` routes + Proxy); `npm audit` passed (`0` vulnerabilities).
- **Mechanical scan:** `0` secrets, `0` tracked `.env`/`private/`/`Test Resume/` files, `0` personal info, `0` debug logs, `0` AI attribution.
