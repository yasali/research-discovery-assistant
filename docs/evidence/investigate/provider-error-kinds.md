# T033 safe provider-reported error kinds — 31 October 2026

Engineering checkpoint only. Optional fixed enum fields now retain a provider-reported error
family (`tool_call_parse`, `json_parse`, `template_render`) and, when recognized, a JSON fault
(`unexpected_eof`, `invalid_character`, `type_mismatch`). They do not establish an independently
verified root cause, processing location or output truncation. Unrecognized messages stay absent.
No new actual model request, qualification refresh or source request occurred in this checkpoint.

The [pinned Ollama Qwen3 parser](https://github.com/ollama/ollama/blob/v0.40.11/model/parsers/qwen3.go)
wraps JSON decoding failures, and propagates them from its tool parser. The
[pinned server routes](https://github.com/ollama/ollama/blob/v0.40.11/server/routes.go) demonstrate
that errors can become JSON error envelopes. A generic HTTP 500 cannot identify their origin.
[The provider's primary issue report](https://github.com/ollama/ollama/issues/17647) also illustrates
why an unannotated JSON error should not automatically be labelled a tool-parser failure.
Those sources inform a conservative prefix classifier, not a diagnosis of any saved local trial.

The host reads at most 256 characters of an error string from an already validated/bounded JSON
chat error object. Only exact anchored prefix families are eligible. A generic JSON decoding
prefix remains `json_parse`; it is not upgraded into a tool-parser or truncation claim. The
classifier never searches the private raw-output suffix of a tool-parser message for a fault.
Template errors retain only their family, without arguments, field names or model text.

Classification requires the chat phase, `/api/chat`, a valid object and either 5xx or a 200 error
envelope. An explicitly mismatched model suppresses the new fields; ordinary error objects without
a model field can retain a reported family. Counter trust remains stricter and unchanged: only an
exact matching model tag can supply known token counters, independently per counter. Identity,
post-identity, validation, malformed/oversized/encoded bodies and unmatched/non-string errors do
not gain a family. The existing HTTP error category, safe exception text, host permissions,
request bytes, retry policy, model options, root ceilings and readiness gate remain unchanged.

No raw error string/suffix, error hash, free-form provider code, private channel or response header
is retained. Strict validation rejects unsupported enum values, details without a family, template
families with JSON details and inconsistent phase/route/status/payload/category combinations.
Old `provider-failure-v1` records omit the fields and remain valid. The checkpoint schema hash
remains `d2a173b63747e2aa3c93892809c4c0feb3362f4fd7f340c0b02d8f97e642c8dd`.

Verification: the 18 initially failing new cases were observed before implementation. The final
24 new cases, 75 focused provider/variant checks and all 712 default Python tests pass (one actual-
model test deselected). Ruff lint/format and mypy over 50 source modules pass; seven UI fixtures
and JavaScript syntax pass. Fixed and SDK fixtures preserve known input plus unknown output without
retry or private error leakage. Agent fixtures verify the strict public trace and uncertain charge.
Fixtures cannot establish a provider cause or actual-agent acceptance.

The offline-built installed wheel has the same package hash as source. Passive imports/help/
comparison checks, new enum fixtures, old actual failed bundles, isolated variant bundles and
recovered fixtures pass with network/process/runtime construction denied. All 460 frozen prior
files and active receipts remain unchanged during this offline checkpoint. The current container
was rebuilt with unchanged pinned bases/lock; read-only/no-network profile, public-bundle, empty UI
and enum-fixture checks pass. Verified image:
`research-discovery-assistant:verify-provider-kinds-20261031`, linux/arm64,
`sha256:73ef44c40b2d2557815fd9dbd6e9a7794d125571b15fdffc70fbcd96d1ce0d1a`.
No other platform was executed.

A fresh actual diagnostic needs its own predeclared scope after this checkpoint. It must preserve
all previous failures and unknown usage, match current qualification and stop after its declared
sequence. This change does not refresh qualifications, enable public single mode, supply a human
prediction, start the fifteen-slot comparison, change the model/provider or grant release.
