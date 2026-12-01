# T-041: expand the knowledge base from 29 to 50 documents
Index entries go in `../../TASKS.md` (open) and `../../DONE.md` (closed).

- **Type:** change
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-01
- **GitHub Issue:** none

## Summary
Expand the indexed knowledge base from 29 to 50 documents (reaching the 30–50 document target in `../../../product/REQUIREMENTS.md`) across six areas chosen by the owner: the `TASKS.md` depth gaps, authentication & web/API security, networking/Linux/Python concurrency, frontend & full-stack (`frontend_engineering`, a new collection), other backend stacks & APIs (Node.js, Go, GraphQL, gRPC), and AI/LLM engineering (LangGraph, Hugging Face Agents Course, pgvector).

## Decision
- 21 sources (62 pages total, 1,957 new chunks, ~392,176 estimated tokens) approved by the owner on 2026-12-01 in `../../../../knowledge_base/source_manifest.csv` (`status=approved`, `added_by=owner`).
- **Licences verified on 2026-12-01** from each upstream repository's licence file or README: all commercially permissive (MIT, Apache 2.0, BSD-3-Clause, CC BY 4.0, CC BY-SA 4.0, CC BY-SA 2.5, PostgreSQL Licence, PSF Licence); zero NC/ND sources.
- **Adjustments made during verification & cleaning:**
  - `db-postgres-locking-explain`: replaced `ddl-constraints.html` with `sql-select.html` because PostgreSQL documents `SKIP LOCKED` (`q-047`) on `SELECT`, not in `explicit-locking.html` (164 chunks, ~32,577 tokens).
  - `fe-react-core`: dropped `you-might-not-need-an-effect.md` (~14,600 tokens) to keep total embedding tokens under 400K (3 pages, 176 chunks, ~38,888 tokens).
  - `sec-owasp-auth-oauth-jwt`: dropped `Session_Management_Cheat_Sheet.md` (~14,503 tokens; cookies/sessions are covered in MDN) to stay under 400K tokens (3 pages, 124 chunks, ~24,666 tokens).
  - Stored canonical MDN URLs after redirect resolution (`Same-origin_policy` and `Transport_Layer_Security` under `/Web/Security/Defenses/`).
  - Added `MDX_COMMENT_RE` stripping outside code fences in `backend/src/gradpath/ingestion/clean.py` so React/Next.js/GraphQL MDX heading comments (`{/* ... */}`) are removed without touching any of the 29 existing documents.
- **Full-stack copy update (owner request, 2026-12-01):** updated backend-only wording to full-stack software engineering across `frontend/app/page.tsx`, `frontend/app/layout.tsx`, `frontend/lib/examples.ts`, `backend/src/gradpath/rag/answer.py` (`NOT_COVERED`), `README.md`, and `brain/product/REQUIREMENTS.md`.
- **Proposed & approved sources (21):**
  - `backend_engineering` (11): `devops-kubernetes-lifecycle-probes` (2 pages, 70 chunks, ~15,249 tok), `db-postgres-locking-explain` (3 pages, 164 chunks, ~32,577 tok), `devops-github-actions-events` (1 page, 80 chunks, ~15,963 tok), `be-kafka-design-consumers` (1 page, 89 chunks, ~19,349 tok), `sec-owasp-auth-oauth-jwt` (3 pages, 124 chunks, ~24,666 tok), `sec-owasp-api-top10-details` (6 pages, 53 chunks, ~8,880 tok), `sec-mdn-web-security-cors` (4 pages, 120 chunks, ~22,916 tok), `be-nodejs-async` (3 pages, 73 chunks, ~14,765 tok), `be-go-effective` (1 page, 131 chunks, ~25,384 tok), `be-graphql-learn` (4 pages, 65 chunks, ~13,494 tok), `be-grpc-core` (3 pages, 23 chunks, ~5,058 tok).
  - `technical_fundamentals` (3): `fund-python-concurrency` (3 pages, 84 chunks, ~18,908 tok), `fund-mdn-networking-tls` (4 pages, 54 chunks, ~9,495 tok), `fund-linux-command-line` (1 page, 48 chunks, ~10,540 tok).
  - `frontend_engineering` (4): `fe-typescript-handbook` (4 pages, 143 chunks, ~28,072 tok), `fe-react-core` (3 pages, 176 chunks, ~38,888 tok), `fe-nextjs-app-router` (4 pages, 104 chunks, ~20,434 tok), `fe-mdn-accessibility` (3 pages, 105 chunks, ~21,422 tok).
  - `ai_engineering` (3): `ai-langgraph-workflows` (3 pages, 115 chunks, ~25,818 tok), `ai-hf-agents-course` (5 pages, 48 chunks, ~9,357 tok), `ai-pgvector-search` (1 page, 88 chunks, ~10,941 tok).
- **Retrieval eval v1.4:** relabelled `q-031`, `q-032`, `q-033`, `q-036`, `q-047`, `q-049`, `q-050` as covered, added `sec-mdn-web-security-cors` to `q-035`, and added 7 verified 0-hit near-topic uncovered questions (`q-051`..`q-057`) in `evaluation/retrieval_questions.jsonl`.

## Changes
- Branch: `feat/t-041-corpus-expansion`
- PR: [#32](https://github.com/Oralino/gradpath-ai/pull/32)
- Files touched: `knowledge_base/source_manifest.csv`, `knowledge_base/index_info.json`, `backend/src/gradpath/ingestion/clean.py`, `backend/tests/test_ingestion.py`, `backend/src/gradpath/rag/answer.py`, `frontend/app/page.tsx`, `frontend/app/layout.tsx`, `frontend/lib/examples.ts`, `evaluation/retrieval_questions.jsonl`, `evaluation/results/retrieval-20261201-233138.json`, `backend/tests/test_evaluation.py`, `brain/product/REQUIREMENTS.md`, `brain/engineering/ARCHITECTURE.md`, `brain/engineering/EVALUATION.md`, `README.md`, `brain/work/TASKS.md`, `brain/work/DONE.md`, `brain/work/tickets/done/T-041-corpus-expansion.md`
- Commits (hash, message):
  - `7777151` docs: open T-041 and propose 21 corpus sources (T-041)
  - `2c13a7b` feat: update app and docs copy from backend-only to full-stack (T-041)
  - `dbca68e` feat: ingest 21 approved corpus sources, sync cloud index, and record v1.4 retrieval eval (T-041)

## Verification
- `ingest --only ...`: all 62 pages fetched cleanly; `Embedding cache: 1727 hits, 1930 misses`; `Indexed 3657 chunks into 'gradpath_kb'`; `knowledge_base/index_info.json` updated to 50 documents, 3,657 chunks (`sources_as_of: 2026-11-19`, `sources_newest: 2026-12-01`).
- `copy_index`: `copied 3657 points to the deployed index and checked them` (Qdrant Cloud).
- `retrieval_eval` (v1.4, 45 covered + 12 uncovered, `retrieval-20261201-233138.json`): Recall@5 `0.956` (`0.933` after 0.45 threshold), Precision@5 `0.618`, MRR `0.972`; at 0.45 threshold, `98%` covered kept and `75%` uncovered rejected; all 7 newly covered questions scored Recall@5 `1.00`.
- Backend `ruff check .` and `ruff format --check .`, `pytest -q tests\test_ingestion.py tests\test_evaluation.py tests\test_rag.py -k "not test_api_"` and `tests\test_index_info.py -k "not test_health"`; frontend `npm run lint && npm run typecheck && npm test` (and `npx next build --webpack` after copy edits). (`TestClient`-based backend tests skipped in sandbox; GitHub CI runs the full suite on push.)
