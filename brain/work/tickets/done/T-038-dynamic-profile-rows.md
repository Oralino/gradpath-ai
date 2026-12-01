# T-038: Projects and Experience follow the resume (no fixed count of 6)
Ticket for removing the fixed 6-entry caps on profile Projects and Experience. Index:
[TASKS.md](../../TASKS.md); limits documented in [SECURITY.md](../../../engineering/SECURITY.md) and
[WALKTHROUGH.md](../../../engineering/WALKTHROUGH.md).

- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Projects and Experience were each capped at 6 entries in three places: the `UserProfile` schema,
resume import (which kept the first 6 and dropped the rest with a note), and the profile form
(counter "Projects (2 of 6)", Add button hidden at 6, validation). The owner wants the count to
follow however many projects and roles the visitor's resume (or form) has.

## Decision
- **No per-list count cap.** The whole-profile size cap is the real bound on prompt size and cost,
  and it already bounds the count: an entry is at least ~50 JSON characters, so a profile can never
  hold more than a few hundred rows. A hidden higher ceiling (for example 20) was rejected: it is
  still a fixed number the owner asked to remove, and the size cap already does the job.
- **Size cap raised from 12,000 to 20,000 characters** (owner decision 2026-12-01). At 12,000 a
  resume with ~10 projects and full verbatim bullets had its descriptions shortened to 400
  characters. 20,000 (~5K tokens) fits ~10-12 entries with full bullets. Rejected: keep 12,000
  (descriptions cut for long resumes); 15,000 to match the resume text cap. Cost: plan prompts grow
  by up to ~2K tokens; still well inside the 256 KB body limit and Ollama's `num_ctx` 16,384.
- Resume import keeps its size-fitting order (shorten descriptions, then trim courses and skills,
  then drop roles and projects from the end), so an oversized resume still yields a valid profile
  with notes.
- The form shows a plain count ("Projects (8)", owner choice over "8 of 8", which would repeat
  itself) and the Add button is always available; the size counter is what stops an over-long
  profile.

## Changes
- Branch: `feat/t-038-dynamic-profile-rows`
- PR: [#28](https://github.com/Oralino/gradpath-ai/pull/28)
- Files touched: `backend/src/gradpath/workflows/schemas.py` (no `max_length` on projects /
  experience, `MAX_PROFILE_CHARS` 20,000), `backend/src/gradpath/profiles/resume.py` (count caps
  removed from `to_profile`), `backend/src/gradpath/api/main.py` (comment),
  `frontend/lib/profileStore.ts` (constants and checks removed, 20,000), `frontend/lib/types.ts`,
  `frontend/components/ProfileForm.tsx` (`Group` without `max`), tests in `test_resume.py`,
  `test_workflow_graph.py`, `profileStore.test.ts`, `ProfileForm.test.tsx`; `SECURITY.md`,
  `WALKTHROUGH.md`.
- Commits (hash, message):
  - `c61426d` feat: let profile projects and experience follow the resume (T-038)

## Verification
- Backend: 1031 passed (`APP_MODE=local`), ruff check and format clean. New tests: 9 projects and
  8 roles kept with no count note; 10 projects and 8 roles with full bullets kept verbatim with no
  notes; 12 projects kept while courses are trimmed to fit; `UserProfile` accepts 12 + 12 entries;
  5 maximal projects still exceed the size cap.
- Frontend: lint, typecheck, 480 tests passed. The size limit is exactly 20,000 code points; 12
  projects and 12 roles validate; "Projects (8)" with Add still shown.
- Reviews: FreeLLMAPI (qwen3.8-27b) on the source diff: no findings. `code-reviewer`: no findings
  (frontend/backend limits match; no leftover references; 256 KB body limit and
  `profile_to_evidence` stay bounded; no per-entry paid API calls).
- Browser (local dev server, sample profile, nothing saved): adding six rows shows "Projects (8)"
  and "+ Add project" stays; "Experience (1)".
- Not done: a real resume import with more than 6 projects through a model (owner can try one on
  the live site after deploy).
