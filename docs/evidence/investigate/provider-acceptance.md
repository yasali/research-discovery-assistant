# T030 actual provider investigation — 31 October 2026

**Result: FAILED actual-agent acceptance, 0/1; T030 remains partial.** The single newly declared
sequence in [the plan](../../investigate-provider-acceptance-plan.md) executed once and stopped.
Its original qualification batches passed; its fresh agent task again received HTTP 500 during
forced final synthesis. Public single execution remains disabled. No replacement trial, prompt/
schema change, model/provider switch, download, warmup or T020 comparison followed.

| Phase | Observed outcome | Reported/reserved usage |
| --- | --- | --- |
| Counter | 5/5 passed under current code, unchanged five wires/profile | 5 models, 0 tools, 17,142 input / 72 output, 0 unresolved |
| Native | 10/10 passed, unchanged query-copy policy and ten original expectations | 10 models, 9 tools, 37,492 input / 393 output, 0 unresolved |
| Fresh agent | 0/1 passed; second model call failed, verified host partial | 2 models, 1 tool, 12,431 input / 573 output, 1 unresolved |
| Aggregate | 17 chat dispatch attempts, 84 guarded loopback HTTP requests | 17 model reservations, 10 tools, 67,065 input / 1,038 output, 1 unresolved |

There were sixteen successful chat responses and one failed HTTP 500 response. The failed request's
actual generation consumption is unknown; request attempts must not be represented as seventeen
confirmed completed generations. Aggregate token counts include the reserved unknown consumption.
The agent's first call reports 3,860 input / 61 output. Its uncertain final reservation remains
charged at **8,571 input / 512 output**. Its two original supplied passage citations remain in a
claim-free host partial; there are zero material claims and no semantic/task-success score.

The first agent wire is byte-identical to T025, SHA-256
`cf389d36a56fd14e89d626cbfa1d8fa104d5a4057e7ab4a0885aff779f8caf94`.
The final wire differs from T025 only at `/messages/2/tool_calls/0/id`, the runtime-generated
opaque call ID. That changes its conservative reservation by one input token; no manually selected
question, prompt, schema, tools, source, setting or ceiling changed. The final call retains the
correct finish-only binding. It is a new root, not a replay of the old uncertain operation.

Unlike T025's missing safe failure record, the new saved observation verifies:

```json
{
  "schema_version": "provider-failure-v1",
  "phase": "chat",
  "route": "/api/chat",
  "http_status": 500,
  "category": "http_server_error",
  "payload_state": "valid_object",
  "reported_input": null,
  "reported_output": null
}
```

This establishes a provider server error with a bounded valid JSON object and no usable reported
counters. It does not identify a native-parser, template, truncation, memory or runtime cause.
Bounded allowlist-only inspection of the owned service metadata in this execution window yielded
zero matching warning/error events. No raw error body, private model channel, credential, response
header or error text was retained in the public diagnostic record. The old cause remains unknown;
the new failure must not be retroactively attributed to an unobserved cause either.

Immutable execution paths are pinned in `provider-acceptance.json`:

- Counter: `experiments/agent-counter-smoke/4a45dff01e2a43eb935443da89bb8157/result.json`.
- Native: `experiments/agent-capability-query-copy/dd9ebc5f7b6c4510b7eee07861ca8203/result.json`.
- Agent: `experiments/agent-smoke/096ddab61e234937ac7c1c3e09cfd1cc/result.json`.
- Sequence: `experiments/investigate-provider-acceptance/15a5cdf057693565b11a133e1e93fd35c5e91a5f0704984c21e220881021a2b4/`.

The sequence directory retains the exact declaration, execution driver, safe request metadata,
phase/result hashes and prior active receipt bytes. The observer delegates the actual installed
HTTP transport unchanged, records only route/method/status/time, and adds 25-chat/125-HTTP bounds;
no fixture transport or fake response is used. Counter/native helpers retain their original root
ceilings and guard logic. The sequence ran from 00:05:25 to 00:06:46 UTC, below its declared envelope.
The native helper has no top-level `status` field, so the observer's native status is null; the
original canonical `native_gate_passed: true` and ten passing rows determine the documented 10/10.

Both previous active receipts were archived byte-for-byte before explicit qualification writes.
All other 448 previously pinned files remain unchanged, including all original failed results,
model/source/profile/policy bytes, old uncertain usage and parent comparison definition. The active
counter receipt was invalidated after the new unknown agent consumption; the native pass alone
cannot permit another agent call. Original baseline receipt pointers were intentionally updated by
this predeclared qualification, not rewritten to conceal any failure.

The new report/trace/provenance/checkpoint/bundle verifies in both the source package and installed
wheel with network/process/runtime construction denied during passive inspection. The previously
verified software package is unchanged: 688 Python tests, seven UI fixtures and T021 reproduction
remain distinct from this failed actual outcome. No source request, application migration,
dependency change, GitHub workflow, push or release occurred. All eight human learning rows and
the requested comparison prediction remain pending.

Stop here as declared. A further generation needs a separately justified diagnostic/design change;
no refresh-and-rerun to select a pass. T030 acceptance and T031/T020 comparison remain open. No
public gate, scorer, expectation, threshold or recorded failure was relaxed.
