# T-040: regression tests for HTML injection and DOCX XML entities
Ticket for locking in the results of the 2026-12-01 injection audit with tests. Index:
[TASKS.md](../../TASKS.md); threat model rows (XSS, file upload) in
[SECURITY.md](../../../engineering/SECURITY.md).

- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
The owner asked whether anyone can inject HTML into a box, a saved profile or a resume import to
run scripts. The audit found no hole: the frontend has no HTML string sinks (no
`dangerouslySetInnerHTML`, `innerHTML`, `eval`), model text goes through `lib/modelText.ts` into
fixed React elements, links pass `lib/safeUrl.ts`, the API returns JSON only, and `python-docx`
1.2.0 parses with `resolve_entities=False`. Live checks on the dev server (no CSP, so React's
escaping alone) and a hand-built malicious DOCX confirmed it. Tests already covered the model-text
renderer and the link gate, but nothing pinned the profile form, the resume-import path or the
DOCX entity case, so a later change could reopen them unnoticed.

## Decision
- Add tests at the three places untrusted text enters, not a new sanitiser: React's escaping is
  the defence, and the tests make sure nothing bypasses it.
  - Profile form loaded from storage with HTML/script payloads in every field.
  - Resume import (paste -> API reply with payloads in the profile and the notes) into the form.
  - Backend: a DOCX whose `document.xml` declares an external entity pointing at a local file,
    plus HTML in its text: the file's content must not appear, the HTML stays literal text.
- Each frontend test checks that no payload element (`img[src=x]`, `svg[onload]`, `iframe`,
  `script`) and no `on*` attribute appears in the page, that the flag the payloads would set is
  never set, and that the payload text is still there as plain text (nothing silently dropped).
- Rejected: adding DOMPurify or another sanitiser. There is no HTML rendering to sanitise, and a
  sanitiser would invite rendering HTML later.

## Changes
- Branch: `test/t-040-injection-regression-tests`
- PR: [#31](https://github.com/Oralino/gradpath-ai/pull/31)
- Files touched: `frontend/components/injectionFixtures.ts` (new: payloads, `expectNoInjection`),
  `frontend/components/ProfileForm.test.tsx`, `frontend/components/ResumeImport.test.tsx`,
  `backend/tests/test_resume_extract.py`; `brain/engineering/SECURITY.md` (XSS and upload rows).
- Commits (hash, message):
  - `518fca6` test: pin HTML injection and DOCX entity defences (T-040)

## Verification
- New tests pass: saved profile with payloads; resume import with payloads in the profile and the
  notes; DOCX with an external entity (the planted file's text never appears, the HTML stays
  literal).
- The tests catch regressions: the DOCX check with an entity-resolving parser swapped in leaks the
  planted file (so the test would fail); `expectNoInjection` throws when a payload is rendered
  through `dangerouslySetInnerHTML` (throwaway test, deleted).
- Full suites: backend 1032 passed, ruff clean; frontend lint, typecheck, 483 passed.
- Manual audit before the tests (2026-12-01): no HTML sinks in the frontend; payloads in every
  profile field on the dev server (no CSP) gave 0 injected elements and 0 event attributes.
