# T-042: llama.cpp / Strata option
Ticket for offering Strata (a local OpenAI-compatible engine) through the existing llama.cpp option.
Index: `../../TASKS.md`; design notes: `../../../engineering/WALKTHROUGH.md`.

- **Type:** feature
- **Status:** done
- **Opened:** 2026-12-01 · **Closed:** 2026-12-05
- **GitHub Issue:** none

## Summary
Let visitors (and the owner's local mode) generate with [Strata](https://github.com/niko1221/strata)
(MIT, free, local; serves OpenAI- and Anthropic-compatible APIs on localhost) next to Ollama,
llama.cpp and the Claude API. Owner decision (2026-12-01): no separate option; the llama.cpp option
becomes "llama.cpp / Strata", with Strata's setup steps in its help.

## Decision
- **Reuse the llama.cpp client, no new server type.** Strata answers the exact requests the llama.cpp
  client sends. Tested 2026-12-01 on the owner's PC with Gyro-M (Qwen3.8-Flash-Next, Strata 0.2.23):
  `GET /v1/models` (200), chat with `chat_template_kwargs.enable_thinking=false` (0 thinking tokens,
  no `<think>` tag), `response_format` json_schema strict (valid JSON matching the schema).
  A separate `strata` server type would duplicate the client for a label; rejected.
- **Deployed site needs Strata's terminal server with `cors_origins`.** The desktop app's model
  address (`127.0.0.1:47831/v1` here) answers `403` to a `POST` from another website unless Strata
  has an API key ("Other websites can't use this API while no API key is set"). Strata's own docs
  say the app allows pages of any site; measured behaviour differs, so the help follows what we
  measured. Started with `strata launch` (port 8080) and `"cors_origins": ["<site>"]` in the model's
  run config, a real browser call from `https://gradpath-ai-phi.vercel.app` listed the model and got
  a valid json_schema reply; an unlisted origin still gets 403.
- **No Strata API key support.** A key would need a key field that the browser sends to localhost,
  which is visitor key handling (an always-hard area). `cors_origins` does the job without a key;
  rejected for now.
- **Model size:** Strata's `/v1/models` has no `meta.n_params`, so Plan shows its existing
  "size not reported" note and still runs (no change).
- **Backend local mode** needs no code: `LLM_PROVIDER=llamacpp` with
  `LLAMACPP_BASE_URL=http://localhost:8080/v1` (server calls send no `Origin`). Docs only.

## Changes
- Branch: `feat/t-042-strata-option`
- PR: [#33](https://github.com/Oralino/gradpath-ai/pull/33)
- Files touched: `frontend/lib/localModels.ts`, `frontend/components/ProviderPicker.tsx`,
  `frontend/components/ProviderPicker.test.tsx`, `frontend/components/RelayScreens.test.tsx`, `README.md`,
  `brain/engineering/ARCHITECTURE.md`, `SECURITY.md`, `WALKTHROUGH.md`, `brain/work/TASKS.md`
- Commits (hash, message): `72ef464` docs: open T-042 for the llama.cpp / Strata option (T-042);
  `6c4be9a` feat: offer Strata through the llama.cpp option with cors_origins setup help (T-042);
  `0cbd558` docs: link T-042 to PR #33 (T-042); `b1670ac` merge of `main` (TASKS.md conflict with T-043)
- Merged: `86d2e9f` (2026-12-05)

## Verification
- Manual (2026-12-01): the probe script and a browser `fetch` from the deployed page, results above.
- Frontend lint, typecheck, tests, build. CI on PR #33: all checks passed (first frontend run hit the
  T-043 flake and passed on re-run; after merging `main` with the T-043 fix: 483 frontend tests passed
  locally and all 8 checks passed).
- Still for the owner: a full Ask run on the deployed site with Strata.
