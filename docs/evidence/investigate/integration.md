# Guarded LangChain model integration — 28 October 2026

Investigate T001–T005 implement the first bounded model-integration checkpoint. The user explicitly
approved the scope transition; Discover remains the supported default fixed mode. This checkpoint
adds no adaptive query, MCP server, tool history, custom Coordinate graph or human learning pass.

## Actual dependencies and inspected behavior

The constrained resolver added LangChain **1.4.7**, langchain-core **1.7.0**, langchain-ollama **1.1.0**,
Ollama SDK **0.6.3** and their required runtime graph. All 49 previously locked package versions were
retained; 25 packages were added. LangGraph 1.2.18 is a transitive LangChain runtime dependency,
not an implemented custom multi-worker topology. MCP was deferred to its parity task. New lock
SHA-256: `719eaa318c4bbef82ca442cf0e0a08f39ac24476f5e9b5cea660a5af2a946751`.
The [receipt](integration.json) preserves the full added-version graph and actual protocol record.

Installed source inspection confirmed separate sync/async HTTPX transport injection, explicit
`stream=False` requirements and environment credential/tracing behavior. A controlled installed-SDK
wire capture found an empty top-level `tools: []` and floating-point temperature representation.
The guard permits only those exact empty-field/numeric differences, records them, and forwards
the original admitted host bytes. The source findings and primary links are in the feature's
[research record](../../../specs/002-investigate-research/research.md).

## Implemented trust boundary

`LangChainModelAdapter` reuses the existing model adapter's packet/counter/qualification/identity
checks, authoritative ledger and finally reconciliation. A narrow shared dispatch-result hook
retains raw consumption even when the framework rejects or changes a response. Explicit host-only
operation IDs let the protocol comparison use one packet under two distinct permits in one root;
ordinary fixed calls retain their original producer-based operation identity.

The SDK receives a deny-all sync transport and a one-send async guard. It must request exactly the
admitted loopback chat route with the same model/messages/schema/options and nonstreaming/nonthinking
settings. Changed tools/history/images/routes/options, duplicate sends and implicit retries cannot
forward. The guard rechecks original task activity/deadline immediately before IO. SDK authorization,
cookies and arbitrary headers are not forwarded: the existing host client sends fixed safe headers.
Cache/callbacks/tracing are explicitly disabled, and inherited runnable context is isolated while
host authority remains in explicit arguments/closures. Framework imports and doctor remain passive.

Raw provider response remains bounded to 256 KiB; request intent to 1 MiB. The guard rejects invalid
completion/channel/usage shape before SDK normalization, withholding private thinking and unexpected
tool calls. Public framework content/usage must agree with the captured raw response. Known counts
survive SDK failures; uncertain IO stays reserved. Cancellation does not grant another dispatch or
publish late findings. Stable errors omit raw provider/SDK secrets.

## Actual public protocol comparison

Command: `research-discovery-assistant integration-smoke --backend langchain`.
Local immutable result: `experiments/integration-smoke/b59abe925e594d08b8c7c4b1ebd0ce00/result.json`.
The isolated root/packet/outcomes/journal were independently checked against the result record.

| Backend | Reported input / output | Duration | Public protocol shape |
| --- | --- | --- | --- |
| Existing direct adapter | 730 / 27 | 13.55 s | Passed: insufficient, nonempty gap, no research claims |
| Guarded LangChain adapter | 730 / 27 | 3.50 s | Passed: insufficient, nonempty gap, no research claims |

Both used the same packet/model/settings and admitted wire SHA-256
`4001427690a2231f4afc0f2fafe73b3155683e3e2e5f8c10230fb18863fc9e38`.
The integration's public content and normalized usage matched its own raw provider response. Shared
usage: **2 model calls, 1,460 input tokens, 54 output tokens, zero tool calls and unresolved usage**.
Ceilings: 2 model calls, 20,000 input tokens, 256 output tokens and 120 seconds; no retries. The root
is intentionally `partial` with `protocol_probe_only`, not a completed research task.

These sequential timings do not establish speed superiority: cold load/prefill/cache effects were
not separated. Counter exactness stays false. Fixed two-message protocol success does not qualify
native tool behavior, a role-history counter, MCP, `create_agent`, scientific quality or learner mastery.
The selected model/tokenizer/source assets and fixed qualification were not changed.

## Agent-run software verification

Four raw-response boundary cases failed before their guard correction (completion, truncation,
boolean and missing usage). The final suite has **252 passing Python tests**, one actual-model test
deselected; 32 new integration cases cover exact wire/accounting, ambient credential/tracing and
inherited callbacks, request mutation, denied sync/duplicate sends, private channels, SDK failures,
usage mismatch, timeouts, late/in-call cancellation, last-moment cancelled/deadline admission, passive argument validation and durable
passed/cancelled/not-started protocol outcomes. Fixtures are software checks, not human judgements.

Locked Ruff lint/format and strict mypy (35 modules) pass, as do JavaScript syntax and three isolated
rendering checks. An isolated installed wheel passes packaged lock/profile, passive doctor/empty UI,
explicit migration and integration-command help checks, with zero provider calls. Remote CI, new
container rebuild and browser checks were not run in this checkpoint; the unchanged UI's prior
skips remain explicit. The model comparison above is separately invoked live evidence.

All 15 historical development bundles and 127 review-packet file hashes still verify under the new
runtime, retaining their original lock identity and summary bytes. No old report, approval score,
source manifest, held-out material or development label was rewritten. Discover T013/T023/T028 and
the Investigate native-tool/MCP/agent/quality/learning tasks remain open. Next dependency: T006,
the strict host-bound common five-tool service, before wrappers and real protocol parity.
