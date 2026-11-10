# Tasks: Coordinate bounded evidence workers

Active completion instruction; actual current Single acceptance T113/T114 precedes this feature.
Work in codex/finish-guide isolated checkout. Preserve the working main app and all prior evidence.
Test contracts before implementation; record completion only with actual evidence. No framework
upgrade, protected evaluation inspection, source/model acquisition, workflow, push or release.

## Phase 1: Contract and dependency foundation

First bounded checkpoint: independent records plus legacy-schema compatibility, before runtime.

- [x] T001 Implement strict independent submission/assignment/plan/snapshot/worker-evidence/checkpoint/provenance/bundle records in `src/research_assistant/coordinate_contracts.py`; write and observe failing tests in `tests/contracts/test_coordinate_contracts.py` first. Freeze existing schema hashes in `tests/fixtures/coordinate_legacy_schemas.json`; preserve legacy ResearchRequest/ResearchInput/TaskRecord/trace schemas. Enforce worker count1–3, distinct roles/IDs, parent/delegation/source bindings and action caps under original limits. Record installed locked LangGraph1.2.18 and promote it explicitly without version changes in `pyproject.toml`/`uv.lock` if local resolution permits. Preserve old bytes and verify compatibility/version inventory. [COO-001/002/006/013/014]

## Phase 2: Durable private state and root authority

- [x] T002 [US3] Test and implement `src/research_assistant/coordinate_state.py` plus `tests/recovery/test_coordinate_state.py`: immutable worker snapshots/packets and one serialized expected-pointer CAS parent checkpoint over existing Store transactions. Preserve original owner/root/config/source/code/lock/deadline, global reservation inventory and private worker operation inventories; completed slots commit before reuse, orphan/conflicting/uncertain/unmatched outputs deny replay, and recovery bypasses completed IO. Add only the (single,coordinate-v1) support-property pair in `contracts.py` so real parent roots can be stored/tested; no old field/table/schema migration or shared AgentState pointer. [COO-004/006/010/011]

## Phase 3: Actual delegated worker execution

- [x] T003 [US1] Write admission/isolation/loop/cancel tests in `tests/integration/test_coordinate_worker.py`, then add narrow default-preserving Session/history seams in `src/research_assistant/investigate.py` and `src/research_assistant/agent_state.py`; implement the actual create_agent worker adapter in `src/research_assistant/coordinate_worker.py`. Keep the original real root, unchanged512/forced2048 wires, root-global planning and atomic reserves, worker-local usage/snapshots/cancel, unique operation prefixes, local action caps and shared model-turn lock through reconciliation. Reuse the T002 supported workflow pair. Reject true unknown/late/cancelled/root-drift work; no fake child TaskRecord/budget, hidden retry or cross-worker history. Existing Single tests must remain unchanged. [COO-002–006/011]

## Phase 4: Source validation and deterministic synthesis

- [x] T004 [US2] Consume the separately authenticated delegated verifier seam added during T003 restore safety in `src/research_assistant/agent_evidence.py` and implement source-safe validation/join in `src/research_assistant/coordinate_evidence.py`, with tests in `tests/contracts/test_coordinate_evidence.py`. Verify registered assignment→derived request→wire→namespaced original reservations; preserve existing default verifier. Keep validated model objects/qualifiers verbatim, dedup exact source identities, reject fabricated/swapped/conflicting support, record all producing origins and repeated actions, cap by whole claims with explicit omissions and missing-role gaps. Add no parent model call or scientific synthesis. [COO-006–009]

## Phase 5: Actual parent graph and recovery

- [x] T005 [US1/US3] Implement the actual StateGraph/Send parent in `src/research_assistant/coordinate.py` with tests in `tests/integration/test_coordinate_graph.py`. Use runtime host context and immutable reducer, one root lease, retry max_attempts1, no framework cache/store/checkpointer, 1–3 distinct assignments and deterministic final validation/publication. Cover all seven guide drills, local failure versus parent CancelledError/NodeCancelledError, last-unit races, original budgets, crash after committed workers and zero completed-worker replay. [COO-003–011]

