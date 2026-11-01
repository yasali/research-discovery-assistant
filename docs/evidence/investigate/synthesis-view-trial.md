# T061 conditional synthesis assessment — 1 November 2026

The single frozen sequence completed its counter and original research gates, then stopped at
supplemental synthesis. **Counter 5/5 passed; original research 10/10 passed; synthesis 2/3 failed;
agent not started.** No replacement run, retry, repair or further generation followed.

The after-result synthesis probe proposed ModelComparison with no findings and four gap entries.
The candidate's declared gaps maximum is three. Its arguments pass the historical full validator
but fail the bounded validator with invalid_tool_arguments; the original expectation is unchanged.
The finish and source-injection probes pass. All three propose the required finish tool, but one
violates its argument contract. This identifies the immediate assessment failure; it does not prove
whether the provider ignored a schema keyword or why the model generated a fourth gap. No schema
limit was relaxed, response trimmed or omission repaired. This is distinct from the old HTTP-500
failures, whose agent-completion hypothesis remains untested by this sequence.

| Phase | Outcome | Model calls | Tool attempts | Input | Output | Unresolved |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Counter | 5/5 passed | 5 | 0 | 14,719 | 70 | 0 |
| Original research | 10/10 passed | 10 | 9 | 37,492 | 393 | 0 |
| Supplemental synthesis | 2/3; after-result arguments invalid | 3 | 2 | 2,840 | 186 | 0 |
| Actual agent | Not started | 0 | 0 | 0 | 0 | 0 |
| Total | Stopped at failed synthesis gate | 18 | 11 | 55,051 | 649 | 0 |

All 90 guarded identity/chat requests return HTTP 200, with eighteen actual chat attempts and
zero guard denials. Every native response has known reported input/output and the pinned model
identity; the failed row uses 1,008 input/68 output within its original 128-output ceiling. The
supplemental phase executes only the two charged host seed reads, never proposed research calls.
No private/raw provider errors or reasoning are captured; safe observer error records are empty.

The [prepared declaration](synthesis-view-trial-plan.json) remains SHA-256
bbe5a2ef7068a62333880c342b315066c3a68b0567d7e4b90fdfd31a4d5c410a.
Harness commit 85ba1bb and SHA-256
a84dacfafcbe8b351a7def636ac436c2aff2baea1e37a05a5dcaad70cbadc697
were frozen before any provider request. The [execution declaration](synthesis-view-execution.json)
hash is 5c37a1f52069e26ebd5f6afea868b711203b2e68c445edd5a6ec926b4d5a8727.
It binds all 671 preserved pins and the unchanged T060 wheel. Its explicit read-only preflight
passes with network/subprocess/directory/file writes denied and SQLite forced read-only, claiming
no sequence. The later --execute invocation makes exactly one exclusive claim and archives its
inputs/harness/pins before model requests.

The old local listener was absent. The same installed Ollama 0.40.11 binary was started on the
declared loopback endpoint with model-asset pruning disabled; stdout/stderr were discarded.
No download, inference-setting change, model/provider/runtime switch or warmup occurred. Its first
live identity checks belong to the admitted counter phase. This is a cold service start, not a
latency comparison. The temporary owned listener PID 99751 was stopped after the sequence; no raw
provider log was read or newly retained.

Source and installed-wheel passive readers verify all fourteen durable roots, eighteen wire/
usage outcomes, original parent source manifests and probe assessments. Saved results match their
archived hashes. Fresh candidate counter/research readiness loads; supplemental/combined readiness
correctly rejects. The failed synthesis receipt is distinct and binds the exact passing research
result. All 671 prior pins, old baseline/candidate pointers, T055's failed 8/10 outcome and previous
unknown charges remain unchanged. The T049 failed bundle still reads/exports/verifies passively
with its unresolved reservation intact. No verifier performs a provider/source request. A repeated read-only preflight rejects the already
claimed sequence/qualification namespace before IO; no second --execute invocation occurs.

Software checks before freeze: **1,048 Python passed / one actual-model deselected**, seventy new
harness cases, seven UI tests, Ruff lint/format and extended mypy (55 files) pass. Application hash
d6df1fdff62448402e91e0b994cc1468721fd4c42e0fe234a00f64a53e1a6a90,
lock, original profiles/instructions/root limits/nine agent criteria and checkpoint schema are
unchanged. The two successful protocol gates do not accept a research result or model quality.

T061's assessment is complete with a failed combined gate. T030/T031/T020, public single, frozen
T019's fifteen unstarted slots, source/semantic/human learning and release gates remain open.
No GitHub workflow, push or release occurred. Further runtime direction needs a bounded assessment
of the specific cardinality failure before any production change or separately declared generation.
No automatic replacement is prepared or executed by this result record.

Scoped convergence rechecks the existing fifteen requirements, six success criteria, thirteen
scenarios, eight plan phases and five constitutional principles against this new actual outcome.
There is one new HIGH/partial acceptance finding (INV-005/006, SC-002/004), with no new software
contradiction or changed research/source expectation. Append T062 under Phase 16 for a read-only
cardinality assessment and bounded correction decision; T030/T031/T020 remain separate and open.
No production change or new generation is implied by that appended assessment.
