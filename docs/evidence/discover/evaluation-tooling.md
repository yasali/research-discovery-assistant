# Development evaluation tooling — 27 October 2026

T021 implements development-only JSONL execution, ranking/claim scorers and registered-run comparison.
It does not perform scientific judgement or create reviewed labels. `eval --split dev` checks the
complete task set and frozen reviewed pool before journal/model access or an experiment directory.
Other splits are rejected by argument/schema validation; no held-out path is discovered. Current
proposals in `evals/dev.jsonl` are unchanged and correctly return `labels_unreviewed`.

Reviewed tasks record reviewer/date, completion criteria and purpose. Individual reviewed relevance
decisions have grade, source basis and reviewer/date. An adequate declared frozen pool permits
Recall@10 and nDCG@10. Partial pools, unjudged returned papers or no labelled relevant papers make
metrics unavailable; unjudged is never converted to irrelevant. nDCG gain is `2^grade - 1`. Empty
retrieval against known relevant labels scores zero; an empty relevant denominator stays undefined.

Experiments snapshot normalized tasks and source-file/taskset/plan/corpus/evaluator hashes. All planned
repetitions begin `not_started`. The root ID is saved before dispatch. Partial/failed/cancelled outcomes
remain recorded, and cancellation leaves later runs `not_started`. Runs use the same declared ceilings
and their own durable root ledger. Evaluation never automatically resumes a crashed assignment or
resets usage. Summaries include planned/attempted/status/usage denominators and unresolved reservations.
Latency includes failed/cancelled attempts; p95 uses nearest rank.

Claim IDs bind exact report hash and occurrence, including findings, disagreements, comparison cells
and limitations. Result claims carry units/denominators. Independent audits bind task/report/claim/
evidence IDs, judgement, core/fabrication flags, source basis and reviewer/date. Duplicate, foreign or
stale audits fail. Supported precision is supported audited claims / all audited claims; unaudited
claims stay explicit. Empty/no-audit precision is `null`, never 100%. A fabricated core conclusion
fails task success even with 99 supported minor claims. Completion/evidence-honesty/gap judgements
remain reviewer inputs. Matching citations never establish semantic support or close acceptance.

Scores are separate immutable audit artifacts; historical reports stay semantically unreviewed.
Fixture reviews are explicitly tagged and cannot authorize a real evaluation through CLI. Host-only
fixture execution exists for software checks. Summaries retain `semantic_acceptance: not_assessed`.
Model citations and host fallback evidence citations are counted separately.

```bash
uv run research-discovery-assistant eval --split dev --config configs/evaluation-dev.json
uv run research-discovery-assistant compare --runs TASK_ID_A TASK_ID_B
uv run research-discovery-assistant claims --run TASK_ID > claims.json
uv run research-discovery-assistant score --run TASK_ID --audits human-audits.jsonl --review human-task-review.json
```

Comparison requires the same question/filters, corpus, model, counter, tool version, model schema and
root ceilings. Missing/different provenance returns an explicit non-comparable result while retaining
failed/cancelled rows. Code/prompt identities remain visible; no multi-mode study is invented.

Agent checks: locked Ruff/format/strict mypy and **181 passing pytest tests, one actual-model test
deselected**. Arithmetic fixtures cover unjudged rankings, empty precision, partial audit coverage,
duplicate/stale audits, comparison-cell context and the 99/100 fabricated-core failure. Zero-model
pipelines retain partial/failed/cancelled/unstarted outcomes, common-condition checks and usage.
Full-set validation is tested before the first root. An actual invocation of the development plan
returned `{"error":"labels_unreviewed"}` before dispatch. No real development score, model tuning,
human source judgement, held-out result or semantic pass is claimed.

T013/T023 stay open for actual human task/label/source/claim review and measured acceptance. No
reviewer-owned checklist or learning/mastery marker was rewritten.

T027 additionally binds evaluation/task/repetition/dev-split and frozen task-file/taskset hashes into
immutable host-owned root context and portable provenance. Tampered bundle context is rejected;
public task requests cannot choose it. The final suite has 184 passing tests, one actual-model test
deselected; [convergence](convergence.md) records this extension. Human review remains pending.
