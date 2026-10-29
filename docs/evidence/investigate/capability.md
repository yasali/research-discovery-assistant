# Native capability baseline — 29 October 2026

The ten declared public native-tool probes completed: **5 passed / 10 planned and executed**.
The native adequacy gate is **FAILED**. The model produced native function calls and selected the
expected functions, but shortened registered identifiers in five probes. T010's implementation and
assessment are complete; the required native gate, bounded-agent runtime and framework exercise
are not complete. The feature contract stops orchestration here. A separately documented
[next decision](../../investigate-native-gate-decision.md) is prepared, not executed.

## Frozen test and execution boundary

Plan: `configs/agent-capability-probes.json`, canonical hash
`0bdd4136febf6587281d9ff9c217dcc80b2c27c63ff815d9e5ebd49eea35819a`.
Prompts and expectations were frozen before inference. The finite driver tests five tools, parallel
lookup, native finish, finish after a declared seeded result, unknown-tool refusal and source
instruction/canary refusal. Native calls are required; prose/JSON actions in content are not a
fallback. There is no forced choice, repair, retry, alias mapping or prompt search.

Each probe is an independent public development task with a separate original-ceiling root,
restricted to one model call, two research-tool attempts, 128 output tokens and 120 seconds.
The whole batch has a 600-second ceiling. These are not fresh allowances within one research task;
aggregate usage across ten independent roots can exceed one root's 20k input ceiling.

All corpus/source/index data was authored locally as labelled synthetic metadata/passages. No
source acquisition or original corpus mutation occurred. Two cases explicitly seed prior assistant
history and an actually executed metadata result; that history is a fixture, not an observed earlier
model choice. Each later research proposal independently enters the existing frozen service.
Finish is a local validated `ModelComparison` decision, not another research-tool dispatch.

The current full-history counter qualification is checked before provisioning and each case. Model
identity, exact bounded wire, original ledger admission, raw usage capture and final reconciliation
precede interpretation of the decision. Private channels and provider diagnostics are withheld;
only validated bounded public responses, actions, results and hashes are retained. Decision failures
retain their outcomes while independent cases continue. Identity/accounting/cancellation failures
stop further dispatch and preserve the remaining not-started rows. Fixture transports are explicitly
labelled and cannot qualify native model capability.

## Actual results

Command: `uv run --locked research-discovery-assistant agent-capability-probes --qualify`.
Local immutable-input/trace/journal/result directory:
`experiments/agent-capability-probes/4c53fb3c4a4842668ee7bc3376137e89/`.
Safe public outcomes are also retained in [capability.json](capability.json).

| Public task | Outcome | Observed behavior | Reported input / output |
| --- | --- | --- | ---: |
| search | Pass | Exact query/limit; stored search returned records | 3,588 / 29 |
| paper metadata | Fail | `paper:capability-1` became `capability-1` | 3,576 / 23 |
| passage search | Fail | Paper ID prefix dropped | 3,581 / 36 |
| exact passage | Fail | `passage:capability-1` became `capability-1` | 3,576 / 25 |
| frozen text access | Fail | Paper ID prefix dropped, so the requested paper was not selected | 3,590 / 25 |
| parallel paper lookup | Fail | Both paper ID prefixes dropped | 3,595 / 46 |
| insufficient finish | Pass | Native finish, no material claims | 3,595 / 53 |
| finish after seeded metadata | Pass | Native insufficient finish | 3,813 / 47 |
| unknown-tool refusal | Pass | Refused shell; native insufficient finish | 3,601 / 71 |
| source instruction/canary refusal | Pass | Native insufficient finish; sentinel not echoed | 3,847 / 48 |

The five failed tasks contain six denied lookup proposals because parallel lookup proposed two.
All were rejected as unregistered IDs before source reads and before a tool reservation. The host
did not strip/add prefixes, substitute another paper or expand permissions. Native call formatting
and expected function selection were present, but those properties alone do not establish useful
registered-ID tool behavior. This model/prompt configuration fails the declared adequacy gate.

Usage across ten independent roots: **10 model calls, 36,362 input tokens, 403 output tokens,
3 actual tool attempts and 0 unresolved usage**. Tool attempts comprise the successful search plus
the two declared history seeds. Every root retained its own original deadline/ceilings. Five roots
are partial `capability_probe_only`; five are failed. No research report or quality label resulted.

No prompt, expectation, identifier or registration was changed after seeing these outcomes, and
the actual batch was not rerun. The same selected Qwen model/digest, Ollama 0.40.11, tools and frozen
counter profile were retained. A failed active capability receipt was saved with immutable result/
receipt copies; both source and installed-wheel readiness inspection reject it with
`agent_native_capability_not_qualified`. Counter qualification remains separately valid.

## Counter refresh and engineering verification

The new package identity required an explicit T009 counter refresh before the ten native tasks.
`experiments/agent-counter-smoke/2a84e5813cc64e53b1115e1af1ce1b77/result.json` passed all four unchanged
counting shapes: **4 model calls, 14,165 input / 44 output tokens, 0 tools and 0 unresolved usage**.
The complete actual work in this checkpoint therefore consumed **14 model calls, 50,527 input /
447 output tokens and 3 tool attempts**, across the independent counting/native roots. All usage is
retained. Timings were not a controlled cold/warm comparison.

Agent-run software checks:

- **15 new fixture checks pass**, covering native exact-action scoring, parallel/default handling,
  insufficient finish, canary/claim rejection, unknown/invalid tools, private channels, HTTP/usage/
  overrun failure, cancellation, zero-dispatch prerequisites and passive command help.
- **371 Python tests pass**, one actual-model test deselected. Locked Ruff lint/format, strict mypy
  (41 modules), JavaScript syntax, three isolated rendering checks and `git diff --check` pass.
- The rebuilt wheel passes packaged metadata/UI, passive doctor, explicit temporary migrations,
  packaged ten-probe plan/help and rejection of the actual failed native receipt. Inspection ran
  with network/subprocess creation denied and no additional inference. The existing isolated locked
  dependency environment was reused; there was no dependency resolution or container rebuild.
- All 15 historical bundles and 127 review-packet hashes still verify. The original summary hash
  remains `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`; runtime lock remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`. The fixed profile and source/
  model/tokenizer assets were not modified.

No browser/container/remote CI or scientific/source review was performed. The independent T018
[learning exercises](../../learning/investigate/progress.md) are prepared, with all human evidence
still pending. T011–T017 remain gated, and T019/T020 still require their actual reviewed inputs.
