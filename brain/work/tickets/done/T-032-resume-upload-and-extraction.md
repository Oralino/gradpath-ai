# T-032: PDF/DOCX resume upload, multi-line education, and extraction reliability
Adds direct PDF/DOCX file upload to "Fill from a resume" on Profile, improves education parsing to support multiple degrees, and ensures local models reliably extract all Projects and Experience entries.

- **Type:** feature
- **Status:** done
- **Opened:** 2026-11-30 · **Closed:** 2026-11-30
- **GitHub Issue:** none

## Summary
While testing local Ollama extraction in T-031, three gaps were identified:
1. Resumes must be pasted as text because PDF/DOCX upload was deferred from Milestone 7 (T-018).
2. Resumes with multiple degrees/programs had them squashed into a single line or truncated at 200 chars.
3. Ollama (`qwen38-27b-64k`) structured decoding skipped optional `projects` and `experience` fields because all fields on `ExtractedProfile` had defaults, resulting in an empty `required` list in `model_json_schema()`.

## Decision
Owner decisions (2026-11-30):
- **Memory-only file extraction endpoint (`POST /api/profile/extract-text`):**
  - Accepts `multipart/form-data` file upload for PDF and DOCX documents up to 2 MB.
  - Validates magic bytes: `%PDF-` for PDF, `PK\x03\x04` containing `word/document.xml` for DOCX (refuses executables and masqueraded files).
  - Protects against DOCX zip bombs: rejects archives exceeding 5 MB uncompressed size or >200 entries before full decompression.
  - Limits PDF extraction to at most 10 pages.
  - Strictly memory-only processing: multipart body parsed in-memory into bytearray without SpooledTemporaryFile disk roll-over; files and text are never written to disk, never executed, never served back, and never logged.
  - Concurrency & event-loop safety: extraction runs in a worker thread (`anyio.to_thread.run_sync`) to avoid blocking the event loop; concurrency is capped at 2 (`limits.EXTRACT`, returning 503 when full).
  - Requires GitHub sign-in in live mode (`relay_access`) and is rate-limited (`"model"` bucket).
  - Returns extracted plain text to the browser; the extracted text is then submitted to the active provider (direct Claude API or local model relay). Paste-text remains available as a fallback.
- **Multi-line Education:**
  - `ExtractedProfile.education` accepts both `str` and `list[str]`, joining entries with newlines so each program/degree is on its own line.
  - `UserProfile.education` remains `str | None` for backward compatibility, with length cap increased from 200 to 500 characters.
  - Frontend renders Education as a multi-line `<textarea>`.
- **Extraction Schema & Prompt Polish:**
  - All fields on `ExtractedProfile` (`education`, `skills`, `coursework`, `projects`, `experience`), `ExtractedProject`, and `ExtractedExperience` are made `required` in the Pydantic schema (no default values; validators coerce `None` safely).
  - Updated extraction prompt to explicitly require extracting every project and work/internship experience present in the resume.
  - Verbatim multi-line bullet preservation for both `projects` and `experience` (`scrub_multiline()`, `DescriptionText` validator accepting `None`/`list[str]` while keeping JSON type `"string"`, removed 1–3 sentence cap).

## Changes
- Branch: `feat/t-031-resume-providers`
- PR:
- Files touched:
  - Backend:
    - `backend/src/gradpath/api/profile.py`
    - `backend/src/gradpath/api/main.py`
    - `backend/src/gradpath/api/limits.py`
    - `backend/src/gradpath/profiles/__init__.py`
    - `backend/src/gradpath/profiles/extract.py`
    - `backend/src/gradpath/profiles/resume.py`
    - `backend/src/gradpath/workflows/schemas.py`
    - `backend/tests/test_resume_extract.py`
    - `backend/tests/test_resume.py`
    - `backend/tests/test_tracing.py`
    - `backend/tests/test_demo.py`
    - `backend/tests/test_cross_site.py`
    - `backend/tests/test_runtime_deps.py`
    - `backend/pyproject.toml`
    - `backend/uv.lock`
  - Frontend:
    - `frontend/components/ResumeImport.tsx`
    - `frontend/components/ProfileForm.tsx`
    - `frontend/lib/api.ts`
    - `frontend/lib/profileStore.ts`
    - `frontend/lib/types.ts`
    - `frontend/components/ResumeImport.test.tsx`
    - `frontend/components/ProfileForm.test.tsx`
    - `frontend/components/RelayScreens.test.tsx`
    - `frontend/lib/api.test.ts`
    - `frontend/lib/profileStore.test.ts`
  - Docs:
    - `brain/design/DESIGN.md`
    - `brain/engineering/ARCHITECTURE.md`
    - `brain/engineering/SECURITY.md`
    - `brain/work/TASKS.md`
    - `brain/work/DONE.md`
    - `brain/work/tickets/done/T-032-resume-upload-and-extraction.md`
- Commits (hash, message):

## Verification
- Backend checks:
  - `pytest -q`: 1041 passed, 1 skipped
  - `ruff check .`: clean
  - `ruff format --check .`: clean (129 files)
- Frontend checks:
  - `npm run lint`: clean (0 errors, 0 warnings)
  - `npm run typecheck`: clean (0 errors)
  - `npm test`: 28 files passed, 479 passed
  - `npm run build`: clean (8/8 static pages, `○ /icon.svg`, `ƒ Proxy (Middleware)`)
- Live local Ollama verification (`qwen38-27b-64k:latest` on real PDF): extracted 2 education lines, 29 skills, 5 projects, 2 experience roles, and verbatim multi-line bullets.
- Security verification:
  - 2 MB upload enforcement via scoped `BodySizeLimit` + handler read bounds (`413 FILE_TOO_LARGE`).
  - Magic-byte check (`%PDF-`, `PK\x03\x04` + `word/document.xml`).
  - DOCX zip-bomb defense (pre-decompression uncompressed size and entry count limits).
  - Max 10 PDF pages limit; encrypted/corrupt/scanned handling without leaking raw text or errors.
  - Privacy: zero file names, bytes, or extracted text emitted in logs or browser storage.
