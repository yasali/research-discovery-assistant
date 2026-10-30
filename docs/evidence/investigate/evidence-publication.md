# Producer-bound evidence and report publication — 30 October 2026

T013 is implemented and verified with controlled HTTP fixtures. The internal single-mode runner now
binds each producing model operation to its exact supplied evidence, validates the native finish,
and publishes a structurally checked report or a deterministic host partial. Public single-mode
CLI/API/UI selection remains T017; the actual-agent exercise remains T014 after compatible code-bound
qualification. No actual-model runtime inference was performed in this checkpoint.

## Evidence bound to the producing call

The passive `agent_evidence.py` helper records task/request/corpus identity, host operation/producer,
exact counted wire/hash, correlated host tool results, referenced paper IDs and supplied passages.
Question and filters are supplied as the explicit structured user request. Each packet is captured
before dispatch and retained only when chat dispatch actually begins. Context is bounded to ten
papers and 100 passages; exceeding it stops before the next model reservation.

Only actual matching `read_passage` or `search_passages` payloads contribute passages. Metadata and
stored-text access references remain distinct and cannot donate citable text. The packet validates
wire/result correlation, tool arguments/payload/provenance and the derived supplied scope. Claims
from one model operation cannot use a later operation's evidence or a task-wide retrieved union.
Trace verification additionally checks packet/wire hashes, resource estimates against reservations,
known/unknown actual usage, and that supplied tool operations settled before the producing model
reservation began. Model/tool IDs provide correlation; ownership and authority remain host-owned.

The existing fixed comparison rules were factored into one supplied-evidence validator. Fixed
packing and wire construction are unchanged. Both modes retain strict paper/version/evidence-level
checks, inference premises, row conditions, units, denominators, uncertainty and gaps. Metadata or
abstract-only context cannot support a complete experimental comparison. The report contract now
accepts the validator's existing conservative abstract label for an explicitly located ABSTRACT
passage in a full-text source, while retaining the actual full-text source provenance. This permits
no upgrade of metadata/abstract evidence to full text. Every cited passage is checked, irrespective
of citation ordering.

## Atomic publication and partial outcomes

`InvestigationRunner.execute` runs, checks and publishes under one owned execution lock. It accepts
root/owner IDs only; a caller-provided proposal is not publication authority. Original stored
passages/source bytes are reverified before publication, with one bounded read cache per source.
Valid model finishes enter the existing synthesizing phase and use atomic journal publication with
the original active deadline. Cancellation prevents publication. No validation step makes another
model call or resets the original budget.

A rejected finish loses all generated findings/rows/disagreements. A claim-free host partial retains
only verified excerpts, explicit gaps and the rejection reason. If synthesis cannot fit after
retrieval, unsent passages may appear only in the **host evidence inventory**, with a host producer;
they never become evidence supplied to an earlier model. Source corruption yields a claim-free
failure with no contaminated excerpts. If the deadline expires at publication, the model finish is
discarded and a deterministic host partial is published where the task remains eligible.

Trace, final packet, canonical native finish, provenance and report are immutable content-addressed
objects. The safe original native response remains in the trace; canonical finish serialization
preserves its validated values. Single provenance references the agent trace explicitly. Passive
read/export verifies trace/root reservations and reproduces the report against the same producing
packet, without broadening its evidence scope. Rehashing a manifest with another producer cannot
launder citations. Portable verification checks consistency, while original journal/source assets
remain authenticity anchors. No scientific support or learner mastery follows from those checks.

## Agent-run verification

- **21 new boundary checks pass**: earlier-versus-final packet scope; exact wire/tool binding;
  metadata/access non-donation; row conditions/units/denominator/uncertainty; unread/level/version/
  context rejection; zero-budget and post-retrieval synthesis fallback; source corruption;
  cancellation during inference and at publication; rehashed producer relabelling; temporal
  evidence eligibility; conservative abstract provenance; per-citation level checks in both orders;
  completed publication; deadline fallback; and estimate/reservation consistency.
- **461 Python tests pass**, one actual-model test deselected. Ruff lint/format, strict mypy
  (44 modules), JavaScript syntax and three existing UI fixture checks pass.
- A rebuilt wheel matches the checkout's source identity. Installed passive doctor, packaged assets,
  empty UI and explicit temporary migration pass. New runtime/evidence imports, construction and
  missing-task rejection are passive with network/process creation denied. Prior-code native
  qualification reuse is rejected. The existing locked dependency environment was reused; only
  the project wheel changed.
- All 15 historical development bundles and 127 review-packet hashes verify. All 165 original and
  ID-copy experiment files retain their hashes; the approved query-copy 10/10 record still matches
  its immutable receipt. Historical summary SHA-256 remains
  `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`; lock remains
  `9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.

Machine-readable checkpoint metadata is in [evidence-publication.json](evidence-publication.json).
Tests use real installed framework execution with controlled HTTP and explicitly stubbed readiness;
fixture outputs remain labelled. No live-source acquisition, model download/provider switch,
browser/container rebuild or remote CI occurred. No GitHub Actions workflows were added. Original
source/model/tokenizer assets and protected evaluations were untouched. Human/source/scientific and
release gates remain separate and open.

T014 is next: an explicitly bounded actual-agent check after refreshing compatible counter/native
qualification for the finished code. T015–T017 retain adaptive checkpoint recovery, additional
cancellation/replay drills and public single-mode controls. Fixed remains the supported default.
