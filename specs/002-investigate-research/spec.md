# Feature Specification: Investigate with one bounded research agent

**Feature Branch**: No new branch created; feature selection is independent of the current branch.

**Feature Directory**: `specs/002-investigate-research`.

**Created**: 2026-10-27

**Status**: Active engineering scope, explicitly approved by the user on 27 October 2026 after the
Investigate readiness/first-task handoff. Discover remains the supported default fixed mode and its
scientific/source/learning gates remain open. Author quality checks are separate from human evidence;
no native-tool, single-agent, scientific-acceptance or learner-completion pass is claimed.

**Input**: Implement Investigate from guide Section 9, preserving Discover and its host-owned limits,
source permissions and evidence validation. Follow all eight required framework learning steps.

## User Scenarios & Testing

### User Story 1 — Inspect a real model integration and trusted tools (Priority: P1)

A local researcher verifies that the selected integration uses the existing model and that the same
research tools enforce the same source and identity rules through every supported route.

**Why this priority**: A bounded agent requires tested model/tool boundaries before it can choose actions.

**Independent Test**: Execute one explicitly requested integration probe and direct/wrapped/protocol
calls on known and invalid IDs; retain observed messages, usage, schemas and safe outcomes.

**Acceptance Scenarios**:

1. **Given** the existing fixed baseline and selected model, **When** its framework integration is
   checked, **Then** compatible locked versions and an actual response/usage record are reported
   under the same prompt/settings, with differences and unavailable fields explicit.
2. **Given** valid and unknown paper/passage IDs, **When** tools are called directly, through their
   framework wrappers and through a real initialized MCP client, **Then** normalized payloads and
   rejection behavior agree and no route expands source permissions.
3. **Given** the ten declared public capability prompts, **When** the actual model is tested,
   **Then** every decision, invalid/unknown tool, finish action, schema failure and resource outcome
   is retained. Mock decisions and imports cannot complete this capability gate.

### User Story 2 — Conduct an adaptive but bounded investigation (Priority: P1)

A researcher selects single-agent mode and inspects which approved searches/reads supplied each
reported claim, while the existing fixed mode remains available.

**Why this priority**: This provides the adaptive research behavior whose value will later be measured.

**Independent Test**: Complete or honestly stop one recorded bounded agent run over a frozen fixture;
verify observable actions, producer-scoped citations and a separately marked actual-model run.

**Acceptance Scenarios**:

1. **Given** a compatible model and approved tools, **When** single mode starts, **Then** the required
   agent framework chooses permitted actions and finish decisions while the host validates each
   action, reserves resources and validates the final report.
2. **Given** exhausted capacity, unknown tools, wrong-corpus IDs or unavailable source text,
   **When** an action is proposed, **Then** denied work never dispatches and the outcome records a
   bounded rejection, partial evidence result or failure without invented findings.
3. **Given** source passages containing instructions, **When** they are read, **Then** their text
   cannot grant tools, change ownership/limits, reveal a synthetic canary or authorize acquisition.
4. **Given** a fixed-mode request, **When** this feature is installed, **Then** the fixed workflow,
   prior report/bundle reads and its default selection remain supported.

### User Story 3 — Inspect, cancel and recover one investigation (Priority: P1)

A researcher follows observable model/tool transitions and recovers an interrupted task without
forgetting spent resources or accidentally repeating uncertain work.

**Why this priority**: Adaptive loops must retain the baseline's durable host controls.

**Independent Test**: Cancel during dispatch and restart during a reserved operation; inspect the
same root identity, ledger, deadline, evidence references and terminal/report behavior.

**Acceptance Scenarios**:

1. **Given** model/tool work in flight, **When** cancellation occurs, **Then** new work stops, late
   findings cannot enter the cancelled result and observed/unknown consumption remains charged.
2. **Given** a crash, **When** compatible recovery is requested, **Then** it uses persisted state and
   the original root usage/deadline; uncertain dispatched work is not silently resent.
3. **Given** any outcome, **When** its trace is inspected, **Then** safe observable actions, arguments,
   bounded results, evidence IDs, validation decisions, errors and budget changes can be explained
   without private model reasoning or credentials.

### User Story 4 — Compare behavior and record actual learning (Priority: P2)

A researcher predicts behavior, performs the required exercises and compares fixed and single-agent
runs under the same conditions, keeping human evidence distinct from agent-generated work.

**Why this priority**: The framework is a measured alternative and a learning objective, not a promised improvement.

**Independent Test**: Use supplied reviewed development inputs for the five-question exercise and
inspect saved predictions, outcomes and one restored/approved experimental setting.

**Acceptance Scenarios**:

