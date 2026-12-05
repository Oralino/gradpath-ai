# T-043: flaky resume import replace-dialog tests
- **Type:** bug
- **Status:** done
- **Opened:** 2026-12-05 · **Closed:** 2026-12-05
- **GitHub Issue:** none

## Summary
The frontend test "Profile: relay resume import shows working progress and respects the unsaved-edits
replace dialog" (`frontend/components/RelayScreens.test.tsx`) failed about 1 run in 6: once in CI on
PR #33 (passed on re-run) and once in 6 local runs. It read the resume textarea and still saw the
pasted text. Test-only bug; the app behaves correctly.

## Cause
`ResumeImport.tsx` (relay effect, and `runProfileExtraction` on the non-relay path) calls
`setText("")` and `setPending(result)` and then `dialogRef.current?.showModal()`. `showModal()` sets the
dialog's `open` attribute at once, but the cleared textarea and the pending import only appear on
React's next render. The tests' `waitFor` resolved on `open` alone, then read the textarea (first
round) or clicked "Replace" (second round, whose handler reads `pending`) before that render.
The sibling test "unsaved edits ask first: keep current, then replace"
(`frontend/components/ResumeImport.test.tsx`) has the same pattern and the same latent race.

## Decision
Fix the tests, not the component: each `waitFor` that waits for the open dialog now also waits for
the textarea to read `""`, which is rendered in the same batch as `pending`. Rejected: moving
`showModal()` into an effect after the render (a product change to fix a test-timing issue), and
adding fixed sleeps or larger timeouts (still racy).

## Changes
- Branch: `fix/t-043-flaky-resume-test`
- PR: https://github.com/Oralino/gradpath-ai/pull/34
- Files touched: `frontend/components/RelayScreens.test.tsx`, `frontend/components/ResumeImport.test.tsx`
- Commits (hash, message): `64272e9` test: wait for the render after showModal in resume import dialog tests (T-043); `e8a4eb8` docs: record T-043 commit and verification (T-043)

## Verification
- Both tests run together 20 times in a row, 20/20 passed (2026-12-05):
  `npx vitest run components/RelayScreens.test.tsx components/ResumeImport.test.tsx -t "relay resume import|unsaved edits ask first"`
- `npm run lint && npm run typecheck && npm test`: clean; 28 files, 483 tests passed.
- CI on PR #34: all 8 checks passed; merged as `a9f0d65`.
