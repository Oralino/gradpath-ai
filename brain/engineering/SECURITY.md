# SECURITY.md
GradPath's own threat model: for each threat in the owner's reference guides
([`../security/`](../security/README.md)), whether it applies here, what defends against it today
(with the file), what is missing, and when that gets done. The guides explain the threats; this file
applies them. Architecture is in [ARCHITECTURE.md](ARCHITECTURE.md), open work in
[`../work/TASKS.md`](../work/TASKS.md).

Written 2026-11-18 (Milestone 4); updated 2026-12-01 (T-037) from the code on `main`. Update it when a
milestone changes the attack surface (login, uploads, frontend, deploy).

**Principle (from the guides):** the model is not the security boundary. Limits, ids, routes,
statuses and permissions are decided in our code; the model only fills validated fields.

## Attack surface today
- **API** (`api/`): `/api/chat`, `/api/jobs/analyze`, `/api/assist`, `/api/career/prepare`,
  `/api/career/runs` (start) and `/api/career/runs/{id}` (poll), `/api/profile/from-resume`,
  `/api/profile/extract-text` (T-032: memory-only PDF/DOCX text extraction),
  `/api/health` and `/api/search` (T-018: no model call, the owner's
  Voyage key, per-IP limited); `/api/auth/*` (T-026: Sign in with GitHub); live routes behind
  a GitHub sign-in (one signed session cookie); no CORS middleware, an Origin check on POSTs
  (T-018 step 8). Deployed on Render behind Vercel (T-020). Browser relay (T-029 step 2):
  `/api/relay/runs` (start), `/api/relay/runs/{id}` (poll) and `/api/relay/runs/{id}/replies`,
  where the visitor's browser answers the run's model calls; see "Browser relay" below.
- **Frontend** (`frontend/`, Milestone 6): Next.js pages that call same-origin `/api/*`, which Next
  forwards to the API, so the backend address stays server-side. The profile and the last plan stay
  in the browser (localStorage / sessionStorage) and leave it only inside a request the visitor makes.
- **Model calls**: Claude through Claude Code (local, Pro plan) or the Anthropic API; Voyage for
  embeddings. Three external services receive data: Anthropic, Voyage, LangSmith (opt-in tracing).
- **Ingestion** (`ingestion/`): fetches approved URLs from `knowledge_base/source_manifest.csv`, run
  by the owner only.
- **Vector store**: local Qdrant in file mode (`backend/data/qdrant/`, no network port).
- **Modes** (T-018, T-034): `APP_MODE` local / live, default live (demo mode removed 2026-12-01).
  Outside local every model route needs sign-in set up on the server (503 `signin_unavailable`),
  a GitHub session (401) and, for the Anthropic routes, a key (`api/deps.require_model_routes`);
  any other mode value answers 403 (deny by default). Sign-in settings are all or nothing: none
  starts with the model routes off, a partial set stops startup (`api/main.check_live_settings`).
- **Built**: visitor keys (T-018), deploy (T-020), GitHub sign-in (T-026), provider relay (T-029/T-031),
  file uploads (T-032: memory-only PDF/DOCX resume text extraction).

Status key: ✅ defended · ⚠️ gap, fix now · 🕒 applies from a later milestone · — does not apply.

## 01 Web application threats