## Phase 6: Local product controls

- [x] T006 [US4] Add dedicated owner-checked Coordinate API/CLI routes and passive availability in `src/research_assistant/coordinate_api.py`, `src/research_assistant/cli.py` and `src/research_assistant/api.py`; integrate mode/worker-count/status/trace/export controls in `templates/index.html` and `static/app.js`. Add `tests/integration/test_coordinate_api.py` and focused UI checks. Preserve legacy modes/request/readers and Fixed default; independent versioned Coordinate artifacts use explicit schema dispatch through `coordinate_artifacts.py`; preserve host source rejections explicitly in the unpublished Coordinate companion, without changing legacy schemas. Actual public creation stays closed until current proof. [COO-001/012–014]

## Phase 7: Verification and actual evidence

- [x] T007 Verify all relevant and full local checks, actual installed-wheel identity/passivity and dependency inventory; document current architecture/graph in `docs/coordinate.md` and software evidence in `docs/evidence/coordinate/software.md`. Preserve all prior source/lock/assets/proofs/failed outcomes and archived main readiness. Record software independently of model quality/human learning. [COO-001–014/COO-SC-001–004]
- [x] T008 After completed package freeze and current Single qualification, prepare/test/commit a separate exact current one-/two-worker actual declaration/operator before inference. Execute at most those original-root probes once, stop first unsuccessful gate and independently verify original owned journals/deadlines/cited packets, charges and unstarted cases in `docs/evidence/coordinate/actual.md`. No automatic replacement, repair, comparison or public-owner smoke. [COO-013/014/COO-SC-005; depends T007]
- [x] T009 Only on genuine current T008 evidence, implement/verify separate data-only Coordinate proof publication in `src/research_assistant/coordinate_readiness.py`; verify CLI/API/UI availability, owner isolation and old/new proof bytes. Fixtures/dictionaries/imports cannot grant actual mode. Keep Fixed default and independent research/human/release gates open. [COO-012–014; depends T008]
- [x] T010 Record guide graph/ownership/last-unit/recovery learning exercises and fair-comparison handoff in `docs/learning/coordinate.md` and `docs/coordinate-comparison.md`, leaving actual human prediction/execution/explanation/semantic fields pending unless supplied. Do not treat worker duplication as independent support or claim superiority from software checks. [COO-008/014/COO-SC-005]

## Dependencies and implementation strategy

T001→T002→T003→T004→T005→T006→T007→T008→T009. T010 records actual progress throughout,
without fabricating learning. Minimal independent increment: T001 records/compatibility, then one
worker through parent before two/three. Scope source/config/history edits sequentially; independent
research/contract reads can run in parallel. Spec Kit planning research delegation has completed;
no production implementation delegation is inferred. Final package/lock changes require fresh
actual qualification before publication. No ordinary coding access to held-out evaluation data.

## Final-source preparation — 9 November 2026

The guide closure review identified a sequencing defect: adding coordinate_readiness.py after
actual probes changes package_hash. The following preparation precedes final freeze and T008;
T009 remains the genuine-evidence-only data publication checkpoint. This corrects implementation
ordering, not criteria, permissions or an unsuccessful actual outcome.

- [x] T011 Prepare/test the strict prospective Coordinate declaration/proof/verifier and closed-by-default runtime integration in `coordinate_readiness.py` before final package freeze, per `docs/guide-closure-design.md`. Reuse current native Single activation, original one-/two-worker roots, exact source/model/settings/code/lock/wire/operator/journal bindings and typed actual evidence. Reject fixtures/reshaped passed flags, wrong owners/roots, stale/current-source drift and unknown/late/orphan outcomes. Implement data-only publication conditionally; no proof, model call or activation during this preparation. Freeze this source before T008; T009 performs publication only after genuine T008 success. Test source/installed/passive behavior and record the prospective contract before inference. [COO-012–014; plan: readiness module; Constitution III/V; depends T007 and guide CLI closure]

