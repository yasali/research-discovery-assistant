# T040 provider render-path check — 1 November 2026

T039 generation stopped without a classified cause. Independent source inspection found a
non-generating debug path in the same runtime version. This permits a different investigation
without another agent trial, output sample or speculative observer expansion.

The pinned [request type](https://github.com/ollama/ollama/blob/v0.40.11/api/types.go#L158-L160)
accepts `_debug_render_only: true`. Both the [normal renderer path](https://github.com/ollama/ollama/blob/v0.40.11/server/routes.go#L3074-L3085)
and [native renderer path](https://github.com/ollama/ollama/blob/v0.40.11/server/routes.go#L3251-L3270)
return before completion dispatch. Native preparation may render/tokenize before returning; this
is not a passive `doctor` call. It uses the existing local model and may exercise its
renderer/tokenizer, with no download, provider/runtime reconfiguration or source acquisition.
Source behavior and a matching version do not alone establish parity; response guards verify the
expected non-generating shape. No specific provider cause is inferred from this source inspection.

The [machine plan](evidence/investigate/provider-render-plan.json) binds unchanged code/lock,
helper, exact saved public observation, both original wires, both debug requests and driver hash.
Run one exclusive directory `experiments/investigate-provider-render/<plan-hash>/`. Preserve all
prior results/receipts and hash-check them before/after. Inspect version/tag/template identity
before and after; require unchanged configured digest/version/template. At most six metadata
requests plus two render requests, 90 seconds overall and 30 seconds per request; no retries.

Use the first successful and failed final-synthesis public wires from T039, adding only the debug
flag. The transport must reject any other chat bytes or a missing/false flag before dispatch.
Do not execute an old operation, reserve/reset an agent root or change a live application request.
Record intent/status before/after each diagnostic. If the first render fails or the response shape
is unexpected, stop further rendering; no alternative variant or generation is included.

Retain only render success/failure, original/debug request hashes, rendered byte length/hash on
verified success, empty generation-field flags, existing fixed error-shape metadata and safe
identity/request metadata. Do not save/print rendered prompts, raw error text/hash or private
output. Reject positive generation counters, nonempty response/private channels, redirects,
encoding/type/size violations or changed identity. An unexpected/transport failure records the
non-generating contract as unverified, with generation count unknown, not a fabricated zero.

Offline mock checks reject missing flags before dispatch, generated/private response shapes and
private-canary retention. The first plan-assembly command used system Python without HTTPX and
stopped before writing this declaration; its corrected locked-environment command made no provider
request. Then run the single declared sequence, recording all outcomes. This changes no application
code, qualifications, limits, model/assets, corpus, human review, public single gate, workflow,
comparison or release. Record `docs/evidence/investigate/provider-render.{md,json}` and stop all
provider requests afterward. A render-path failure narrows the failure stage; successful rendering
does not establish completion/parser/model quality. T030/T031/T020 remain open.
