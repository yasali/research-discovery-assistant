# Approved development subset and freeze — 27 October 2026

The user replied **“approve, continue”** to the explicit remaining-batch question covering 28
pending relevance grades and 14 task criteria. These decisions are recorded with reviewer identity
“user in this chat”, separately from the earlier dev-01/PICV judgement. This records acceptance of
the presented task/source decisions, not independently verified whole-paper reading, learner
mastery, pilot inclusion/rights, claim support, pool adequacy or release.

Receipt: `evals/reviews/development-batch-20261027.json`. It binds the original batch/context/criteria
hashes, exact source paragraph IDs/text hashes, original task-file revision/hash and the new task
file. All original agent proposals and dev-01's prior reviewed judgement/criteria are preserved.
There are now **15 tasks, 29 reviewed relevance judgements and 15 accepted task criteria**.

The host freezes this explicitly approved subset for reproducibility as `reviewed_partial` at
`2026-10-27T19:47:43Z`. This is not `reviewed_frozen_adequate`. Other retrieved papers remain
unjudged. Recall@10 and nDCG remain undefined with `inadequate_declared_pool`; no unknown paper is
converted to irrelevant. Source task-file SHA-256:
`727fa00ae8df6a0553eec78e87a24942eadaa2f0c68607058f4c26dfa8d3782d`.

The existing evaluator explicitly supports frozen partial pools, with unavailable ranking metrics.
The next bounded evaluation is one fixed-mode repetition across the 15 reviewed tasks. It is an
exploratory development workload, not a quality pass or acceptance result. Every outcome is retained
under the original per-root ceilings; there is no source acquisition, hidden retry, model change,
pilot expansion or held-out inspection. Scientific claims still need independent report-bound audits.

The old unreviewed-label rejection test depended on the real development file remaining unreviewed.
It now uses isolated synthetic review states, with both default admission and the fixture-only path
covered. Its assertions still require `labels_unreviewed`, no root dispatch and no output/data
provisioning; no rejection criterion was weakened to admit this dataset. Actual real-data/source
checks verify all 28 new decisions against the exact frozen passages and preserve prior decisions.

All software checks pass: Ruff, format, strict mypy, JavaScript syntax and **185 pytest tests** with
one actual-model test deselected. These agent-run checks do not establish scientific quality.
The local model check confirmed the existing qualified identity and performed zero inference.
