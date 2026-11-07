# T100 explicit Fixed paper selection

Implemented [explicit registered-paper selection](../../fixed-paper-selection.md) after the
[coverage diagnosis](preparation-coverage.md). This restores the inherited Discover US2 selected-paper
contract through Fixed requests, CLI/API and search-result controls. No actual-trial paper ID is
hard-coded, inferred from prose or used as a regression expectation.

The original `ResearchRequest` remains unchanged. `FixedPaperRequest` is an opt-in strict shape
with one to five ordered unique IDs; public task input accepts either shape. Default canonical
request/schema/prompt bytes and Single checkpoint schema identity remain unchanged. Invalid,
empty, duplicate or Single selections are rejected. Frozen comparison/preparation builders reject
selection before authority checks; old protocols do not inherit the new route.

Selection resolves the complete ID set against the frozen corpus and existing filters before
source reads. Unknown/wrong-corpus IDs or filter conflicts cause a recorded rejection without
substitution or model dispatch. Stored-source integrity is verified within one reserved
`paper-selection` tool operation. The unchanged passage retrieval/packing/model/validation stages
retain original root limits. Packer validation binds the selected paper order to the request.
Crash recovery preserves IDs, root/deadline and settled charges without repeating selection.

The CLI exposes repeated `--paper ID`. The local UI exposes labelled checkboxes, a count, a five-paper
cap and clear control. New searches/collection changes clear selection; Single and active-run
states disable it. Detached result controls cannot restore selection for another corpus. Saved
report cards cannot create selections. A live in-app-browser check searched the existing frozen
collection and observed one checked result plus “1 of 5 papers selected”; no comparison button was
clicked or model task created. The owned loopback preview was refreshed from PID62853 to
PID8696; the existing model service was not restarted or changed.

## Verification

- 2,403 distinct default Python cases pass in three manifest-verified partitions of801 each;
  zero missing/overlapping cases. One actual-model case was excluded at collection. This is complete
  partitioned coverage, not a single uninterrupted run.27 Python cases are new.
- All10 UI fixtures pass. Ruff/format and mypy69 pass.
- The first broad run caught the shared request-field schema regression (1 failure/114 passes)
  and was stopped. The opt-in subtype corrects it without changing the original Single schema
  expectation. That exact schema assertion passes. The initial failed log is retained.
- One partition's initial explicit-node selector could not reuse a time-generated parameter ID;
  it ran no cases. Its corrected selector verifies function/parameter ordinals against the full
  collection and changes no expectations. Its original log/exit code are retained.
- Source and isolated installed-wheel passive checks agree: default request/schema, original
  Single checkpoint schema, synthetic selected-record roundtrip and old failed bundle/exact wire
  all verify. Imports/doctor/checks attempt zero writes, sockets, subprocesses or database opens.
- The wheel matches72 application resources and14 shared inputs. An offline standalone dependency
  install was unavailable from cache; the local wheel was installed without dependency resolution
  and checked with the existing locked libraries read-only. Their actual versions match `uv.lock`.
  No standalone fresh dependency installation, download or version change is claimed.

Current application hash: `7005901c5fa92eb840683c1ecb4e1cb77e8fcada0950ddbee28add04608d23a4`. Lock remains
`9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`. The public input union and task/Fixed-packet schemas change; the old default
request and Single checkpoint schemas do not. All72 old application resources are archived with
original fingerprints. All2,680 prior pins are preserved:2,670 non-source pins remain unchanged,
and ten intentionally replaced active source files retain exact archived preimages. Original
source/model assets, database bytes, journals, declarations/operators and failed/unstarted trial
outcomes are unchanged. No migration, dependency upgrade, actual generation or live acquisition.

## Remaining gates

Old native/scoped qualifications are historical for their original source; they cannot qualify
this new source. Both frozen operators reject the changed producing identity passively, without
refreshing or rerunning anything. T096 remains one failed Fixed trial and two unstarted agent
trials, with no accepted current preparation trial. Explicit selection must be included in a
separately declared protocol before it can address that frozen trial's routing mismatch.
T097 still needs accepted current trials, independent prediction/source/cache attribution and
its own execution freeze. Public Single remains blocked; Fixed remains default. No comparison,
human/source/scientific acceptance, held-out access, workflow, push or release occurred.
[Exact checks, versions and preservation hashes](fixed-paper-selection.json).
