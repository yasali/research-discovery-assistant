# First reviewed-subset development pass — 27 October 2026

**Result: 15 partial reports; no published complete report and no scientific acceptance pass.**
Evaluation `eval-e1b27874a77c4da58e1892063aabc9ac` ran all 15 approved development questions once,
serially, in fixed mode with the existing local model and frozen 50-record/five-text pilot.
Source/task decisions were reviewed; generated research claims were not. No tuning, repair, retry,
model/corpus change or held-out run occurred during this pass.

## Actual outcomes

| Outcome / issue | Count |
| --- | ---: |
| Planned / attempted / retained outcomes | 15 / 15 / 15 |
| Published complete / partial / failed / cancelled reports | 0 / 15 / 0 / 0 |
| Partial reports carrying an error code | 7 / 15 |
| Evidence-level mismatch rejections | 4 |
| Incomplete-context rejection | 1 |
| Model timeouts | 2 |
| Material claims in the published reports | 10 |
| Human-audited claims / task reviews | 0 / 0 |
| Supported-claim precision / human task-success rate | Undefined / unmeasured |

The seven error outcomes retained host evidence and explicit gaps; rejected generated findings did
not enter those partial reports. Eight other partial reports contain ten material claims in total.
All 15 reports, provenance records and portable bundles were exported; source/link/hash consistency
checks passed. These checks do not establish support for the claims or correctness of gap statements.

| Task | Published status | Error | Material claims |
| --- | --- | --- | ---: |
| dev-01 | partial | model_timeout | 0 |
| dev-02 | partial | none | 1 |
| dev-03 | partial | none | 1 |
| dev-04 | partial | none | 3 |
| dev-05 | partial | evidence_level_mismatch | 0 |
| dev-06 | partial | incomplete_context | 0 |
| dev-07 | partial | evidence_level_mismatch | 0 |
| dev-08 | partial | none | 1 |
| dev-09 | partial | evidence_level_mismatch | 0 |
| dev-10 | partial | evidence_level_mismatch | 0 |
| dev-11 | partial | none | 1 |
| dev-12 | partial | none | 1 |
| dev-13 | partial | none | 1 |
| dev-14 | partial | model_timeout | 0 |
| dev-15 | partial | none | 1 |

## Resources and judgement coverage

There were **90 tool attempts and 15 model calls**, one model attempt per root and no retries.
Every root retained the original ceilings: 12 tool attempts, 10 model calls, 20,000 input tokens,
4,000 output tokens, 120 seconds and a 10-second tool timeout bounded by remaining time.
All charged per-root usage stayed within those ceilings. There are two unresolved model reservations.

| Accounting category | Input tokens | Output tokens |
| --- | ---: | ---: |
| Reported counters from resolved calls | 125,213 | 7,946 |
| Conservative reservations retained for two unknown calls | 22,315 | 8,000 |
| Total charged (`reported_and_reserved`) | 147,528 | 15,946 |

Unknown consumption was not made free or reported as exact actual tokens. End-to-end pass wall time
was 807.403 seconds (13 min 27 s); per-task median was 45.979 seconds and nearest-rank p95 was
91.735 seconds over 15 outcomes. These times include the execution path; backend load/cold-start
and inference were not separately captured, and backend concurrency was not independently measured.
No throughput or cross-mode performance claim follows from this pass.

The frozen relevance pool is explicitly partial: **29 of 150 returned paper entries were judged**
across the fifteen questions. Unjudged entries are not irrelevant. Recall@10/nDCG are unavailable
for all 15 tasks with `inadequate_declared_pool`; no ranking quality score is claimed. The 131
structurally resolving citation references comprise 23 model citations and 108 host retained-evidence
references. Those counts are not supported-claim counts or independent supporting studies.

## Frozen identities

- Source task-file SHA-256: `727fa00ae8df6a0553eec78e87a24942eadaa2f0c68607058f4c26dfa8d3782d`.
- Canonical taskset SHA-256: `b6dbb4a1cb05b89376364763229ac123daadf4141f8b4bfbe173ade4497b1d7b`.
- Corpus SHA-256: `6e9855136435eb2c39064767bb886135576178be668b8a8e33342cfdbde15f2a`.
- Packaged code SHA-256: `58deda96c5a3046635714a51f28a48c74013cba25fa18ef34bfa13e0a5f94a20`;
  every run records revision `ea546b634357fb778365786643864d0947ac4c7b`.
- Lock SHA-256: `ce9281583e5400203e3a013c4fa13259fe27468510a4019b7110b4bd36d3f735`.
- Model: `qwen3:4b-instruct-2507-q4_K_M`, digest
  `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, Ollama 0.40.11.
  Counting remains qualified conservative, not universal exact parity.
- Immutable summary SHA-256: `8265b7a1ee426175a49c704cca238a8a01ec35074486c0183ac809da45ab7cd9`.

Outcomes, source snapshot, metadata and summary are local at
`experiments/dev/eval-e1b27874a77c4da58e1892063aabc9ac/`. These generated records/source excerpts
remain outside Git. The snapshot and each root bind the evaluation/task/repetition/dev split and
source/canonical task hashes; this was verified for every root.

## Audit preparation and subsequent approval

The [audit plan](development-evaluation-audit-plan.md) declared dev-01, dev-04, dev-06, dev-11 and
dev-13 before inspecting reports. It retains the timeout and empty outcomes. The sample contains
**five material claims across the five-task sample** (three tasks emit claims; two emit none),
out of ten claims over all fifteen tasks.
`scripts/prepare_claim_review.py` exported all 15 reports and created blank claim/task drafts for
the declared subset. It performs no inference, scoring or judgement. Blank drafts are rejected by
the actual audit schemas; existing review directories cannot be overwritten. Literal source text
is fenced in the readable review card, with exact citations and attribution.

Current packet:
`experiments/claim-review/eval-e1b27874a77c4da58e1892063aabc9ac-card/`.
Review card SHA-256: `74ccb74c63886e4fdf996bf8dc75442e5798b6fdce2bac89932e12ae3ff5d074`.
Preparation manifest SHA-256: `8b0e307ca1f4197a3df13cca27200a7eadb1f0543455f3f4371e953edac108de`.
Use `review-card.md`, `claim-labels.json`, the five blank claim rows and five blank task reviews.
Review each claim's support/core status against its cited text and each task's completeness,
evidence honesty, gaps and missing-source behavior against the frozen accepted criteria. Keep
outside-sample claims explicitly unaudited. Empty-claim outcomes have undefined precision.
Historical reports remain semantically unreviewed; review scores have a separate lifecycle.

After this pass, the user approved the displayed claims C1–C5. The separately recorded
[attributed approval](claim-review-results.md) covers 5 supported / 5 audited claims out of 10
published claims; no task-success reviews were supplied. The original summary's zero audit count
is preserved as the state at evaluation time. The later [abstract-label correction](abstract-label-correction.md)
preserves every outcome and does not rerun the baseline or claim a quality gain.

T033 completes the bounded pass and audit-input preparation. T013's full-pool review coverage and
T023/T028's scientific/source/claim acceptance obligations remain open. The >=90% supported-claim
target, fabricated-core failure rule, pilot expansion and release gates are unchanged. Software
checks remain separate: **185 tests pass, one actual-model test deselected**, alongside Ruff,
format, strict mypy and JavaScript checks; they do not turn these partial results into a quality pass.
