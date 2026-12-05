# DONE.md
Finished work and releases, newest first; closed tickets are linked here. Open work is in `TASKS.md`.

## 2026-12-05
- [T-044 Roadmap sources on a local model](tickets/done/T-044-local-roadmap-sources.md): a Plan run on Ollama showed no sources on any roadmap item, so the critic blocked the plan. Local servers turn the JSON schema into a grammar that writes optional fields last and lets the model skip them; `resource_chunk_ids` has a default, so it was optional. The relay now sends a schema with every field required (replies still validated against the real models). Not reproduced locally (the cause is the most likely one, not proven); the deployed run after the fix finished "Checked" with sources on all 9 items. Tests: 1034 backend passed. Merged in [#37](https://github.com/Oralino/gradpath-ai/pull/37).
- [T-042 llama.cpp / Strata option](tickets/done/T-042-strata-option.md): the llama.cpp option is now "llama.cpp / Strata"; Strata reuses the llama.cpp client (models list, no-thinking chat and strict json_schema checked on the owner's PC), and its help gives the `strata launch` + `cors_origins` steps the deployed site needs (the desktop app's address refuses other sites without a key). No key support (visitor key handling). Tests: 483 frontend passed. Merged in [#33](https://github.com/Oralino/gradpath-ai/pull/33); the owner still runs a full Ask with Strata on the deployed site.
- [T-043 Flaky resume import replace-dialog tests](tickets/done/T-043-flaky-resume-import-test.md): `showModal()` opens the dialog before React renders the cleared resume box and the pending import, so two tests (relay and non-relay) sometimes read stale text or clicked "Replace" too early (about 1 run in 6). Each wait for the open dialog now also waits for the cleared box; test-only. Tests: 20/20 repeat runs, 483 frontend passed. Merged in [#34](https://github.com/Oralino/gradpath-ai/pull/34).

## 2026-12-01
- [T-041 Corpus expansion to 50 documents & full-stack copy](tickets/done/T-041-corpus-expansion.md): approved and ingested 21 new sources (157 pages total, `1,700 -> 3,657` chunks across 50 indexed documents; new `frontend_engineering` collection; MDX comment stripping in `clean.py`), synced Qdrant Cloud (`3,657` points), updated user-facing copy from backend-only to full-stack (`frontend`, `NOT_COVERED`, `README.md`, `REQUIREMENTS.md`), and ran retrieval eval v1.4 (`Recall@5 0.956`, `MRR 0.972`, `75%` uncovered rejected). Opened in [#32](https://github.com/Oralino/gradpath-ai/pull/32).
- [T-040 Injection regression tests](tickets/done/T-040-injection-regression-tests.md): after an audit found no HTML-injection or XXE hole, tests pin it: HTML/script payloads in a saved profile and in a resume import render only as text, and a DOCX external entity never pulls a server file into the text. Tests: 1032 backend passed, 483 frontend passed. Merged in [#31](https://github.com/Oralino/gradpath-ai/pull/31).
- [T-039 No CSP on the local dev server](tickets/done/T-039-dev-server-csp.md): `proxy.ts` sends no page CSP and no nonce when `NODE_ENV` is `development` (`next dev` only); production builds inline `production` and keep enforcing. Removes ~70 dev-tool console errors per page. Tests: 481 frontend passed. Merged in [#29](https://github.com/Oralino/gradpath-ai/pull/29).
- [T-038 Projects and Experience follow the resume](tickets/done/T-038-dynamic-profile-rows.md): no fixed cap of 6 on profile projects and experience (schema, resume import, form); the whole-profile size cap, raised from 12,000 to 20,000 characters, is the only bound. The form heading shows a plain count. Tests: 1031 backend passed, 480 frontend passed. Merged in [#28](https://github.com/Oralino/gradpath-ai/pull/28).
- [T-037 Security audit hardening](tickets/done/T-037-security-audit-hardening.md): hardened `_extract_docx` with a `ZIP_STORED`/`ZIP_DEFLATED` allowlist and 64 KB streaming decompressed-byte + CRC verification; redacted `r.skill` and `invented` IDs from warning logs; added hidden-route inventory test (`test_mode_guard.py`); flipped CSP default to enforcing unless `CSP_REPORT_ONLY=true`; added `Test Resume/` to `.gitignore`; updated `Dockerfile` comment and `SECURITY.md`. Tests: 1029 backend passed (`local` and `live`), 480 frontend passed, `pip-audit`/`npm audit` clean.
- [T-036 Update cross-spawn for CVE-2026-137199](tickets/done/T-036-cross-spawn-cve.md): resolved Dependabot alert #1 (`GHSA-ghv9-86vm-4v8m` / `CVE-2026-137199`, transitive dev dependency via `eslint`) by updating `cross-spawn` from `7.0.6` to `7.1.2` in `frontend/package-lock.json` (`package.json` untouched). `npm audit` found 0 vulnerabilities; frontend lint, typecheck, 480 tests, and webpack build passed.
- [T-035 T-034 review follow-ups](tickets/done/T-035-t034-followups.md): reject whitespace-padded and control-char `GITHUB_CLIENT_ID`/`GITHUB_CLIENT_SECRET` at startup in `check_live_settings`; wrap Ask, Job Analysis, and Plan forms (plus Plan corrections) in `<fieldset disabled>` linked via `aria-describedby="mode-note"` when a live server has no model features (`Edit profile` links remain active); updated `README.md`, `CLAUDE.md`, and `DESIGN.md`. Tests: 1024 backend passed (`local` and `live`), 480 frontend passed.
- [T-034 Remove demo mode](tickets/done/T-034-remove-demo-mode.md): demo mode, `demo_runs/` and the recorded examples removed (owner decision); `APP_MODE` is local or live, default live, which starts with nothing set up and keeps missing features off (503 `signin_unavailable` / `retrieval_unavailable`; `/api/health` reports `signin_enabled` and `models_enabled`). New release check: the deployed health shows both true. Merged in [#24](https://github.com/Oralino/gradpath-ai/pull/24).
- [T-033 Profile row titles and collapsible sections](tickets/done/T-033-profile-collapsible-sections.md): row titles moved from a fieldset legend (drawn on the border) into a `<summary>` inside the box; every profile section and Project/Experience row is collapsible, with Expand all / Collapse all, and errors open the section that holds them. Merged in [#23](https://github.com/Oralino/gradpath-ai/pull/23).

## 2026-11-30
- [T-032 PDF/DOCX resume upload & extraction](tickets/done/T-032-resume-upload-and-extraction.md): Added memory-only `POST /api/profile/extract-text` (2 MB cap, magic bytes, DOCX zip-bomb defense, 10-page PDF limit, `limits.EXTRACT` concurrency cap), multi-line Education (up to 500 chars), required `ExtractedProfile` schema fields, and verbatim multi-line Projects/Experience bullet extraction (`scrub_multiline()`). Tests: 1041 backend passed, 479 frontend passed.
- [T-031 Local models in resume import](tickets/done/T-031-resume-local-providers.md): Extended `/api/relay/runs` (`kind="resume"`) and `ResumeImport.tsx` so Profile supports Claude, Ollama, and llama.cpp, plus updated `SignInNotice` copy.
- [T-027 App INFO logs](tickets/done/T-027-app-info-logs.md): Configured the `gradpath` logger at INFO with a single stderr handler using uvicorn's `DefaultFormatter` (idempotent across app creations, caplog propagation preserved). Privacy audit of all 15 `log.info` call sites confirmed 0 leaks. Tests: 1011 passed, 1 skipped.
- **PR #20 merged into `main` (`6076780`) and live on Render + Vercel:** Merged Milestone 9 (T-029 LLM provider layer) and T-030 (Content-Security-Policy). Render and Vercel production branches switched back to `main` and verified live. Production verification confirmed CSP Report-Only active with 0 violations; browser console warning for invalid `http://[::1]:*` in `connect-src` identified for cleanup on `fix/t-027-csp-polish`.

## 2026-11-29
- [T-030 Content-Security-Policy](tickets/done/T-030-content-security-policy.md): Implemented nonce-based CSP for the frontend (middleware / proxy) and strict CSP for the backend API. Report-Only phase by default via `CSP_REPORT_ONLY` env var. Merged in PR #20 (`6076780`).
- [T-029 LLM provider layer](tickets/done/T-029-llm-provider-layer.md): Visitors choose between Claude API (visitor key) or local models (Ollama, llama.cpp on `localhost`) via browser relay. Modal provider picker dialog, 7B model size recommendation for Plan. Merged in PR #20 (`6076780`).

## 2026-11-28
- [T-020 Milestone 8, deploy](tickets/done/T-020-deploy.md): GradPath live at
  `gradpath-ai-phi.vercel.app` on free tiers (Vercel, Render running the API's Docker image,
  Qdrant Cloud); Voyage budget and cache, Sign in with GitHub, the site vouching for visitor
  addresses, direct calls to Render refused, Trivy in CI, security headers, release checks, public
  README. Merged in [#19](https://github.com/Oralino/gradpath-ai/pull/19). CSP deferred to T-030.
- [T-028 Waking-up screen](tickets/done/T-028-wake-up-screen.md): while the API wakes from
  Render's free-tier sleep (measured 43 s), a full-page "Waking up AI braincells..." screen with
  an animated nerve-cell drawing and a timer; retries for 3 minutes, then "The braincells didn't
  wake up." with Try again and a link to the issues. Designed by design-advisor, approved by the
  owner from a mock-up. On the Milestone 8 branch (`255e885`, `c72686c`).
- [T-026 Sign in with GitHub](tickets/done/T-026-github-sign-in.md): live mode's shared passcode
  replaced by a GitHub sign-in (OAuth App with PKCE, accounts 30+ days old, 1-day signed cookie,
  per-user limits). Checked with the owner's real sign-in on the deployed site; `LIVE_PASSCODE`
  deleted. On the Milestone 8 branch (`3bed7f9`, `09e8744`, `eba80cc`).

## 2026-11-27
- [T-025 Slim API image](tickets/done/T-025-slim-api-image.md): the Docker image installs only the
  API's runtime set (dependency groups `local`, `eval`, `ingest` left out): 1.27 GB -> 560 MB
  unpacked, deployed on Render. On the Milestone 8 branch (`0995875`, `8cf9f8a`).

## 2026-11-21
- [T-022 Same-label chips told apart](tickets/done/T-022-same-label-resources.md): chips that share
  "title: section" in one list add the page name, e.g. "(docker overview)". Merged in
  [#16](https://github.com/Oralino/gradpath-ai/pull/16) (`6c4148d`).
- [T-023 Monitoring sources](tickets/done/T-023-monitoring-coverage.md): Prometheus (Apache 2.0) and
  OpenTelemetry (CC BY 4.0) docs added, 1,700 chunks; retrieval eval unchanged; a monitoring
  question now gets a cited answer. Merged in [#15](https://github.com/Oralino/gradpath-ai/pull/15)
  (`2329f3a`).
- [T-024 Answers may fill gaps again](tickets/done/T-024-answer-gap-filling.md): the no-advice rule of
  T-019 removed after the owner's local test; 172/178 claims supported, refusals unchanged.
  Merged in [#14](https://github.com/Oralino/gradpath-ai/pull/14) (`49da242`).
- [T-021 One topic of a job gets an answer](tickets/done/T-021-topic-routing.md): the whole-job rule
  needs whole-job wording; routing eval 36/36. Merged in
  [#13](https://github.com/Oralino/gradpath-ai/pull/13) (`15879f5`).
- **Milestone 7 (demo and live modes) finished:** [T-018](tickets/done/T-018-demo-live-modes.md).
  Demo mode with recorded runs and no keys, live mode on a visitor's own key, source search,
  passcode and per-IP limits, Origin check, the answer eval and grounding check; release checks
  recorded in the ticket. Merged to `main` in [#11](https://github.com/Oralino/gradpath-ai/pull/11) (`926fd6c`).
- [T-019 Answers follow the sources](tickets/done/T-019-answers-follow-sources.md): the answer prompt
  forbids advice the evidence doesn't state; unsupported claims 7/166 -> 1/151; the 4 RAG
  recordings re-recorded.

## 2026-11-20
- **Milestone 6 (frontend) finished:** [T-011](tickets/done/T-011-frontend.md). Ask, Job, Plan and
  Profile screens; design critique fixes `e694acb`; release checks recorded in the ticket
  (retrieval re-check `ce9ce74`). Merged to `main` in
  [#8](https://github.com/Oralino/gradpath-ai/pull/8) (`14af492`).
- [T-017 Request bodies reject unknown fields](tickets/done/T-017-request-extra-forbid.md): found by
  the release security checklist; `ChatRequest`, `AnalyzeRequest` and `ResumeRequest` now use
  `extra="forbid"`. `a6d6fcf`.
- [T-016 Background runs + polling](tickets/done/T-016-run-polling.md), `1d1effe`, and the Plan screen
  (T-011 step 10), `1d5c3c3`: live stage progress, honesty states, corrections; real runs via
  `/plan` and Ask.
- Job screen (T-011 step 9), `c160c5d`; [T-015 readable citation links](tickets/done/T-015-readable-citation-links.md), `c839eb2`.
- [T-014 Resume import](tickets/done/T-014-resume-import.md): "Fill from a resume" on the Profile
  screen and `POST /api/profile/from-resume`; one fast-tier call, never traced or stored, contact
  details dropped and scrubbed, limits enforced in code with notes; reviewed twice + QA; checked
  with the fictional resume and the owner's own (kept out of git). `3b4cffd`.
- Profile screen (T-011 step 7), `a4c0ee0`; see the T-011 ticket.
- [T-013 /api proxy timeout](tickets/done/T-013-dev-proxy-timeout.md): Next's proxy cut `/api/*` at
  30 s (a rate-limited answer failed; every workflow run would). `experimental.proxyTimeout` is now
  330 s, above the 300 s run budget; checked with a 40 s stub (200 with the fix, 500 at 30 s
  without). `c15c033`.
- [T-012 Partial answer status](tickets/done/T-012-partial-answer-status.md): RAG answers can be
  `partial` with a "Not covered: ..." sentence; the model writes the sentence, code sets the status,
  downgrades still win. Real runs: `q-031` and `q-049` partial, a fully covered question answered.
  Shown on the Ask screen as "Partial answer" with a caution badge. `0ea9ae7`.

## 2026-11-19
- [T-010 Milestone 5: hybrid retrieval + reranking](tickets/done/T-010-hybrid-retrieval.md): labels
  v1.3 (50 questions); local rerankers (MiniLM, bge) and BM25 + RRF hybrid measured against
  semantic-only; neither helped (semantic Recall@5 0.961 / MRR 0.987 vs hybrid 0.921 / 0.914);
  retrieval stays semantic-only, experiments kept in the eval; 455 tests. Merged as `d8d97b9`.
- Answer-step abstention check (T-010 follow-up): of the 4 near-topic uncovered questions that
  clear the 0.45 threshold, the answer model refused 2 and gave honest, labelled partial
  answers for 2; no invented answer. Results in `../engineering/EVALUATION.md`.
- [T-009 Fill the knowledge-base gaps](tickets/done/T-009-corpus-gaps.md): 10 sources (Docker,
  Kubernetes, GitHub Actions CI/CD, MDN caching, RabbitMQ, Kafka, behavioural interviews,
  LangChain, Hugging Face, OWASP LLM Top 10); docs template markup stripped; 1,592 chunks;
  retrieval labels v1.2. Merged as `6390fef`.

## 2026-11-18
- [T-006 Milestone 4: router + fallback](tickets/done/T-006-router-fallback.md): rules + Haiku router
  (30/30 labels), labelled workflow fallback with a time budget, `POST /api/assist` with a route
  log, threat model `SECURITY.md`; adaptive served 4/4 in the comparison; 425 tests. Merged as `56fd164`.
- [T-008 Tag neutraliser misses invisible and fullwidth variants](tickets/done/T-008-tag-neutraliser-unicode.md):
  untrusted text normalised (NFKC, format characters removed); look-alike openers neutralised.
- [T-007 Ingestion redirects could reach any host](tickets/done/T-007-ingestion-url-allowlist.md):
  https manifest hosts only; private, numeric and localhost hosts refused.
- [T-003 Milestone 3: agentic workflow](tickets/done/T-003-agentic-workflow.md): LangGraph workflow
  (job + profile -> gaps -> roadmap + questions -> critic, bounded revision), `POST
  /api/career/prepare`, workflow CLI and evaluation (4/4 cases), concurrency caps; 251 tests. Merged as `e100ccb`.
- [T-005 Ingestion polish](tickets/done/T-005-ingestion-polish.md): polite redirects, content-type
  check, stale-chunk handling, atomic index rebuild via an alias. Merged as `e100ccb`.
- [T-004 Spaced closing tags slipped past tag neutralising](tickets/done/T-004-spaced-closing-tags.md):
  `< /evidence>` now neutralised in every prompt path (found in the T-003 step 5b review).
- [T-002 Milestone 2: retrieval evaluation + tracing](tickets/done/T-002-retrieval-evaluation.md):
  labelled question set (40), eval runner (Recall@5 0.968, MRR 0.984, threshold 0.45 confirmed),
  LangSmith tracing rules with redaction, GitHub Actions CI; 116 tests. Merged as `93f1b79`.
- Milestone 1 PR merged as `ec3310f`.

## 2026-11-17
- [T-001 Milestone 1: RAG foundation](tickets/done/T-001-rag-foundation.md): provider layer, ingestion
  (956 chunks), retrieval, `POST /api/chat`, `POST /api/jobs/analyze`, code review fixes; 89 tests.
- All source licences confirmed from each project's own licence file; BLS page saved manually
  (the site blocks scripted downloads).
- Project setup: `brain/` docs, `CLAUDE.md`, `README.md`, `.env.example`, `.gitignore`, git repo.
  The original spec moved to `../archive/SPEC.md`.
- Public GitHub repo `Oralino/gradpath-ai`; local pre-commit hook blocks `.env` files.
- Voyage AI and LangSmith (Personal Access Token) keys set in the owner's local `.env`.
- 18 knowledge-base sources in `knowledge_base/source_manifest.csv`, approved by the owner; the Google
  SRE book is link-only (its CC BY-NC-ND licence forbids derivatives, so it is not chunked).
