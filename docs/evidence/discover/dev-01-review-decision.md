# First bounded source-review decision — 27 October 2026

The user replied **“approve and move on”** after the explicit request to accept/change/leave
unjudged the PICV grade-2 judgement and completion criteria in the dev-01 source-review card.
This records that specific decision as reviewer **“user in this chat”**, not a legal name, whole-
paper inspection, source-rights audit, claim audit or learner mastery.

`evals/dev.jsonl` now records dev-01 with human source-review purpose, the presented completion
criteria, one reviewed PICV relevance judgement (grade 2), and `pool_status: reviewed_partial`.
`pool_frozen_at` remains null. The leakage-paper proposal for dev-01 is still unreviewed. All other
fourteen task rows and every original proposal are unchanged. Acceptance does not transfer PICV's
grade to other questions involving the same paper.

The machine-readable receipt is `evals/reviews/dev-01-picv-20261027.json`. It retains the exact user
reply, scope, UTC recording/observed-review times, original card revision/hash, before/after task-file
hashes, frozen corpus identity and the three verified METHODS paragraph/text hashes. Original card
revision: `e34430b9283fe1181bde720470d4f52ba4c5c2b9`; SHA-256:
`13c30c470f407c33fb3cc3466fc3e837b82992f31816582d424c7a7536d8f4e0`.
Task file after this decision: `bc05f3fe6746e736c46df428ae6cbf2689723ea0590030964afd2ae7eb60b1e9`.
No source/model bytes, held-out material, release criteria or reviewer-owned checklist markers changed.

T032 also adds version-2 review preparation and a native Markdown batch. This retains the accepted
review separately from blank pending fields, shows pending criteria/grades and exact source context,
and includes the three approved source-basis paragraphs even when the lexical sample differs.
The packet has 15 task contexts, 50 pilot records and five stored full texts; **28 original proposed
relevance judgements and 14 task criteria remain pending**. Other retrieved candidates remain
unjudged, not irrelevant. Criteria proposals describe checks, not independently validated answers.

Generated local packet: `experiments/review-preparation/discover-20261027-review-batch/`.
Context bytes: 980,175; SHA-256:
`4828d40be324eca519e351c3aa159c5f097e5350c647d418e9d237234330e298`.
The criteria-proposal file is also bound by its raw hash in that context. Markdown batch SHA-256:
`8252985762c1a4e7c09e710652465bee9ae84e1fad96de7fe3b7331e3b621c3f`.
Generated source excerpts remain outside Git. Older preparation outputs are not overwritten.
The browser-blocked local HTML preview is not retried or indirectly served; the Markdown document
and offline structural/source checks provide a safer alternative without browser/network access.

Validation checks receipt/card/task/source identities, one reviewed judgement only, unchanged peer
rows/proposals, blank pending fields, source fencing, appendix links, deterministic offline output
and existing-output protection. The default evaluation still rejects `labels_unreviewed` before
root creation, network or output provisioning. For dev-01 alone, ranking remains undefined with
`inadequate_declared_pool`. These checks establish software/record integrity, not model quality.

Standard verification: Ruff, format, strict mypy, JavaScript syntax and whitespace checks pass;
184 pytest tests pass, one actual-model test deselected. No inference or live acquisition ran.