| Threat | Status | Where / defence today | Gap and when |
|---|---|---|---|
| SQL injection | — | No SQL database. Qdrant is queried through its client with typed filters, never string-built queries. | If a database is added (accounts, Later), parameterised queries only. |
| XSS | ✅ | API returns JSON only; model text is bounded (1,000 chars, router reason 200). The frontend follows strict plain-text rendering (React escaping, no `dangerouslySetInnerHTML`, no raw-HTML markdown: only the safe subset in `frontend/lib/modelText.ts` rendered as fixed React elements, links stripped to text); links only `http(s)` (`frontend/lib/safeUrl.ts`) and only `source_url` values from the manifest. Enforcing nonce-based Content-Security-Policy (`frontend/proxy.ts` + `api/main.py`, T-030, enforcing by default since T-037; none on the local `next dev` server, T-039). Regression tests (T-040): HTML/script payloads in a saved profile and in a resume import render only as text (`components/injectionFixtures.ts`). | Keep plain-text rendering and URL checks on any new UI components. |
| CSRF | ✅ | One cookie since T-026 (`gp_session`, SameSite=Lax: browsers don't send it on a cross-site POST); the visitor key is a custom header a form can't set, and every model route needs it; FastAPI rejects every content type a form can send (measured: `text/plain`, url-encoded, multipart, none -> 422); `OriginCheck` refuses a POST whose `Origin` isn't in `ALLOWED_ORIGINS` (403, before anything runs); no CORS middleware, so cross-origin reads and preflights get no permission (T-018 step 8, `test_cross_site.py`). | Deployed Vercel site verified 2026-12-01: forged foreign `Origin` returns 403 `cross_site`. Preview deployments get 403 unless listed. |
| SSRF | ✅ | `ingestion/fetch.py`: only manifest URLs with status `approved`; robots.txt re-checked on every redirect hop; content-type allow-list; at most 5 redirects. Users can't submit URLs. | Fixed in T-007: every URL and redirect hop must be https on port 443 and a manifest host; private, numeric and localhost hosts refused. Known limit: no DNS check of a manifest host. |
| Path traversal | ✅ | `workflows/cli.py` `out_allowed`: a real profile's results only under `private/`; `evaluation/workflow_eval.py` `load_profile` refuses paths outside the repo. The API takes no file paths. | Uploads (7) never use a client file name as a path. |
| Unsafe file uploads | ✅ | DOCX XML is parsed with entities off (`python-docx` `resolve_entities=False`): a test plants an external entity pointing at a server file and checks it never reaches the text (T-040). T-032 / T-037: `POST /api/profile/extract-text` handles PDF and DOCX in memory only (multipart parsed directly into bytearray; zero disk temp files at any size). Enforces 2 MB body size limit (handler read cap + middleware exception), magic bytes (`%PDF-` / `PK\x03\x04` + `word/document.xml`), DOCX zip-bomb decompression caps (5 MB uncompressed checked both in central directory and by streaming real decompressed bytes in 64 KB chunks so spoofed headers are rejected, 200 entries), max 10 PDF pages. Runs in a worker thread (`anyio.to_thread.run_sync`) with concurrency capped at 2 (`limits.EXTRACT`, else 503). Files are never written to disk, never executed, never served back, and never logged. | Verified in `test_resume_extract.py`. |
| Remote code execution | ✅ | No `eval`, `exec`, `pickle`, `shell=True` or `yaml.load` in `src/` (re-checked 2026-12-01). Models have no tools (see 07 Excessive agency). | Keep it that way; the release secret scan greps for these. |
| Insecure deserialization | ✅ | JSON only, parsed by Pydantic with `extra="forbid"` on every request body. | — |
| Security misconfiguration | ✅ | Settings typed in `config.py`; secrets are `SecretStr`; `.env` gitignored. Security headers (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, HSTS on Vercel) and enforcing CSP (`CSP_REPORT_ONLY=true` opts into report-only, T-037) on every page and API reply (pages served by the local `next dev` server get no CSP, T-039) (`next.config.ts`, `frontend/proxy.ts`, `SecurityHeaders` in `api/main.py`). Debug off; `/docs`, `/redoc`, `/openapi.json`, `/api/debug/forwarded`, `/api/demo` return 404 through the site (`SiteOnly` refuses direct Render calls). | Verified on live site 2026-12-01. |

## 02 Authentication and access control

There are no accounts or passwords. Since T-026 live mode has a sign-in (GitHub OAuth) and one
session cookie; the rows below say how each threat applies to it.

| Threat | Status | Rule for Milestone 7 |
|---|---|---|
| Brute force, password spraying, credential stuffing | ✅ | No passwords at all since T-026 (the T-018 passcode and its per-IP lock are gone): GitHub does the authentication. The session cookie is HMAC-SHA256 signed with a 32+ character `SESSION_SECRET` (constant-time compare), so guessing one is hopeless and a forged cookie locks nobody out. Sign-in routes have a per-IP limit (10/min, 50/day). |
| Session hijacking, session fixation, login CSRF | ✅ | T-026: `gp_session` is HttpOnly, Secure, SameSite=Lax (Strict would drop the cookie on GitHub's redirect back), 1 day, signed with a purpose so the sign-in cookie can't pass as it; a new value at every sign-in (no fixation: the server never accepts an unsigned id). Login CSRF: a random `state` in a signed 10-minute cookie must match the callback (constant time), plus PKCE. No open redirect: every redirect is built from `PUBLIC_SITE_URL`. Known limits: sign-out deletes the browser's cookie but a copied cookie stays valid for its day (block the numeric id, or change `SESSION_SECRET` to sign everyone out); the GitHub token is never stored or logged and carries no scopes (public profile only), but is not revoked and doesn't expire (an OAuth App has no expiry setting; the 8-hour expiry is a GitHub App option, checked 2026-11-28); the visitor can revoke it under GitHub → Settings → Applications. |
| Privilege escalation, broken access control | ✅ | One role (visitor). Settings that cost money (revision limit, model choice, mode) come only from server settings, never from the request (`api/career.py`, `config.py`). |
| IDOR / BOLA | ✅ | Live mode (T-018 step 5): each run is bound to the key that started it (HMAC owner tag; another key gets the same 404 as an unknown id). Run ids (T-016): random uuid4, validated, not listable, the same 404 for unknown/expired/malformed; a run record never holds the posting or profile; the result (profile-derived reasoning) is kept in memory for 15 min after the run, at most 20 runs. Anyone holding a run id can read that result until it expires. Guide 02 says unguessable ids aren't access control: done for live mode (above); local mode stays unbound (one user). |

## 03 API security

| Risk | Status | Where / defence today | Gap and when |
|---|---|---|---|
| Input validation | ✅ | Pydantic schemas with bounds: resume text 100–15,000 (stripped), question 2,000, job description 50–20,000, profile 20,000 total (projects and roles have no count cap; the total bounds them, T-038), corrections 10 × 500, router message 3–2,000 (whitespace-only refused). | — |
| Mass assignment | ✅ | `extra="forbid"`; the workflow refuses node writes to protected keys (`workflows/graph.py` `_wrap`). | — |
| Excessive data exposure | ✅ | Fixed error messages (`api/main.py`); exception text never returned; results are typed response models. 422s carry only `loc`/`msg`/`type`: no `input` or `ctx`, unknown field names and non-identifier locations masked (`safe_validation_errors`, T-018 step 6). | — |
| Resource limits | ✅ | Concurrency caps (`api/limits.py`: chat 2, jobs 1, career 1, search 2, extract 2, else 503); source search embeds without waiting or retrying (`ThrottledEmbeddings.embed_query_now`: a full Voyage window or a 429 answers 429 at once, one Voyage request at most, T-018); revision limit 0–3; recursion backstop. | Workflow time budget done (T-006: 300 s, then a labelled fallback); per-IP rate limits done (T-018 step 7, `api/ratelimit.py`). |
| Inventory | ✅ | Routes listed in `test_mode_guard.py` (resume import T-014; run start and poll T-016; `/api/search`, T-018; relay T-029; text extraction T-032). `test_mode_guard.py` fails if either an OpenAPI route or a hidden `include_in_schema=False` route (T-037) is added without being listed. | Keep the list in ARCHITECTURE.md current. |

## 04 Network and infrastructure

| Threat | Status | Defence / plan |
|---|---|---|
| DDoS, abuse of model routes | ✅ | Concurrency caps, per-IP and per-user limits, and model routes only behind GitHub sign-in (live is the default; with no sign-in settings they stay off). Free tiers cap the damage: no payment method anywhere (owner rule), so nothing can bill. |
| MITM | ✅ | HTTPS on Vercel and Render (HSTS `max-age=63072000; includeSubDomains; preload`); Anthropic, Voyage and Qdrant Cloud clients use HTTPS. Ingestion: https only (T-007). |
| Exposed services | ✅ | Local Qdrant is a file, not a server; the API listens on localhost in development; Render sits behind `SiteOnly`. |
| Supply chain | ✅ | Exact pins in `uv.lock`, `uv sync --locked` in CI, GitHub Actions pinned to commit SHAs. CI scans the API image with Trivy on every push (T-020 step 5): fails on any HIGH or CRITICAL that has a fix, and on any CRITICAL at all; Debian's security fixes are installed at build time and the unused `pip` is removed. `pip-audit` and `npm audit` clean on 2026-12-01 (Dependabot alert #1 fixed in T-036). | Accepted, no fix published yet (2026-11-28, 13 distinct HIGH in Debian 13 base packages): util-linux mount and nsenter flaws (4), acl, ncurses, sqlite FTS5/session (3), OpenSSL QUIC (2), systemd-homed, perl Archive-Tar. None is reachable by the API (no mounts, logins, QUIC, FTS5 or tar handling); each is picked up by the next build once Debian ships a fix, and CI fails if one stays unfixed after that. Later option: a minimal base image without these packages (Chainguard's free `python:latest` scanned with 0 findings on 2026-11-28, but it is Python 3.15 with no version pinning on the free tier and no shell; see the T-020 ticket). A future accepted CRITICAL goes in `.trivyignore` with a reason and an expiry date. |

## 05 Database and data

| Threat | Status | Defence / plan |
|---|---|---|
| Data breach, exfiltration | ✅ | No personal data stored: the repo holds only fictional sample profiles; the owner's real data lives in `private/` (gitignored, alongside `Test Resume/` since T-037). Nothing is persisted per request. |
| Tampering, poisoning | ✅ | Only owner-approved, licence-checked sources (`source_manifest.csv`, `status=approved`); each chunk keeps its `document_id` and `source_url`; atomic rebuilds via an alias (T-005). Redirects can't leave the approved hosts (T-007). |
| Backups | ✅ | The index is rebuildable from the manifest and the embedding cache; code and labels are on GitHub. |
| Cryptography | ✅ | Secrets only in `.env` locally and the hosts' environment settings when deployed; TLS in transit. |

## 06 Human and organisational

Solo project, so the realistic risks are a phished account or a leaked key.
- Two-factor authentication on GitHub, Anthropic, Voyage and LangSmith **(owner)**.
- Keys only in `.env`; the release checks scan diffs, logs and commit messages.
- Ransomware or a lost PC: everything but `.env` and `private/` is on GitHub; keep your own backup of
  `private/`.

## 07 AI, LLM and RAG

| Threat | Status | Where / defence today | Gap and when |
|---|---|---|---|
| Direct prompt injection | ✅ | User text is data in delimited blocks (`workflows/prompting.py` `block()`, `rag/answer.py`); the router HTML-escapes the whole message and the model only names a `kind`, while code picks the route (`router/route.py`). Ids, statuses, pass/fail and limits are decided in code. Tested: `test_router.py`, the wf-004 injection eval case. | — |
| Indirect prompt injection | ✅ | Retrieved chunks and postings are wrapped and labelled as data; models have no tools, so injected text can only bend wording. | Fixed in T-008: untrusted text is NFKC-normalised and stripped of invisible format characters, and any tag opener (or a look-alike bracket) followed by one of our tag names is neutralised. |
| RAG poisoning | ✅ | See 05 Tampering: approved sources only, provenance per chunk, rebuild and rollback. | A diff review of changed chunks on re-ingest (Later). |
| Sensitive information disclosure | ✅ | No secrets in prompts. Logs record exception types, indices, and counts only (`jobs/analyze.py` and `rag/answer.py` updated in T-037; router, workflow retry filter, API handlers). Tracing redacts and is off for visitors (`tracing.py`). Voyage receives questions and requirement text, not the profile; Anthropic receives the job description and profile (needed for the task). Resume import (T-014, T-031): the pasted resume goes to the fast model once (via direct Claude call or relay `kind="resume"` for Ollama/llama.cpp), under `tracing_context(enabled=False)` (tested, also through `ChatClaudeCode`), is never logged or stored, and model/SDK errors are logged by type only; contact details are dropped by the prompt and scrubbed in code. | Live mode (T-018 step 5, verified 2026-12-01): the key travels in the `X-Anthropic-Key` header, is shape-checked, passed only to the model client and never logged, stored, traced or returned (`test_visitor_key.py`); live refuses to start with a server key; the anthropic/httpx loggers are capped at WARNING. |
| Cross-tenant leakage | — | Single shared public corpus; no user documents are indexed. | Rule: uploads are never added to the shared collection. |
| Vector database attacks | ✅ | Local file store locally; Qdrant Cloud key only on the Render server (separate from PC dev key). | Read-only Qdrant serving key remains an optional future check. |
| Excessive agency | ✅ | No model has tools: `ChatClaudeCode` runs with `tools=[]`, `setting_sources=[]`, `max_turns=3` (`providers/claude_code.py`). Every output is a validated Pydantic model; nothing the model says triggers an action. | Keep: any future tool needs an allow-list and server-side checks. |
| Insecure output handling | ✅ | Outputs validated; ids filtered to known facts and chunks; model text bounded; the frontend renders it as text (see XSS). | — |
| Unbounded consumption | ✅ | Size limits, concurrency caps, revision limit, `max_turns`, one batched Voyage call per request; per-IP limits (T-018 step 7). The owner's Voyage key (T-020 step 2): every server-paid query embedding spends from a daily (300) and lifetime (20,000) budget stored in Qdrant, so restarts don't reset it, and search fails closed when it's spent (`retrieval/budget.py`); repeated questions reuse a cached vector keyed by a hash, with no query text stored (`retrieval/query_cache.py`); `SEARCH_ENABLED=false` turns public search off. | Time budget done (T-006). |
| System prompt leakage | ✅ | The prompts are public in the repo by design; none holds a secret or a rule that security depends on. | — |
| Model supply chain, theft, poisoning | — | Hosted models only; no model files, no fine-tuning. Libraries pinned (see 04). | — |
| Hallucination | ✅ | Answers only from retrieved evidence, citations checked in code, abstention below the 0.45 threshold, critic + revision, evaluations in EVALUATION.md. | Grounding check beyond citation ids (TASKS). |

### Browser relay (T-029 step 2, `providers/relay.py`, `api/relay.py`)
For local models the visitor's browser is the model: each model call in a relay run is a prompt
the browser polls for, runs on Ollama or llama.cpp (LM Studio's client is kept, not offered)
and answers. (A browser model, transformers.js, was tested and dropped in T-029 step 4.)

| Threat | Status | Defence |
|---|---|---|
| Someone else's run: reading its prompts (the visitor's posting and profile) or answering them | ✅ | Runs are tied to the GitHub user (`deps.relay_owner`, HMAC of the user id with a per-process secret); another user, an unknown, expired or malformed id all get the same 404. Prompt ids are uuid4 and one reply each. Relay runs have their own store, so career run ids don't work there. Tested in `test_api_relay.py`. |
| A forged or hostile reply | ✅ | The reply only shapes the visitor's own run. It is bounded (20,000 characters, the 256 KB body cap), its `<think>` block is stripped, structured replies are validated by the same Pydantic schemas as Claude's (ids filtered to known chunks, citations checked in code) and the frontend renders model text as text. Never logged: logs hold exception types only. |
| A held server thread (closed tab, slow or silent model) | ✅ | Every wait ends: 420 s per reply (it covers a prompt queued behind another), 90 s without a poll closes the run, the visitor can stop it (`DELETE`), a run deadline (relay budget 900 s + 420 s), at most 40 prompts and 4 waiting. At most 2 relay runs on the server (`limits.RELAY`, apart from the Claude slot) and 1 per user (409). |
| Spending the owner's Voyage budget | ✅ | Live relay runs need a GitHub sign-in (owner decision) and count against the `model` / `workflow` limits like Claude runs; a start is refused (409 / 503) before anything is charged; polls, replies and cancels have their own `relay` bucket (300 a minute per IP, 150 per user: a refused poll would look like a closed tab). Searches still go through the persistent Voyage budget. |
| Visitor data reaching LangSmith | ✅ | Live mode forces tracing off; relay prompts are built from the same chains. |
| Another website using the visitor's local model server (it answers any page the browser is on) | ⚠️ advice | GradPath can't set the visitor's server. The setup help tells them to allow only this site: Ollama's `OLLAMA_ORIGINS`, and for llama.cpp `--cors-origins <site>`, with a warning, because llama-server's default is `*` (its `--help`, build 12835). Strata (T-042): `"cors_origins": ["<site>"]` in the model's run config; checked 2026-12-01 that its terminal server then answers only that site (an unlisted origin's `POST` got 403). Checked 2026-11-28: with `--cors-origins http://localhost:3001`, another origin's GET got 403 and its preflight named only :3001. The page itself only calls `localhost` or `127.0.0.1` (CSP3 `connect-src` rejects bracketed IPv6 literals like `[::1]`; `localhost` resolves to IPv6 automatically), with no cookies, no referrer and no redirects (`lib/localModels.ts`). Model names (llama.cpp: the file path) stay in the browser. |

## 08 Testing and operations
- **Tests:** injection cases in `test_router.py` and the workflow tests (`test_workflow_*.py`); eval case
  wf-004; routing labels rt-026 to rt-028.
- **Logging:** types, indices, and counts only, never prompts, model text, or exception text; route log in `logs/routes.jsonl` (T-006), `gradpath.*` INFO logging configured (T-027).
- **Incident response (solo):** if a key leaks, revoke it at the provider first, then remove it from
  history; record what happened in a bug ticket.

## Release security checklist
From guide 09, narrowed to this app. Run before each release; the project's release checks in
`CLAUDE.md` point here.
- [x] Every request body is a Pydantic model with bounds and `extra="forbid"`.
- [x] No stack traces or exception text in responses, or in logs for model/SDK/validation errors (other unexpected errors log traceback server-side only).
- [x] Model and retrieved text enters prompts only through the delimiting helpers.
- [x] Models have no tools; outputs are validated before use.
- [x] Concurrency, size, revision and time limits in place.
- [x] Secret scan: diff, logs, commit messages; no `.env` tracked.
- [x] `uvx pip-audit` and `npm audit` clean (re-checked 2026-12-01; Dependabot alert #1 fixed in T-036); CI's Trivy gate green.
      Trivy (free image CVE scan, locally or as a CI job) was also recommended to the owner:
      decide it with `pip-audit` and `npm audit` in T-020 step 5.
- [x] From Milestone 6: model text rendered as text; links `http(s)` only.
- [x] From Milestone 7: auth on model routes, per-IP limits, `OriginCheck` (`ALLOWED_ORIGINS`), visitor key never
      logged or traced, the API starts with no settings (live, features off; T-034), and the
      deployed `/api/health` reports `signin_enabled` and `models_enabled` true (a blank or
      misspelled sign-in setting starts the site with sign-in off, silently; padded OAuth id/secret
      rejected since T-035).
- [x] From Milestone 8 (re-checked 2026-12-01): HTTPS only (308 + HSTS), basic security headers
      and enforcing nonce-based CSP (`CSP_REPORT_ONLY` defaults enforcing since T-037; off only under
      `next dev`, T-039), `/docs`
      unreachable on the deployed site, separate dev and prod keys (Voyage: `gradpath-server` on
      Render; Qdrant: `render-api` on Render, the PC keeps its own key). GitHub secret scanning,
      push protection, dependency graph and Dependabot alerts turned on by the owner.
- [x] GitHub sign-in (T-026, checked 2026-11-28): the OAuth App's callback is exactly
      `PUBLIC_SITE_URL/api/auth/github/callback` (no token-expiry option exists for an OAuth App:
      see the session row above); the client
      secret and `SESSION_SECRET` only in Render's dashboard; a real sign-in through the deployed
      site sets `gp_session` (Vercel's rewrite passes the redirects and both Set-Cookie headers);
      Render's logs show no code, state, login or id (`RedactAuthQuery`); `LIVE_PASSCODE` deleted.
- [ ] Live deploy, Voyage (T-020 step 2): the server uses its own revocable Voyage key; the
      budget numbers (`EMBED_BUDGET_DAILY`, `EMBED_BUDGET_TOTAL`) are set on purpose; a restart
      keeps the counts (check on the deployed site); the owner knows `SEARCH_ENABLED=false`.
      One server instance only: the counters are read once per UTC day and written back, so two
      instances (a second Render instance, a long deploy overlap) would overwrite each other's
      counts. Live refuses a local Qdrant folder (`QDRANT_URL` required; without it the knowledge base stays closed, T-034). Known limit:
      live-mode plans spend from the same daily budget (about one embedding per skill), so
      signed-in visitors can use up the day's public searches.
- [ ] Live deploy (T-018): exactly one uvicorn worker (the run store, run-owner secret and slots
      are per process); never `--log-level trace`; no proxy or platform log format that records
      request headers (`X-Anthropic-Key`); `ANTHROPIC_BASE_URL` / `ANTHROPIC_API_URL` unset (live
      refuses to start otherwise).
- [x] Live deploy, site only (T-020 step 4, checked 2026-11-28): straight at the Render URL every path but
      `/api/health` answers 403 `site_only` (`/docs` and `/openapi.json` included);
      the site works. Changing the secret: set the new value in Render and Vercel, then
      redeploy Vercel; until both match, the site answers 403 `site_only` (a short outage, never
      an opening).
      **Runbook, secret mismatch.** Symptom: every action on the site shows "The site can't
      reach its server right now". Render's logs (search `wrong site secret`) show the one-time
      warning; no such line means Vercel sends no secret at all (missing or badly pasted, so
      `proxy.ts` treats it as unset). Fix (owner): copy the value from Render (the source of
      truth), paste it into Vercel's `PROXY_SHARED_SECRET` with no surrounding spaces, redeploy
      Vercel, then reload the site and run a search. If the value may have leaked, Generate a
      new one in Render first. Emergency switch: delete `PROXY_SHARED_SECRET` in Render only; the
      site works at once, but until it's restored direct calls are not blocked and visitors
      share one rate-limit bucket. (Rejected for now, owner 2026-11-28: zero-downtime rotation
      through a `PROXY_SHARED_SECRET_PREVIOUS`; reasons in the T-020 ticket.)
- [x] Live deploy, client address (T-020 step 4, checked 2026-11-28): `PROXY_SHARED_SECRET` set to the same 32+
      character random value in Render and Vercel (server settings only, never a `NEXT_PUBLIC_`
      name; not in `.next/static`); through the site the debug page's `rate_limit_key` is the
      visitor's real public IP even with a forged `X-Forwarded-For`; straight at the Render URL a
      forged `X-GradPath-Client-IP` is ignored; no response, log or page shows the secret;
      `DEBUG_FORWARDED` off again afterwards (or the page removed).
- [ ] Live deploy, proxy (T-018 step 7 review): check the real `X-Forwarded-For` chain on Render
      before setting `TRUSTED_PROXY_HOPS` (too low: every visitor shares one address, so the
      per-IP limits, sign-in's included, hit everyone at once; too high: a client-written entry
      is trusted); run uvicorn with `--no-proxy-headers` (verified in `backend/Dockerfile`) and no
      `FORWARDED_ALLOW_IPS=*`; `/docs`, `/redoc`, `/openapi.json` unreachable on the deployed site
      (verified 404 on 2026-12-01).
