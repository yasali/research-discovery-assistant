# Discover data model

**Status**: Strict contracts, durable control, the fixed report pipeline, recovery and versioned
run manifests, evaluation tooling and separate saved-review inspection are implemented and verified
within their recorded task scopes. Schema validity does not establish scientific support.

## Immutable source and evidence records

| Entity | Required fields / rules |
| --- | --- |
| PaperRecord | Local ID; provider IDs; original/normalized DOI; title/authors/date/type; version/group identity; source snapshots; explicit missing fields and availability. Similar title alone cannot merge works. |
| SourceSnapshot | Provider/source type; credential-free origin/query; acquisition date; bytes/hash; permission/licence evidence; parser identity; coverage and acquisition outcome. Rights evidence is mandatory for stored reusable full text. |
| Passage | Corpus/paper/version/source IDs; metadata/abstract/full-text type; exact bounded text; section/paragraph or page/span locator; content hash; parser version. Identity includes source version and content/locator. |
| CorpusManifest | Corpus ID/date; topic scope/cutoff; included source identities and hashes; permission records; parser/index/config identities; missing/excluded counts. Freeze creates an immutable version. |
| RetrievalHit | Paper or passage identity, deterministic score/rank and concrete match reason. Paper/passage ranks are separate. |
| PackedEvidence | Producer invocation and corpus ID; exact selected passage texts/IDs and hashes; token count/estimate method; omissions/truncation. Do not expose an unmarked truncated paragraph as a complete passage. |
| EvidenceItem | Claim candidate, supplied passage IDs, source type, qualifiers, inference/missingness labels and uncertainty. No evidence-free material claim. |

## Request and report records

`ResearchRequest`: bounded question, corpus ID, approved filters/scope, `fixed` mode, trusted
application-supplied owner, task ID and resource-limit configuration. User/model inputs cannot
choose another task's ledger or grant tools. Initial question limit is 2,000 characters and JSON
request-body limit 64 KiB, adapted from the earlier application; enforce before expensive work.

The implemented public `ResearchRequest` contains question/corpus/mode/filters only. Trusted owner,
task ID, root limits and restart-safe timestamps are supplied separately in the host's `TaskRecord`.
The question bound and HTTP request-body limit are enforced before expensive work.

New `PackedEvidence` records use `evidence-v3`: explicit ABSTRACT paragraphs inside full-text
acquisitions do not satisfy non-abstract context requirements. Their missing-context gaps enter
the counted prompt and completion validation. `evidence-v2` remains supported for exact historical
inspection with its original rules; it cannot start new model dispatch. Recorded comparison controls
include the saved packet version. Acquisition provenance and actual scientific support stay distinct.

`ToolResult`: status `ok`, `empty`, `unavailable`, `retryable_error`, `fatal_error` or
`budget_exhausted`; typed payload, error code, operation identity and provenance. Source unavailable
is a normal outcome. A retry is a new counted attempt, never an implicit SDK side effect.

`ResearchReport`: ranked reading list, comparison rows, findings, disagreements/incomparability,
limitations, evidence-level labels, trusted citations, terminal status, corpus date and run bundle.
Comparison rows preserve method, dataset/population, split, metric, reported result, uncertainty,
limitations, units and denominators. Unknown values are explicit, never inferred from model memory.

`Citation`: corpus/paper/version/passage IDs, exact source hash and locator, bounded excerpt and
trusted source URL constructed from stored source records. Validate it against the producing
invocation's packed evidence; corpus membership alone is insufficient.

## Durable execution records

`Task`: trusted owner, root task ID, request/config versions, status, absolute deadline, step/stage,
evidence references, ledger identity, checkpoint/workflow schema version and last accepted revision.

`BudgetLedger`: root limits, consumed usage, unresolved reservations and reconciliation state.
`Reservation`: operation ID, call kind, reserved input/output/attempt capacity, timestamps and
actual/estimated usage. Atomic transactions prevent two dispatches spending the same last unit.
Crashes leave conservative unresolved capacity charged until reconciliation; unknown is not zero.

Current reservations are keyed by root task and operation IDs and include reserved/actual counters,
state, outcome, eligible retry ancestry and UTC creation/reconciliation times. Older records preserve
missing times explicitly. Reusing an operation ID cannot authorize another dispatch. Reconciliation
after cancellation can record actual spend but does not publish late findings or resume the task.

`RunManifest`: code/working-tree identity, lock hash, source/corpus/index/parser/model/settings/
prompt/tool/schema/workflow identities, task/split hash, usage/errors/timing and outcome/trace links.
Do not accidentally use the ancestor home repository's HEAD as this project's code identity.

`fixed-run-v2` adds schema/system/counter/parser/runtime identities, generation options and timed
safe stage events. V1 reports remain readable without rewriting their bytes. `portable-run-v1`
bundles contain hash-checked referenced artifacts and normalized evidence for offline inspection;
original source/index/model assets remain separately required for raw-source rechecks or a full
rerun. Inspection does not import a bundle into the journal or authorize dispatch.

## Separate review records

`RecordedClaimScore`: the existing immutable `claim-audit-score-v1` artifact binds task/report,
original audit/review input hashes, individual attributed judgements, optional task review,
computed denominators and scoring time. The read path revalidates the record and recomputes its
score against the exact report. Inspection lists records independently, including conflicting
reviews; it does not mutate `ResearchReport.semantic_review`, authenticate reviewers, train a model
or amend an evaluation result. The API/CLI wrapper includes material claim IDs/text for inspection.

## State transitions

```text
queued → running → waiting_for_tool → running → synthesizing → completed
                                     ↘ partial / failed
active states → cancelled
```

Any active stage can finish partial/failed when supported by a recorded reason. Cancellation
prevents new dispatch and late report publication. A terminal record is not overwritten by a late
worker/model response. Explicit recovery of a crashed active run preserves task/ledger identity and
deadline; incompatible workflow versions require recorded migration or restart-required status.
Completed/failed/cancelled records are not silently rescheduled.

## Boundaries reserved for later features

WorkerAssignment/WorkerResult arrive with Coordinate; preferences and feedback have separate scopes
and migrations in Remember and Improve. Do not add personal memory to a task checkpoint or treat
feedback as verified labels in Discover.
