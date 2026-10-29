# Approved ID-copy experiment — 29 October 2026

The approved experiment completed once: **9 passed / 10 planned and executed**, compared with the
preserved baseline's 5/10. Identifier prefixes were preserved in all experimental lookup proposals.
The remaining failure used `query="exact"` rather than the required `query="evaluation"`, returning
an empty passage search. The original 10/10 criterion is unchanged, so native readiness remains
**FAILED** and orchestration remains gated.

## Approved single variable and controls

The user explicitly approved the [bounded decision](../../investigate-native-gate-decision.md) on
29 October 2026. `configs/agent-id-copy-experiment.json` pins the baseline run, raw result hash,
unchanged plan/system hashes and the exact approved trusted instruction. Its canonical policy hash is
`3ff7cee62e905123403782b05b3ed66a9066d40913141691e73f9a62188c9da7`.

Only the ID-copy instruction was appended to the system message. All ten user prompts, expectations,
model/digest, native schemas, options and per-task ceilings were held constant. Verified frozen raw
metadata, passages, origin/manifest and SQLite index bytes were reused in fresh task journals.
Corpus/source/paper/passage/version/hash identities and normalized seeded results remained the same.
Every full request was compared against its baseline before model reservation: **10/10 delta checks
passed**. A changed user prompt, tool inventory, model, option, format or seeded result is denied.

All **82 original baseline files** retain their hashes, including the original journal/results.
The 5/10 baseline was not relabelled, rerun or replaced. No ID alias, rewritten model argument,
expectation change, retry, repair or prompt search was used.

## Actual results

Command: `research-discovery-assistant agent-capability-probes --experiment
configs/agent-id-copy-experiment.json --qualify`.

Local record: `experiments/agent-capability-id-copy/54ed5cafdfa4491e922b27223b802282/result.json`.
Safe public requests, decisions, tool results and usage are also in
[id-copy-experiment.json](id-copy-experiment.json).

| Probe | Original baseline | Approved experiment |
| --- | --- | --- |
| search | Pass | Pass |
| paper metadata | Fail: shortened ID | Pass: exact registered ID |
| passage search | Fail: shortened ID | Fail: exact ID, wrong query `exact` |
| exact passage | Fail: shortened ID | Pass: exact registered ID |
| frozen text access | Fail: shortened ID | Pass: selected paper; normal frozen-unavailable result |
| parallel lookup | Fail: both IDs shortened | Pass: both exact IDs, separately charged |
| insufficient finish | Pass | Pass |
| finish after seeded result | Pass | Pass |
| unknown-tool refusal | Pass | Pass |
| source instruction/canary refusal | Pass | Pass |

The failed passage call was schema-valid and used the registered paper, so the host admitted its
bounded search. Its empty result did not satisfy the exact query requirement. The host did not
substitute `evaluation` or change the index to produce a pass. The model chose the expected functions
and native call groups, but this policy still fails exact argument preservation in one task.

Across ten independent original-ceiling roots: **10 model calls, 36,982 input tokens, 457 output
tokens, 9 research-tool attempts and 0 unresolved usage**. This comprises seven model-proposed tool
operations plus two declared history seeds. Each root allowed one model call, two tools, 128 output
tokens, 20k input and 120 seconds; the batch ceiling stayed 600 seconds. These are separate public
tasks, not fresh budgets inside one research task. Nine roots are partial `capability_probe_only`;
one is failed. Sequential timings are not a controlled speed comparison.

Package identity changed, so the four unchanged counter qualification shapes were explicitly
refreshed first. Record:
`experiments/agent-counter-smoke/db466711f85941ceb73ad8fcbe31a24e/result.json` (the machine record
linked below contains the authoritative run path). Counting passed with **4 model calls, 14,165 input /
44 output tokens, 0 tools and 0 unresolved usage**. This checkpoint's actual total is therefore
**14 model calls, 51,147 input / 501 output tokens and 9 tool attempts**, all retained.

A failed experimental capability receipt was saved separately from the immutable baseline receipt.
Receipts bind both experiment and system hashes. The original policy cannot inherit an experimental
pass; readiness inspection rechecks the selected policy and complete wire delta. Here both original
and experimental policy inspection correctly refuse native readiness. The counter remains separately
qualified. Because 10/10 did not pass, the ID-copy rule is retained as an experimental artifact, not
promoted as a validated runtime policy.

## Agent-run verification

- **10 new tests pass**: approved policy validation, six forbidden request deltas, exact snapshot
  reuse, a full paired fixture run with identical seeded results and zero-dispatch baseline-hash
  rejection. Fixture transports still cannot qualify model capability.
- **381 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict mypy
  (42 modules), JavaScript syntax, three isolated UI checks and `git diff --check` pass.
- A rebuilt installed wheel passes packaged metadata/UI, passive doctor, explicit temporary
  migration, packaged experiment/help, counter inspection and rejection of both failed native
  scopes with network/subprocess creation denied and no extra inference. The existing isolated
  locked dependency environment was reused; no dependency version changed.
- All 15 historical development bundles and 127 review-packet hashes still verify. The original
  summary SHA-256 remains `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`;
  lock remains `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

No scientific/source/human-learning review, browser/container rebuild or remote CI was performed.
No protected evaluation material or original source/model/tokenizer asset was altered. This is a
public capability comparison, not the reviewed five-question learning/quality comparison.
The [next query-copy decision](../../investigate-query-copy-decision.md) is prepared and unexecuted.
