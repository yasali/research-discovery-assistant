# Single-mode record foundation — 29 October 2026

T011 is implemented after the approved [query-copy policy](query-copy-experiment.md) passed all ten
actual native probes. This checkpoint adds the explicit single-mode record, shared ledger/recovery
allowlists and provenance schema. It adds no adaptive runtime or supported single-mode CLI/API/UI
selection. Fixed remains the supported default.

## Implemented boundary

`ResearchRequest` accepts explicit `mode="single"`; omitting it still produces fixed with identical
canonical fixed request bytes. `TaskRecord` pairs single only with `single-v1` and rejects mixing it
with fixed/future versions. A single `workflow_supported` property defines the exact fixed/fixed-v1
and single/single-v1 pairs used by ledger admission and generic post-compatibility recovery. Unknown
historical fixed workflow strings stay readable for diagnostics and remain ineligible for execution.

Recovery preserves the original root/owner, request, created/deadline timestamps, limits and spent/
unresolved reservations. It neither allocates a new root nor resets usage. The existing cancellation,
deadline, owner, contention and resource checks remain authoritative. This generic state transition
is not an adaptive checkpoint compatibility check: T015 must provide that before an agent resumes.

`single-run-v1` provenance is paired only with single-v1; fixed-run-v1/v2 stay paired with fixed-v1.
Portable verification additionally requires task/provenance workflow equality. Existing fixed
records and all 15 inspected historical development bundles still verify. Per-producing-call evidence
and adaptive report publication remain T013; these record allowlists do not certify model claims.

A minimal supporting guard in `workflow.py` rejects single before fixed task creation. A second
rejects an explicitly stored single task before fixed claim, execution-lock creation or resource
spend. The latter gap was reproduced with a failing test before adding the guard. Existing API
scheduling consequently returns `503 mode_not_available`, without creating storage or scheduling a
job. The old public-request test now uses Coordinate as the unsupported future mode, and dedicated
single-mode acceptance/denial tests enforce the new contract. No protected evaluation/scorer changed.
No migration was needed for the existing JSON journal records.

## Agent-run verification

- **19 new contract checks pass**: fixed canonical defaults, explicit single round trip, invalid
  workflow pairs, preserved unresolved/settled usage and ceilings across restart, cancelled/expired/
  unknown/foreign recovery denial, fixed creation/execution/API guards and provenance pairs.
  The portable-manifest integration test also rejects task/provenance workflow confusion.
- **408 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict
  mypy (42 modules), JavaScript syntax and three isolated UI fixture checks pass.
- The rebuilt wheel passes passive doctor, packaged assets, empty UI, explicit temporary migration,
  single record round trip and fixed-runner rejection in the reused isolated locked environment.
  Network/process creation is denied during the extra passive inspection; zero inference occurs.
- All 15 historical development bundles and 127 review-packet hashes verify. All 165 original and
  ID-copy experiment files retain their hashes. The approved query-copy result still matches its
  immutable passed receipt. Original summary SHA-256 remains
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9` and lock remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

No additional actual model calls were made for T011. Its code changes correctly invalidate current
use of the earlier code-bound counter/native qualification; installed passive inspection rejects
that reuse without overwriting the historical 10/10 receipt. Before later runtime inference, refresh
qualification explicitly for the finished compatible code/serializer. The two approved copy rules
remain frozen; the public synthetic capability base prompt is not a research instruction.

T012 is next: framework `create_agent`, pre-dispatch middleware and guarded transport, independently
charged multiple tools, synthesis reserve and source-injection controls. T013–T017 retain separate
evidence/publication/recovery/cancellation/user-interface work. Browser/container rebuild, remote CI,
source/scientific acceptance and human learning review were not performed here. All scientific,
source, human and release gates remain separate and open.
