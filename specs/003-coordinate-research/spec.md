# Feature Specification: Coordinate bounded evidence workers

**Feature**: `003-coordinate-research` · **Created**: 2026-11-09  
**Branch**: `codex/finish-guide`; feature selection is independent of branch naming.  
**Status**: Active engineering under the user's “finish it” and “continue” instructions.  
**Input**: Complete guide §10 after genuine current Investigate qualification and activation
(T113/T114). Keep Fixed supported/default and preserve every historical outcome. Source,
scientific, human-learning, held-out and release acceptance remain independent.

## User Scenarios & Testing

### User Story 1 — Assign distinct bounded investigations (Priority: P1)

A researcher chooses Coordinate and one to three workers, inspects their roles/subquestions and
follows their searches against the registered collection. Each worker uses the existing bounded
LangChain agent. A parent LangGraph represents planning, fan-out, aggregation and validation.

**Independent Test**: Run one worker through the parent, then two with the same total allowance;
inspect assignments, private histories and original ledger reservations.

**Acceptance Scenarios**:
1. Given a question and registered corpus, when a task starts, then a deterministic plan assigns
   overview for one worker, methods/results for two, or methods/results/limitations for three;
   each assignment names its subquestion, exclusions and source scope without recursive delegation.
2. Given concurrent workers, when they request the last available model/tool allowance, then at
   most one reservation succeeds and all consumption belongs to the same parent root/deadline.
3. Given insufficient remaining capacity, when a worker requests a turn, then it receives an
   explicit partial/failure outcome without a new root, larger allocation or hidden retry.

### User Story 2 — Inspect source-backed combined results (Priority: P1)

The parent validates worker packets, preserves their supported claims/citations and displays
coverage and missing work. Aggregation is deterministic; it introduces no extra model-generated
claim or cross-paper conclusion.

**Independent Test**: One worker succeeds, one returns no evidence, and one supplies a fabricated
passage ID; retain valid claims, reject fabricated support and identify every missing role.

**Acceptance Scenarios**:
1. Given worker results, when joining, then only authenticated supplied passages and structurally
   valid model findings are eligible; worker prose cannot become source evidence.
2. Given the same paper/version or passage across workers, when joining, then support is counted
   once by source identity and overlap/repeated actions are measured rather than called independent
   confirmation. Qualifiers, evidence levels, uncertainty and conditions remain intact.
3. Given absent/failed/unsearched work, when publishing, then the result explicitly identifies
   partial coverage and never turns an unsearched disagreement into literature agreement.

### User Story 3 — Cancel, recover and inspect safely (Priority: P1)

A researcher cancels or resumes the original task and inspects each worker's public trace,
reservations and saved evidence without sharing workers' private histories.

**Independent Test**: Interrupt after a worker packet commits; resume with that packet reused and
no repeated completed/uncertain model or tool dispatch. Cancel during fan-out and reject late output.

**Acceptance Scenarios**:
1. Given a committed worker result, when recovering the parent, then it is independently validated
   and bypasses execution under the original root/code/source/deadline.
2. Given a reserved/uncertain dispatch without matching durable public output, when recovering,
   then replay is denied and original charges are retained.
3. Given one worker timeout, when others can continue safely, then its failure stays local;
   trusted parent cancellation stops every worker and prevents late publication.
4. Given a task owned by another trusted namespace, when inspecting/resuming/exporting, then
   access is denied server-side. Source text cannot change authority or permissions.

### User Story 4 — Use and measure the additional mode (Priority: P2)

The researcher uses CLI/API/UI controls and exports the graph plan, typed outcomes, source links,
resource totals and overlap. Existing Fixed/Single records remain readable.

**Independent Test**: Exercise new mode controls, passive availability/status and export/reload;
verify unchanged legacy wire/schema/record identities and truthful engineering/learning records.

**Acceptance Scenarios**:
1. Given existing Fixed/Single artifacts, when this feature is installed, then their schema and
   source-scoped readers retain their original interpretation; Fixed remains the default.
2. Given no genuine current Coordinate qualification, when public creation is requested, then it
   fails closed while inspection remains passive. Controlled fixtures never qualify actual mode.
3. Given learning records, when progress is saved, then generated design/tests do not impersonate
   the user's predictions, executions, explanations or mastery.

### Edge Cases

