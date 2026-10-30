# Investigate data and trust boundaries

Design status: engineering scope authorized 27 October 2026. These entities are planned until their
tasks have evidence. Discover v2/v3 history and its open scientific/learning gates are retained.

## First integration checkpoint

`PackedEvidence`: reuse the current host-created v3, exactly two system/user messages, supplied
source IDs, output schema, prompt hash, full-request counter and limits. No tool/history extension
is accepted by this checkpoint. The model-facing output schema remains `ModelComparison`.

`ModelDispatch`: transient internal raw bounded provider JSON plus an optional safe integration
error. It is not a persisted public response. The common model adapter reads raw usage before
raising a driver error, so SDK parsing/rejection cannot turn known consumption into zero. Raw
thinking/tool channels are withheld from framework normalization and excluded from public artifacts.

`IntegrationObservation`: safe driver/package versions, actual SDK request hash, admitted host wire
hash, allowed serialization normalization, public content/usage agreement and safe error code.
Never store authorization/cookies, ambient tracing credentials or private reasoning. Input/output
responses are bounded to 1 MiB/256 KiB respectively. One operation permits exactly one chat forward.

`IntegrationProbeRecord`: declared public synthetic prompt, identical fixed packet/model/settings,
separate direct/framework operation IDs under one isolated root, both outcomes/errors/usage,
identity/schema/counter/lock/code hashes and explicit protocol-only purpose. No research label,
claim-quality judgement, agent adequacy or human learning completion is produced.

## Agent entities, in later dependent tasks

- `InvestigationRoot`: reuse authoritative task/owner/corpus/limits/deadline and reservations; add
  explicit `single` / `single-v1` only after tested allowlist changes. Fixed remains default.
- `ToolInvocation`: registered allowlisted tool, strict bounded arguments, host-injected root/owner/
  corpus/mode and unique operation ID. Public arguments cannot supply authority or permit IDs.
- `ToolResult`: typed ok/empty/unavailable/error/budget outcome, normalized bounded payload and exact
  source evidence IDs. The execution service owns one reservation per actual execution; wrappers
  do not add a duplicate charge or grant reusable permits.
- `AgentDecision`: bounded public tool proposal or finish with supplied-evidence references.
  Proposals are data, not execution authority. No private reasoning is persisted.
- `AgentCounterProfile` / `CapabilityProbeRecord`: separately qualified full history/schema/result
  counter and ten declared public native-tool prompts. Fixed two-message qualification is insufficient.
- `InvestigationCheckpoint`: task/code/config/schema/workflow identity, next step, last public
  decision, evidence IDs and durable operation intents/results. Original unknown usage/deadline
  survives; missing durable output after possible dispatch stops replay rather than silently resending.
- `LearningExerciseRecord`: eight guide steps, agent-authored artifacts/checks and separate nullable
  human prediction/execution/explanation evidence. Null human fields mean pending.
- `DevelopmentComparison`: reviewed task/split hashes, all planned outcomes and one declared variable,
  with unchanged corpus/model/tools/root ceilings and independent task/claim audit denominators.

Limits are inherited: 12 tools, 10 model calls, 20,000 cumulative input, 4,000 output, 120 seconds,
10-second tool timeout, at most one eligible explicitly admitted retry. Final orchestration adds no
fresh budget. Cancellation prevents dispatch/publication and reconciliation preserves consumed usage.
Framework checkpoints and protocol request IDs are never permission grants.

## T013 implemented evidence boundary

`AgentEvidencePacket` binds one host model operation/producer to its exact native wire and the
correlated tool results actually present there, with derived paper IDs and passages. Metadata and
access references do not donate passages. `InvestigationResult` retains those packets alongside
safe observations and original-ledger usage. Single provenance's optional `agent_trace_hash` is
required for published single bundles; fixed provenance cannot carry it. Model and host-inventory
producers remain distinct. Immutable CAS publication uses the existing journal transaction and
original deadline; no schema migration or new root budget is introduced. Adaptive checkpoints and
public single-mode controls remain later tasks.

## T025 synthesis counting scope

The counter profile continues to bind the unchanged full registry. `CountEstimate.tool_schema_hash`
binds the actual tool list in its counted request: either that full registry or the exact finish
entry only. Existing full-tool trace estimates retain their meaning and passive verification.
Counter qualification v2 requires all five declared shapes, including finish-only research history;
v1 receipts remain historical and cannot grant readiness for the new request shape. No database
migration or new task/checkpoint state is introduced.

## T026 safe failure metadata

Optional per-call `provider_failure` uses strict `provider-failure-v1`: host phase, allowlisted
route/category/payload state, HTTP status and independent optional nonnegative reported counts.
No free-form provider error/message/header field exists. Passive validation binds chat/validation
counts to the call's recorded actual counters; historical calls without the field remain readable.
No stored object is rewritten and no migration or new root is needed.

## T015 durable checkpoint

`single-checkpoint-v1` records task/owner/root hash, code/lock/schema/runtime/profile/policy/corpus
identities, exact reservation snapshot hash, terminal flag and bounded public `InvestigationResult`.
Strict `SavedCall`/`Decision` records preserve accepted SDK call IDs without persisting arbitrary
framework objects. Existing immutable CAS and atomic task checkpoint pointer provide durability;
reservations remain the authoritative spent/unknown ledger. Verified output can be reused; missing
or unmatched output cannot authorize a resend. Portable single bundles include and validate the
terminal checkpoint; historical bundles without it remain readable. No migration is introduced.
