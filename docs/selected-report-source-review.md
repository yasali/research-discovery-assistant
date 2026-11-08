# Source review of the stopped selected-Fixed report

Status: agent-authored draft, awaiting a specific semantic judgement. The original model report
has zero findings and zero citations. This worksheet is separate from that report and grants no
qualification, scientific acceptance or learner mastery. No generation or retry was performed.

## Proposed finding

Models fitted on training data predict case-control status on testing data using a 0.5 cutoff; the listed testing metrics are sensitivity, specificity, positive predictive value and negative predictive value.

Scope: one supplied METHODS paragraph from *Improving machine learning reproducibility in genetic
association studies with proportional instance cross validation (PICV)*, registered paper
`openalex:W2807111212`. No numeric performance, population size, uncertainty estimate or whole-paper
coverage is claimed. Author: Codex coding agent. Draft state: `agent_draft_unreviewed`.

## Exact supplied evidence

> These models fit to the training data are then used to predict case-control status for the held-out testing data, using a cutoff of 0.5 for case versus control prediction assignment from the fitted values. These predictions are then used to calculate the sensitivity, specificity, positive predictive value, and negative predictive value for the testing data.

Passage: `passage:12148d8b61a6594b6597cd6d42bd757418ce64dc435310558ec4e4ff56132c4e`. Source type: `full_text`.
Locator: `PMC5907739:11413`, section `METHODS`.
Quote SHA-256: `905ccf4e7a044de70736a06f17638970a679dae5c503f1ab7fc00ffb20003f82`. The draft quote matches this supplied paragraph exactly.

## What the checks establish

The recorded request selected the intended paper. All four candidates were supplied with no
packing omissions. The actual model returned a schema-valid partial output containing only eight
gaps; the preparation gate still rejects its zero citations. One model attempt, two tools and
all known usage settled in the original root, with no unresolved charge. Original T096/T104
failed and unstarted outcomes remain unchanged.

The proposed finding resolves to supplied evidence and passes the existing structural level and
exact-quote checks. Those checks do not determine whether its wording is faithful; even an invented
claim can be structurally well formed. No model-generated claim is added by this worksheet, and
empty actual-model claim precision remains undefined. Bundle integrity is separate from original
journal/raw-source authentication; T104's independent audits remain the record for those checks.

## Specific review requested

Does the quoted paragraph support the proposed finding as written, require narrower wording, or
leave you unable to assess it? This question was sent separately for explicit source judgement.
Document approval does not supply that verdict. No specific reply has been received at this
checkpoint; human semantic review remains pending. Other source/learning/scientific gates also
remain independent.

## Reproduce the passive view

```sh
uv run --locked --no-sync python -B scripts/inspect_selected_report.py \
  --bundle data/qualifications/selected-preparation-trials/64bd73b54bf2aff27c04fb0de220af61e71e1d059e0095c3f77dff9e826f2d2a/bundle.json \
  --sha256 385ca8ce654438794d026484bab3c3813d97dc219b51ecea593395ce39ed910f \
  --draft experiments/investigate-selected-review/20261108-v1/draft.json \
  --draft-sha256 c0dc1c593d8f4ba7aac9bc0bc11f6184267a6d97ac4524537cab71523aa16664
```

The inspector emits the original question/system/schema, supplied passage text/locators, exact
public model JSON and unreviewed draft to stdout. It opens no database, writes no files and makes
no model/network request. The caller chooses where to retain stdout. Original hashes and paths
are local checkout references; source/model assets remain outside Git.

The model's reason for abstaining is unknown. No correctness defect in routing, packing,
transport or the ledger has been established. Safe gaps-only partial/insufficient output remains
valid; the cited-finding preparation requirement also remains unchanged. A future prompt/policy
experiment needs source-grounded review and a separate bounded declaration. No new attempt,
prompt/schema/source change, public activation, comparison, acquisition, workflow, push or release
is part of this review. [Software/evidence record](evidence/investigate/selected-report-review.md).