Conflicting same-ID passages; duplicate native tool-call IDs in different workers; source injection;
looping worker; delayed model response; cancellation during queueing; sibling reservation still in
flight; unknown usage; CAS conflict/orphan object; crash before pointer commit; old code/lock/profile;
invalid worker count; empty source results; missing role; private reasoning; malformed/cross-worker
trace; output cardinality omission; newly stale Single proof after package changes.

## Requirements

### Functional Requirements

- **COO-001**: Provide explicit Coordinate submission with worker count1–3, original question,
  corpus and ordinary filters; keep Fixed default and legacy request/schema bytes unchanged.
- **COO-002**: Persist distinct deterministic assignments with derived Single requests, exclusions,
  root/request/config/source hashes and stable operation namespaces; forbid recursive delegation.
- **COO-003**: Use an actual LangGraph parent and actual existing LangChain create_agent worker loop.
- **COO-004**: Keep exactly one original root:12 tools/10 models/20k input/4k output/120 seconds,
  tools bounded by10 seconds; worker limits may be stricter and never additive root budgets.
- **COO-005**: Atomically reserve before every real dispatch; reconcile known/unknown usage through
  cancellation/errors. Model turns serialize through admission/reconciliation so global remaining
  capacity drives ordinary/forced decisions; tools can execute concurrently. No hidden retries.
- **COO-006**: Keep worker histories/checkpoints isolated and validate delegated request→wire→
  reservation→supplied evidence linkage without fabricating child TaskRecords.
- **COO-007**: Validate claims against each producing worker's supplied context; reject invented,
  swapped or source-conflicting packets. Host aggregation preserves model objects verbatim.
- **COO-008**: Deduplicate exact source/paper-version identities, retain per-worker origins and
  measure overlap/repeated normalized tool actions; omit only whole claims with explicit gaps.
- **COO-009**: Publish partial/insufficient outcomes with explicit missing/failed/unsearched roles;
  do not invent scientific synthesis or infer agreement from absent work.
- **COO-010**: Persist immutable worker slots plus one serialized CAS parent checkpoint; recover
  completed packets and deny unmatched/uncertain dispatch replay without resetting deadlines.
- **COO-011**: Distinguish worker-local failure from parent cancellation; prevent new work and
  exclude late output from cancelled publication.
- **COO-012**: Provide owner-checked CLI/API/UI status, cancellation, recovery and portable exports
  with graph/assignment/worker/resource/source details; imports/help/doctor/status stay passive.
- **COO-013**: Require separately declared current actual engineering qualification before public
  activation; preserve failures, old source/model assets and all legacy validation boundaries.
- **COO-014**: Record fixtures/software, actual protocol/agent evidence, human learning and research
  acceptance separately. No held-out inspection, acquisition, model switch, workflow or release.

### Key Entities

CoordinateSubmission, CoordinatePlan, WorkerAssignment, WorkerSnapshot, WorkerEvidence,
CoordinateCheckpoint, CoordinateProvenance/Bundle, CoordinateQualification and Activation.
A real parent TaskRecord and BudgetLedger own execution; companions represent public Coordinate
semantics and delegated Single requests without changing legacy record schemas.

## Success Criteria

- **COO-SC-001**: One-, two- and three-worker controlled runs retain exactly one root and never
  exceed its original allowances; last-unit races produce at most one admitted reservation.
- **COO-SC-002**: Every published claim/citation resolves through authenticated producing worker
  context; fabricated IDs, cross-worker swaps and conflicting source identities are rejected.
- **COO-SC-003**: All seven guide drills are covered, including partial failure, overlap, loops,
  cancellation, crash recovery and injection refusal. Completed worker recovery repeats zero IO.
- **COO-SC-004**: Passive inspection/export and existing Fixed/Single regression checks pass; actual
  availability depends on current evidence rather than fixture/import/passed flags.
- **COO-SC-005**: Qualification reports every planned/started/failed/unstarted case, original usage
  and deadline. No quality/latency superiority or human learning completion is assumed.

## Assumptions and Dependencies

Use the existing local model, registered pilot and locked packages. T113/T114 established bounded
Single engineering acceptance; source/semantic/human review is still separate. Guide allocations
are illustrative: a shared pool and per-worker action caps preserve existing512/forced2048 wires.
Deterministic host aggregation is selected to preserve evidence and avoid extra model budget.
Preferences/feedback are the next distinct milestone. Public activation will need fresh proofs
when the completed package/lock changes; the main working preview is preserved during development.
