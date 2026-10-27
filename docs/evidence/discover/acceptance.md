# Discover acceptance record — 27 October 2026

**Gate: OPEN — research-quality acceptance has not been established.** This record reports actual
scope and missing evidence; it does not complete T013, T023 or T028.

| Measure | Observed result | Interpretation |
| --- | --- | --- |
| Frozen pilot | 50 metadata records, 42 abstracts, 5 permission-checked structured full texts, 713 passages | Technical acquisition/parser audit recorded in [pilot evidence](pilot-complete.md); human relevance and semantic review pending. |
| Actual local-model protocol smoke | 2 public synthetic probes passed; 1,373 input and 54 output tokens, 2 calls, 0 unresolved reservations | Transport/schema qualification only; see [model transport](model-transport.md). Not research claims. |
| Actual-model fixed-workflow smoke | 1 run: partial; 12,650 input / 141 output tokens, 6 tools, 1 model call, 0 unresolved | [Integration evidence](actual-model-workflow.md); no complete comparison, 0 material claims, no quality score. |
| Source-review progress | 1 accepted PICV relevance judgement and dev-01 criteria; 28 original proposed judgements and 14 task criteria remain pending | [Bounded decision](dev-01-review-decision.md). Pool remains partial/unfrozen; no relevance score or scientific acceptance inferred. |
| Reviewed development quality runs | 0 | Current proposals are rejected with `labels_unreviewed` before model dispatch. Fifteen task proposals exist; no tuning or quality run has occurred. |
| Human-audited research claims | 0 supported / 0 audited | Precision is undefined; the target of at least 90% has not been measured or met. No sampled research runs or task-completion denominator is available. |
| Software suite | 184 passed, 1 actual-model test deselected | Includes controlled failure, citation/source-integrity, budget, cancellation and recovery cases. Fixtures do not establish model quality. |
| Installed packaging | Wheel and offline/read-only container smoke passed; 0 provider calls | Clean installation, UI assets, lock/profile metadata, read-only diagnostics and explicit migrations verified. |
| Browser coverage | Comparison/recovery and deferred trace/bundle controls checked | Fresh partial/cancelled saved-run views, rendered traces and the bundle control passed on 27 October; see [browser evidence](browser-verification.md). Worksheet local-file preview remains denied by URL policy. |

Corpus identity:
`corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac`.
The pilot remains at 50/5. No expansion toward 300/30 and no protected held-out inspection or run
was performed. All failed/partial/cancelled fixture outcomes remain covered by the saved-outcome
and scoring checks; they are not reclassified as successful research tasks.

To close the gate, an actual reviewer must supply source-grounded task/relevance decisions and
pilot relevance/source review, then freeze the development pool before evaluation. Run the qualified
development workflow under its recorded limits; retain every planned, failed, cancelled and partial
outcome. Independently audit declared material-claim samples and task completion using report-bound
IDs, preserving units, evidence levels and the fabricated-core-conclusion failure rule. Report
supported/audited and audited/total claim counts, task success/total planned tasks, ranking judgement
coverage, failures, time/tokens/tool calls and skipped checks. Use [the evaluation plan](../../evaluation-plan.md)
and [rubric](../../../evals/rubric.md); do not replace human evidence with generated labels.

Document authorization is already recorded. The missing input is substantive review evidence,
not another generic approval. No learner mastery, scientific acceptance, release or three-mode
comparison is claimed. Discover remains active under the latest project instructions. The interrupted
Investigate planning is preserved as inactive; see [sequencing status](../../engineering-sequencing.md).
