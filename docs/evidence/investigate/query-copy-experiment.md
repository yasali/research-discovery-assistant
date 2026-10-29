# Approved query-copy experiment — 29 October 2026

The user approved the [one-run decision](../../investigate-query-copy-decision.md). The actual
experiment passed **10/10**. The previous passage failure now proposes `query="evaluation"` with
`paper:capability-1` exactly preserved. All other tool, parallel, finish, unknown-tool and synthetic
source-instruction/canary cases pass. The original **5/10** and ID-copy **9/10** results remain intact;
all **165 earlier files** retain their hashes. This is public synthetic native capability evidence,
not scientific/source acceptance, a reviewed five-question comparison or human learning completion.

## Frozen policy and controls

`configs/agent-query-copy-experiment.json` pins the 9/10 parent result, original plan, parent system
and ID-copy experiment hash. Its canonical hash is `43aa6f9c7003269c743aa4aa353768d382555e0ba97ff381226404976f47385b`.
The combined trusted system hash is `1b76fce9cf56332ee77b2928b58d7d3dcc465961e84d94181ff61b5347ed6b73`. The approved ID-copy instruction remains
fixed; only the approved query-copy suffix was appended. Both instructions are frozen for later
runtime under the user's explicit approval, without another routine approval step.

The loader verifies the parent's complete ID-copy wire lineage against the original baseline. Each
new full wire request must equal its parent plus only the query-copy suffix before model reservation.
**10/10 delta checks passed.** Frozen metadata/raw/passages/origin/manifest/index bytes, corpus/paper/
passage/source/version/hash identities, normalized seeded results, user prompts/expectations, model/
digest, tool schemas, options and ceilings are unchanged. No aliases, rewritten arguments, changed
index/scorer, forced tool choice, retries, repair, prompt search or model/provider switch occurred.
Each input count increased by exactly 51 tokens versus the parent (510 total).

Local result: `experiments/agent-capability-query-copy/98a00fa643bf40fc9276ae8ece072490/result.json`. All public requests, decisions, tool results and usage are retained in
[query-copy-experiment.json](query-copy-experiment.json). A separate passed capability receipt binds
this selected experiment/system/code/lock/model identity. Installed-wheel passive inspection accepts
only this scope; original and ID-copy-only scopes remain rejected. Network/process creation was
denied during that inspection. A later code/model/schema/lock change still requires matching
qualification before inference; this checkpoint does not qualify future runtime changes.

## Actual usage and preflight correction

The ten native roots used **10 model calls, 37,492 input / 393 output tokens, 9 tool attempts and
0 unresolved usage**. Seven operations were model-proposed; two were declared seeded history calls.
Original per-root ceilings remain one model, two tools, 128 output, 20k input and 120 seconds;
the batch ceiling remains 600 seconds. These independent public roots do not reset any research task.

Two four-shape counter refreshes each passed with 14,165 input / 44 output tokens and no tools or
unresolved usage. First: `experiments/agent-counter-smoke/4321b9d67875479da281e11b0e97c359/result.json`. Final: `experiments/agent-counter-smoke/73178da2df0c42a2a0e8d521c3ec50a4/result.json`.
The first explicit experiment invocation rejected the legacy baseline's missing `system_hash`
**before provisioning a capability run or making a capability model call**. The compatibility fix
checks every recorded system message directly and is covered by the three-stage legacy fixture.
The code-bound counter was refreshed after that fix, followed by exactly one actual ten-case batch.
All consumption is retained: **18 model calls, 65,822 input / 481 output tokens, 9 tools, 0 unresolved**
across the independent counter and capability roots. No failed model case was retried.

## Agent-run verification and next work

- **389 Python tests pass**, one actual-model test deselected; Ruff lint/format and strict mypy
  (42 modules) pass. The experiment module has 18 fixture checks, including both complete wire
  policies, legacy baseline loading, parent lineage tampering, frozen reuse and zero-dispatch denial.
- JavaScript syntax and three isolated UI fixture checks pass. All 15 historical development bundles
  and 127 review-packet hashes verify; the original summary hash remains
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`.
- The rebuilt installed wheel passes passive doctor, packaged profiles/config, empty UI, explicit
  temporary migration and selected-policy qualification inspection with no extra inference. The
  existing locked dependency environment was reused; lock hash remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.
- No browser/container rebuild, remote CI, source/scientific acceptance or human learning review
  was performed. Protected evaluations and original source/model/tokenizer assets were untouched.

T024 is complete. T011's explicit single-mode record/ledger/recovery/provenance contracts may now
proceed; adaptive runtime and CLI/API/UI single selection remain unavailable until their own tasks
pass. Discover stays the supported default. Human, quality, source and release gates remain separate.