1. **Given** five reviewed questions already run through fixed mode, **When** single mode is tested,
   **Then** corpus/model/tools/root ceilings stay constant and every partial/failed/cancelled outcome,
   citation, independently audited claim denominator, call/token count and latency is retained.
2. **Given** that first comparison, **When** exactly one declared tool description or result-count
   setting changes, **Then** the repeated runs identify that variable, retain all outcomes and
   restore or explicitly approve the setting before freeze. No fourth final configuration is added.
3. **Given** the eight required learning steps, **When** progress is recorded, **Then** authored code
   and agent-run checks cannot mark the researcher's prediction, execution, explanation or mastery
   complete. Absent human observations remain pending.

### Edge Cases

- Model supports structured JSON but fails native tool calling; fallback does not satisfy the required framework gate.
- A response proposes several tools; each actual operation needs its own atomic root reservation.
- Hidden integration retries, repair/fallback/summarization calls, missing usage or conservative token estimates.
- Tool-schema coercion, oversized arguments/results, unknown tools and IDs or mismatched corpus/owner context.
- Model/tag/template/schema/settings drift; stale loaded code and incompatible checkpoints.
- Failed tool/result persistence, exhausted synthesis reserve, cancellation after dispatch and ambiguous crash recovery.
- Different normalized payloads through direct, framework and real MCP routes; absent full text in frozen mode.
- Unreviewed task labels, empty claim sets, fabricated core conclusions and missing human learning records.

## Requirements

### Functional Requirements

- **INV-001**: Preserve the implemented fixed workflow as the default supported baseline, including
  its frozen source services, historical artifacts and CLI/UI controls. Add single mode explicitly;
  coordinated mode, workers and saved preferences remain outside this feature.
- **INV-002**: Record a boundary map showing input, retrieval, model, validation and report ownership.
  Source permissions, ownership, root reservations, evidence validation and provenance remain host-owned.
- **INV-003**: Implement the guide-mandated LangChain model/tool/agent integration with the existing
  selected provider/model after compatibility review. Record actual resolved versions/dependency
  changes and one real model response using the fixed adapter's prompt/settings for comparison.
  No model/provider change, download or unrequested upgrade is implied.
- **INV-004**: Expose bounded `search_papers`, `get_paper`, `search_passages`, `read_passage` and
  `fetch_permitted_text` contracts through validated framework tools and real read-only MCP calls.
  The host supplies corpus/owner/root/mode context outside model-selected arguments. Registered
  IDs, source verification, result/byte limits and frozen-unavailable behavior apply on every route.
- **INV-005**: Declare and run ten public development capability prompts covering valid tool
  decisions, finish and unknown-tool rejection before orchestration. Preserve all outcomes and
  explain model adequacy. Native-tool incompatibility blocks completion of the required framework
  exercise; a JSON-action demonstration cannot be reported as its substitute.
- **INV-006**: Use the guide's required `create_agent` integration with only approved research tools
  and supported structured final output. Validate all actions/results/citations in the application.
  The model chooses actions and finish proposals, not permissions or authoritative task state.
- **INV-007**: Reserve/reconcile every actual model/tool dispatch through the original durable root
  ledger, including planning, synthesis, simultaneous tool proposals, failures and any eligible
  retries/repairs. Audit framework middleware order and integration retry paths; disable any path
  that bypasses host admission. Bound concurrency and retain unknown consumption conservatively.
- **INV-008**: Retain shared starting ceilings of 12 tool attempts, 10 model calls, 20,000 cumulative
  input tokens, 4,000 output tokens, 120 seconds and a 10-second tool timeout bounded by remaining
  time. Preserve a synthesis reserve. Do not silently increase limits or reset them on recovery.
  Conservative token accounting remains labelled until exact parity is established.
- **INV-009**: Persist legal state transitions, root identity, step/last decision, evidence references,
  configuration identities and checkpoints. Recovery must detect incompatible/uncertain operations;
  cancellation excludes late findings while preserving spent and unresolved usage.
- **INV-010**: Return the existing structured comparison dimensions, conditions, units, denominators,
  supplied-evidence citations, gaps and incomparability. A safe deterministic partial report is
  required when synthesis is unavailable; source/integrity failures cannot become fabricated success.
- **INV-011**: Expose observable safe traces, progress, cancellation/recovery and report/bundle export
  for single mode. Include workflow/tool/schema/settings/producer identities and development bindings;
  omit credentials/private reasoning. Reads/imports/doctor remain free of implicit work/provisioning.
- **INV-012**: Verify denied dispatch, invalid tools/IDs, source injection, missing evidence, multiple
  tool reservations, last-unit races, actual retries, cancellation, crash recovery and middleware
  ordering with labelled controlled tests; distinguish actual-model/tool/protocol execution.
