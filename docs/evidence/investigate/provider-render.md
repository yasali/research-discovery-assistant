# T040 provider render-path inspection — 1 November 2026

**Both original public request shapes render successfully through the actual provider debug path,
with zero generation. The original HTTP 500 cause remains unresolved.** This is independent
renderer evidence, not another actual-agent trial, parser/model-quality pass or acceptance.

The [declared plan](../../investigate-provider-render-plan.md) used the exact T039 first and final
public wires, adding only the official render-only flag. The pinned provider
[request type](https://github.com/ollama/ollama/blob/v0.40.11/api/types.go#L158-L160) and
[normal/native handler branches](https://github.com/ollama/ollama/blob/v0.40.11/server/routes.go#L3074-L3085)
return before generation. The [native branch](https://github.com/ollama/ollama/blob/v0.40.11/server/routes.go#L3251-L3270)
may also render/tokenize during preparation. Source behavior was checked against the unchanged
reported runtime version; actual response guards separately verified the expected debug shape.

All eight permitted requests succeeded: three metadata reads, two render requests, then three
metadata reads. Version, digest and template identities match before/after. First render: 12,401
bytes; final render: 12,442 bytes. Only rendered length/hash and empty generation-field flags were
retained. No rendered prompt, raw error text/hash, header or private output was saved or printed.
No body, schema, message ID, tool selection, evidence or budget was changed in application calls.

The offline guard rejected missing debug flags before dispatch and rejected positive generation
counters/private response fields. Its private canary did not enter saved metadata. A plan-assembly
command initially used system Python without HTTPX and stopped before declaration/request; the
correct locked-environment command succeeded. That local failure made zero provider requests.
The actual driver and declaration are archived and SHA-bound in the machine evidence.

All 499 prior pinned artifacts, current qualification pointers, old failures, source snapshots and
application/lock hashes remain unchanged. No root was replayed, admitted agent call retried,
unknown usage reset, qualification refreshed, service restarted, model/provider switched, source
acquired or asset downloaded. No workflow, comparison, push or release occurred.

Current rendering succeeds; this rules out an always-reproducible syntax rejection of these two
saved shapes in this debug path. It does not prove the historical failure stage, provider state
parity, completion behavior, parser correctness or scientific quality. Generation/postprocessing
and transient runtime behavior remain possible areas for independent investigation; this record
does not choose a cause or corrective request change. Provider requests stopped after the declared
sequence. T030 actual acceptance, T031/T020 and human/source/learning/release gates remain open;
public single stays disabled. Further work must use independent evidence rather than selecting
another speculative scalar-observer trial.
