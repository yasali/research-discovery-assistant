# Synthesis-only tool exposure — 30 October 2026

T025's binding fix is verified with fixtures, but its one actual trial **failed (0/1)**. Current-code
counter qualification passed 5/5 and unchanged native capability passed 10/10 first. The actual agent
searched passages successfully, then sent a synthesis request exposing only `ModelComparison`.
The local provider returned HTTP 500 without usable counters. The host retained uncertain usage,
invalidated agent counter readiness and published a claim-free partial. No further generation,
repair, prompt change or retry followed. The original T014 failure remains intact.

The [decision](../../investigate-synthesis-decision.md), [predeclared trial plan](synthesis-trial-plan.json)
and [machine evidence](synthesis-only.json) separate the implementation result from the failed
actual-agent gate. General single-mode CLI/API/UI selection and durable adaptive recovery remain
unfinished. Scientific/source review, human learning and release acceptance remain open.

## Binding and counting change

Installed LangChain 1.4.7 constructs its bound tool list from middleware `request.tools`, then appends
the declared ToolStrategy finish schema. Installed langchain-ollama 1.1.0 explicitly ignores
`tool_choice`; it cannot provide the intended control. Forced synthesis now overrides research tools
with an empty list, leaving the existing exact `ModelComparison` schema as the sole bound tool.
The full ordinary research-tool set and the system/final instructions remain unchanged.

The counter and forwarding guard use that same exact wire. They allow only the unchanged full
registry or its exact finish entry, reject arbitrary subsets and altered schemas, and keep historical
research calls/results available as context. Each estimate hashes its actual request tool list;
the unchanged profile still pins the full registry. Rendering uses the supplied list, with every
existing guard constant retained, including the **full registry's** tool guard. No evidence trimming,
counter discount, synthesis-reserve reduction or larger root ceiling was introduced.

Counter qualification v2 requires five shapes. The original four wires are byte-identical; the fifth
uses short public synthetic counting messages and correlated unavailable research history with the
finish-only tool list. Its guarded input is 5,827 tokens; actual reported input was 2,977. The shorter
fixture was authored before inference to keep qualification within the original 20,000-input root,
not to alter the research question or counter margin. The four original inputs total 14,165; their
sum with the fifth reservation is 19,992. Historical v1 receipts remain immutable and cannot qualify
the new shape. This remains a measured conservative estimate, not exact backend-token parity.

## Operational recovery and qualification outcomes

The first qualification invocation stopped at identity inspection because port 11434 was unavailable.
It admitted one model operation but dispatched **zero chats**, consumed zero tokens and retained all
five planned outcomes (one failed, four not started). Its failed record is
`experiments/agent-counter-smoke/ca915f12a9c240cfade5492ed565a26e/result.json`.

The installed binary was already Ollama 0.40.11, with the existing model directory and key present.
The service was explicitly restored on loopback with `OLLAMA_NO_CLOUD=true` and `OLLAMA_NOPRUNE=true`.
A read-only identity check verified the original model/digest/template without inference or download.
The [operational recovery note](synthesis-service-recovery.json) was saved before the one additional
qualification invocation. The original trial plan and failure were preserved.

The restored invocation passed **5/5**, using 17,142 input / 72 output tokens and zero unresolved
usage. The unchanged native batch then passed **10/10**, using 37,492 input / 393 output tokens,
nine tool attempts and zero unresolved usage. These qualification costs belong to their separate
declared roots, not the research root below. Their complete local records are:

- `experiments/agent-counter-smoke/1ce5732f30fd4e599f3a849030eb96d6/result.json`
- `experiments/agent-capability-query-copy/6b323d8c31884c7dbb5345436d270360/result.json`

## Actual trial: finish-only wire, provider failure

The original public case, frozen corpus/model, copy instructions, source results and nine pass
criteria were retained. The root still has 12 tools / 10 models / 20,000 input / 4,000 output tokens,
120 seconds and a 10-second tool timeout. Synthesis reserve remains 8,000 input tokens; per-call
output reservation remains 512. No second trial was run.

