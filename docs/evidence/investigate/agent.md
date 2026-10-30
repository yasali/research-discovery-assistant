# One bounded actual-agent assessment — 30 October 2026

T014's single predeclared development run **failed the agent gate (0/1)**. Current-code counter
qualification passed 4/4 and unchanged native capability qualification passed 10/10 first. The
installed framework then made two actual model calls and executed one model-selected passage
search. The next model response selected `read_passage` during a host-required synthesis-only
call. The host rejected it before tool dispatch with `agent_synthesis_only`. No native finish or
model-generated finding was accepted. A verified, claim-free host partial preserves two excerpts.

This completes the bounded assessment, not successful agent acceptance. No retry, prompt retuning,
counter relaxation, larger budget or model/provider change followed the failure. Fixed remains the
supported default; general single-mode CLI/API/UI execution and adaptive recovery remain unfinished.

## Frozen case and commands

The agent-authored [plan](../../../configs/agent-runtime-check.json) was pinned before inference.
It asks for `search_passages`, paper `openalex:W2807111212`, query `evaluation`, limit 2, followed by
one supported finding, a partial comparison and missing-context gaps. A read-only development
preflight found two full-text METHODS passages of 61 and 78 characters. These are section headings;
they do not establish evaluation results. This was case-authoring by the coding agent, with no
human prediction, task acceptance or semantic review supplied.

The case uses the existing frozen pilot, corpus
`corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac`, manifest hash
`6e9855136435eb2c39064767bb886135576178be668b8a8e33342cfdbde15f2a`. The model is unchanged:
`qwen3:4b-instruct-2507-q4_K_M`, digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, Ollama 0.40.11.
The approved query-copy policy, five tools, schemas, tokenizer and original root ceilings remain
unchanged: 12 tool attempts, 10 model calls, 20,000 input / 4,000 output tokens, 120 seconds and a
10-second tool timeout. Per-call output admission remains 512 tokens.

The following commands were executed sequentially, once each, using the locked existing environment
and `UV_CACHE_DIR=/tmp/research-assistant-uv-check-cache`:

```bash
uv run --locked --no-sync research-discovery-assistant agent-counter-smoke --qualify
uv run --locked --no-sync research-discovery-assistant agent-capability-probes --experiment configs/agent-query-copy-experiment.json --qualify
uv run --locked --no-sync research-discovery-assistant agent-smoke
```

The first two exited 0; `agent-smoke` exited 1. Qualification used 14 model calls across its declared
roots: 51,657 input / 437 output tokens, nine tool attempts and zero unresolved reservations. These
are qualification costs, separate from the one research root below. The counter is conservative,
not an exact tokenizer guarantee. The refreshed ten native cases retain the original frozen
prompts, expectations and query-copy experiment controls; this is no new prompt experiment.

## Actual trace and resource accounting

| Step | Observable decision | Host result |
| --- | --- | --- |
| 1 | `search_passages` with the exact requested paper/query/limit | One successful tool execution; two passages returned |
| 2 | `read_passage` for a returned registered passage ID | Denied during synthesis-only mode; zero additional tool executions |
| Publication | No accepted `ModelComparison` finish | Partial / insufficient, zero findings or comparison rows; two host-labelled inventory citations |

The first call used 3,860 input / 61 output tokens; the second used 4,836 / 78. The root therefore
used **2 model calls, 1 tool attempt, 8,696 input / 139 output tokens, zero unresolved usage**, in
32.016 seconds. All three reservations settled. Both calls' complete safe wires, responses,
producing packets and actual counters are retained. Private reasoning is excluded.

Before the second call, 16,140 input tokens remained. Its non-final guarded input estimate was
9,874; adding the unchanged 8,000-token future synthesis reserve would require 17,874. The host
therefore appended the existing final-synthesis instruction. That admitted final request had a
9,918-token guard and exposed the existing full tool set. The model selected another research
tool despite the synthesis instruction. The current host denial worked, but the full tool exposure
and conservative reserve interaction need a separate fixture/design checkpoint before further
actual-agent work. This observation does not justify reducing the guard or raising ceilings.

The second call's `sdk_matches` acceptance marker remains false because synthesis validation
stopped before that marker was assigned; the trace records `agent_synthesis_only`, not a detected
SDK serialization mismatch. No schema repair or hidden continuation ran.

Six of nine predeclared structural criteria passed: known usage, actual model dispatch, successful
model-selected research, supplied passages, partial scope and portable-bundle verification. Native
finish, a model-produced cited report and absence of a report error failed. All criteria were retained.
The host excerpts are an inventory, not evidence of generated conclusions or a scientific pass.

Local artifacts are retained under
`experiments/agent-smoke/41a88dc64fd8474191d8310c07d9c602/`: `plan.json`, `result.json`,
`observation.json` and `bundle.json`. Task ID is
`agent-check:41a88dc64fd8474191d8310c07d9c602`, owner `local-agent-check`. The immutable report hash is
`d0ca94d571c18bd1a7f6604ce3093d4a826b557ae05757371ec31e3bc7293845`.
The [machine record](agent.json) includes exact result, trace/bundle hashes, per-call decisions,
reservation records, qualification references and all outcomes. Raw source/model files stay outside Git.

## Software verification and remaining work

- Eight new fixture checks pass: successful driver recording cannot qualify an actual agent;
  unknown-tool, publication-failure and cancellation outcomes retain observations/usage;
  missing qualification, changed corpus and altered limits reject before task/run creation;
  CLI help stays passive.
- **469 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict mypy
  (45 modules), JavaScript syntax and three existing UI fixture checks pass. The initial failing
  driver checks preceded implementation; fixtures use the installed framework with labelled HTTP.
- The rebuilt installed wheel matches source identity. Passive doctor, packaged assets, empty UI
  and explicit temporary migration checks pass. New imports/help and missing-qualification denial
  pass with network/process creation denied and no application-data provisioning.
- Installed passive read/export of the actual root also passes with network/process creation
  denied: original stored evidence and portable-bundle verification agree, all three reservations
  are settled and both qualification receipts remain compatible. No additional inference occurred.
- All 15 historical development bundles, 127 review-packet hashes and 248 files across the original
  5/10, ID-copy 9/10 and query-copy 10/10 runs remain intact. Historical summary hash remains
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`;
  lock hash remains `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

`agent-smoke` is an explicit diagnostic, not public single-mode task selection. It verifies compatible
qualification and corpus identity before creating one fresh root, saves the observation before
publication, and retains every final outcome. That saved observation is not an adaptive checkpoint.
Imports and doctor stay passive; no corpus/index migration, acquisition or model asset change occurs
in the driver. Browser/container rebuilding and remote CI were not run for this CLI-only boundary.
No GitHub Actions workflow was created. No live-source request, model download, paid service,
protected-evaluation access, push or release occurred.

T025 records the next fixture/design remediation boundary for synthesis-only tool exposure. T015–T017
remain unfinished; a successful actual-agent report has not been demonstrated. Scientific/source
acceptance, human learning and the reviewed five-question comparison remain separate and open.
