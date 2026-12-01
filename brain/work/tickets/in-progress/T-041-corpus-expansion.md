# T-041: expand the knowledge base from 29 to 50 documents
Index entries go in `../../TASKS.md` (open) and `../../DONE.md` (closed).

- **Type:** change
- **Status:** in progress
- **Opened:** 2026-12-01 · **Closed:**
- **GitHub Issue:** none

## Summary
Expand the indexed knowledge base from 29 to 50 documents (reaching the 30–50 document target in `../../../product/REQUIREMENTS.md`) across six areas chosen by the owner: the `TASKS.md` depth gaps, authentication & web/API security, networking/Linux/Python concurrency, frontend & full-stack (`frontend_engineering`, a new collection), other backend stacks & APIs (Node.js, Go, GraphQL, gRPC), and AI/LLM engineering (LangGraph, Hugging Face Agents Course, pgvector).

## Decision
- 21 sources (62 pages total, ~1,959 chunks, ~392,776 estimated tokens) proposed in `../../../../knowledge_base/source_manifest.csv` with `status=proposed` and `added_by=owner`. Nothing is downloaded into `knowledge_base/raw/` or embedded until the owner approves the list (`knowledge_base/README.md`).
- **Licences verified on 2026-12-01** from each upstream repository's licence file or README: all commercially permissive (MIT, Apache 2.0, BSD-3-Clause, CC BY 4.0, CC BY-SA 4.0, CC BY-SA 2.5, PostgreSQL Licence, PSF Licence); zero NC/ND sources.
- **Adjustments made during verification:**
  - `db-postgres-locking-explain`: replaced `ddl-constraints.html` with `sql-select.html` because PostgreSQL documents `SKIP LOCKED` (`q-047`) on `SELECT`, not in `explicit-locking.html` (164 chunks, ~32,577 tokens).
  - `fe-react-core`: dropped `you-might-not-need-an-effect.md` (~14,600 tokens) to keep total embedding tokens under 400K (3 pages, 177 chunks, ~39,433 tokens).
  - `sec-owasp-auth-oauth-jwt`: dropped `Session_Management_Cheat_Sheet.md` (~14,503 tokens; cookies/sessions are covered in MDN) to stay under 400K tokens (3 pages, 124 chunks, ~24,666 tokens).
  - Stored canonical MDN URLs after redirect resolution (`Same-origin_policy` and `Transport_Layer_Security` under `/Web/Security/Defenses/`).
- **Proposed sources (21):**
  - `backend_engineering` (11): `devops-kubernetes-lifecycle-probes` (2 pages, 70 chunks, ~15,249 tok), `db-postgres-locking-explain` (3 pages, 164 chunks, ~32,577 tok), `devops-github-actions-events` (1 page, 80 chunks, ~15,963 tok), `be-kafka-design-consumers` (1 page, 89 chunks, ~19,349 tok), `sec-owasp-auth-oauth-jwt` (3 pages, 124 chunks, ~24,666 tok), `sec-owasp-api-top10-details` (6 pages, 53 chunks, ~8,880 tok), `sec-mdn-web-security-cors` (4 pages, 120 chunks, ~22,916 tok), `be-nodejs-async` (3 pages, 73 chunks, ~14,765 tok), `be-go-effective` (1 page, 131 chunks, ~25,384 tok), `be-graphql-learn` (4 pages, 65 chunks, ~13,495 tok), `be-grpc-core` (3 pages, 23 chunks, ~5,058 tok).
  - `technical_fundamentals` (3): `fund-python-concurrency` (3 pages, 84 chunks, ~18,908 tok), `fund-mdn-networking-tls` (4 pages, 54 chunks, ~9,495 tok), `fund-linux-command-line` (1 page, 48 chunks, ~10,540 tok).
  - `frontend_engineering` (4): `fe-typescript-handbook` (4 pages, 143 chunks, ~28,072 tok), `fe-react-core` (3 pages, 177 chunks, ~39,433 tok), `fe-nextjs-app-router` (4 pages, 105 chunks, ~20,473 tok), `fe-mdn-accessibility` (3 pages, 105 chunks, ~21,422 tok).
  - `ai_engineering` (3): `ai-langgraph-workflows` (3 pages, 115 chunks, ~25,833 tok), `ai-hf-agents-course` (5 pages, 48 chunks, ~9,357 tok), `ai-pgvector-search` (1 page, 88 chunks, ~10,941 tok).
- **Phase 2 plan (after owner approval):** flip approved rows to `approved`, run `ingest --only ... --dry-run` to inspect template/HTML cleaning, run `ingest --only ...` to embed new chunks via Voyage (cache serves the existing 1,700 chunks), sync Qdrant Cloud via `copy_index`, relabel the 7 uncovered questions in `evaluation/retrieval_questions.jsonl` now covered (`q-031`, `q-032`, `q-033`, `q-036`, `q-047`, `q-049`, `q-050`) and add replacement near-topic uncovered questions, then re-run `retrieval_eval` and update docs.

## Changes
- Branch: `feat/t-041-corpus-expansion`
- PR:
- Files touched: `knowledge_base/source_manifest.csv`, `brain/work/TASKS.md`, `brain/work/tickets/in-progress/T-041-corpus-expansion.md`
- Commits (hash, message):

## Verification
- Phase 1 HTTP + `robots.txt` + licence + cleaner dry-check: all 62 URLs returned HTTP 200, passed `robots.txt`, and `load_manifest` parsed all 51 manifest rows (`29` approved, `1` link_only, `21` proposed) with `bad_urls=[]`.
- Backend `ruff check .` and `ruff format --check .` passed (125 files); `test_ingestion.py` + `test_evaluation.py` (119 passed) and `test_index_info.py -k "not test_health"` (13 passed, 1 deselected) passed (`TestClient`-based tests skipped in sandbox; GitHub CI runs the full suite on push).