| Step | Observable request/outcome | Accounting |
| --- | --- | --- |
| 1 | Exact original `search_passages` arguments; two passages returned | 3,860 input / 61 output tokens; one successful tool execution |
| 2 | Forced synthesis exposes only `ModelComparison`; provider HTTP 500 | Actual counts unavailable; 8,572 input / 512 output remain reserved |
| Publication | No accepted native finish | Claim-free partial / insufficient; zero findings or rows, two host inventory citations |

The first request is byte-identical to the failed parent's first request. After normalizing only
assistant call IDs, host operation IDs and tool duration, the second request differs from its parent
only by removal of research-tool definitions. Its counted tool-list hash is
`ee368ae07f5a62ffa67e01908a51ed10c4eece170a7d80d8e8dff6bfc923169d` and guarded input is 8,572.
The safe trace retains both producing packets, wires, first public response and all original-ledger
reservations. The missing second response is recorded as null, not reconstructed.

The root lasted **42.671 seconds** and charged **2 model calls, 1 tool attempt, 12,432 input /
573 output tokens, one unresolved reservation**. Only 3,860 / 61 are known actual tokens; the rest
are reserved for the uncertain second call. Unknown usage is not zero or a measured consumption
figure. Two reservations settled and the final model reservation remains uncertain. Subsequent
agent readiness is blocked by the counter invalidation; no uncertainty was cleared to obtain a pass.

Five of nine criteria passed: model dispatch, successful model-selected research, supplied passages,
partial scope and bundle verification. Known usage, native finish, a model-produced cited report
and absence of report error failed. Provider status is confirmed as 500; its underlying cause is
not established. Raw provider error/generation payloads and private reasoning were not exported.
The second `sdk_matches` acceptance marker remains false because the provider failure stops the
operation before that marker is assigned; it is not evidence of a detected serialization mismatch.

Artifacts are in `experiments/agent-smoke/c653d1516fb144d89ef8730c99f5db26/` (`plan.json`,
`result.json`, `observation.json`, `bundle.json`). Task is
`agent-check:c653d1516fb144d89ef8730c99f5db26`, owner `local-agent-check`. Report hash is
`4de17aa7473f398dd222a291e328cbb9776bcea27ff3a0edebe71d21d3c208bc`.
Original T014 remains a separate 0/1 assessment; this trial is also 0/1. Neither is scientific or
semantic acceptance. The two short METHODS headings remain an inventory, not evaluation findings.

## Software checks and next boundary

- **12 new boundary checks** pass: native finish through the narrowed installed-framework binding,
  preserved research history, exact wire/count/hash correspondence, ignored-tool denial, SDK
  reinsertion denial, provider rejection/unknown usage without repair, unchanged guard constants,
  arbitrary subset/empty/mutated schema denial, trace hash relabelling denial and v1/incomplete
  receipt rejection. Focused suite: **65 passed**.
- Full suite: **481 passed, one actual-model test deselected**. Ruff lint/format, strict mypy
  (45 modules), JavaScript syntax and three existing UI fixture checks pass. Initial red tests
  reproduced the exposure defect; an interim test-placement error was corrected before the final
  full suite and before inference.
- Rebuilt wheel/source identity and packaged assets match. Passive doctor/help, empty UI and
  explicit temporary migration checks pass. Imports, missing qualification and prior-code receipt
  denial pass with network/process creation denied. Installed passive read/export of the actual
  trial verifies the report and retains the uncertain reservation, with zero further inference.
- **341 prior files** remain unchanged, including T014 and prior qualifications' experiment files.
  Known historical counter/native immutable receipt hashes remain intact. All 15 historical fixed
  bundles and 127 review-packet hashes verify. Lock, profile, source/model/tokenizer assets and
  protected evaluations were unchanged. No live-source acquisition or GitHub workflow occurred.

T026 is the next bounded diagnostic/design task: establish a privacy-preserving provider-failure
record and inspect the failed final-call boundary without another generation, altered limits or
hidden repair. The cause must be established before declaring another trial. T015–T017 and all
source/human/scientific/release gates remain open. Browser/container rebuilding and remote CI were
not run for this CLI/runtime boundary; nothing was pushed or released.
