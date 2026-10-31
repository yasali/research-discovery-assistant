# T034 actual error-kind observation — 31 October 2026

**Diagnostic sequence completed; actual-agent acceptance FAILED (0/1).** The separately declared
[T034 sequence](../../investigate-provider-error-kind-plan.md) ran once and stopped. Counter 5/5
and unchanged native 10/10 passed under current code. The single fresh agent task again received
HTTP 500 during forced final synthesis. The validated error object matched no allowlisted prefix:
`reported_error_kind` and `reported_json_error` are both null. No specific cause is established.
The classifier correctly leaves an unknown category absent rather than manufacturing a diagnosis.

| Phase | Result | Reported/reserved usage |
| --- | --- | --- |
| Counter | 5/5 | 5 models, 0 tools, 17,142 input / 72 output, 0 unresolved |
| Native | 10/10 | 10 models, 9 tools, 37,492 input / 393 output, 0 unresolved |
| Fresh agent | 0/1; verified partial | 2 models, 1 tool, 12,428 input / 573 output, 1 unresolved |
| Aggregate | 17 chat dispatch attempts, 84 guarded loopback HTTP requests | 67,062 input / 1,038 output, 10 tools, 1 unresolved |

Sixteen chat requests returned successfully; the final request returned HTTP 500. Unknown actual
consumption of that request remains charged at **8,568 input / 512 output**, not zero or a measured
completion. The first agent request is byte-identical to T030. Runtime-generated call IDs change
conservative token reservations; no question, schema, prompt, tool, model option or root ceiling
was selected differently. The final request still exposes only the finish tool.

The safe failure retains phase `chat`, route `/api/chat`, HTTP 500, `http_server_error`, a validated
JSON object and no reported counters. No raw error suffix, error hash, free-form provider code,
private content or response header was retained. Bounded allowlist-only reading of the owned
service output yielded no recognized diagnostic category; raw output was not forwarded or saved.
Timing alone cannot establish whether the provider failed before or after generation.

The host published a verified claim-free partial with two original passage citations. Actual
agent/task-success and claim quality do not pass. The new unknown reservation invalidated counter
readiness; public single remains disabled. Both old active receipts were archived before the
declared qualification writes, and 458 other pinned prior files remain unchanged. All old failed
roots and uncertain usage remain intact. The machine record pins the phase/driver/result hashes:

- Counter: `experiments/agent-counter-smoke/23d8043d911c4943b854d8bb21fa87ec/result.json`.
- Native: `experiments/agent-capability-query-copy/deded04af3804f51ad5d6398cbd1ee54/result.json`.
- Agent: `experiments/agent-smoke/e53af997389b40f69f65987dd5afb427/result.json`.
- Sequence: `experiments/investigate-provider-error-kind/a824885d02948361fb1cb45092382b01cc20db0de62185a0984f0853dfdd4162/`.

No replacement trial, implicit warmup, prompt/schema/guard change, source acquisition, application
migration, model/provider switch, download, workflow, push, comparison or release followed. T034
assesses this declared diagnostic; T030 actual acceptance and T031/T020 remain open. All human
learning/prediction/source/semantic gates remain separate. Further work is offline request/history
and provider-template analysis, not another unchanged generation to select a pass.
