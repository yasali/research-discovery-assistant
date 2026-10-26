# Discover local-model transport checkpoint — 26 October 2026

## Agent-run software checks

Ruff lint/format, strict mypy and **135 deterministic tests pass; one actual-model test is deselected**
by default. Model fixtures cover reservation before HTTP, consumed operation IDs, denied and
unqualified calls, identity mismatch, timeout, malformed/truncated responses, missing/boolean usage,
late cancellation, observed overrun, oversized responses, redirects, unexpected thinking/tool
channels and client cancellation with unresolved usage. Tiny synthetic tokenizer fixtures test
read-only loading, changed assets, path escape and implementation-version mismatch.

Protocol fields were checked against the official [chat API](https://docs.ollama.com/api/chat)
and [model details API](https://docs.ollama.com/api-reference/show-model-details).
The adapter accepts only validated loopback endpoints and fixed version/tags/show/chat routes.
It has no pull/provision/delete action, environment proxy, redirect following or implicit retry.
Each request reserves from the original root ledger before provider traffic. A response is bounded
to 256 KiB; total IO is bounded by remaining root time and a 90-second call ceiling. Actual counters
are reconciled even after errors/cancellation; unknown usage retains its reservation. Late output
cannot be returned as an active result. Usage overruns persist and fail the task before further work.
Provider metadata is control-plane traffic inside the bounded model attempt; it does not create
research source-tool actions. Failed preflight can consume an attempt with zero generated tokens.

`model-check` explicitly reads assets/provider identity and performs zero inference. `doctor` and
Python imports still perform no model API request, migration, acquisition or asset provisioning.
`model-smoke --qualify` explicitly runs two public probes under one isolated task/ledger and saves
protocol qualification only after both pass. It does not run the development questions or labels.

## Reused assets and versions

The existing Qwen tokenizer files were read from the earlier adapter's pinned asset inventory,
verified against original size/hash and copied unchanged into this project's ignored `data/models/`.
The original sibling repository/assets were not edited. No model weights or new tokenizer snapshot
were downloaded. `configs/model-profile.json` records revision, original URLs, hashes and licence.

Added the earlier adapter's exact `tokenizers==0.23.3` dependency at T016, retaining existing locked
versions. New transitive packages were resolved by uv; Spec Kit and sibling environments were not
upgraded. The selected model remains `qwen3:4b-instruct-2507-q4_K_M`, digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
Actual Ollama runtime: **0.40.11**, tokenizer family `gpt2`, declared context 262,144. This is
capability metadata, not a measured research throughput or usable-context claim.

The read-only counter verifies four pinned files and the reviewed two-message HF template path.
Its `qwen3_chatml_schema_guard:aeb13307a71acd8f` method counts framed messages plus a schema/token
guard. `counting_exact` remains **false**: small protocol probes do not establish universal backend
parity. Runtime/template/rendering/model/asset/schema/instruction identities bind qualification;
changes require requalification. No scientific claim quality is implied.

## Actual public protocol probes

Command: `research-discovery-assistant model-smoke --qualify`.
Record: `experiments/model-smoke/7c1d035e341643998f1d7cafaba8d6c4/result.json` (local generated data).
The isolated journal contains only synthetic public metadata, outside the real research store.

| Probe | Guarded input reserve | Reported input / output | Duration | Result |
| --- | --- | --- | --- | --- |
| Public ASCII | 1,730 | 664 / 27 | 7.03 s | Structured protocol response passed |
| Public Unicode, quotes and literal control-marker data | 1,775 | 709 / 27 | 1.52 s | Structured protocol response passed |

Shared root: **2 model calls, 1,373 reported input tokens, 54 output tokens, zero unresolved usage**.
Limits: two model calls, 20,000 input/256 output tokens and the original 120-second deadline. There
were no retries. The qualification stamp is local at `data/models/research-qualification.json`.
Both outputs were explicitly insufficient/no-research-claim protocol responses. The default pytest
suite did not rerun these live probes; the separate marked test is available for explicit execution.

Packing v2 sets `think: false` and escapes angle brackets in the nested user JSON. Literal ChatML
control markers in source/question/metadata remain JSON data while exact decoded source text and
hashes are retained. A deterministic regression checks this framing boundary; it does not claim
that all semantic prompt injection has been solved.

## Remaining work

T016's bounded transport and limited research-schema protocol qualification are complete. The
fixed comparison workflow/UI/export, runtime fault drills, task/label human review and scientific
acceptance are still outstanding. No research question was sent to the model in this checkpoint;
no source/claim-quality score, held-out result, learner assessment, push or release is claimed.
