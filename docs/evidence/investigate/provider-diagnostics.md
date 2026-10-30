# Safe provider diagnostics — 30 October 2026

T026's diagnostic implementation and assessment are complete. **510 software tests pass**, including
29 new provider-boundary checks. This checkpoint made **zero actual provider requests or model
generations**. The two earlier agent failures, active qualification pointers and uncertain reservation
remain unchanged. The specific cause of T025's HTTP 500 is still **undetermined**; no model-quality,
successful-agent or scientific/source acceptance follows from these fixture results.

## What the historical evidence establishes

The host adapter previously raised on non-200 status before reading the response. The saved safe
trace therefore has no second response, and the owned service log retains HTTP status 500 without
error/warning metadata that establishes a cause. The request, input context and reservation remain
available, but cannot reconstruct the missing provider response. Native-schema rejection, parser
failure, truncation and runtime failure cannot be distinguished from that HTTP status alone.

Installed Ollama SDK 0.6.3's response-error paths can put response text in exceptions. The guarded
adapter continues to shield that text from the SDK and application records. It now retains a strict
`provider-failure-v1` record with host phase, allowlisted route, HTTP status, host-observed category,
bounded-payload state and independently valid reported counters. No error text, arbitrary provider
code, headers, generated content or private reasoning is retained in that record. Categories such
as `http_server_error` describe observations, not a speculative underlying cause.

## Error accounting and publication

Non-200 envelopes now obey the same existing JSON, identity-encoding and 256-KiB bounds as successful
responses. Oversized declared or streamed bodies stop at the bound; unsupported encoding/content
type, duplicate keys, malformed/non-object JSON and interrupted reads retain conservative metadata.
Error-body counters require an exact matching model tag. Booleans, negative/noninteger and missing
counts remain unknown independently, so one valid count survives the other count's failure.

Known usage also survives successful-envelope validation failures. Explicit `done_reason=length`
can be labelled `completion_truncated`; malformed JSON is not assumed to mean model truncation.
An HTTP 200 envelope containing an error cannot masquerade as a valid finish. Identity and
post-identity failures do not replace chat usage; the host records the phase explicitly.

Fixed and framework adapters preserve valid error-envelope usage without passing error bodies to
the SDK. Single traces retain safe diagnostic metadata; passive verification rejects free-form or
misattributed diagnostic records. Historical traces without the optional field remain readable.
Cancellation continues to prevent publication, and no error/diagnostic path schedules a retry,
repair, tool or follow-up model call. Request bytes, limits, prompts, model/profile and dependencies
are unchanged. The counter's original unknown-usage invalidation remains in force.

T025's reservation is still **uncertain**, with **8,572 input / 512 output** reserved. Its report is
still a claim-free host partial with zero generated findings and two evidence-inventory excerpts.
Its total charged usage remains 12,432 input / 573 output, including known actual 3,860 / 61.
Those figures were not replaced by invented counters or new diagnostic metadata. No diagnostic
field was backfilled into an old result, receipt or immutable bundle.

## Agent-run software checks

- **29 new boundary checks pass**: status/category privacy; bounded, encoded, malformed, duplicate,
  non-object and mismatched-model error envelopes; independent valid/invalid/missing counts;
  identity/chat/post-identity/validation phases; fixed and framework accounting; explicit truncation;
  strict trace validation; streamed-size enforcement; transport exceptions; cancellation without
  publication; and rejection of error envelopes presented as HTTP 200 finishes.
- Focused suite: **109 passed**. Full suite: **510 passed, one actual-model test deselected**.
  Ruff lint/format, strict mypy (45 modules), JavaScript syntax and three existing UI fixtures pass.
  The initial 18 failing diagnostic tests preceded implementation. No fixture establishes actual
  provider behavior or source support.
- Rebuilt wheel and checkout identities match. Installed passive doctor/help, packaged assets,
  empty UI and explicit temporary migration checks pass. Imports and missing-qualification denial
  pass with network/process creation denied. Installed passive read/export still verifies the
  historical failed single bundle and preserves its uncertain usage and blocked readiness.
- All **440 pinned prior files and active qualification pointers** are unchanged. All 15 historical
  fixed bundles and 127 review-packet hashes verify; original native 5/10, ID-copy 9/10 and query-copy
  10/10 records remain intact. Lock hash remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

Machine evidence is in [provider-diagnostics.json](provider-diagnostics.json). Browser/container
rebuilding and remote CI were not run for this adapter/trace change. No source acquisition, model
download/switch, qualification refresh, GitHub workflow, push or release occurred. Source/model/
tokenizer assets and protected evaluations were untouched; no human learning fields were filled.

The unresolved provider cause remains a gate for further actual inference and public single-mode
acceptance. Any future provider investigation or trial needs its separately declared evidence scope;
the uncertain operation cannot be resent or reset. Offline T015 recovery fixtures can proceed under
the original root/ownership/deadline contracts, without claiming actual-agent readiness or exposing
single mode publicly. Scientific/source/human and release gates remain open.