## Current-source actual prerequisite outcome — 9 November 2026

The committed current Single sequence at scope817e731a5103e44bfdaf66b437abfb7ca2b1336f08e8a47aa36a19fb7fe84ee2
stopped after its counter passed5/5. Native research preflight refused the frozen baseline's older
lock9a3b277… against current5000f58…, before any native-research dispatch or producer. Synthesis,
agent and both Coordinate cases remain unstarted. T008/T009 stay unchecked; no public proof is
published and no failed/unstarted case is promoted. All88 package versions/sources, profile/tool
identities and model identities match, but the existing exact-lock gate remains unchanged.
[Stopped sequence and independent audit](../../docs/evidence/closure/qualification-stopped.md).
The original declaration is consumed; no automatic retry, baseline rewrite, repair or replacement.

## Lock-restoration checkpoint — 9 November 2026

The user requested finishing backend work before UI changes. The reviewed design is
[lock-restoration-design.md](../../docs/lock-restoration-design.md); it supersedes only T001's
optional direct dependency promotion and preserves the original exact-lock check and criteria.

- [x] T012 Restore only pyproject.toml/uv.lock to a9fb493 after verifying the delta is exclusively the redundant root LangGraph edge. Verify offline locked consistency, all resolved package records/artifacts/dependencies, installed versions, unchanged package source hash, focused capability/readiness/Coordinate operator checks and rebuilt installed-wheel origin/passivity. Keep the previous2917-case evidence under its original lock. Preserve main/assets and all historical/consumed outcomes; record actual verification before a checkpoint commit. No model call in this task. [COO-002/013/014; Constitution V]
- [x] T013 After T012, commit a fresh exact current Single declaration using the unchanged operator and original recipe. Execute that separately designed lock-restoration sequence once, stop first unsuccessful gate, audit original receipts/wires/owned journals/deadlines and record unstarted dependents. Only genuine current success permits data-only Single activation and proceeding to T008/T009. No automatic retry/replacement, changed expectations, baseline rewrite or stale-proof reuse. [COO-013/014; depends T012]

T012 verification:236 focused source/170 installed cases, offline exact lock and complete resolved
record parity, unchanged package source, static/passivity checks; commit6adb984.
T013 outcome: first metadata request refused connection to the local model server, before any
generation; counter failed1/unstarted4, downstream phases and Coordinate unstarted. Original
charged attempt and full-auditor refusal are preserved; independent query-only stopped audit
passed. No activation, service startup or retry. T008/T009 remain open.
[Actual stopped outcome](../../docs/evidence/closure/lock-restored-actual.md).

- [x] T014 Under the user's explicit "sure" authorization to service startup and continued qualification, start the installed local Ollama service, verify the original runtime/model inventory without generation, and commit a fresh exact unchanged-recipe/current-source Single declaration with original bounds. Execute once and audit original owned journals/wires/deadlines, preserving both consumed failures. Only genuine success permits data-only Single activation and T008; first failure stops dependents with no automatic retry, repair, replacement, download or provider change. [COO-013/014; depends T012/T013; design: explicit service-start authorization]

T014 passed the original counter5/research10/synthesis3/agent9 gates and data-only Single proof
publication, as recorded in [service-start-single.md](../../docs/evidence/closure/service-start-single.md).
T008's first actual case then failed at the host native-binding validator; case2 stayed unstarted.
No Coordinate proof is published and the original root remains unchanged.

- [x] T015 Correct the proven native finish-binding mismatch per [coordinate-native-binding-correction.md](../../docs/coordinate-native-binding-correction.md). Observe failing controlled history-contract tests before implementation; require the exact supported Single binding on every actual call, retain fixture-only legacy absence, reject mixed/alternate bindings and retain all private-history/wire/SDK/root/source/reservation checks. Reconstruct the failed original trace query-only without retrospective acceptance or replay. Verify affected worker/evidence/graph/readiness/recovery, static and installed checks, preserving all original outcomes. Measure dispatch validation cost offline before another actual declaration. No inference in this task. [COO-002/006/013/014; Constitution I/III/V]

