# T096 offline preparation coverage diagnosis

The user approved continued engineering after the stopped assessment at `af9a485`.
The new checkout-only [inspector](../../../scripts/inspect_preparation_coverage.py) reads one
explicit hash-bound preparation bundle and emits metadata only. There is no execution route.
Application package `de40b96b23d0963b311e73bcf04fae41ca0d345aa52a282ee8a796cf0ce74024` and the lock remain unchanged.
The original trial, failed citation requirement, two unstarted arms, declarations and operators
retain their meaning and exact bytes. This diagnosis neither retries nor accepts that trial.

## Observed coverage

The frozen question explicitly describes inspecting registered paper `openalex:W2807111212`.
The reader itself reports literal registered-ID mentions; it does not interpret negation,
semantic intent or source instructions as routing authority.

| Boundary in the saved Fixed trace | Observed fact |
| --- | --- |
| Ranked paper search | Named paper is rank 10 among 10 hits |
| Fixed selection | First five hits selected; named paper excluded |
| Passage retrieval | Zero retained passages from the named paper |
| Exact model packet | 16 passages from other selected papers; zero from the named paper |
| Packing | All 16 candidates supplied; zero omitted |
| Public model response / report | Insufficient, zero findings, zero citations; original failed gate retained |

The [fixed workflow](../../../src/research_assistant/workflow.py) passes the whole question to
keyword search (line 530), selects `hits[:5]` (line 542), retrieves passages only for those papers
and supplies that selection to packing (line 581). The preserved checkpoint/packet reproduces
this selection boundary. This missing paper was excluded before retrieval and packing; increasing
the report token cap would not change the recorded input. The saved trace does not establish why
the model abstained, or predict whether different inputs would produce an acceptable report.
No scientific/source relevance or model-quality judgement is supplied by this structural audit.

## Reader boundaries and verification

The inspector checks portable integrity plus checkpoint, request/configuration/code/lock/corpus,
selected-paper, retained-passage, packet, producer and public model-response linkage. It exposes
six coverage stages, separating absent hits, selection, retrieval, candidate construction,
packing omission and supplied evidence. Prefix collisions are rejected; a literal negated ID
remains a mention without becoming permission. No passage text, model prose, provider credentials
or private reasoning is printed. References outside preparation bundles, changed hashes,
traversal and symlinks are rejected. Imports, help and the explicit read are passive.

A portable bundle alone is not original journal/raw-source authenticity or current readiness.
The output marks both limitations explicitly. The separately recorded original-owned-journal
[T096 assessment](prospective-preparation-trials.md) is retained unchanged. All 2,664 prior pins,
including the current central database bytes and original assessment artifacts, remain intact.
Source and isolated installed readers agree while all writes, network connections, subprocesses
and database opens are denied. Zero generation, acquisition, new runtime roots or replacement
attempts occurred. Existing source/model assets were not modified.

Software checks: 67 affected cases pass (26 new, 41 existing Fixed/trial-operator cases), Ruff,
formatting and mypy pass. The prior full default suite passed 2,350 cases with one actual-model
case deselected at `af9a485`; that full suite is not claimed as a fresh run for this checkout-only
reader. Fixtures are software evidence, separate from the actual failed trial and human review.

Reproduce the passive inspection from this repository:

```sh
uv run --locked --no-sync python -B scripts/inspect_preparation_coverage.py \
  --bundle data/qualifications/supported-comparison-trials/e3c58f2625f6ff261715938b1460fdf24a7e433417a11eae105d99a468156072/bundle.json \
  --sha256 87e949d5e323c38f7820f05b0de2c52be67167c94fda6ab5404f5323c266f0bb
```

## Next prerequisite

Resolve the mismatch between the paper-specific preparation question and Fixed's frozen
keyword/top-five routing before proposing another actual assessment. Do not silently force this
paper into the baseline, alter the frozen question/citation criteria, widen limits, repair the
response or replay the consumed scope. A new selection/request policy would need its own
specification, synthetic regressions independent of this paper and matching changed-identity
qualification. This finding is not permission to select a replacement pass.

T096 remains open with zero accepted current trials. T097 still needs accepted trials, independent
prospective prediction/source/cache attribution and its separate execution freeze. Original human,
source/scientific, held-out and release gates remain open. Public Single is still blocked, Fixed
remains the default, and no comparison, workflow, push or release occurred.
[Exact observations and preservation hashes](preparation-coverage.json).
