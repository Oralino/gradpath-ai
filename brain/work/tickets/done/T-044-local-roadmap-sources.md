# T-044: roadmap items cite no sources on a local model
The bug ticket for Plan runs on a visitor's local model (browser relay) whose roadmap items carry
no sources. Index: `../../TASKS.md`.

- **Type:** bug
- **Status:** done
- **Opened:** 2026-12-05 · **Closed:** 2026-12-05
- **GitHub Issue:** none

## Summary
Observed 2026-12-05 on the deployed site (`/plan`, live mode) with Ollama
`qwen38-27b-64k:latest`, the sample posting and the sample profile: steps 1-4 completed and the
skills gap cited profile facts, but every one of the 10 roadmap items showed `sources: none`. The
critic then marked items 1-5 blocking, the plan was revised once and the run finished "with open
issues". An Ask run on the same model cited sources correctly.

## Cause
Most likely cause, found but **not reproduced** (all 8 local roadmap replies with today's schema cited sources):

On the relay path the server sends the step's JSON schema to the browser, which passes it to the
local server as a grammar (Ollama `format`; llama.cpp `response_format`). That grammar writes the
**required** properties first and lets **optional** ones be skipped. `DraftItem.resource_chunk_ids`
and `depends_on` have defaults, so Pydantic leaves them out of `required`. In the replies logged
on 2026-12-05 Ollama wrote each item's keys as `completion_criteria, effort_hours_estimate,
exercise, objective, order, requirement_ids, topic, why_it_matters` (required, alphabetical), then
`depends_on`, then `resource_chunk_ids` last. After writing a whole item the model may close the
object (`}`) instead of adding sources: legal in the grammar, and with Ollama's default sampling
(temperature 0.8) that can happen. Once the first item ends without sources the rest tend to copy
the pattern, which matches "every item had none". The revision shows the previous items without
their sources (`roadmap._render`, `exclude={"resources"}`) and accepts a plan that lost all its
sources, because `no_resources` is only a minor issue. The Claude path has no grammar, which is why
only local models were affected.

What was ruled out (2026-12-05, all on the owner's PC with `qwen38-27b-64k`, `think: false`,
`num_ctx` 16384, exactly as `frontend/lib/localModels.ts` calls Ollama):
- Prompt truncation: the real roadmap prompt is 7,013 tokens (revision 8,969), under the 16,384
  context.
- Sources never offered: every gap to address carried `evidence_ids`, and the evidence blocks were
  in the prompt.
- Retrieval on the deployed site: `/api/search` for "Docker packaging and deployment" returned
  evidence (`insufficient: false`); `/api/health` reports search, sign-in and models on.
- The code dropping valid ids: `check_items` kept every id the model returned.
- The revision stripping sources: with the first critic findings forced to blocking, the revision
  kept the good sources and removed only the two the critic called unrelated.
- Frontend rendering: `PlanResult` shows `item.resources` directly.

Full local runs: the real graph with `BrowserRelayChatModel` and a channel that calls Ollama like
the page does. Run 1: 8 items, 2-5 sources each, complete with no revision. Run 2 (forced
revision): 8 items, 2-4 sources each after the revision. The recorded roadmap prompt replayed 6 more
times with today's schema: every item had sources each time. Replayed 4 times with the fixed schema
(every property required): every item had sources, so the fix doesn't hurt the model's answers.

## Decision
Send local models a schema in which every property is required
(`providers/relay.require_every_property`, used by
`BrowserRelayChatModel.with_structured_output`). Then the grammar must write `resource_chunk_ids`
(and `depends_on`) for every item. It may still be an empty list, so "the knowledge base doesn't
cover this" stays expressible. The server still validates replies against the real Pydantic
models, so defaults and the existing checks are unchanged. It also places `resource_chunk_ids`
right after `requirement_ids` in the grammar's order, before the long text fields. The fix covers
every structured step and every local server (Ollama and llama.cpp both build such grammars), and
the Claude path is untouched.

Rejected:
- Removing the defaults from `DraftItem`: it changes the model every provider uses and the tests
  that build drafts. The problem is specific to grammar-constrained local servers.
- Making `no_resources` blocking, or rejecting a revision that loses sources: when the knowledge
  base has evidence but none of it fits, an item without sources is a legitimate answer, and
  blocking it would force a revision round for it. Revisit if the owner's re-run still shows the
  symptom.
- Lowering the temperature in the page's Ollama call: not tested, and it would change every
  local-model answer.

## Changes
- Branch: `fix/t-044-local-roadmap-sources`
- PR: [#37](https://github.com/Oralino/gradpath-ai/pull/37) (merged 2026-12-05, merge commit `aa5649a`)
- Files touched: `backend/src/gradpath/providers/relay.py` (`require_every_property`, used in
  `with_structured_output`), `backend/tests/test_relay.py` (regression test), this ticket,
  `brain/work/TASKS.md`, `brain/engineering/WALKTHROUGH.md`.
- Commits (hash, message): `27bbbbd` fix: require every schema field for local models so roadmap sources can't be skipped (T-044)

## Verification
- `test_structured_output_marks_every_field_required_but_still_accepts_defaults`: the schema the
  browser receives for `RoadmapReply` requires every `DraftItem` field, including
  `resource_chunk_ids` and `depends_on`; the model class itself is unchanged, and a reply without
  those fields still validates with the defaults. It fails on `main` (the sent schema equalled
  `model_json_schema()`).
- `uv run pytest -q`: 1034 passed, 1 skipped. `ruff check` and `ruff format --check` clean.
- Deployed run, 2026-12-05 (after Render deployed `aa5649a`): Plan on the deployed site in live
  mode with Ollama `qwen38-27b-64k:latest`, the sample posting and the sample profile finished
  "Checked" (status `complete`, no revision). All 9 roadmap items cite sources (2-3 each); the only
  notes are two minor ones about a Kafka and a React source the critic found off-topic (the same
  two flagged in the local runs). One run, so an occasional failure can't be fully ruled out; if
  it comes back, reopen with that run's relay replies (the browser's network tab,
  `POST /api/relay/runs/{id}/replies`).
