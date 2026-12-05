# TASKS.md
Open work. Owner-only items are marked **(owner)**. Finished work moves to `DONE.md`.
Non-trivial work gets a ticket in `tickets/open/` (moved to `tickets/in-progress/`, then
`tickets/done/`, as its status changes); open tickets are listed here as links.
Milestones follow the spec's order, adjusted to the owner's decisions (`../product/REQUIREMENTS.md`).

## Current
- [ ] [T-044](tickets/in-progress/T-044-local-roadmap-sources.md): roadmap items cited no sources on a local model (Ollama). Fix on `fix/t-044-local-roadmap-sources`: the relay sends a schema with every field required, so the local server's grammar can't skip `resource_chunk_ids`. Not reproduced locally; left for the owner: re-run Plan on the deployed site after deploy **(owner)**.
- [x] [T-042](tickets/done/T-042-strata-option.md): offer Strata through the llama.cpp option ("llama.cpp / Strata") with its `cors_origins` setup steps (owner, 2026-12-01; PR #33, merged 2026-12-05). Left for the owner: a full Ask run on the deployed site with Strata **(owner)**.
- [x] [T-043](tickets/done/T-043-flaky-resume-import-test.md): fix the flaky resume import replace-dialog tests (wait for React's render after `showModal()`; test-only; PR #34, 2026-12-05).
- [x] [T-041](tickets/done/T-041-corpus-expansion.md): expand the knowledge base from 29 to 50 documents across six areas and update user-facing copy to full-stack (ingested 3,657 chunks, Qdrant Cloud synced, retrieval eval v1.4 Recall@5 0.956; owner, 2026-12-01).
- [x] [T-040](tickets/done/T-040-injection-regression-tests.md): regression tests for HTML injection (profile, resume import) and DOCX XML entities (owner, 2026-12-01).
- [x] [T-039](tickets/done/T-039-dev-server-csp.md): no CSP on the local `next dev` server (production keeps enforcing; owner, 2026-12-01).
- [x] [T-038](tickets/done/T-038-dynamic-profile-rows.md): Projects and Experience follow the resume (no fixed count of 6); profile size cap 12,000 -> 20,000 (owner, 2026-12-01).
- [x] [T-037](tickets/done/T-037-security-audit-hardening.md): security audit hardening (DOCX streaming size check, log hygiene, hidden-route inventory, fail-safe enforcing CSP default, `.gitignore`, Dockerfile comment, and `SECURITY.md` refresh).
- [x] [T-036](tickets/done/T-036-cross-spawn-cve.md): update `cross-spawn` (`7.0.6` -> `7.1.2`) in `frontend/package-lock.json` for Dependabot alert #1 (`GHSA-ghv9-86vm-4v8m` / `CVE-2026-137199`).
- [x] [T-035](tickets/done/T-035-t034-followups.md): T-034 follow-ups (reject padded GitHub OAuth settings at startup, disable Ask/Job/Plan form controls when not set up, and update README/CLAUDE mode wording).
- [x] [T-034](tickets/done/T-034-remove-demo-mode.md): remove demo mode and the recorded
      examples; live is the default and starts with nothing set up (owner, 2026-12-01).
- [x] [T-032](tickets/done/T-032-resume-upload-and-extraction.md): PDF/DOCX resume upload,
      multi-line education, and Projects/Experience extraction fix (owner, 2026-11-30).
- [x] [T-031](tickets/done/T-031-resume-local-providers.md): support local models (Ollama,
      llama.cpp) in resume import via browser relay (owner decision, 2026-11-30).
- [x] [T-030](tickets/done/T-030-content-security-policy.md): Content-Security-Policy for the
      site, designed after T-029 (owner, 2026-11-28).
- [x] [T-027](tickets/done/T-027-app-info-logs.md): the API's own INFO log lines (sign-in
      outcomes and others) never reach the logs; only warnings do. Found closing T-026.
- [x] DESIGN.md: record the GitHub sign-in row of the live panel (replaces the passcode field and
      decisions 11-12; design-advisor drafts, owner approves; T-026).
- [x] DESIGN.md: record the visible input rows and "Build plan again" on the Plan screen
      (design-advisor drafts, owner approves; T-011 design critique).
- [x] PDF/DOCX resume upload (T-014 did pasted text; completed under [T-032](tickets/done/T-032-resume-upload-and-extraction.md)).
- [x] A "sources as of" date the API returns and the footer shows (T-018 step 3).

Answer quality (owner decision 2026-11-19: before Milestone 7's public demo):
- [x] Answer eval set: 20 cases (14 must-contain, 6 must-refuse), scored in code (T-018 step 10).
- [x] Answers add unsupported advice: fixed by the no-advice prompt rule, 7/166 -> 1/151
      unsupported claims ([T-019](tickets/done/T-019-answers-follow-sources.md)).
- [x] Grounding check: Haiku checks each claim against its cited chunk; 96% supported (T-018 step 10).
- [ ] Re-run the retrieval and answer evals as a release check when sources, prompts or models change.

Security gaps from `../engineering/SECURITY.md` (proposed, waiting for the owner):
- [x] [T-007](tickets/done/T-007-ingestion-url-allowlist.md): ingestion URLs limited to https manifest hosts.
- [x] [T-008](tickets/done/T-008-tag-neutraliser-unicode.md): tag neutraliser handles invisible and look-alike characters.
- [ ] Add `uvx pip-audit` to the release checks (dependency vulnerabilities). Ran for Milestone 6:
      clean (T-011); `npm audit` for the frontend also found 0 vulnerabilities (2026-11-20). Adopting
      both in `CLAUDE.md` is the owner's call.
- [x] **(owner)** After the Milestone 8 PR merges: switch Render's branch and Vercel's production
      branch back to `main` (both confirmed live on `main` as of 2026-11-30).
- [ ] **(owner)** Two-factor authentication on GitHub, Anthropic, Voyage and LangSmith.

## Corpus (before Milestone 5)
- [x] Fill corpus gaps (T-009, 2026-11-19): 10 sources added.
- [x] Citations for raw GitHub files point at raw.githubusercontent.com; map them to the docs
      sites' readable URLs ([T-015](tickets/done/T-015-readable-citation-links.md)).
- [x] Before Milestone 5: the 0.45 threshold no longer separates near-topic uncovered questions.
      Reranker scores tried in T-010: no better. Follow-up moved to "Current" (answer-step abstention).
- [ ] More new-grad backend job descriptions in `private/job_descriptions/` (one so far).
- [x] **After Milestone 6 (owner decision 2026-11-19):** corpus update driven by need, in a T-009-style
      ticket ([T-041](tickets/done/T-041-corpus-expansion.md), 2026-12-01: 21 sources added covering K8s probes/lifecycle, Postgres locking/EXPLAIN/SELECT, GitHub Actions triggers, Kafka design/consumers, plus security, networking, frontend, backend stacks, and AI engineering; `q-031`, `q-047`, `q-049`, `q-050` relabelled with 7 new near-topic uncovered questions).

## Milestones
The milestone plan and its story (what, why, what it does) live in [MILESTONES.md](MILESTONES.md).

## Deferred from the Milestone 1 code review (2026-11-17)
Before any deploy (Milestones 7–8):
- [x] Passcode and per-IP rate limits on the model routes (T-018 step 7); closes the T-006 gap
      (`/api/assist` spending its routing call while a workflow runs) and the step 5 finding (a
      made-up key spending a Voyage search: now behind the passcode).
- [ ] Optional: a free key pre-check (models list, cached per owner tag) and a kinder message for
      Anthropic's "no credit" 400 (from the T-018 step 5 review).
- [x] Enforce `APP_MODE`; the app starts and serves demo mode with no keys set (T-018 step 1).
- [x] Live mode passes the visitor's key to every model route (T-018 step 5).
- [x] LangGraph's "Retrying task" log line no longer carries exception text (filter in
      `workflows/graph.py`, T-003).
- [x] `workflows.cli --out` saves a real profile's results only under `private/` (T-003).
- [x] A 422 handler that drops `input` from FastAPI's validation errors (T-018 step 6).
- [x] Re-checked (T-018 step 5): every API route builds models through `deps.get_answer_model` /
      `get_extraction_model` -> `get_chat_model(api_key=...)`, and tracing is off in live mode.
Milestone 2 (tracing):
- [x] Wire `LANGSMITH_TRACING` explicitly and decide what may reach LangSmith (T-002, `tracing.py`).
- [x] `ChatClaudeCode._generate` worker thread now runs in a copy of the caller's context (T-002).
      `run_manager` is still not passed in: it only matters for token streaming, which we don't use.
- [x] Grounding check beyond citation ids: per-claim grounding check, T-018 step 10.
Workflow (from the T-003 evaluation):
- [ ] The roadmap sometimes says "no source in the knowledge base" for a gap that has retrieved
      evidence (PostgreSQL, twice). `no_resources` flags it as minor; consider blocking, or a prompt
      rule to cite listed evidence.
- [ ] Every first roadmap needed a revision (4/4): record which check fires before tuning.
Ingestion polish (T-005, done 2026-11-18):
- [x] Re-check robots.txt and the host gap after a redirect to another host.
- [x] Check Content-Type before cleaning (a PDF would be cleaned as HTML).
- [x] A document that now yields zero chunks keeps its stale processed JSONL.
- [x] Make the index rebuild atomic (build a new collection, then swap via an alias).

## Later
Interview practice with feedback, multi-JD comparison, resume alignment, progress tracking,
multi-user accounts.

## Bugs
None open.
