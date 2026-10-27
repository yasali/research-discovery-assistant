# Attributed claim approval and separate scores — 27 October 2026

The user replied **“approve and continue”** after the request to judge displayed claims C1–C5.
That positive approval is interpreted as support for those five claims only and attributed to
**“user in this chat”**. It is not an independently observed source-inspection exercise or a
whole-paper audit. The exact reply, interpretation, card hash, labels, report IDs and score
references are preserved in `evals/reviews/claims-c1-c5-20261027/decision.json`.

Card SHA-256: `74ccb74c63886e4fdf996bf8dc75442e5798b6fdce2bac89932e12ae3ff5d074`.
Claim IDs and evidence IDs remain exactly bound to the reviewed reports. The host treats every
audited material claim as core conservatively; this is a stricter host policy, not a separately
supplied reviewer classification. No fabricated conclusion was reported in the approval.
No task-success review or learner mastery is invented.

| Measure | Result and scope |
| --- | --- |
| Attributed supported / audited claims | 5 / 5 (100% in this purposive sample) |
| Audited / total published material claims | 5 / 10 (50% coverage) |
| Other published claims | 5 remain unaudited |
| Selected tasks | dev-01, dev-04, dev-06, dev-11, dev-13; selected before report inspection |
| Claim-bearing reviewed reports | dev-04 (3 claims), dev-11 (1), dev-13 (1) |
| Empty selected outcomes | dev-01 and dev-06 retained; their empty claim precision is undefined |
| Human task-success reviews | 0; task success remains unmeasured |
| Semantic acceptance | `not_assessed`; no whole-project quality or release pass |

Three separate immutable score artifacts were written under the original roots' audit directories.
They do not rewrite the original reports or evaluation summary; historical reports remain labelled
semantically unreviewed. Each score retains exact report/audit hashes and has task success null
because no task review was supplied. The original 15 partial outcomes and two unresolved model
reservations are preserved. The remaining full-pool, pilot/source, task-completion and learning gates
stay open. The >=90% target is measured only on the five approved claims, not on all ten claims or
all fifteen tasks.

## Offline rejection diagnosis

Without new inference, the five stored structured-response rejection cases were replayed against
their exact packets/corpus. All original errors reproduced:

- dev-05: metadata label on body text, plus a full-text claim citing a separate abstract source.
- dev-07: metadata label on full-text METHODS paragraphs.
- dev-09: metadata labels on full-text INTRO paragraphs.
- dev-06: complete output despite explicit missing supplied full-text context.
- dev-10: five conservatively abstract-labelled claims cite an explicit ABSTRACT paragraph acquired
  within a full-text source; a separate sixth mismatch claims full-text evidence from an abstract
  source. The latter must still be rejected.

The conservative dev-10 labels reveal a source-origin/content-label distinction to address in a
separate bounded correction. They do not justify accepting its other overclaim or rewriting any
historical outcome. Existing body/abstract, membership, version and incomplete-context rejection
rules remain in force. No validator was changed during this diagnosis and no baseline was rerun.

The separate [T035 correction](abstract-label-correction.md) now permits only the conservative
explicit-abstract case. Offline verification still rejects all five complete original responses,
verifies all 15 bundles and preserves 127 packet files plus the original summary and three audit
scores. See the structured [receipt](../../../evals/reviews/claims-c1-c5-20261027/verification.json).
