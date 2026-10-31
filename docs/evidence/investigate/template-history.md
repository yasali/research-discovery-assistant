# T035 template/history inspection — 31 October 2026

**Inspection completed; no provider cause or actual-agent acceptance established.** T034 inference
stopped as declared. This separate step used four explicitly accounted metadata requests and zero
chat/generation requests, qualification writes, research tools or source acquisition. It preserved
all original requests, failed roots, receipts and unknown usage.

The [inspection plan](../../investigate-template-history-plan.md) initially allowed three guarded
version/tags/show reads for the existing pinned model. Those reads validated identity, but macOS
rejected the requested process address-space limit before rendering. That failed local setup is
retained. The recovery declaration allowed one additional show read only, because the verified
template had not been saved before failure. Total metadata reads are four, not three. There was
no repeated model operation, chat, warmup, download, application migration or active receipt write.

The existing 4,040-byte provider template matches the pinned hash
`40c21f34cf67d8c760ef72f8ad3ae5afad514299d4b06e91dd9a8d705af7b541`.
Offline rendering used the installed Jinja immutable sandbox in the already verified local image,
with read-only filesystem, no network, 512-MiB memory cap, one CPU, 32-PID cap, 15 CPU seconds per
worker and two-second per-render limits. Only hashes/counts/fixed error classes were returned.
Original public input and the small verified template snapshot remain ignored local artifacts;
rendered prompts, raw error text and private channels are not retained in public records.

| Offline case | Default undefined handling | Strict undefined handling |
| --- | --- | --- |
| Five qualified public shapes | 5/5 rendered | 4/5 rendered; `repeated_context_format` has `UndefinedError` |
| Saved actual first and final requests | 2/2 rendered | 2/2 rendered |
| Final request without only call `id`/`type` | Rendered, same output hash as actual final | Rendered, same output hash as actual final |
| Final request with only a short synthetic tool result | Rendered | Rendered |

All nine default-mode renders passed. Removing the runtime call ID/type fields produces exactly
the same offline final prompt hash, so this control supplies no justification to strip those fields
from live SDK history. Shortening a tool result also renders, but was neither dispatched nor used
to change retrieval/evidence. Both controls are diagnostics, not alternative research outcomes.

The strict-only rejection illustrates a limit of this test: that public counting shape passed the
actual provider, so Python/Jinja strict-mode behavior cannot be assumed to match the provider's
renderer. Successful offline rendering does not prove provider parity or rule out a provider-only
render/generation/parser failure. No token-limit, truncation or native parser cause follows from
these results. The actual HTTP 500 remains unclassified.

The endpoint listener identifies as `ollama` (PID 80271); its stdout/stderr point to the existing
owned `/private/tmp/rda-synthesis-ollama-server-20261030.log`. Bounded safe inspection finds no
recognized error-family metadata. No provider process, log level, model/runtime or configuration
was restarted/changed. The local application server was separately restarted with verified T033
code; it remains at port 8002 with fixed default and single disabled.

The machine record pins the original/recovery declarations, scripts, input and both renderer
outputs under `experiments/investigate-template-history/e89f5dc141209b66c3c8cefca98d924f89bb00e9ad88a8057c36a54f561cec43/`.
Renderer request hashes use normalized sorted JSON with default separators; they are not original
wire-byte hashes. All 458 non-active prior pins and current active receipt bytes remain unchanged
by this inspection; source/model assets still validate. No GitHub workflow, push, release, source
expansion, held-out access, human answer, task-success review or new comparison was introduced.

T035 closes this bounded inspection only. T030 actual-agent acceptance and T031/T020 remain open.
The current implementation continues to preserve uncertain consumption and fail closed; further
provider diagnosis needs a genuine evidence-backed change rather than another unchanged generation.
