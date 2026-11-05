# Prospective supported-recipe comparison — 5 November 2026

**Decision: prepare a separate design; keep execution unsupported.** T088 implements a checkout-only
proposal tool for the supported required-gap recipe. It preserves the original T019 plan, its
fifteen unstarted slots, T030/T020/T031 conditions and all old failures/charges. This proposal does
not complete or replace that experiment, authorize inference, supply human inputs or change Single
activation.

The original matched-512 protocol has a failed, older-code counter receipt, older native receipt
and absent description-variant receipts. [T087](evidence/investigate/comparison-readiness.md)
records those observations. [T086](evidence/investigate/deadline-scoped-activation.md) instead
activates one required-gap recipe with 512-token action selection and 2,048-token synthesis.
That evidence supports designing the configured system's comparison; it cannot be copied into the
original protocol or a new variant.

## Proposed controls

| Control | Prospective rule |
| --- | --- |
| Workload | The same five public questions/criteria and frozen 50-record/five-text corpus; no held-out inputs |
| Model | Same model/digest/runtime/template, temperature 0, seed 0, context 24,000, no streaming/thinking |
| Allocation | Common host-stage maxima: ordinary model turns up to 512 where present; dedicated synthesis up to 2,048 in every arm |
| Root ceilings | Original 12 tools, 10 models, 20,000 input, 4,000 output, 120 seconds; 10-second tools bounded by remaining time |
| Fixed | Deterministic retrieval and at most one 2,048-token report call; default Fixed remains 4,000 and legacy comparison 512 |
| Single | Required-gap action/synthesis policy; same allocations in baseline and description variant |
| One variable | Only the previously declared `search_passages` description sentence; no change to finish schema, allocation, sources or other descriptions between the two Single arms |
| Schedule | Alternate Fixed/Single by the five task indices, then five variants, serially; fifteen separate planned slots and no root IDs |
| Results | Retain partial/failed/cancelled/empty/unstarted outcomes; unknown usage stays charged; reviews and coverage remain independent |

The allocation policy is common by role; options are **not identical for every model call**. Fixed
has no model action-selection phase. Prompt, packing, finish-schema and routing differences must be
frozen and disclosed. This is a configured-system comparison, not a causal estimate of LangChain's
contribution. Equal ceilings establish neither equal consumption nor speed/quality superiority.
The common 2,048 dedicated-synthesis maximum stays within each original 4,000-output root; it grants
no extra root allowance. In the existing Single recipe, an ordinary 512-token native turn can
already propose a valid finish. Such an early finish remains capped at 512: do not reclassify it,
retry it or add a synthesis call after seeing its result to manufacture matched settings. Only
host-forced dedicated synthesis gets 2,048. Disclose this exposure difference against Fixed's
single report stage in the future freeze and analysis. Actual reporting remains subject to source,
producer-evidence and semantic review.

## Implemented proposal tool

`scripts/supported_comparison_proposal.py` uses the locked environment and existing strict metadata
helpers. It has no model/task/execution operation. Imports, describe and check remain read-only,
without databases, model assets, network or subprocesses. It authenticates the exact T019 parent
before using its public metadata and does not follow its source/label file references.

```sh
uv run --locked python scripts/supported_comparison_proposal.py describe
uv run --locked python scripts/supported_comparison_proposal.py prepare \
  --output experiments/supported-comparison-proposals/my-proposal
uv run --locked python scripts/supported_comparison_proposal.py check \
  --proposal experiments/supported-comparison-proposals/my-proposal/proposal.json \
  --sha256 EXACT_HASH_RETURNED_BY_PREPARE
```

These are checkout-only commands, not additions to the installed public CLI. `prepare` exclusively
claims one explicitly named planning directory and writes one canonical `proposal.json`; an
existing/partially written directory cannot be overwritten or reset. `check` pins exact bytes and
rejects malformed, duplicate, extra, coerced or edited protocol/limit/delta/schedule fields and
symlink/traversal paths. Exit 0 means a valid **non-executable proposal**. The result explicitly says
`proposal_valid_execution_unsupported`, `execution_supported: false` and
`execution_authorized: false`. No `run` command exists. Approval fields, populated execution/human
records and the original executor's manifest cannot grant authority through this format.

Code/lock/planner references describe preparation, not qualification. An old, canonically preserved
proposal can still be inspected after reference drift; the check reports the mismatch and continues
to deny execution. Qualification/execution manifests, human/source/cache records, actual results and
claim/task reviews remain null. No scope or attempt nonce is generated. The original worksheet's
missing answers are not filled or copied into this new protocol.

## Runtime work required before any actual use

The existing trusted Fixed constructor accepts only the legacy 512 comparison cap. The existing
AgentCounter rejects combining its description-variant argument with required-gap synthesis.
Tests confirm both refusals before storage or asset access. Existing public Single also rejects
comparison evaluation bindings. None of those controls is relaxed by this tool.

A later bounded integration must therefore implement a distinct trusted Fixed-2048 binding,
a conditional description-variant binding with its own complete-wire counts/profile identities,
and a separate prospective comparison manifest/factory/admission path. The proposed Fixed contract
allows one admitted report generation; it must disable any hidden retry/repair rather than treating
the root retry ceiling as an automatic scheduling grant. It must preserve default
Fixed, the original matched-512 executor, public recipe constants and all old checkpoint/provenance
interpretations. Do not remove the global original-baseline barrier or feed a comparison binding
through the ordinary public factory.

Bind each prospective arm and its exact source/wires/scope/qualifications to task provenance and
recovery. Recheck source, model identity, ownership, reservations, original wall deadline, known and
unknown usage and proof/receipt linkage before dispatch and publication. Cancellation and uncertain
recovery must never repeat a spent operation or reset the root. Exclusively record all slots and
creation intent before actual task dispatch; stop later scheduling at the first unsuccessful gate.

Package changes make the current activation stale. Complete and verify the runtime changes as one
coherent integration before freezing producing identities or preparing any explicit new actual
qualification declaration. No copied/current receipt supplies readiness for changed code or a
variant. Separate bounded declarations must specify every required counter/native/synthesis/agent
or fixed check, exact envelopes, stop conditions and original journal verification; this proposal
supplies **no preparation-generation budget**. Human prediction, source/scope and cache/backend
observations must be independently attributed before a future execution freeze. Missing inputs,
reviews, readiness or residency evidence remain visible rather than invented.

The [implementation evidence](evidence/investigate/supported-comparison-proposal.md) records the
prototype and its actual checks. Runtime support, actual qualification, comparison execution,
scientific/source/semantic review and all eight human learning outcomes remain unfinished.