- [x] T016 Implement the measured static-schema construction correction per [static-schema-efficiency-design.md](../../docs/static-schema-efficiency-design.md). Observe cold/warm construction tests failing first; cache only three immutable fixed JSON definitions with fresh returned views and uncached variants, preserve exact registry/schema/wire bytes, reject invalid/mixed and runtime schema mutations. Keep all original qualification, identity, asset/source/journal/reservation/deadline checks live; no token-count/authority/model/prompt cache. Verify affected/full default/static/UI plus installed source/lock/passivity before final freeze and any separately declared actual run. [COO-002/003/013/014; Constitution III/V; depends T015]

- [x] T017 After the verified final source0212db0f… freeze, commit and execute the fresh exact unchanged-recipe Single declaration once, audit original current owned journals/wires/deadlines and conditionally publish its data-only proof. Preserve all earlier failures/charges and historical success; do not replay a prior root or alter profiles/criteria. Only genuine current success permits a new exact T008 one-/two-worker declaration; first unsuccessful dependent case stops. Verify the final preview loads the frozen code after publication. [COO-013/014; depends T016; software evidence: static-schema-final.md]

Final-source outcome: T017 passed and Single proof689e852b… is active. The new exact Coordinate
sequence1a57ae53… passed case1 and failed case2's source-evidence criterion (empty methods search;
results evidence_level_mismatch). All IO/accounting/deadlines verified, but no cited two-worker
result or Coordinate activation. T008/T009 remain unchecked. The consumed sequence is not retried
or promoted; source-selection/grounding improvement requires a separately bounded experiment.
[Final actual audit](../../docs/evidence/coordinate/final-actual.md).

- [x] T018 Under the user's explicit new "finish" instruction after the failed two-worker result, execute the bounded [source-grounding follow-up](../../docs/coordinate-source-grounding-followup.md). Record the single query-only source-adequacy check, freeze/commit one exact source-targeted question/declaration on unchanged0212db0f… code/current Single proof, execute one-/two-worker cases once with original criteria and ceilings, stop first unsuccessful gate, and independently audit original live journals/cited packets/levels/SDK/HTTP/deadlines. Preserve the prior failed question and its known retrieval/level limitations; no general quality claim, retries, expectation change, source/model acquisition or provider switch. Genuine success alone permits T009 data-only publication and final CLI/API/UI verification. [COO-002/004/006/007/013/014; depends T017; source-adequacy contract reviewed before inference]

## Final engineering checkpoint — 10 November 2026

The explicitly authorized source-grounding follow-upa4b983d7… passed both unchanged original
one-/two-worker qualification gates on frozen source0212db0f… and lock9a3b277…. Both reports
remain partial with explicit gaps and a deduplicated source, not scientific completion. Original
owned journals, exact source levels/cited packets/native bindings/HTTP, settled usage and120-second
deadlines verified. Data-only proofa5334692… activates only1/2 workers. CLI/API and the browser
confirm availability; count3 stays disabled. Internal task/trace reads return404 to the public owner.
Main hashes, historical proof bytes and failed logs remain unchanged. No public research smoke,
new inference during audit/publication, acquisition, push or release occurred.

T008/T009/T018 are complete against [actual evidence](../../docs/evidence/coordinate/source-grounding-actual.md),
with [current software verification](../../docs/evidence/closure/static-schema-final.md) unchanged.
The earlier consumed1a57ae53… failure and unstarted long draft remain preserved. Source-targeted
success does not establish general autonomous retrieval reliability, human/scientific/held-out
acceptance, fair-comparison superiority or release readiness. Engineering is ready for UI changes.