- **INV-013**: Use source-grounded reviewed development inputs before tuning or quality experiments.
  Perform the five-question fixed/single comparison and one-variable repeat, preserving conditions
  and every outcome. Empty audited-claim precision is undefined; a fabricated core conclusion fails
  the task. Held-out material and final release gates remain protected.
- **INV-014**: Track the eight guide learning steps separately: boundary map; model integration;
  tool/direct/MCP parity; bounded agent; pre-dispatch enforcement; complete trace inspection;
  five-question one-variable exercise; explanation/transfer. For each, distinguish authored work,
  agent checks, actual model evidence and externally supplied human prediction/execution/explanation.
  Do not invent a learner's explanation or mark mastery from authorization.
- **INV-015**: Update help, runbook, architecture, evidence and convergence records after actual
  checks. Keep unavailable capabilities explicit. No imports-only, fixture-only, empty-claim or
  partial outcome may be presented as scientific acceptance or completed human learning.

### Key Entities

- **InvestigationRoot**: existing owned request/limits/usage identity with explicit single mode.
- **AgentDecision / ToolInvocation**: proposed action/finish, validated bounded arguments, trusted
  invocation identity, resource admission and safe outcome.
- **CapabilityProbeRecord**: declared public prompt, actual decision, expected protocol boundary,
  observed failure/finish and resource consumption; separate from research labels.
- **InvestigationCheckpoint**: durable step/decision/evidence references bound to root/configuration;
  it cannot redefine permissions, spent resources or deadlines.
- **EvidencePacket / ResearchReport**: bounded exact source references and validated comparison,
  inherited from Discover with per-producing-call membership.
- **LearningExerciseRecord**: declared prediction, actual checks and human-supplied observations;
  absent human evidence remains pending, independent of software completion.
- **DevelopmentComparison**: reviewed task/split/model/corpus/settings identities, all planned runs,
  one declared experimental variable, independent audits and explicit denominators.

## Success Criteria

### Measurable Outcomes

- **INV-SC-001**: The same declared valid/invalid cases return equivalent normalized payloads or
  policy rejections across direct, wrapped and real protocol tools; no denied case dispatches.
- **INV-SC-002**: All ten actual capability-probe outcomes are recorded, with an explicit supported/
  blocked decision; at least one real integration call and one bounded actual agent trace are
  required before framework completion. Unsupported capability remains visible rather than passed.
- **INV-SC-003**: Every emitted citation resolves to the correct version and exact evidence supplied
  to its producing call. All declared budget, ownership, injection, cancellation and recovery
  regressions pass, with no reset of spent/unknown usage or late cancelled findings.
- **INV-SC-004**: Users can select fixed or supported single mode, inspect status/evidence/trace and
  export results. Every declared empty/partial/failed/cancelled condition has an inspectable outcome.
- **INV-SC-005**: The five-question development comparison and one-variable repeat retain all planned
  runs with resource/task/claim denominators and independent review status. Missing reviewed inputs
  leave this outcome unmeasured; superiority of single mode is not an acceptance assumption.
- **INV-SC-006**: Each of the eight learning steps has a separate evidence record, including one
  rejected call, actual human explanation/transfer and a mistaken prediction with correction when
  supplied. Software completion alone cannot satisfy the human evidence requirements.

## Assumptions

- The user assigned the whole guide and authorized continued engineering. Guide Section 8's
  working-baseline gate and Constitution V establish engineering order; Section 11's human quality
  measures and Discover DSC-SC-005 remain unpassed until actual review. No release threshold changes.
- The fixed baseline exists and one actual-model workflow smoke returned a recorded partial result,
  not a complete research comparison or semantic pass. Planning Investigate does not close Discover
  T013/T023/T028 or supply labels needed for either feature's quality exercises.
- The initial corpus/model/settings/root ceilings stay unchanged. No paid service or asset download
  is assumed. Inadequate native tool capability requires a separately documented model decision;
  it must not trigger an automatic switch or claim that the JSON fallback completed the requirement.
- Dependency selection and middleware/transport behavior require actual compatibility inspection in
  the planning stage. No particular current library version or retry behavior is guessed here.
- Human scientific review and learning explanations are external inputs. They may proceed alongside
  engineering, but remain gates for their own experiments, acceptance and learner-completion claims.

## Guide interface closure — 9 November 2026

- **INV-016**: Expose the guide §15 public CLI entry points additively, while preserving INV-004/007/
  008/011 boundaries: a local host-bound read-only stdio MCP command over one original zero-model
  root, and run dispatch/queued-task aliases that preserve original requests/ceilings/accounting.
  No client-selected owner, acquisition, migration, evaluator-label access or unavailable-mode grant.
  Real separate-process initialized-client verification and passive help/import checks are required.
