# Full-history counter checkpoint — 28 October 2026

T009 is implemented and separately qualified. `AgentCounter` counts a complete native-tool request,
including earlier assistant calls, tool results, tool definitions and optional structured finish
format. It does not reuse Discover's two-message qualification or introduce an adaptive agent.
Native decision capability, research acceptance and human learning remain separate open gates.

## Profile and counting boundary

The strict `agent-counter-v1` profile binds the unchanged fixed profile bytes, selected tokenizer/
runtime/templates, LangChain schema conversion and Jinja versions. The five tool definitions match
actual framework wrappers; the additional `ModelComparison` definition reserves the intended finish
schema. A passive unbound metadata factory performs schema conversion without runtime authority.
Future changes to the actual agent finish schema or serialization require matching qualification.

The estimate sums pinned-template tokens and full-wire tokens (at least one unit per four UTF-8
bytes), then adds 256 guard units, 16 per message and 32 per tool. Every repeated context is counted
again; no cache or incremental-history discount is applied. This is deliberately conservative,
with `exact=false`, and the measured cases do not establish a universal upper bound.

Requests are limited to 1 MiB and 32 strict system/user/assistant/tool messages with complete
correlated result groups, the pinned tool inventory, deterministic original 24k context/options,
streaming/reasoning off and an optional exact finish schema. Unknown fields, malformed/duplicate/
nonfinite JSON, altered tools/options and unescaped control delimiters fail before admission.
Source/model/tokenizer assets are only read and hash-checked. Imports and doctor do no provisioning
or inference. The new profile is packaged, including the Docker context allowlist; local qualification
receipts are ignored by Git and excluded from the image.

## Explicit qualification and actual results

Command: `uv run --locked research-discovery-assistant agent-counter-smoke --qualify`.
The four predeclared counting shapes use only public synthetic history. Prior tool results in these
packets are labelled synthetic fixtures; no proposed tool executes. The existing bounded HTTP client
retains loopback/route/size/header controls. The host reserves each call before identity inspection
and actual chat, captures raw usage before channel checks, and reconciles in `finally`. Unknown usage
remains reserved. Underestimation/output overrun blocks qualification even when the ledger raises
its own overrun error after retaining consumption. Cancellation withholds late output and stops the
remaining probes. No retry, provider switch, acquisition or model download occurs.

The [Ollama chat API](https://docs.ollama.com/api/chat) documents prompt/output usage counters, and
its [tool-calling guide](https://docs.ollama.com/capabilities/tool-calling) describes returning prior
assistant calls and tool results in history. Actual pinned local behavior below, rather than those
examples, supplies this checkpoint's evidence.

Local record: `experiments/agent-counter-smoke/bc6e4f5136d54d2dae9a478f0b55dc28/result.json`.
Its journal, public wire packets and all four outcomes are retained. Safe measured metadata is also
recorded in [counter.json](counter.json).

| Public counting shape | Conservative reservation | Reported input | Reported output |
| --- | ---: | ---: | ---: |
| Tool inventory, initial question | 7,094 | 3,474 | 2 |
| One prior assistant call and tool result | 7,232 | 3,524 | 11 |
| Parallel calls and both results | 7,329 | 3,562 | 11 |
| Repeated Unicode context and finish format | 8,221 | 3,605 | 20 |

All four passed without underestimation. Original-ceiling isolated root usage: **4 model calls,
14,165 input tokens, 44 output tokens, 0 tool attempts and 0 unresolved usage**, within 120 seconds.
The root is intentionally `partial/counter_probe_only`. Sequential cold/warm timings were not
controlled; no speed comparison is claimed. Responses are represented by public-channel hashes,
not stored private reasoning, and native decision correctness was not assessed.

The selected model/digest and Ollama 0.40.11 identity are unchanged. The separate active qualification
and immutable receipt/result copies live under `data/qualifications/`. Readiness verifies their
hashes, all four outcomes/estimates, assets, schema/profile, probe plan, package and lock identity.
A failed explicit `--qualify` records a failed active receipt and cannot retain a readiness pass.
The original fixed qualification and its profile were not modified.

## Agent-run software verification

Counter tests were observed failing before the counter existed. Driver boundary checks caught an
overrun escaping final reconciliation before that error was recorded correctly; passive CLI help
and fixture setup issues were also corrected. Final verification:

- **32 new fixture checks pass** across request/history/profile validation and probe accounting,
  including known/unknown/invalid usage, input/output overruns, private-channel rejection, transport
  failure, cancellation before/during/after dispatch, receipt tampering and active invalidation.
- **356 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict mypy
  (40 modules), JavaScript syntax, three isolated UI checks and `git diff --check` pass.
- The first full suite had one four-second timeout in an existing MCP frame/control test while
  actual model/packaging work was also running. The unchanged test passed alone; the complete
  suite then passed without model work. No threshold, assertion or expectation was changed.
- The rebuilt wheel passes packaged lock/profile, passive doctor/empty UI and explicit temporary
  migration checks in the existing isolated locked runtime environment. Its new profile/default
  lookup and actual saved qualification inspection pass with network/subprocess creation denied.
- All **15 historical bundles** and **127 review-packet file hashes** still verify. The old summary
  SHA-256 remains `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`.
  Lock SHA-256 remains `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

No new browser/container/remote CI run or source/semantic/human-learning review was performed.
The four actual counting calls above are separate from default pytest and do not satisfy T010's
ten native-tool decisions. T010 is the next bounded dependency; `single` mode is not available yet.
