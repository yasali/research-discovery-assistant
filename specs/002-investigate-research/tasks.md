# Tasks: one bounded Investigate agent

Status: the user explicitly approved Investigate engineering on 27 October 2026. Fixed remains
supported/default; Discover scientific review, human learning, held-out and release gates stay open.
Tests are required by INV-012 and precede implementation at each boundary. IDs are feature-local.

## Phase 1: Scope and boundary foundation

- [X] T001 Record the approved feature transition, real fixed boundary map and eight separate pending human learning records in `AGENTS.md`, `.specify/feature.json`, `docs/evidence/investigate/boundaries.md`, `docs/learning/investigate/progress.md` and `docs/feature-register.md`. [INV-001–002, INV-014–015]

## Phase 2: User Story 1 — verified integration and trusted tools

Independent first increment: an actually tested two-message integration under the existing root
ledger; later tool/MCP/capability increments retain their own gates.

- [X] T002 [US1] Resolve/pin the selected LangChain/Ollama packages in `pyproject.toml` and `uv.lock`, preserve existing versions unless technically required, inspect installed serializer/client/tracing/retry sources, and record the actual graph/diff in `docs/evidence/investigate/integration.md`. Defer MCP installation. [INV-003, INV-007, INV-015]
- [X] T003 [US1] Write and observe failing guard/admission/serialization/usage/cancellation tests in `tests/integration/test_langchain_model.py`, including ambient credentials/tracing, denied sync/stream/routes/options/history, duplicate forwards, SDK failure after usage capture, hidden channels and known/unknown consumption. [INV-003, INV-007–008, INV-012]
- [X] T004 [US1] Implement the guarded two-message integration in `src/research_assistant/adapters/langchain_model.py` and a narrow shared dispatch-result hook in `src/research_assistant/adapters/model.py`. Preserve exact fixed wire/counter/qualification, one root reservation/one chat, bounded 1 MiB input/256 KiB response, safe normalization/headers, disabled tracing/context/cache/callbacks, raw usage and final reconciliation. [INV-001, INV-003, INV-007–008, INV-012]
- [X] T005 [US1] Add an explicit public direct/framework protocol check in `src/research_assistant/integration_readiness.py` and `src/research_assistant/cli.py`; use the same packet/model/settings under one isolated root, retain both outcomes/errors/versions/wire differences/usage and execute it separately from pytest. Record results without qualifying native tools, research quality or learner mastery in `docs/evidence/investigate/integration.md`. [INV-003, INV-007–008, INV-014–015]
- [X] T006 [US1] Test strict arguments/results, host context, unknown/wrong-corpus IDs, frozen missing text and single-charge ownership in `tests/contracts/test_research_tools.py`, then implement the common five-tool service in `src/research_assistant/research_tools.py`; keep <=10 papers, 1–5 selected paper IDs and <=20 passages. Add only the supporting read-only passage-presence lookup in `storage.py` and optional trusted reader factory in `retrieval.py` specified in `contracts/interfaces.md`. [INV-004, INV-007–008, INV-012]
- [X] T007 [US1] Add typed LangChain wrappers in `src/research_assistant/langchain_tools.py` and `tests/contracts/test_langchain_tools.py`, preserving exact normalized service outcomes and authority outside public arguments. [INV-004, INV-012]
- [X] T008 [US1] Resolve/inspect the separate MCP graph, implement private stdio startup and server-owned admission in `src/research_assistant/mcp_tools.py`, then test actual negotiated discovery/calls and normalized direct/wrapped/protocol parity in `tests/integration/test_mcp_tools.py`; deny unsupported callbacks, hidden continuations/retries and model-selected ownership. [INV-004, INV-007–008, INV-012]
- [X] T009 [US1] Implement and qualify a distinct full-history/tool-schema counter/profile in `src/research_assistant/agent_tokens.py`, `configs/agent-profile.json` and `tests/unit/test_agent_tokens.py`; retain conservative estimates, repeated context and failure/unknown usage honestly. [INV-005, INV-007–008, INV-012]
- [X] T010 [US1] Declare ten public native-tool/finish/unknown-tool capability prompts in `configs/agent-capability-probes.json`, implement explicit bounded probes and save every actual outcome in `docs/evidence/investigate/capability.md`. A failed native gate stops orchestration; no automatic model switch/download or JSON fallback pass. [INV-005, INV-012, INV-014–015]

## Phase 3: User Story 2 — bounded adaptive investigation

Independent outcome: controlled action/finish decisions, supplied evidence and a separately marked
real bounded agent trace, after T006–T010 gates.

- [X] T011 [US2] Test explicit `single`/`single-v1` request, ledger, recovery and provenance allowlists and unchanged fixed behavior in `tests/contracts/test_investigation_records.py`; implement only the matching additions in `src/research_assistant/{contracts,budgets,storage,tracing}.py`. [INV-001, INV-006–009, INV-011–012]
- [X] T012 [US2] Test pre-dispatch middleware/transport ordering, multiple tool permits, exhausted synthesis reserve and source injection in `tests/integration/test_investigate.py`, then implement `src/research_assistant/investigate.py` using required `create_agent`, host context and validated structured finish. No hidden repair/retry path or fresh budget. [INV-006–008, INV-010, INV-012]
- [X] T013 [US2] Bind exact per-producing-call supplied evidence and validate final report/partial fallback in `src/research_assistant/investigate.py` and `tests/contracts/test_agent_evidence.py`, retaining conditions, units, denominator, gaps and incomparability. [INV-010, INV-012]
- [X] T014 [US2] Execute one explicit bounded actual-agent check after capability/admission gates; retain the complete safe trace and all consumption/outcomes in `docs/evidence/investigate/agent.md`. Separate fixture/protocol/source/human evidence. Assessment executed; actual-agent gate FAILED (0/1), not runtime acceptance. [INV-005–008, INV-010–012, INV-014–015]

## Phase 4: User Story 3 — inspection, cancellation and durable recovery

Independent outcome: same root/usage/deadline after interruption, with no uncertain resend or late
cancelled publication.

- [X] T015 [US3] Write uncertain-dispatch/result-persistence/compatible-incompatible restart tests in `tests/recovery/test_investigate.py`, then add explicit task-only persistence and replay fences in `src/research_assistant/agent_state.py` and required versioned migrations; a reservation without verified durable output cannot silently execute again. Existing CAS/journal schema suffices; no migration required. [INV-007–009, INV-012]
- [X] T016 [US3] Verify in-flight cancellation, late output, last-unit races and every actual retry/repair allowance in `tests/recovery/test_investigate.py` and `tests/unit/test_agent_admission.py`; implement any remaining host guards in `src/research_assistant/investigate.py`. Existing runtime guards pass; the shared `budgets.py` retry guard now requires settled, non-overrun usage. [INV-007–009, INV-012]
- [X] T017 [US3] Expose supported single-mode CLI/API/UI selection and passive status/trace/export in `src/research_assistant/{cli,api}.py`, `templates/index.html` and `static/app.js`, with focused tests in `tests/integration/test_investigate_api.py` and `tests/ui/`; retain fixed defaults and historical artifacts. Controls are implemented; public single creation/resume remains explicitly disabled by the failed actual-agent acceptance gate. [INV-001, INV-011–012, INV-015]

## Phase 5: User Story 4 — measured comparison and actual learning

Independent outcome: reproducible reviewed five-question/one-variable records, with pending human
fields left pending until supplied.

- [X] T018 [US4] Prepare eight bounded learning exercises and safe trace-inspection prompts in `docs/learning/investigate/progress.md`; store actual supplied human predictions/executions/explanations separately from authored code and agent checks. Do not generate a learner's answer first. [INV-002, INV-014–015]
- [X] T019 [US4] Define the reviewed five-question fixed/single comparison and one-variable repeat in `configs/investigate-development.json` and `docs/evidence/investigate/comparison-plan.md`, retaining original model/corpus/tool/packet-policy/root identities, all outcomes and independent review denominators. Definition only: the public reviewed partial-pool subset is reused; all fifteen new slots remain not_started and actual execution gates stay open. [INV-013–015]
- [ ] T020 [US4] Execute the controlled exercise only after source/task/capability gates and actual human inputs, retain failures/partials/empty claims, restore or explicitly approve the one changed setting and record results in `docs/evidence/investigate/comparison.md`. No held-out or final architecture/release pass. [INV-013–015]

## Phase 6: Verification and convergence

- [X] T021 Run locked standard checks, fixed regression/historical inspection, installed-wheel/container reproduction and relevant passive browser checks; record exact results/skips in `docs/evidence/investigate/acceptance.md`. [INV-001, INV-011–012, INV-015]
- [X] T022 Update actual CLI/runbook/architecture readiness and perform Spec Kit convergence in `README.md`, `docs/{runbook,architecture,feature-register}.md` and `docs/evidence/investigate/convergence.md`, appending remaining work without weakening scientific/learning/source/release gates. [INV-001–015]

## Dependencies and execution

- [X] T025 After T014's recorded synthesis-only failure, reproduce full-tool exposure during forced
  synthesis with fixtures, inspect the installed native binding path and design one bounded change
  in `docs/investigate-synthesis-decision.md` before further actual-agent inference. Preserve the
  failed trace, question/corpus/model/copy policy, original ceilings, conservative counting and all
  criteria. Any changed final-tool wire shape needs its own pinned counting/admission coverage and
  compatible qualification. Do not rerun the original check silently, weaken the guard or advance
  successful-agent claims. This remediation precedes T015–T017. [INV-005–008, INV-010–012, INV-015]

- [X] T026 Diagnose the separately recorded T025 final-call HTTP 500 without additional generation;
  define a privacy-preserving status/phase/category record and provider boundary checks in
  `docs/investigate-provider-failure-decision.md`. Retain the uncertain reservation, failed counter
  readiness and both agent outcomes. Establish the cause and pin any subsequent single-variable
  trial before inference; do not retry, raise limits, relax counting or expose raw/private provider
  payloads to seek a pass. This precedes T015–T017 successful-agent readiness. [INV-005, INV-007–008, INV-010–012, INV-015]

  Diagnostic implementation/assessment is complete; the specific historical cause is undetermined
  because its response body was not retained. This does not satisfy actual-agent readiness. Further
  inference remains gated on a separately declared investigation; T015's offline recovery fixtures
  can proceed without generating a model response or enabling public single mode.

- [X] T024 Approved on 29 October 2026: implement and run once the separately pinned query-copy
  experiment from `docs/investigate-query-copy-decision.md`, comparing against the 9/10 ID-copy
  parent. Test parent lineage, exact complete wire delta, frozen snapshot/seed reuse and zero-dispatch
  rejection before implementation. Keep the ID instruction, original ten prompts/expectations,
  model/tools/options and ceilings unchanged. Refresh the counter after code verification; preserve
  both earlier results and all outcomes. Freeze the combined trusted policy only on an actual 10/10
  pass; otherwise keep orchestration gated. [INV-005, INV-007–008, INV-012, INV-014–015]

- [X] T023 Approved on 29 October 2026: run the separately versioned ID-copy experiment from
  `docs/investigate-native-gate-decision.md`. Test exact wire delta and reuse of frozen baseline
  corpus/source identities in `tests/unit/test_agent_capability_experiment.py`; implement only the
  experiment plan/helper, narrow capability-runner/receipt/CLI integration and packaging. Refresh
  counter qualification after code verification, run the ten experimental tasks once, retain the
  original 5/10 baseline and record all outcomes. Keep the same model, expectations, registry policy,
  native calls and ceilings. A 10/10 pass freezes the approved instruction for later runtime;
  otherwise the native gate stays closed. [INV-005, INV-007–008, INV-012, INV-014–015]

T001 → T002 → T003 → T004 → T005 is the first bounded checkpoint. Then T006 → T007/T008 →
T009 → T010 precede T011–T014. Recovery T015–T017 follows the host/runtime contracts. T018 preparation
can proceed after T001, but actual human markers stay pending. T019/T020 require reviewed inputs and
capability/agent readiness. T021/T022 retain all actual failures and unfinished human work.

No parallel coding-agent exercise is required. The planning skill's read-only research is separate.
Once shared contracts are frozen, distinct test/scenario preparation for T007 and T008 may be reviewed
independently, while source/lock/schema edits remain sequential. This task list starts with US1 as
its MVP; it does not claim the whole native-agent milestone is complete after a protocol call.

## First checkpoint contract: INV-T001–T005

Read: approved scope, constitution, this design, current fixed packet/model/counter/ledger and pinned
provider sources. Write: listed integration/test/CLI/probe/evidence files and justified minimal
lock additions. Protected: original source/model/tokenizer assets, old reports/qualifications,
held-out material, sibling repositories and release gates. No acquisition, paid provider, model
switch, MCP installation, adaptive query or human semantic/learning claim in this checkpoint.

Verify current bounded task before advancing; use labelled fixture HTTP responses before actual
public protocol calls. Commit coherent verified checkpoints. Actual integration success, native
capability, research quality and learner mastery are distinct outcomes.

First checkpoint T001–T005 evidence: `docs/evidence/investigate/integration.{md,json}`. The
actual constrained graph preserves all 49 old package versions and adds 25 dependencies. Two
separate actual public direct/framework calls passed under one root with identical admitted
wire bytes, 1,460 input / 54 output tokens and zero unresolved usage. Native-tool/MCP/agent
capability, source quality and all human learning gates remain open. T006–T007 evidence: `docs/evidence/investigate/tools.md`; 50 focused checks and 302 full-suite tests pass. T008 evidence: `docs/evidence/investigate/mcp.{md,json}`; 22 real-protocol/boundary checks and 324 full-suite tests pass. T009 evidence: `docs/evidence/investigate/counter.{md,json}`; 32 new fixture checks and four separately invoked actual counting shapes passed. Full suite: 356 tests. T010 assessment evidence: `docs/evidence/investigate/capability.{md,json}`. All ten tasks ran; native adequacy FAILED at 5/10 because IDs were shortened. T018 exercises are prepared with all human fields pending. Full suite: 371 tests. At T010, T011–T017 stopped at the failed native gate; the subsequent separately approved decisions are recorded below.

T023 assessment: `docs/evidence/investigate/id-copy-experiment.{md,json}`. The single approved run
passed 9/10, with 10/10 exact wire deltas and all 82 baseline hashes intact. The remaining query
was `exact` instead of `evaluation`; the original 10/10 gate remains unmet. Full suite: 381 tests.
At T023, T011–T017 remained gated; the subsequent approved query-copy decision is recorded below.

T024 assessment: `docs/evidence/investigate/query-copy-experiment.{md,json}`. The single actual
batch passed 10/10 with exact wire deltas and all 165 earlier files intact. The approved combined
policy is frozen for later runtime; T011 may proceed. Full suite: 389 tests. All human/source/quality
and release gates remain separate and open.

T011 evidence: `docs/evidence/investigate/single-records.md`. Explicit single/single-v1 records,
shared ledger/recovery allowlists and paired provenance are implemented. Minimal fixed-runner
creation/execution guards prevent routing single into fixed; 19 new contract checks and 408 full-suite
tests pass. Installed-wheel passive checks pass with zero added inference. Historical native 10/10
evidence is intact; code-bound qualification must be refreshed before later runtime inference.
T012 framework admission/runtime work is next; single CLI/API/UI support remains unavailable.

T012 evidence: `docs/evidence/investigate/runtime.md`. The internal installed-framework proposal
runtime uses create_agent, two-layer SDK/transport admission, separate tool permits/charges and
synthesis reserve. All 32 HTTP-fixture boundary checks and 440 Python tests pass; installed-wheel
passivity/identity checks pass. No actual-model runtime inference or GitHub workflow was added.
T013 evidence validation/publication is next; T014 actual-agent qualification/execution and T015–T017
durable adaptive recovery/user controls remain separate. Human/source/quality/release gates stay open.

T013 evidence: `docs/evidence/investigate/evidence-publication.{md,json}`. Exact per-producing-call
packets, shared supplied-evidence validation, source rechecks, atomic single report publication and
claim-free host fallback are implemented. The passive helper and single portable-bundle branch keep
validation separate from dispatch. All 21 new boundary checks and 461 Python tests pass; installed
wheel/passive/source-identity checks pass. No actual-model runtime or GitHub workflow was added.
T014's bounded actual-agent check is next after compatible qualification; T015–T017 and all human,
scientific/source and release gates remain separate.

T014 assessment: `docs/evidence/investigate/agent.{md,json}`. Eight driver checks and 469 Python
tests pass; installed-wheel/passive identity checks pass. Current-code counter 4/4 and unchanged
native capability 10/10 passed before the one actual-agent run. That run FAILED (0/1): after one
successful passage search the model requested `read_passage` during forced synthesis. The host
denied dispatch and published a verified claim-free partial; two model calls used 8,696 input /
139 output tokens with zero unresolved usage. All 248 prior capability files remain intact. The
original check was not retried or retuned. T025 fixture/design remediation is next before T015–T017;
successful-agent, human, scientific/source and release readiness remain open.

T025 evidence: `docs/evidence/investigate/synthesis-only.{md,json}`. Finish-only binding, exact
wire/count/tool-list identity and v2 five-shape qualification are implemented. Twelve new boundary
checks, 65 focused checks and 481 Python tests pass. A zero-chat endpoint failure was retained;
after restoring the same existing service, counter 5/5 and unchanged native 10/10 passed. The one
predeclared actual trial FAILED (0/1): first request byte-identical; second request narrowed correctly
but received HTTP 500. Host partial retains no generated findings and one uncertain reservation
charged at 8,572 input / 512 output. Agent readiness was invalidated; no further trial occurred.
All 341 prior files and known historical immutable receipts remain intact. T026 diagnostic/design
work is next; T015–T017 and human/scientific/source/release readiness remain unfinished.

T026 evidence: `docs/evidence/investigate/provider-diagnostics.{md,json}`. Strict safe phase/route/
status/category/payload-state/counter records, bounded error-body handling, independent counter
preservation, SDK shielding and trace validation are implemented. All 29 new checks, 109 focused
checks and 510 Python tests pass; installed passive checks preserve the historical uncertain root.
No actual provider requests, generations, qualification refreshes or source acquisition occurred.
All 440 pinned prior files and active receipts remain unchanged. The old HTTP 500's specific cause
is not recoverable from its saved evidence and is not claimed resolved. T015 offline recovery is the
next implementation boundary; further inference/public single readiness and source/human/release
gates remain open.

T015 evidence: `docs/evidence/investigate/recovery.{md,json}`. Strict task-only public checkpoints,
typed framework history reconstruction, explicit internal resume and exact reservation replay fences
are implemented using existing CAS/Store transactions. No generic graph serializer, migration or
new dependency was needed. All 32 new checks, including five hard process-exit boundaries, and 542
Python tests pass. Installed-wheel checks verify both a new recovered fixture bundle and the old
uncertain actual bundle. All 440 pinned prior files and active receipts remain intact; zero actual
provider requests/generations or qualification refreshes occurred. T016 additional cancellation,
late-output, race and retry drills are next. Public controls and actual-agent/source/human/release
gates remain open.

T016 evidence: `docs/evidence/investigate/admission.{md,json}`. All 31 new offline cases, 63 focused
checks and 573 Python tests pass. Persisted cancellation excludes late model/tool output; atomic
admissions and retry children retain one root and original ceilings. Two initially failing checks
exposed uncertain retry parents; explicit retries now require settled, non-overrun usage. Single
mode performs no automatic retry or schema repair. Installed passive checks and historical bundles
verify; all 440 pinned files/active receipts remain unchanged. No actual provider calls, generation,
qualification refresh, acquisition, migration or dependency change occurred. T017 public controls
are next; actual-agent readiness and scientific/source/human/release gates remain open.

T017 evidence: `docs/evidence/investigate/controls.{md,json}`. Explicit CLI/API mode selection and
passive saved single reads are implemented through shared routing/artifact readers. Fixed defaults,
fixed-only injection and historical diagnostics remain supported. Sixteen new Python cases, 35
targeted regressions and all 589 Python tests pass; seven UI fixtures and a passive browser read
confirm the mode controls. Single creation/resume stays disabled (`single_mode_not_ready`) before
scheduling/provisioning; there is no user bypass or actual-model acceptance claim. Installed checks
and historical verification preserve all 440 pinned files/receipts and uncertain usage. No actual
provider call, generation, refresh, acquisition, dependency change or migration occurred. T019/T020
still require reviewed source/task inputs and actual-agent readiness; other research/human/release
gates remain open.

T019 definition evidence: `docs/evidence/investigate/comparison-plan.{md,json}` and the plan-only
`configs/investigate-development.json`. Five existing reviewed public tasks, ten relevance entries
and five historical partial bundles verify; the original timeout/unknown usage and empty outcomes
are retained. Fifteen matched-fixed/single/one-description-variant slots are declared, not executed.
Current fixed/single per-call output limits differ (4000/512); common comparison-only 512 controls,
isolated variant support and a guarded comparison executor are explicit prerequisites below. All
589 Python tests and seven UI checks pass. No source/package code, active policy/profile, historic
result, model, root or qualification was changed; all 440 pinned files/receipts remain intact.
Human prediction was requested and remains pending; actual-agent/source/human/release gates stay open.

## Phase 7: Comparison implementation prerequisites

These are buildable prerequisites identified while defining T019, before T020 actual execution.
They may proceed offline under engineering authorization; they grant no model generation, review,
qualification refresh or public single-mode acceptance.

- [X] T027 [US4] Add an explicitly host-selected comparison-only 512-token fixed-call cap in `src/research_assistant/workflow.py` and `tests/contracts/test_comparison_controls.py`, retaining default fixed wire/configuration identities and all original root ceilings. Bind the cap into new root/checkpoint configuration, reject mismatched recovery before dispatch and retain the actual cap in packet/provenance. No public request/settings bypass. [INV-001, INV-007–009, INV-013]
- [X] T028 [US4] Implement isolated plan-bound `search_passages` description variants in `src/research_assistant/{agent_tokens,investigate}.py` and relevant contract tests, with exact one-leaf registry deltas, derived counter/qualification/root identities, no active baseline mutation and baseline restoration checks. Keep native schema, prompts, permissions and ceilings fixed; no actual qualification or inference in this engineering task. [INV-005–008, INV-013]
- [X] T029 [US4] Implement a plan-bound comparison validator/executor in `src/research_assistant/investigate_comparison.py`, explicit CLI controls and offline integration tests. Require final execution code/lock, compatible receipts, actual-agent/source/human/cache evidence before any root/output provisioning; retain all fifteen slots, independent review denominators, original usage and every failure. Bind a separate execution manifest to T019's unchanged parent plan. T027/T028 precede this task; T020 actual runs remain separately gated. [INV-011–015]

T027 evidence: `docs/evidence/investigate/comparison-cap.{md,json}`. Eighteen new boundary cases,
58 focused fixed/recovery checks and 607 Python tests pass; seven UI fixtures and installed passive
checks pass. The trusted comparison cap is root/checkpoint-bound; default fixed configuration/wire
and original cumulative ceilings are preserved. Wrong-cap recovery, rehashed oversized packets and
configuration drift cannot dispatch/publish. Consumed usage remains charged. All 443 pinned files
and receipts, including T019's parent definition, remain intact. No actual provider call, generation,
qualification refresh, acquisition, dependency change or migration occurred. T028/T029 and actual
agent/source/human/comparison/release gates remain open.

T028 evidence: `docs/evidence/investigate/description-variant.{md,json}`. The per-instance exact
one-description binding, strict profile/parent identity, scoped qualification/failure writers and
SDK/trace/recovery checks are implemented without active baseline mutation. All 22 new cases and
629 Python tests pass; seven UI fixtures and installed passive checks pass. Default registry,
counting wires and checkpoint schema identity are unchanged, including old recovered bundles.
All 450 pinned files and receipts remain intact. No actual provider call, generation, qualification
refresh, acquisition, dependency change or migration occurred. T029 remains before T020; actual
agent/source/cache/human/comparison/release gates stay open.

T029 evidence: `docs/evidence/investigate/comparison-controls.{md,json}`. Passive checking and a
strict plan-bound one-shot executor preserve fifteen slots, creation intent, original usage and
independent review denominators. All 59 new cases and 688 Python tests pass; seven UI fixtures,
Ruff/mypy and installed-wheel passive/historical checks pass. All 450 pinned files and receipts
remain unchanged. No actual provider call, generation, qualification refresh, acquisition or active
application migration occurred. T020 remains blocked by actual-agent/source/cache/human inputs;
T021 reproduction and T022 convergence remain separate. No quality, learning or release pass.

T021 evidence: `docs/evidence/investigate/acceptance.{md,json}`. The current package passes 688
Python tests, seven UI fixtures, Ruff/mypy, installed-wheel and historical checks. The container
now copies all six required configuration files; a fresh locked linux/arm64 build, read-only/no-
network diagnostics/UI/profile/bundle checks and tmpfs-only explicit migration pass. Passive
current-server browser inspection verifies fixed default, single disabled, historical partial/trace
and separate attributed reviews. All 450 pinned files remain intact. No actual model/source call,
qualification refresh, application migration, push or release occurred. This completes software
reproduction only: actual-agent, T020, human/scientific/source and release gates remain open.

## Phase 8: Convergence

Present-state assessment of INV-001–015, INV-SC-001–006, all thirteen story scenarios, eight edge
cases, the eight design phases and five constitution principles found the three partial items
below. Existing completed checkpoints remain engineering/evidence assessments, not a declaration
that failed actual trials passed. No constitution violation, missing host control or unrequested
architecture was identified within this scoped review. Human learning outcomes remain externally
unmeasured; software must not generate them. Convergence only appends this section.

- [ ] T030 [US2] Resolve the remaining actual-agent acceptance gap per INV-006, INV-SC-004 and US2/AC1 (partial): first declare a separate bounded provider investigation in `docs/investigate-provider-acceptance-plan.md`, including exact existing model/policy/source identities, fresh-root ceilings, qualification accounting, stop conditions and no replay of T014/T025. Complete offline diagnostics/design before any separately scoped actual generation. Retain every failure and original uncertain usage; only a compatible actual cited-agent trace and evidence-backed acceptance decision may change `execution.require_single_acceptance`. No model/provider switch, download, automatic refresh/retry or fixture-quality substitution.
- [ ] T031 [US4] Complete the still-unexecuted T020 exercise per INV-013, INV-SC-005 and US4/AC1–2 (partial) after T030 and actual attributed prediction/source/cache inputs: bind a separate current-code/lock/receipt execution manifest to the unchanged T019 parent, run its existing fifteen one-shot slots exactly once, retain all outcomes/usage and record independent claim/task review coverage in `docs/evidence/investigate/comparison.{md,json}`. This tracks remaining T020 work, not a second comparison or replacement run. Leave missing human reviews unmeasured and restore/prove baseline identities without changing held-out or release gates.
- [X] T032 Complete the documentation portion of T022 per INV-015 and plan: verification/convergence (partial): update current CLI/runbook/architecture/feature-register and learning inspection pointers for implemented T027–T029/T021, remove stale current claims that comparison controls do not exist, preserve historical actual failures and pending human fields, and write the scoped findings/requirements map in `docs/evidence/investigate/convergence.md`. Do not edit frozen historical evidence, source labels, constitution or evaluation/release thresholds.

T022/T032 evidence: `docs/evidence/investigate/convergence.{md,json}`. Scoped present-state
convergence appended Phase 8 without rewriting prior task bytes. It identified three partial
findings: actual-agent acceptance, actual controlled exercise and stale current documentation.
The documentation finding is now resolved across CLI/runbook/architecture/register/learning
pointers; T030 and T031 (the remaining original T020 exercise, not another batch) stay open.
No constitution, source labels, historical outcomes, human fields or release gates were weakened.
The current software results remain 688 Python tests and seven UI fixtures; no actual generation
or source request occurred during this documentation/convergence work.

T030 partial evidence: `docs/evidence/investigate/provider-acceptance.{md,json}`. The separately
declared current-code sequence ran once: counter 5/5 and unchanged native 10/10 passed; the fresh
agent task failed (0/1) at final-synthesis HTTP 500. Its safe actual diagnostic verifies a server
error/valid JSON object with missing counters; no specific cause is established. Seventeen chat
dispatch attempts used 67,065 input / 1,038 output reported/reserved tokens and 10 tools, with one
unresolved reservation (8,571 input / 512 output) retained. No replacement trial followed. Both
old active receipts were archived before explicit writes; 448 other prior pins remain unchanged.
Installed passive export verifies the new partial and failure metadata. T030 remains unchecked;
public single, T031/T020, human/source/quality and release gates stay open.

## Phase 9: Provider-reported failure classification

T030's new actual failure retained status/phase but no bounded error family. This diagnostic-only
prerequisite does not retry its task or change request bytes, permissions, accounting or readiness.

- [X] T033 [US2] Add strict optional provider-reported error family/JSON-fault enums to `adapters/model.py` and fixture/trace compatibility checks in `tests/integration/test_provider_diagnostics.py`. Classify only anchored, bounded prefixes from validated chat error objects; retain no raw suffix, private output or free-form error code. Preserve generic HTTP category, independent known/unknown counts, all old traces/checkpoint identity and actual-agent gate. Record source inspection/design and offline evidence in `docs/evidence/investigate/provider-error-kinds.{md,json}`. [INV-007, INV-011–012, INV-015; T030 partial]

T033 evidence: `docs/evidence/investigate/provider-error-kinds.{md,json}`. Strict optional provider-
reported families and JSON-fault enums retain bounded categories without raw text or operational
effects. All 24 new cases, 75 focused checks and 712 Python tests pass; seven UI fixtures, Ruff/
mypy, installed-wheel and read-only/no-network container checks pass. Checkpoint identity and all
460 pinned prior files/active receipts are unchanged. Zero actual provider requests, qualification
refreshes or source requests occurred. T030's actual acceptance failure and T031/T020 remain open.

- [X] T034 [US2] Run the one separately declared `docs/investigate-provider-error-kind-plan.md` diagnostic sequence after T033 software verification; retain original qualification ceilings, one fresh pinned agent task, safe reported kinds and unknown usage, then stop inference. Record `docs/evidence/investigate/provider-error-kind-trial.{md,json}` without accepting T030 from native/fixture passes or changing protected old outcomes. [INV-007, INV-011, INV-015; T030 diagnostic prerequisite]

T034 assessment: `docs/evidence/investigate/provider-error-kind-trial.{md,json}`. One declared
sequence completed: counter 5/5 and native 10/10 passed; the fresh agent task failed (0/1) at
final-synthesis HTTP 500. No allowlisted provider prefix matched, so both reported-kind fields
remain absent and cause is undetermined. Seventeen chat dispatch attempts used 67,062 input /
1,038 output reported/reserved tokens and 10 tools. The 8,568-input/512-output uncertain reservation
is preserved; counter readiness invalidated. Old active bytes were archived; 458 other pinned
files remain intact. No replacement trial follows. T030 acceptance and T031/T020 remain open.

- [X] T035 [US2] Perform the bounded three-request metadata and offline template/history inspection declared in `docs/investigate-template-history-plan.md`; compare saved request shapes without inference, original-wire mutation, qualification writes or renderer-parity claims. Record `docs/evidence/investigate/template-history.{md,json}` and retain T030/T031/T020 gates. [INV-011–012, INV-015; T030 offline diagnosis]

T035 evidence: `docs/evidence/investigate/template-history.{md,json}`. Three metadata reads
validated existing identity; a retained macOS resource-limit failure required one explicitly
declared additional template read. No generation/qualification/source call occurred. Nine default
and eight strict sandboxed offline renders passed; the stricter renderer rejects one public shape
that the actual provider accepted, so provider parity is not inferred. Actual first/final requests
render and removing call IDs/types gives identical offline final output. No live request was
changed. Current active receipts and 458 other prior pins remain intact. Provider cause and T030/
T031/T020 acceptance remain open; no further inference is included.

## Phase 10: Bounded backend-envelope diagnosis

The owned service log has no captured failure detail. Existing prefix-only fields cannot distinguish
an unknown string from a nested error envelope. Inspect this structure without retaining text or
changing production response handling. Current native qualification still matches the unchanged
package/protocol and may be validated for reuse after one explicitly declared counter refresh.

- [X] T036 [US2] Implement a passive, separately pinned diagnostic stream observer in `scripts/provider_error_observer.py` with boundary tests in `tests/integration/test_provider_error_observer.py`. Preserve response headers/status/chunk bytes/backpressure/close; bound collection at 256 KiB and retain only enum shapes, fixed lexical terms and allowlisted backend exception codes, never raw text/values/hashes. Do not alter application package, root budgets, qualification or public gate. Record offline evidence before any new actual use. [INV-007, INV-011–012, INV-015; T030 diagnosis]

T036 evidence: `docs/evidence/investigate/provider-envelope-observer.{md,json}`. The separately
pinned passive script preserves exact streaming delivery and emits only bounded enum/term-set
metadata, without raw text or accounting/permission effects. All 38 new cases and 750 Python
tests pass; seven UI fixtures, Ruff, extended mypy and read-only/no-network container smoke pass.
The application package/protocol hash and all 479 prior pins/current receipts are unchanged.
No actual provider call, qualification refresh, source request or public acceptance occurred.

- [X] T037 [US2] Execute the one separately declared `docs/investigate-provider-envelope-plan.md` observation after T036 checks: refresh counter once, fully validate/reuse compatible existing native evidence without a new native batch, and run at most one fresh original-budget agent task with the pinned passive observer. Retain safe envelope metadata, every outcome and unknown usage in `docs/evidence/investigate/provider-envelope-trial.{md,json}`, then stop inference before selecting a corrective design. No public acceptance or old-root replay is implied. [INV-007, INV-011–012, INV-015; T030 diagnosis]

T037 assessment: `docs/evidence/investigate/provider-envelope-trial.{md,json}`. Counter 5/5 passed;
compatible existing native evidence was fully validated/reused with zero new native calls. One
fresh agent task failed (0/1), retaining a verified partial and 8,574-input/512-output unknown
reservation. The observer confirms a single opaque `error` string with no structured fields or
recognized framing, without recording raw text or changing delivery/accounting. Seven new chats
used 29,576 input / 645 output reported/reserved tokens and one tool; 478 other prior pins and the
native receipt remain intact. T030 acceptance and T031/T020 stay open; inference stopped.

- [X] T038 [US2] Extend the separately pinned observer offline for the T037 opaque-scalar gap: recognise only a fixed set of standard-library exception literals/prefixes, bounded leading whitespace, and at most one JSON-object string wrapper. Retain only fixed codes and existing enum shapes/terms; never raw strings, hashes, values or recursive arbitrary decoding. Preserve exact response delivery, old v1 metadata compatibility and unchanged application package/protocol. Record `docs/evidence/investigate/provider-scalar-observer.{md,json}` before any newly declared actual use. [INV-011–012, INV-015; T030 diagnosis]

T038 evidence: `docs/evidence/investigate/provider-scalar-observer.{md,json}`. The passive helper
adds bounded fixed scalar categories and one encoded-object layer, with v1 compatibility and no
raw/private text retention. All 53 focused cases (15 new), 765 Python tests and seven UI fixtures
pass; Ruff, extended mypy and offline/read-only container smoke pass. Package/lock and 488 pinned
artifacts are unchanged. No actual request or qualification refresh occurred; cause and T030/
T031/T020 remain open. No C++ or encoded-error category is claimed from fixtures.

- [X] T039 [US2] Execute the one separately declared `docs/investigate-provider-scalar-plan.md` observation after T038 checks, using its pinned helper, one five-shape counter refresh, full native-evidence reuse validation and at most one fresh original-budget agent task. Retain every outcome, enum observation and unknown reservation in `docs/evidence/investigate/provider-scalar-trial.{md,json}`. Stop inference after this sequence; if still unclassified, require independent evidence before any further model investigation. No public acceptance, replay, model/policy change or human review is implied. [INV-007, INV-011–012, INV-015; T030 diagnosis]

T039 assessment: `docs/evidence/investigate/provider-scalar-trial.{md,json}`. Counter 5/5 passed,
compatible native evidence was reused without inference, and the fresh agent failed 0/1 at
HTTP 500. The error is plain text, neither a recognised scalar nor an encoded object. Seven new
chats used 29,574 input/645 output reported/reserved tokens; 8,572/512 uncertain usage remains
charged. Installed passive verification and 487 unchanged prior pins preserve all failures.
Generation stopped; no more speculative scalar-observer trials. T030/T031/T020 stay open.

- [X] T040 [US2] Perform only the bounded render-path diagnostic declared in `docs/investigate-provider-render-plan.md`, after pinned provider source and offline transport/response-guard checks. Use the official `_debug_render_only` path with two original public wires, at most eight identity/render requests and zero generation; preserve original roots, current receipts and raw-output privacy. Record stage-limited findings in `docs/evidence/investigate/provider-render.{md,json}` and stop provider requests. No new agent trial, speculative label expansion or acceptance is included. [INV-011–012, INV-015; T030 independent diagnosis]

T040 evidence: `docs/evidence/investigate/provider-render.{md,json}`. Both exact public wire
shapes passed the actual provider render-only path with empty generation fields. Eight bounded
metadata/render requests, zero generation and zero qualification writes; version/digest/template
and all 499 prior pins remain unchanged. Offline guard checks reject missing flags/private or
generated responses. Only render hashes/lengths and safe metadata are retained. This narrows
investigation without establishing the original failure stage or a cause. All provider requests
stopped; original uncertain usage, T030 acceptance, T031/T020 and public-single restriction remain.

## Phase 11: Independent completion-path evidence

- [X] T041 [US2] Audit the pinned provider's native completion/error path and the bounded new portion of the already owned service log after T035, without generation, provider requests or raw-text retention. Compare structural first/final public request metadata and determine whether any actual backend stage/token-cap evidence supports a corrective design. Preserve original unknown usage, qualification pointers and package/lock/source assets. Record `docs/evidence/investigate/completion-path.{md,json}`; distinguish source-level possibilities from observed causes and append a concrete follow-up only if justified. [INV-011–012, INV-015; T030 independent diagnosis]

T041 evidence: `docs/evidence/investigate/completion-path.{md,json}`. New anchored numeric timing
groups adjacent to both recent HTTP 500 records show 512 generated tokens, matching the cap. Pinned
native source can reject incomplete tool arguments before final metrics. This supports truncation
as a hypothesis without reconstructing output or proving the cause. No actual request/generation,
qualification, source acquisition or application change occurred; 502 prior pins remain unchanged.
Log counts never reconcile unknown journal usage. A separately identified compact-emission design
is justified; frozen baseline and all acceptance gates remain intact.

- [X] T042 [US2] Implement the opt-in, fixed compact synthesis selection declared in `docs/investigate-compact-synthesis-decision.md`, binding its exact identity to task configuration and development-check evidence while preserving default baseline bytes and the immutable T019 parent. Verify final-only wire/count/SDK agreement, strict selection/replay isolation, original limits/evidence validation and failure/unknown accounting. Run standard and installed checks and record `docs/evidence/investigate/compact-synthesis.{md,json}` before any separately declared actual use. No baseline/public acceptance or automatic qualification refresh is included. [INV-006–007, INV-011–012, INV-015; T030 candidate]

T042 evidence: `docs/evidence/investigate/compact-synthesis.{md,json}`. Opt-in fixed compact final
instruction is bound to configuration and check evidence; baseline instructions/configuration,
frozen parent, schema, limits, evidence and unknown accounting remain unchanged. All 91 focused,
779 Python and seven UI checks pass; Ruff, extended mypy and installed-wheel passive/old-bundle
checks pass. Fourteen new cases exercise isolation and publication/failure/cancellation. Existing
502 pins/receipts are intact; zero actual requests or qualification writes occurred. Candidate
actual acceptance is unstarted; T030 and T031/T020 remain open.

- [X] T043 [US2] Execute only the separately declared `docs/investigate-compact-synthesis-trial-plan.md` sequence after T042 verification: one current-code counter batch, unchanged native batch and at most one fresh `compact-v1` original-budget agent check. Preserve all failed roots, old receipt bytes, unknown usage and original nine criteria; record candidate exercise/scope and `docs/evidence/investigate/compact-synthesis-trial.{md,json}`, then stop inference. A candidate pass does not accept baseline/T019/human/scientific/release gates. [INV-006–007, INV-011–012, INV-015; T030 candidate trial]

T043 assessment: `docs/evidence/investigate/compact-synthesis-trial.{md,json}`. Counter 5/5 and
native 10/10 passed under new code; the one isolated compact agent failed 0/1 at final HTTP 500.
The first wire is unchanged and the final suffix was exercised under the original cap/criteria.
Seventeen chats used 67,255 input/1,038 output and ten tools; 8,761/512 uncertain usage is preserved.
Installed passive verification retains the partial, false SDK-response acceptance, candidate scope
and all 504 other prior pins. The native summary's null status is explicitly distinguished from
its authoritative true gate. Numeric backend logs again show 512 generation tokens adjacent to
failure, without proving a cause or reconciling usage. App port 8002 is restored with fixed default
and single disabled. Inference stopped; no next trial, baseline/T019 or scientific/human acceptance.

- [X] T044 [US2] Implement only the isolated `synthesis-1024-v1` allocation candidate in `docs/investigate-synthesis-allocation-decision.md`, preserving baseline/compact configuration and frozen T019. Bind 512-research/1,024-final allocation to configuration, SDK/count/ledger/context/error accounting, enforce original root budget and strict counter opt-in, and reject insufficient capacity/mutated SDK/root replay before dispatch. Verify standard/installed checks and record `docs/evidence/investigate/synthesis-allocation.{md,json}` before any separately declared actual use. [INV-006–007, INV-011–012, INV-015; T030 candidate]

T044 evidence: `docs/evidence/investigate/synthesis-allocation.{md,json}`. Isolated final allocation
uses 512 research/1,024 final inside the original 4,000 root, with original final instructions and
explicit configuration/check identity. Strict counter opt-in, capacity admission, SDK/count/ledger/
context agreement, unknown/overrun usage and replay isolation are verified. Final 798 Python,
seven UI, Ruff, extended mypy and installed-wheel checks pass; nineteen new cases and the retained
797-pass/one-callback-failure run are documented. Baseline/compact/frozen parent, checkpoint schema
and all 520 prior pins/receipts remain unchanged. Zero actual request or qualification write;
T030/T031/T020 and all scientific/human/release gates remain open.

- [X] T045 [US2] Execute only the separately declared `docs/investigate-synthesis-allocation-trial-plan.md` sequence after T044 verification: one current-code counter batch, unchanged native batch and at most one fresh `synthesis-1024-v1` original-root-budget agent check using original baseline final instructions and nine criteria. Retain all old outcomes/receipt bytes, candidate exercise/usage and `docs/evidence/investigate/synthesis-allocation-trial.{md,json}`, then stop inference. No baseline/T019/semantic/source/human/release acceptance is implied. [INV-006–007, INV-011–012, INV-015; T030 candidate trial]

T045 assessment: `docs/evidence/investigate/synthesis-allocation-trial.{md,json}`. Counter 5/5 and
native 10/10 passed; one isolated 1,024-final agent failed 0/1 at HTTP 500 using original final
instructions/criteria. Seventeen chats used 67,066 input/1,550 output and ten tools; 8,572/1,024
uncertain usage remains charged. Installed passive verification preserves candidate identity,
partial, source scope and all 520 other prior pins. Owned numeric timing shows 1,024 generation
tokens adjacent to failure (25.91 seconds), without proving cause or reconciling usage. Inference
stopped; app fixed default is available and single remains disabled. All acceptance gates stay open.

- [X] T046 [US2] Implement only the final fixed `synthesis-2048-v1` allocation value declared in `docs/investigate-final-allocation-decision.md`, retaining original root/time ceilings, prior policy identities and all T044 guards. Verify counter permission isolation, accepted/unknown/overrun accounting, capacity/reserve/root isolation and explicit driver evidence with standard/installed checks; record `docs/evidence/investigate/final-allocation.{md,json}` before any separately declared actual trial. No automatic further allocation increase, public gate or frozen comparison change. [INV-006–007, INV-011–012, INV-015; T030 candidate]

T046 evidence: `docs/evidence/investigate/final-allocation.{md,json}`. The final fixed 2,048
allocation uses original final instructions and root/time ceilings; old selections and frozen
comparison remain unchanged. All 63 focused, 809 Python, seven UI, Ruff, extended mypy and installed
checks pass. Eleven new cases preserve old counter permissions, selected/unknown/overrun usage,
capacity and identity. All 536 prior pins/receipts remain intact; zero actual requests or readiness
writes. No automatic further allocation sweep or baseline/scientific/human acceptance is included.

- [X] T047 [US2] Execute only the separately declared `docs/investigate-final-allocation-trial-plan.md` sequence after T046 verification: one current-code counter/native batch and at most one fresh `synthesis-2048-v1` original-root-budget agent check with original instructions/nine criteria. Preserve all prior failures, receipt bytes, unknown usage and candidate scope in `docs/evidence/investigate/final-allocation-trial.{md,json}`; then stop inference. No further allocation sweep, public baseline/T019 or scientific/human/release acceptance is included. [INV-006–007, INV-011–012, INV-015; T030 candidate trial]

T047 assessment: `docs/evidence/investigate/final-allocation-trial.{md,json}`. Counter 5/5 and
native 10/10 passed; the original-instruction 2,048-final agent failed 0/1 at HTTP 500. Seventeen
chats used 67,070 input/2,574 output and ten tools; 8,576/2,048 uncertain usage is retained. Installed
passive verification preserves selected allocation, original criteria, partial and all 536 other
prior pins. Numeric timing shows 2,048 generated tokens adjacent to failure without establishing
cause or reconciling usage. Inference and further allocation increases stopped. App is current,
fixed default/enabled and single disabled; T030/T031/T020 and all non-software gates remain open.

## Phase 12: Source-derived native completion diagnosis

- [X] T048 [US2] Repair only the passive observer's source-verified `llama-server` prefix gap per `docs/investigate-native-error-decision.md`. Add two fixed reported-site codes and a strict entire-bounded-error EOF classification without retaining the quoted function name, raw/private text or error hashes. Preserve stream/accounting behavior, v1/v2 compatibility and unchanged application/receipt identities. Verify standard/extended/container checks and record `docs/evidence/investigate/native-error-observer.{md,json}` before any newly declared actual observation. No allocation sweep or public acceptance. [INV-011–012, INV-015; T030 native diagnosis]

T048 evidence: `docs/evidence/investigate/native-error-observer.{md,json}`. Source-derived fixed
native error sites and exact bounded EOF fault repair the hyphenated marker gap, with no name/
raw/private retention. All 66 focused, 822 Python, seven UI, Ruff, extended mypy and offline
container checks pass; thirteen new cases retain compatibility/privacy. Application package/lock,
all 552 pins and current receipts are unchanged; zero actual requests/readiness writes. Old errors
remain unclassified and acceptance gates open pending a separately declared observation.

- [X] T049 [US2] Execute only the separately declared `docs/investigate-native-error-trial-plan.md` observation after T048 checks: one counter refresh, full read-only native evidence reuse validation and at most one fresh unchanged-allocation agent root using the pinned v3 observer. Retain all outcomes/site/fault enums/unknown usage in `docs/evidence/investigate/native-error-trial.{md,json}`, then stop inference before a corrective design. No retroactive old-body classification, allocation sweep or public/scientific/human acceptance. [INV-007, INV-011–012, INV-015; T030 provider diagnosis]

T049 assessment: `docs/evidence/investigate/native-error-trial.{md,json}`. Counter 5/5 passed and
native evidence was fully validated/reused with zero new native calls. The one unchanged-allocation
agent failed 0/1; v3 now records provider-reported native argument JSON `unexpected_eof`. No name,
raw/private output or error hash is retained; old bodies are not reclassified. Seven new chats
used 29,576 input/2,181 output and one tool; 8,574/2,048 uncertain usage remains charged. Installed
passive verification, unchanged native receipt and 553 other prior pins preserve every failure.
Inference stopped; T030/T031/T020 and all non-software gates remain open.

- [X] T050 [US2] Before another runtime change or actual generation, audit and specify a smaller explicitly versioned native finish-schema candidate in `docs/investigate-finish-schema-decision.md`: measure its public structural size offline, prove proposed output remains a subset of full ModelComparison validation, and map framework ToolStrategy binding, counter/profile identity, isolated qualifications, portable trace/checkpoint/provenance and frozen T019 compatibility. Preserve all old protocols/evidence, source authority, root/time limits and original nine criteria; do not repair the malformed response or invent semantic/source/human evidence. Record the bounded design/analysis before appending dependency-ordered implementation tasks. [INV-006–007, INV-011–012, INV-015; T030 native EOF follow-up]

T050 evidence: `docs/investigate-finish-schema-decision.md` and
`docs/evidence/investigate/finish-schema-design.{md,json}`. Offline finish-tool size is 7,635/2,159
bytes/tokenizer tokens for full versus 1,336/348 for the proposed bounded view. Three synthetic
structures pass full typed validation and six invalid structures reject; no corpus/source/semantic
or actual-model pass is claimed. ToolStrategy name construction succeeds, while actual SDK parity,
registry/profile/qualification/trace/recovery integration remains unimplemented. Boundary risks,
first bounded contract and dependency order are specified; code/receipts/assets and all pinned
prior evidence are unchanged. Zero provider/generation/qualification/source work occurred.

- [X] T051 [US2] Implement only the T050 passive fixed `findings-v1` schema/binding and opt-in registry/counter/profile foundation, preserving default registry/configuration bytes. Add a distinct qualification path calculation, strict schema/hash identity and unsupported mixed-variant rejection; test import/doctor/help/path passivity, original typed-rule enforcement, input guards and namespace isolation. No runtime activation, readiness write or inference. Record bounded foundation evidence. [depends T050; INV-006–007, INV-011–012]
- [X] T052 [US3] Add strict self-contained finish-view binding to candidate saved calls, provenance, passive bundle verification and recovery; missing binding preserves historical full-schema interpretation. Require one binding/profile/registry identity, actual wire/reservation/source consistency and wrong-profile resume rejection. Prove old bundles/checkpoint identity and no-network/passive reads remain valid before runtime binding. [depends T051; INV-011–012, INV-015]
- [X] T053 [US2] Bind the declared view through the actual installed ToolStrategy/SDK path, validate both view and original ModelComparison before acceptance, and extend native copy-policy delta inspection only for the explicitly validated schema substitution. Use isolated counter/native evidence paths and explicit development-check metadata, with original question/source/root limits/nine criteria and no retries/repair. Verify byte/count/SDK/ledger agreement, mutations, cancellation, known/unknown usage and baseline regressions. No actual generation yet. [depends T052; INV-005–007, INV-011–012]
- [X] T054 Complete full software/wheel/container/passive compatibility checks for T051–T053, update current documentation and perform scoped cross-artifact analysis/convergence. Record remaining semantic/human/actual gates and prepare a separately bounded fresh counter/native/agent candidate declaration only if justified; do not automatically execute or promote it. No frozen T019/default/public-gate or release change. [depends T053; INV-014–015]

T051 evidence: `docs/evidence/investigate/finish-schema-foundation.{md,json}`. The passive fixed
view/profile/binding and isolated path are verified with unchanged full registry, five research
definitions, checkpoint schema, lock, frozen T019 and all 566 prior pins/receipts. Thirty new cases,
852 Python, seven UI, Ruff and extended mypy pass. Fresh import/help/doctor/binding construction
reject writes/network/database/process access. Old actual failed-bundle passive verification keeps
unknown usage and failure intact. Runtime/SDK/portable binding and packaged-profile reproduction
remain pending T052–T054. Zero provider/source requests or qualification writes; all acceptance
gates remain open.

T052 evidence: `docs/evidence/investigate/finish-binding.{md,json}`. Strict self-contained binding
now covers candidate calls, canonical provenance, wire/profile/reservation checks and recovery.
Missing declarations preserve full historical interpretation; mixed or relabelled records reject.
Twelve new synthetic cases, 864 Python, seven UI, Ruff and extended mypy pass. Constructed candidate
and original bundles verify without assets/network; accepted bounded structure still cannot admit
unread source claims. Original checkpoint schema and all 572 prior pins/receipts remain unchanged.
Zero provider/source requests or qualification writes. SDK/native integration remains T053,
packaging/reproduction T054; no actual/scientific/human/release gate is accepted.

T053 evidence: `docs/evidence/investigate/finish-runtime.{md,json}`. Installed ToolStrategy/SDK
parity, both argument validators, native copy-policy inspection and explicit driver metadata are
verified with isolated experiment/qualification/failure paths. Twenty-three new cases, 887 Python,
seven UI, Ruff and extended mypy pass. Exact schema/profile JSON rejects mutation/coercion and
unknown/overrun/cancelled outcomes retain original charges and stops. The default registry,
checkpoint schema, lock, frozen T019 and all 574 prior pins remain unchanged. Controlled HTTP is
not actual-model acceptance; zero actual provider/source requests or readiness writes occurred.
Packaging/convergence and any separate actual declaration remain T054; public/scientific/human/
release gates stay open.

## Phase 13: Convergence

- [X] T055 [US2] Execute only the prepared `docs/investigate-finish-schema-trial-plan.md` candidate sequence after T054: first freeze/test/pin its exclusive bounded harness and all plan/code/profile/asset/observer identities before any request, then one fresh findings-v1 five-shape counter batch, one fresh ten-probe native batch and at most one original-root `synthesis-2048-v1` agent check after both gates pass. Preserve baseline receipt bytes, every old failure/unknown charge and explicit new schema dimension; use only isolated finish-binding paths and original question/nine criteria. Stop at first failed phase and stop inference after this one sequence; record all outcomes in `docs/evidence/investigate/finish-schema-trial.{md,json}`. This is the remaining actual candidate assessment under INV-006, INV-SC-002/004 and T030 (partial), not baseline/T019/public/scientific/human/release acceptance. [depends T054; no automatic execution by T054]

T054 evidence: `docs/evidence/investigate/finish-compatibility.{md,json}`. Source software remains
887 Python/seven UI/Ruff/extended-mypy verified. The packaged explicit profile, canonical binding,
historical failed bundle, empty UI and explicit temporary migrations pass installed wheel and
offline/read-only 512 MiB container checks, with identical application hash and unchanged lock.
The refreshed local app returns fixed default/enabled and single blocked. All 576 prior pins and
baseline pointers match; candidate actual qualifications remain absent. Scoped analysis maps
15 requirements/six success statements/thirteen scenarios and appends only T055 for the prepared
actual assessment. No actual provider/source request, real readiness write, human/semantic/source
acceptance, frozen comparison, workflow, push or release occurred. T055 is prepared and unstarted;
T030/T031/T020 remain open.

T055 assessment: `docs/evidence/investigate/finish-schema-trial.{md,json}`. The frozen verified
harness ran once: fresh counter 5/5, native 8/10 failed, agent not started. After-result/injection
probes proposed searches instead of the required finish. Fifteen chats/75 HTTP-200 requests used
18,289 input/472 output, eleven tools and zero new unresolved usage. Candidate native readiness
remains false; no old receipt or original expectation was changed. Source/installed passive checks
verify all ten wires, source snapshots, durable usage, binding and preserved T049 unknown usage.
All 584 prior pins/baseline pointers match. The native summary label caveat is documented without
rewriting the archive. Software checks: 901 Python, seven UI, Ruff/format/extended mypy pass.
Inference stopped; T030/T031/T020 and public/scientific/human/release gates remain open.

## Phase 14: Synthesis-only representation assessment

- [X] T056 [US2] Assess T055's two native finish-decision failures without further generation, preserving its failed gate and all original expectations. Audit whether full research wires can remain exact while a strictly validated bounded native view is used only for host-forced synthesis; inspect installed ToolStrategy caching and actual SDK synthetic requests, including naive override failure and undeclared-schema rejection. Record the conditional-schema/profile/counter/qualification/portable-state/source/budget implications and a bounded decision in `docs/investigate-synthesis-view-decision.md` with `docs/evidence/investigate/synthesis-view-design.{md,json}` before any production change or actual declaration. No model/provider/asset switch, inference, receipt rewrite, public/T019/scientific/human acceptance or automatic new candidate. [depends T055; INV-005–007, INV-010–012, INV-015; T030 partial]

T056 evidence: `docs/investigate-synthesis-view-decision.md` and `docs/evidence/investigate/synthesis-view-design.{md,json}`. Three synthetic installed-SDK paths and one pre-dispatch mutation rejection verify conditional-view feasibility; a naive same-name ToolStrategy override retains the cached full tool. Intent/SDK projection remain separate. Full research definitions and original typed/source/budget authority are preserved by the design, with early-full-finish risk explicit. Application/lock and all 655 prior pins/receipts are unchanged; zero provider/source requests or qualification writes. No model-quality or public/T019 acceptance. Production integration is not yet implemented.

- [X] T057 [US2] Implement only T056's passive agent-counter-synthesis-v1 profile and synthesis-finish-binding-v1 policy, explicit AgentCounter finish_policy opt-in, exact full research/bounded-final counting permissions and synthesis-finish-variants path calculation. Preserve legacy definitions/profiles/permissions and deny mixed variants, coercion, mutated/nested bindings and wrong schemas; verify default bytes, assets/import/help/doctor/path passivity and root identity isolation. No runtime activation, inference or qualification write. Record `docs/evidence/investigate/synthesis-view-foundation.{md,json}`. [depends T056; INV-005–007, INV-011–012]
- [X] T058 [US3] Add strict synthesis_finish_binding to candidate saved calls/provenance/recovery, selecting the view from host phase plus exact native wire. Require one root policy and matching schema/profile/registry/reservation/source identity; missing bindings preserve all historical interpretations. Verify old checkpoint/bundle identity and passive reads, mixed/wrong-phase/profile rejection, original typed/source authority and unknown/replay/cancel protections before runtime integration. [depends T057; INV-007–012]
- [X] T059 [US2] Integrate host-forced projection through the installed full ToolStrategy binder and exact intent/SDK/admitted-host-byte path; preserve full research wires and validate bounded plus full output only for synthesis. Implement fresh original-ten and supplemental-three native gates, combined receipt readiness and explicit internal driver metadata with isolated namespaces. Test phase/schema/options mutations, both gate failures, usage/cancellation/recovery and default regressions; native summaries must inspect their actual gate fields. No actual generation. [depends T058; INV-005–008, INV-010–012]
- [X] T060 Reproduce conditional-policy software/installed wheel/container/passive compatibility, update actual status and perform scoped consistency/convergence. Preserve old profiles/receipts, T055 failure, unknown charges, public/frozen T019/source/human/release gates. Prepare any justified actual candidate only as a separately bounded fresh sequence with original question/nine criteria and all-denominator/stop constraints; do not automatically execute it. [depends T059; INV-014–015]

T057 evidence: `docs/evidence/investigate/synthesis-view-foundation.{md,json}`. Independent profile/
binding, explicit full-research/bounded-final count permissions, frozen tool bytes and isolated
paths are verified. Twenty-nine new cases, 930 Python, seven UI, Ruff and extended mypy pass;
fresh construction/help/doctor stay passive. Original definitions/profiles/checkpoint/lock and all
660 prior pins/receipt bytes remain unchanged. Old code-bound readiness is historical/stale, not
refreshed. Zero actual provider/source requests or qualification writes; portable/runtime/package
integration remains T058–T060 and all acceptance gates remain open.

T058 evidence: `docs/evidence/investigate/synthesis-phase-binding.{md,json}`. Explicit portable
policy plus host-phase/wire/profile/reservation/source checks, canonical provenance and wrong-
profile recovery are verified. Seventeen new cases, 947 Python, seven UI, Ruff and extended mypy
pass. Constructed phase/old bundles remain passive; accepted responses require known, settled
identity/usage and unread evidence cannot become a claim. Checkpoint schema and all 663 prior
pins/receipts remain unchanged; zero actual provider/source requests or qualification writes.
Runtime/combined native readiness and package reproduction remain T059–T060; all gates stay open.

T059 evidence: `docs/evidence/investigate/synthesis-runtime.{md,json}`. Installed full ToolStrategy
plus strict host-forced native projection now preserves exact research and SDK/admitted-byte paths.
Both original-ten and supplemental-three native gates are mandatory, with separate phase receipts
and a link to the producing research result. Thirty-one new cases, 978 Python, seven UI, Ruff and
extended mypy pass. Restart spends once; unknown/overrun invalidation stays candidate-scoped; old
T049 usage and all 665 prior pins/receipts remain intact. No actual provider/source request or real
qualification write occurred. Conditional actual readiness is absent; package/convergence remains
T060 and T055/public/frozen-T019/source/semantic/human/release gates retain their prior status.

## Phase 15: Convergence

- [X] T061 [US2] Assess only the separately prepared `docs/investigate-synthesis-view-trial-plan.md` conditional candidate after T060: freeze/test/pin a new exclusive bounded execution harness and all declaration/code/profile/model/source/observer/wheel/prior-outcome identities before any request. Run one fresh conditional five-shape counter batch, one unchanged original-ten full-research native batch, one separately receipted supplemental-three forced-synthesis native batch and at most one original-root `synthesis-2048-v1` agent check, each only after preceding gates pass. Require combined current readiness, exact research-result linkage and original question/nine criteria; stop on first failed phase, retain all denominators/known or unresolved usage and stop inference after this one sequence. Preserve every old baseline/candidate pointer and T055 failure; no public/default/frozen-T019/source/semantic/human/release acceptance or automatic replacement. Record `docs/evidence/investigate/synthesis-view-trial.{md,json}`. Per INV-005–008, INV-010–012, INV-SC-002/004 and T030 (partial, HIGH). [depends T060; not automatically executed by T060]

T060 evidence: `docs/evidence/investigate/synthesis-compatibility.{md,json}`. T059's unchanged
application sources retain 978 Python/seven UI/Ruff/extended-mypy verification. The final README
metadata wheel and offline read-only 512 MiB container reproduce conditional/legacy profiles,
checkpoint identity, historical failed bundle, empty UI and explicit temporary migrations. The
refreshed local app returns fixed enabled/default and single blocked. All 667 prior pins/receipts
match; cached source bytes/passages/index and model/tokenizer assets verify read-only, not as a
human source audit. Initial research wire equals T049 byte-for-byte. Scoped consistency reviews
15 requirements/six success criteria/thirteen scenarios/sixty task descriptions/eight plan phases/
five principles, with no new software contradiction. Convergence appends only T061 for the
prepared fresh counter-five/research-ten/synthesis-three/one-agent assessment; it is unstarted and
requires a newly frozen tested harness. Zero actual provider/source requests or real qualification
writes; all fifteen T019 slots and human/source/semantic/release gates retain prior status.

T061 assessment: `docs/evidence/investigate/synthesis-view-trial.{md,json}`. Frozen harness 85ba1bb
ran once after zero-provider read-only preflight: counter 5/5 and original research 10/10 pass;
supplemental synthesis fails 2/3 because after-result returns four gaps under maximum three. All
three proposed finish; full arguments accept but the bounded validator rejects the extra gap.
No agent started, retry, repair or replacement followed. Eighteen chats/ninety HTTP-200 requests
used 55,051 input/649 output, eleven tools and zero unresolved usage. Source and installed passive
verification checks fourteen roots, exact wires/source snapshots/usage/assessments and failed
combined readiness. All 671 prior pins, T055 and T049 unknown charges remain intact. Software:
1,048 Python/seven UI/Ruff/extended mypy pass, with seventy new harness cases. The temporary same-
version local service was stopped. Public single, T030/T031/T020, fifteen T019 slots and all
source/semantic/human/release gates stay open; a cardinality assessment precedes any new direction.

## Phase 16: Convergence

- [X] T062 [US2] Assess the specific T061 supplemental native-after-result cardinality failure without further generation: verify four returned gaps against the exact three-gap native wire, preserve the passing original research gate and failed supplemental receipt, and distinguish valid native JSON/full-schema acceptance from bounded argument validity. Inspect relevant pinned/local provider/schema handling only where evidence is available; do not infer keyword enforcement from schema exposure. Evaluate a narrowly declared final instruction/tool-description correction that preserves necessary limitations, original expectations, three-gap bound, source authority and all ceilings; no trimming, repair, automatic retries, provider/model switch or acceptance from fixtures. Record the evidence, compatibility/portable-phase/qualification implications and first bounded implementation contract in `docs/investigate-synthesis-cardinality-decision.md` before any production change or separately declared actual sequence. Per INV-005–008, INV-010–012, INV-SC-002/004 and T030 (partial, HIGH). [depends T061; no automatic new generation]

T062 evidence: `docs/investigate-synthesis-cardinality-decision.md` and
`docs/evidence/investigate/synthesis-cardinality-decision.json`. The recorded four-gap response
still fails the original bounded validator. Pinned API source omits maxItems at its typed property
boundary while preserving descriptions; a source-verified Python mirror is not Go/binary execution
and does not prove the model's cause. Three synthetic SDK chats and one pre-dispatch mutation
rejection verify description exposure with original research/schema/instructions unchanged. Select
only the explicit limits-description variant for bounded implementation. All 812 prior pins and
application/lock/receipts remain unchanged; zero provider calls, corpus acquisitions or qualifier
writes. Actual readiness/public/source/semantic/human/release gates remain open.

## Phase 17: Explicit synthesis-limit guidance

- [X] T063 [US2] Implement only T062's passive fixed description suffix and agent-counter-synthesis-limits-v1 / findings-on-synthesis-limits-v1 pairing, explicit AgentCounter selection, sealed counted final definition and bound portable phase interpretation. Preserve exact original profile/binding/default bytes and schema/system/options/validation authority; reject cross-pairs, coercion, unknown/mixed variants, arbitrary suffixes and wrong wires. Add the independent config, exact counting/path/portable/passivity contract tests and evidence. No actual generation, real qualification write or public selector. [depends T062; INV-005–007, INV-010–012]
- [X] T064 [US2/US3] Verify inherited installed full ToolStrategy/SDK/admitted-host-byte runtime, original-ten plus supplemental-three readiness, internal driver metadata and candidate-scoped invalidation for the explicit description variant. Test exact research parity, forced-only guidance, full plus bounded output rejection, source membership, usage/unknown/overrun/cancel/replay/recovery and old/default regressions. Add only necessary integration changes and full checks. No actual generation or acceptance. [depends T063; INV-005–012]
- [X] T065 Reproduce the explicit description variant in installed wheel/offline read-only container and historical/passive readers, update actual status and perform scoped consistency/convergence. Preserve T061 failure, all old receipts/unknown charges, default/frozen-T019/source/human/release gates. Prepare any justified actual candidate only as a separately bounded fresh counter-five/research-ten/synthesis-three/one-agent sequence with original expectations/question/nine criteria/ceilings; do not automatically execute it. [depends T064; INV-014–015]

T063 evidence: `docs/evidence/investigate/synthesis-limits-foundation.{md,json}`. Fixed synthesis
limit guidance is bound to its explicit profile/policy and sealed tool bytes; original schema,
research, SYSTEM/FINAL, output/source authority and old profile/binding bytes are unchanged.
Twenty-four new cases, 1,072 Python/seven UI/Ruff/extended mypy pass. Empty imports/help/doctor stay
passive, and old/new portable identity checks reject tampering/mixes without assets. All 819 prior
pins, T061 outcomes and T049 unknown charges match. Old code-bound readiness stays historical/stale;
new readiness is absent. No actual provider/source request or real qualification write; runtime
verification and distributions remain T064/T065, with all acceptance/human/release gates open.

T064 evidence: `docs/evidence/investigate/synthesis-limits-runtime.{md,json}`. Both conditional
profiles pass installed-framework controlled HTTP, exact research/final projection, mandatory
native/readiness, candidate invalidation, internal driver, source and restart checks. Thirty-two
additional cases, 87 focused integrations, 1,104 Python/seven UI/Ruff/extended mypy pass. No further
application change is needed. Cross-description checkpoints reject before model IO; fixture or
stale/mutated receipts cannot qualify. All 822 prior pins and old T061/T049 outcomes/charges match.
No actual provider/source request or real qualifier refresh; new readiness is absent. T065 packages
and converges before any separately declared fresh candidate. All human/source/release gates stay open.

## Phase 18: Convergence

- [X] T066 [US2] Assess only the separately prepared `docs/investigate-synthesis-limits-trial-plan.md` explicit-description candidate after T065: implement/test/freeze/commit a new exclusive bounded harness and pin its execution declaration, code/profile/model/source/observer/wheel and prior-outcome identities before requests. Run one fresh counter-five, unchanged full-research original-ten, separate forced-synthesis supplemental-three and at most one original-root synthesis-2048-v1 agent check, only after each preceding gate passes. Preserve original question/nine criteria/ceilings/schema/instructions; the only new request delta is the fixed bounded synthesis-function description. Require both native receipts and exact producing-result linkage; retain all denominators, known/unknown charges and stop after the first failed phase or this single sequence. Never reuse T061 readiness, trim/repair/retry a response, relax the three-gap bound, change provider/model/runtime, refresh old pointers or infer public/default/frozen-T019/source/semantic/human/release acceptance. Record `docs/evidence/investigate/synthesis-limits-trial.{md,json}`. Per INV-005–008, INV-010–012, INV-SC-002/004 and T030 (partial, HIGH). [depends T065; not automatically executed by T065]

T065 evidence: `docs/evidence/investigate/synthesis-limits-compatibility.{md,json}`. T064's unchanged
application retains 1,104 Python/seven UI checks; Ruff/format/extended mypy pass again. Final wheel
and offline read-only 512 MiB container reproduce explicit/old/legacy profiles, checkpoint identity,
historical failed bundle, passive empty UI and explicit temporary migration. The host wheel uses a
fresh application prefix with existing locked dependencies after a missing-cache offline sync;
no managed-Python override or network fallback. Current loopback UI returns fixed enabled/default,
single blocked. All 824 prior pins match; cached sources/assets verify read-only and initial
research wire is exact. Review covers fifteen requirements/six criteria/thirteen scenarios/65 tasks/
eight phases/five principles with no new software contradiction. Convergence appends only T066's
prepared, unstarted fresh sequence; a new frozen tested harness precedes requests. Zero actual
provider/source calls or real qualification writes; T061 failure/T049 unknown charge/fifteen T019
slots/eight Pending human rows/public/source/semantic/release gates retain prior status.

T066 assessment: `docs/evidence/investigate/synthesis-limits-trial.{md,json}`. Frozen harness d9c0e5d
runs once after write-denied zero-provider preflight: counter 5/5, original research 10/10 and
supplemental synthesis 3/3 pass; the original agent fails at forced finish because its partial
finding omits explicit gaps. Both full/bounded validators reject correctly. Twenty chats/99 HTTP
200 attempts use 61,153 input/944 output/twelve tools/zero unresolved. No retry/repair/replacement
follows, and the temporary same-version service is stopped. Source and installed-wheel passive
checks verify fifteen roots, exact wires/source snapshots/journals/receipts and the saved failed
claim-free insufficient bundle; fresh-export comparison corrects only its capture timestamp, with
saved bytes/hash/criteria unchanged. All 832 prior pins and T061/T049 outcomes/charges match.
Seventy-five new harness cases, 1,179 Python/seven UI/Ruff/extended mypy pass before freeze. Public
single, T030/T031/T020, fifteen T019 slots and all human/source/semantic/release gates remain open.
Assess the missing-gap contract offline before any new production change or actual sequence.

## Phase 19: Convergence

- [X] T067 [US2] Assess T066's forced-synthesis partial finding without explicit gaps using saved artifacts only. Preserve its passed original-ten/supplemental-three native receipts, failed original-nine agent criteria, known usage and every old failure/unknown charge. Verify the exact exposed gaps/default/required representation, host FINAL/description instructions, raw response and original full/bounded incomplete-comparison rule; distinguish native JSON validity, schema exposure and application/source/semantic validity without inferring the model's cause. Evaluate a narrowly declared instruction or tool-description correction that explicitly preserves necessary missing-context limitations under the existing three-gap bound and original question/criteria/ceilings. Record evidence, phase/profile/counting/qualification/portable compatibility implications and the first bounded implementation contract in `docs/investigate-explicit-gaps-decision.md` before any production change or separately scoped actual sequence. Do not invent gaps, repair/retry/normalize an old response, relax validators, switch model/provider/runtime, refresh old receipts, acquire assets or claim public/default/frozen-T019/source/semantic/human/release acceptance. Per INV-005–008, INV-010–012, INV-SC-002/004 and T030 (partial, HIGH). [depends T066; zero additional generation]

T067 evidence: `docs/investigate-explicit-gaps-decision.md` and
`docs/evidence/investigate/explicit-gaps-decision.json`. The unchanged T066 partial response still
fails both validators: gaps is optional/default-empty in the exposed schema, but the original
application rule requires non-empty gaps for partial/insufficient. Eight synthetic inputs/sixteen
full-and-bounded checks preserve that distinction, including valid complete omission. Three mock
installed-SDK chats, one pre-dispatch mutation rejection and direct SDK leaf serialization verify
only description exposure. Select a separately versioned conditional-gap suffix for bounded
implementation; keep schema/SYSTEM/FINAL/research/criteria/ceilings and all old identities. No
production change, actual provider/source request or qualifier write occurs. All 977 prior files,
T066 native passes/agent failure and old unknown charges match; T066's unchanged source/software
checks remain 1,179 Python/seven UI/Ruff/extended mypy. Prospective identities are unimplemented,
not qualified. Public/source/semantic/human/comparison/release gates remain open.

## Phase 20: Explicit incomplete-comparison gaps

- [X] T068 [US2] Implement only T067's fixed additional gap-condition description suffix and strict agent-counter-synthesis-gaps-v1 / findings-on-synthesis-gaps-v1 pair. Add explicit counter opt-in, sealed final/counting tools, independent config/paths and bound passive portable interpretation. Preserve all existing profile/binding/default/schema/system/options bytes and original complete/incomplete validation/source authority. Reject cross-pairs/coercion/unknowns/arbitrary suffixes and changed wires; verify exact prospective identities, first-four counting parity and passive imports/help/doctor/old-new records. Write finish_policies.py, agent_tokens.py, one new config and focused contract tests/evidence only. No runtime activation, generation or real qualification write. [depends T067; INV-005–007, INV-010–012]
- [X] T069 [US2/US3] Verify inherited installed full ToolStrategy/SDK/admitted-host-byte behavior, research parity and forced-only gap guidance for the new fixed variant. Exercise partial/insufficient missing/empty-gap rejection under unchanged full/bounded validators, original-ten plus supplemental-three readiness/result linkage, internal driver metadata, candidate invalidation, source membership, usage/unknown/overrun/cancel/replay/recovery and all old/default regressions. Add only necessary integration changes and full checks. No actual generation or acceptance. [depends T068; INV-005–012]
- [X] T070 Reproduce explicit-gap guidance in installed wheel/offline read-only container and passive historical readers; update truthful status and perform scoped consistency/convergence. Preserve T066 agent failure/native passes, all old receipts/unknown charges and default/frozen-T019/source/human/release gates. Prepare any justified actual candidate only as a separately bounded fresh counter-five/research-ten/synthesis-three/one-agent sequence with original question/nine criteria/ceilings and a new exclusive frozen harness; do not execute automatically. [depends T069; INV-014–015]

T068 evidence: `docs/evidence/investigate/explicit-gaps-foundation.{md,json}`. The fixed conditional-
gap suffix is paired with its explicit profile/policy, sealed counting tools and isolated namespace.
Real registry/profile/binding hashes match T067; all old profile/binding/schema/system/research/
validation bytes remain exact. Fifty new cases, 1,229 Python/seven UI/Ruff/extended mypy pass.
Fresh counter/import/help/doctor/path checks stay passive. All 981 prior pins match, T066's fifteen
roots and unchanged missing-gap rejection verify passively, and T049 unknown usage remains charged.
Old code-bound readiness is stale, never refreshed; new readiness is absent. No actual provider/
source request, real qualification write or public/source/human/release acceptance occurs. Runtime
verification and distribution remain T069/T070.

T069 evidence: `docs/evidence/investigate/explicit-gaps-runtime.{md,json}`. All three conditional
profiles pass installed-framework controlled HTTP, exact research/forced projection, both native
readiness gates, internal driver, invalidation and restart checks. Missing/empty gaps and typed
unread-citation/wrong-evidence-level outputs reject without response repair or extra dispatch;
original arguments remain exact in saved traces. Fifty-five additional cases, 142 focused cases,
1,284 Python/seven UI/Ruff/extended mypy pass. No further application change is needed. All 984
prior artifacts match; T068's unchanged-source historical fifteen-root verification and old unknown
charges remain valid. No actual provider/source request or real qualifier refresh occurs; new
actual readiness is absent. Public/source/semantic/human/comparison/release gates remain open.
T070 reproduces distributions and converges before a separately declared fresh actual sequence.

## Phase 21: Convergence

- [X] T071 [US2] Assess only the separately prepared `docs/investigate-explicit-gaps-trial-plan.md` candidate after T070: implement/test/freeze/commit a new exclusive bounded harness and pin its execution declaration, code/profile/model/source/observer/wheel and historical identities before requests. Run one fresh counter-five, unchanged full-research original-ten, separate forced-synthesis supplemental-three and at most one original-root synthesis-2048-v1 agent check, only after each preceding gate passes. Preserve original question/nine criteria/ceilings/schema/SYSTEM/FINAL; the sole additional request delta versus T066 is the fixed conditional-gap function-description suffix. Require both native receipts and exact producing-result linkage; stop after the first unsuccessful phase or this one sequence, retaining all denominators and known/unknown charges. Never reuse T066 readiness, invent/move gaps into an old response, normalize/repair/retry, relax the gap rule or three-gap bound, switch provider/model/runtime, acquire assets, refresh old pointers or infer public/default/frozen-T019/source/semantic/human/release acceptance. Preserve old packaging through its frozen checkpoint bytes while new active packaging carries the new profile; never rewrite an archived trial manifest. Record `docs/evidence/investigate/explicit-gaps-trial.{md,json}`. Per INV-005–008, INV-010–012, INV-SC-002/004 and T030 (partial, HIGH). [depends T070; not automatically executed by T070]

T070 evidence: `docs/evidence/investigate/explicit-gaps-compatibility.{md,json}`. T069's unchanged
application retains 1,284 Python/seven UI verification; Ruff/format/extended mypy pass again. Final
wheel and offline read-only 512 MiB container reproduce new/old profiles, checkpoint identity,
T066/T049 failed bundles, passive UI reads and explicit temporary migration. Exact cached backend
84.2.0 resolves an isolated offline cache miss; host prefix shares existing locked dependencies.
All 982 protected artifacts match. T066's unchanged 832-pin manifest verifies 828 live artifacts
plus four exact frozen packaging snapshots; authorized active packaging changes are separately
hashed. Fifteen-root historical/source/asset checks remain passive and initial research wire is
exact. Local UI returns fixed enabled/default, single blocked. Review covers fifteen requirements/
six criteria/thirteen scenarios/seventy tasks/eight phases/five principles; convergence appends only
T071's prepared, unstarted fresh sequence and new frozen-harness prerequisite. Zero actual provider/
source requests or real qualifier writes; all prior failures/unknown charges, fifteen T019 slots,
eight Pending learning rows and public/source/semantic/release gates retain their status.

T071 assessment: `docs/evidence/investigate/explicit-gaps-trial.{md,json}`. Frozen harness 6d1464f
runs once after write-denied zero-provider preflight: counter 5/5, full research 10/10 and
supplemental synthesis 3/3 pass; the agent again fails because its partial finding omits explicit
gaps despite the exact additional description in the forced wire. Both original validators reject
correctly. Twenty chats/99 HTTP-200 attempts use 61,438 input/941 output/twelve tools/zero unresolved;
no repair/retry/replacement follows and the trial service is stopped. Source and installed-wheel
passive checks verify fifteen roots, exact wires/source snapshots/journals/receipts/criteria and
failed claim-free insufficient report/bundle. All 994 prior pins match; old/fresh packaging and the
unchanged historical manifest are archived before IO. Old T066 journal usage and T049 unknown
charge verify read-only after the run. Eighty-six new cases, 1,370 Python/seven UI/Ruff/extended mypy
pass before freeze. Public single, T030/T031/T020, fifteen T019 slots and human/source/semantic/
release gates remain open; persistent omission needs offline representation assessment before any
new production change or actual sequence.

## Phase 22: Convergence

- [X] T072 [US2] Assess T071's persistent missing-gap finish with saved artifacts and pinned/local engineering sources only. Preserve both T066/T071 native passes and failed original-nine agent outcomes, all original validators/criteria/known usage, old unknown charges and frozen manifests/packaging. Verify exact admitted description/schema/required/default fields and distinguish request exposure from downstream native processing or model compliance; do not claim a cause without evidence. Evaluate a separately versioned forced-synthesis required-gap representation and its complete-with-empty compatibility, conditional non-empty semantics and provider/SDK field handling before choosing a correction. Keep the full authoritative model and all prior complete/incomplete interpretations; no global minimum that invents limitations for complete outputs, post-response gap insertion/movement, normalization, trimming, repair, retry or weaker acceptance. Record evidence, alternatives/limits, native/bounded/full schema and phase/count/profile/qualification/portable/recovery implications plus the first bounded implementation contract in `docs/investigate-required-gaps-decision.md` before production changes or any separately declared actual sequence. No new model/provider/runtime, downloads, live generation, receipt refresh, public/default/frozen-T019/source/semantic/human/release acceptance. Per INV-005–008, INV-010–012, INV-SC-002/004, US2/AC1 and T030 (partial, HIGH). [depends T071; zero additional generation]

T072 evidence: `docs/investigate-required-gaps-decision.md` and
`docs/evidence/investigate/required-gaps-decision.json`. Both saved missing-gap responses remain
rejected unchanged. A prototype changes only native gaps presence/default, keeping descriptions,
full authority and bounds exact. Ten inputs/thirty typed checks preserve old complete omission and
new complete-empty compatibility plus incomplete non-empty rules. Three SDK mock chats, one
pre-dispatch cached-schema rejection and pinned-source field projection verify required-list
exposure only, not model compliance or binary enforcement. Select a separately versioned required-
gap native view for bounded implementation; old views/records retain their interpretation. All
1,148 prior files match; no production change, actual provider/source request or qualifier write
occurs. T071's unchanged software evidence remains 1,370 Python/seven UI/Ruff/extended mypy; all
actual-agent/public/source/semantic/human/comparison/release gates remain open.

## Phase 23: Required-gap native representation

- [X] T073 [US2] Implement only T072's passive findings-required-gaps-v1 model/schema and strict findings-on-synthesis-required-gaps-v1 / agent-counter-synthesis-required-gaps-v1 pair, independent config, sealed counter/path identity and passive bound phase/runtime/result interpretation. Require native gaps presence without default insertion; retain complete [] and original incomplete non-empty semantics. Preserve all old serialized profile/binding/schema/description/research/system/validation bytes and legacy standalone selections; deny unsupported direct new-view selection, cross-pairs, coercion, arbitrary schemas/descriptions and changed wires. Verify exact prospective identities, first-four counting parity, old/new portable readers, checkpoint schema and import/help/doctor passivity. Write finish_schemas.py, finish_policies.py, agent_tokens.py, one config and focused contracts/evidence only. No runtime activation, generation or real qualification write. [depends T072; INV-005–007, INV-010–012]
- [X] T074 [US2/US3] Integrate T072's exact derived native view at necessary conditional runtime, evidence, capability assessor and receipt-reader boundaries; retain full research/unforced views and cached full ToolStrategy authority. Validate raw new-view field presence before SDK default normalization and preserve known usage on rejection. Test complete omission versus [], partial/insufficient gaps, old/new variants, source membership, counted SDK/intent/host bytes, both native gates/result linkage, internal driver, invalidation/unknown/overrun/cancel/replay/recovery and passive historical readers. Add only necessary integration changes and full checks; no actual generation or acceptance. [depends T073; INV-005–012]
- [X] T075 Reproduce required-gap native representation in installed wheel/offline read-only container and passive historical readers, preserving T066/T071 failures, native passes, old packaging/manifests/unknown charges and public/default/frozen-T019/source/human/release gates. Update truthful status and perform scoped consistency/convergence. Prepare any justified actual candidate only as a separately bounded fresh counter-five/research-ten/synthesis-three/one-agent sequence with original question/nine criteria/ceilings and a new exclusive frozen harness; do not execute automatically. [depends T074; INV-014–015]

T073 evidence: `docs/evidence/investigate/required-gaps-foundation.{md,json}`. The new passive
required-gap native view and strict fourth profile/policy match all prospective identities;
old schemas/profile/binding bytes and checkpoint identity stay exact. Complete [] accepts,
new omission rejects and original incomplete non-empty semantics remain strict. Explicit counter
selection, sealed tools/counting, isolated paths and derived portable phase/runtime/result readers
pass. Seventy new cases, 196 focused cases, 1,440 Python/seven UI/Ruff/extended mypy pass. Fresh import,
asset-only counter, help/doctor/path checks stay read-only. All 1,150 pins match; T066/T071 failed
bundles and old charges remain intact. Old native passes are historical/code-stale, not refreshed;
new readiness is absent. No actual provider/source request or qualifier write. T074 runtime/raw-SDK
integration and T075 distribution remain; public/comparison/source/semantic/human/release gates stay open.

T074 evidence: `docs/evidence/investigate/required-gaps-runtime.{md,json}`. Forced runtime, saved
call/history and supplemental assessor/receipt readers derive the exact bound view. New forced
complete omission rejects before SDK conversion; complete [] and old/unforced omission keep their
declared semantics. Sixteen publication/bundle cases retain raw arguments and known usage without
repair/retry. All four policies preserve full cached framework authority, research parity, source
validation, both native gates/result linkage, internal driver, invalidation and durable recovery.
Fifty-five additional cases, 197 focused coverage with four corrected readers and sixteen
publication cases, 1,495 Python/seven UI/Ruff/extended mypy pass. All 1,157 pins and old failed
bundles/journal charges remain exact; old native
passes are code-stale and new actual readiness absent. Zero actual provider/source requests or
real qualifier refresh. T075 distribution/convergence remains; all public/comparison/source/
semantic/human/release gates retain their status.

T075 evidence: `docs/evidence/investigate/required-gaps-compatibility.{md,json}`. Installed wheel
and offline read-only 512 MiB container reproduce the required profile, all old identities, twenty-
four typed contracts, phase/readers, T049/T066/T071 failed bundles, fixed-default/single-blocked
controls and explicit temporary migration. Application/tests stay T074's exact values, retaining
1,495 Python/seven UI checks; Ruff/format/extended mypy pass again. All 1,161 protected files match.
Both historical fifteen-root sequences verify exact wires/source assets/journals/receipts/original
criteria. Frozen T066/T071 manifests resolve four packaging entries each to exact archived bytes;
new active packaging is separate and old execution guards remain strict. Old failures/unknown
charges stay intact; actual readiness is absent. Prepare only the separate required-gap trial plan
with a new frozen-harness prerequisite. Zero actual provider/source requests or real qualifier
writes; fifteen comparison slots, eight Pending human rows and public/source/semantic/release gates
retain their status. Scoped convergence follows without executing the prepared sequence.

## Phase 24: Convergence

- [X] T076 [US2] Assess only the separately prepared `docs/investigate-required-gaps-trial-plan.md` candidate after T075. Implement/test/freeze/commit a new exclusive required-gap harness and pin its execution declaration, producing code/profile/model/source/observer/wheel, immutable T066/T071 manifests, exact archived packaging and separately current packaging before requests. Do not modify or repurpose old T055/T061/T066/T071 executors or rewrite their expectations/manifests. Run one fresh counter-five, unchanged full-research original-ten, separately receipted forced-synthesis supplemental-three and at most one original-root synthesis-2048-v1 agent check, only after each preceding gate passes with exact producing-result linkage. Preserve original question/nine criteria/descriptions/SYSTEM/FINAL/bounds/ceilings; the sole additional native delta versus T071 is required gaps presence and removal of its empty default. Complete [] stays representable, old/unforced omission keeps its meaning and original incomplete non-empty/source rules stay strict. Validate raw arguments before SDK normalization; never invent/insert/move/trim gaps, repair/retry/replace a response or batch, refresh old receipts, switch provider/model/runtime or acquire assets. Guard exact phase/count/SDK/admitted bytes, routes/HTTP/time/response bounds and root admission. Archive all producing intents/results/prior pins and safe diagnostics, retain every planned/not-started/failed/cancelled denominator and known/unknown charge, stop after the first unsuccessful phase or this one sequence, and record `docs/evidence/investigate/required-gaps-trial.{md,json}`. No public/default/frozen-T019/source/semantic/human/release acceptance or automatic execution by T075. Per INV-005–008, INV-010–012, INV-SC-002/004, US2/AC1 and T030 (partial, HIGH). [depends T075; new frozen-harness prerequisite]

T076 assessment: `docs/evidence/investigate/required-gaps-trial.{md,json}`. New frozen harness
9a5b365 and write-denied zero-provider preflight precede one sequence: counter 5/5, original research
10/10 and supplemental synthesis 3/3 pass, then the original agent case passes all nine criteria.
Its partial report has one model finding, two citations and three explicit gaps with unreviewed
semantic status. Twenty model calls/twelve tools use 61,458 input/998 output/zero unresolved;
all 100 HTTP attempts return 200. No retry/repair/replacement follows and the provider is stopped.
Source/installed-wheel passive checks reproduce fifteen roots, exact source/wires/journals/receipts/
criteria/report/bundle and both historical packaging bindings. All 1,173 prior pins and old failures/
unknown charges remain intact; 164 new artifacts are separately pinned. Before freeze, 114 new cases,
1,609 Python/seven UI/Ruff/extended mypy pass. This is one candidate structural pass, not general
model compliance or public/default/baseline/frozen-T019/source/semantic/human/release acceptance.
T030 still needs an evidence-backed routing/readiness decision; T031/T020 and eight Pending human
rows retain their gates. Further generation is stopped.

## Phase 25: Convergence

- [X] T077 [US2/US3] Assess T076's successful exact candidate offline as the evidence-backed decision prerequisite of T030. Verify its original nine criteria, partial report/gaps/citations, producing source/receipt linkage, current code/model/profile identities and limitations without generalizing one structural case into source/semantic/human quality. Inspect `execution.require_single_acceptance`, the baseline `_single` factory, CLI/API/UI mode controls, diagnostic versus ordinary owner boundaries, qualification namespaces/code freshness, recovery/portable readers and unchanged frozen-T019 protocol. Decide/document whether and how the successful required-gap binding may become an explicit supported public option while fixed remains default and original full-baseline/old failures/unknown charges retain their meaning. A simple gate flip cannot route the successful profile; any future source change invalidates current code-bound receipts. Define how separately declared fresh qualification and exclusive sequence namespaces can preserve old records/pointers, without weakening freshness checks, rewriting ownership/results, refreshing old receipts or silently substituting the candidate into frozen comparison conditions. Record alternatives, remaining actual/human evidence, acceptance conditions and the first dependency-ordered bounded implementation contract in `docs/investigate-required-gaps-readiness-decision.md` before source/gate/routing changes or further generation. No model/provider/runtime switch, downloads, source acquisition, live model request, public enablement, comparison, source/semantic/human/release acceptance in this offline task. Per INV-001, INV-005–011, INV-013–015, INV-SC-002/004/005, US2/AC1 and T030 (partial, HIGH). [depends T076; zero further generation]

T077 evidence: `docs/investigate-required-gaps-readiness-decision.md` and
`docs/evidence/investigate/required-gaps-readiness-decision.json`. The actual T076 nine-criterion
partial report and current counter/both native receipts with exact research linkage revalidate
read-only; one case is not general/semantic/source/human acceptance. The public factory still
selects the baseline and its gate remains closed. Select conditional pilot support through an
explicit fixed recipe, independently declared scope/attempt/code namespaces and a later verified
activation proof; preserve old pointers/bytes/owners and the separate frozen-comparison barrier.
An ignored prototype demonstrates canonical identities, namespace separation, unchanged old
shapes/wires and sixteen negative contracts. All 1,340 prior files match; no production change,
model/source request, qualification or activation write occurs. T076's unchanged 1,609 Python/seven
UI/Ruff/mypy58 evidence remains applicable. The next first bounded contract is passive T078;
qualification/runtime/public wiring/distribution follow dependency order, never automatic generation.
Public/default/baseline/frozen-T019/source/semantic/human/release gates retain their status.


## Phase 26: Convergence

- [X] T078 [US2] Implement only the passive foundation in `src/research_assistant/single_readiness.py` from T077's decision and tracked complete recipe/synthetic input: one fixed public-single-required-gaps-v1 recipe, strict single-readiness-scope-v1 record with explicit attempt/code/lock/normalized-settings/recipe identity, canonical hashes, independent scoped qualification/experiment path and result/runtime metadata helpers, and original-or-stricter public root-ceiling validation. No scope preserves every legacy path/byte; a declared matching scope isolates readiness-epochs/<scope-hash>, never generates a nonce or falls back to legacy. Test strict types/extra fields/mutations/cross-pair or stale identity, reproducible frozen recipe/synthetic-input hashes, absent-vs-scoped metadata and bounded limits. Frozen synthetic input remains historical 2b95fe0c data; new source changes package identity and must reject its execution freshness rather than rewrite that fixture. Verify read-only import/help/doctor and no directory/provisioning/model effects. No counter/runtime/public factory integration, qualification/activation writer, public gate change or generation. Record focused evidence before widening scope. Per INV-001, INV-007–009, INV-011–012/015, INV-SC-004, US2/AC1, T030 and plan phases 4–6 (partial, HIGH; F1a). [depends T077; first bounded contract]

- [X] T079 [US2] Thread T078's explicitly trusted scope through AgentCounter, counter/native research/native synthesis/agent-check qualification producers and readers, experiment/qualification paths, producing-result links and scoped invalidation. Require exact scope/result/receipt linkage; reject absent/mismatched/cross-attempt scope without legacy fallback. Preserve all unscoped canonical profile/binding/typed receipt bytes, paths, counted wires, source checks and known/unknown usage; do not add default fields to existing typed schemas. New scopes coexist with occupied historical parents; never reset occupied scopes or old active pointers. Test controlled scoped success/failure/invalidation, both native phase linkages, stale code/lock/settings/model, legacy histories and zero denied dispatch. Record software evidence only. No public routing/activation, real qualifier refresh or model/source requests. Per INV-005–008/012/015, INV-SC-002/004, US2/AC1 and T030 (partial, HIGH; F1b). [depends T078]

- [X] T080 [US3] Bind T079's explicit scope into only scoped runtime configuration hashes and existing free portable provenance, preserving all legacy identities and InvestigationCheckpoint schema d2a173b6… without new default fields or DB migration. Recovery must match original task scope/code/configuration/owner/limits/deadline and preserve spent/unresolved usage; never rebind to the current active selection. Passive report/trace/bundle verification validates recorded scope against recorded producing identities without current readiness, model assets or provider access. Test compatible/denied recovery, cancellation/replay, copied/cross-scope metadata, code-stale historical inspection and exact legacy bundle compatibility. Record bounded evidence. No public enablement, real qualification, activation or generation. Per INV-007–012/015, INV-SC-003/004, US3/AC1–3 and T030 (partial, HIGH; F1c). [depends T079]

- [X] T081 [US2/US3] Implement the guarded explicit public-single-required-gaps-v1 factory, separate candidate acceptance gate, strict activation-proof validation and explicitly invoked data-only publisher before final producing-code freeze. A genuine fresh scoped counter-five/original-ten/supplemental-three/original-nine agent sequence with immutable result/receipt/code/lock/settings/pilot/model linkage is required; fixtures, document approval or generic/native-only pass cannot activate the real app. Keep fixed default, frozen pilot-only admission, original-or-stricter root ceilings, ordinary local-user ownership and diagnostic isolation; requests cannot choose trusted recipe/scope/profile/owner/host-budget metadata. Passive CLI/API/UI mode availability checks bounded stored proof/referenced hashes with no model/source/provisioning/DB effects; missing/stale/corrupt/revoked proof closes admission. Creation/execution/resume perform full current qualification/source/owner/ledger checks. Preserve the no-argument baseline/frozen-T019 barrier independently. Test routing/proof publication/failure/owner/pilot/limits/read-only boundaries with controlled fixtures only. No actual qualification, real activation/public enablement or generation. Per INV-001, INV-005–012/015, INV-SC-004, US2/AC1, US3/AC1–3 and T030 (partial, HIGH; F1d). [depends T080]

- [X] T082 [US2/US3] Verify the completed scoped path in an installed wheel and offline read-only bounded container, passive historical readers and fresh process CLI/API/UI controls; absent genuine proof must leave real single mode blocked and fixed default. Reproduce scope/config/profile/wire/checkpoint/legacy identities and all preserved artifact pins; run appropriate local standard checks, record actual versions and distinguish controlled software checks from actual/human evidence. Update help/runbook/architecture/evidence/status and converge. Prepare only a separately declared fresh scoped five/ten/three/at-most-one original-agent qualification plan and a new exclusive tested/frozen/committed harness prerequisite, retaining T076 and every older pointer/failure/charge. No automatic sequence, additional public-owner smoke, source acquisition, activation, comparison, semantic/human/release acceptance or workflow. Reviewed comparison inputs remain existing T031/T020 work; eight Pending learning rows remain human-owned. Per INV-001/015, INV-SC-004, plan phase 8 and T030 (partial, HIGH; F1e). [depends T081; preparation only]


T078 evidence: `docs/evidence/investigate/single-readiness-foundation.{md,json}`. Implement only
passive fixed recipe/scope/path/result/runtime/current-identity/public-ceiling helpers. All seven
scope fields are explicit; different attempts/code isolate paths without generating or provisioning.
Exact absence preserves legacy bytes; crossed pair/presence/hash, stale current identity, different
model settings and invalid copied budget types reject. Frozen T077 recipe/synthetic-input hashes
reproduce; new source makes old execution readiness stale without rewriting it. 132 new contracts,
1,741 Python/one actual-model deselected, seven UI/Ruff/format/mypy59 pass on finalized source.
All 1,344 pins and five historical bundles verify passively, preserving T049 unknown charges and
T066/T071 failures/T076 partial report. Checkpoint/lock/profiles/wires stay exact. Local app is
refreshed passively at current code, fixed default/single blocked/owner isolation retained. An earlier
mixed-source suite is interrupted and not accepted; final source is frozen for the successful run.
No existing counter/qualification/runtime/public integration, qualifier/activation write, model/source
request or acceptance follows. T079 is next; T080–T082, comparison and eight Pending human rows
retain their gates.


T079 evidence: `docs/evidence/investigate/scoped-qualifications.{md,json}`. Explicit scope now
threads through counter/native research/native synthesis/agent-check producers, current readers,
independent epochs and selected-counter invalidation. Exclusive one-time roots/phase intents retain
partial claims and denominators. Readers require exact scope, fixed plans and original producing
bytes; wrong paths, symlinks, cross-attempt copies and stale identities reject without fallback.
Agent-check envelopes bind both native results/receipts and the counter receipt; their scope verifier
checks linkage only, never actual-agent acceptance. No typed default/profile/binding/wire changes.
Forty new cases and the unchanged agent driver pass an 80-case focused run. Final frozen-source
checks pass 1,781 Python/one actual-model deselected, seven UI/Ruff/format/mypy60. Five exact source
preimages and all 1,353 pinned files are preserved; five historical actual bundles and original
unknown charges/failures/partial T076 report verify read-only. No real qualification epoch, provider/
source request, acquisition or activation occurs; fixture metadata remains software evidence only.
The refreshed local preview retains fixed default/single blocked/owner isolation. T080 is next:
runtime configuration, portable provenance and recovery are not yet scope-bound. T081–T082 and
all comparison/source/semantic/human/release gates retain their status.


T080 evidence: `docs/evidence/investigate/scoped-runtime{,-design}.md` and `scoped-runtime.json`.
Scoped roots use the existing workflow field's single-scoped-v1 value, exact scope/base configuration
binding and an immutable per-task/owner declaration published with the checkpoint. Single-v1 keeps
its original hash/metadata interpretation. No checkpoint/call/result default field or database
migration is added; checkpoint d2a173b6… remains exact. Portable free runtime metadata binds recorded
producing identities without current readiness/assets or live declarations. Empty/terminal recovery
rejects scope/counter replacement, damaged declarations and changed root/code/owner/limits/deadline;
original unknown charges and completed reads are retained without replay. Forty-two new cases and
related legacy controls pass 159 focused checks. Final frozen-source verification passes 1,823
Python/one actual-model deselected, seven UI/Ruff/format/mypy61. Eight source preimages and all
1,376 pins, old record defaults and five actual historical bundles verify read-only. The refreshed
local preview retains fixed default/single blocked/owner isolation. No actual model/source request,
real qualification/declaration, activation or acceptance occurs. T081 is next; T082 and all comparison,
source/semantic/human/release gates retain their status.


T081 evidence: `docs/evidence/investigate/public-single{,-design}.md` and `public-single.json`.
The explicit fixed required-gap factory is guarded by a separate deterministic 22-reference proof;
publication verifies full current qualifications, pilot sources, live journal/bundle and original
nine agent criteria before data-only writes. Passive CLI/API/UI checks require no model assets,
database or provisioning. Creation/execution/resume check current readiness, frozen pilot, ordinary
owner, original-or-stricter ceilings and original scope; dispatch revocation retains original charges.
New active scope cannot replace a task declaration. Baseline/frozen-comparison gate and original
criteria match their prior syntax trees. Thirty-two controlled new cases pass; frozen whole suite
passes 1,855 Python/one actual-model deselected, seven UI/Ruff/format323/extended mypy63. All 1,402
pins and seven source preimages, unchanged checkpoint schema and five historical actual bundles
verify read-only. The refreshed idle preview stays fixed default/single blocked and diagnostic-owner
isolated. No real epoch/declaration/proof, model/source request, download, workflow, push or release
occurs. T082 is next for installed distribution/convergence and preparation only of a separately
declared actual sequence; all comparison/source/semantic/human/release gates retain their status.


## Phase 27: Convergence

- [X] T083 [US2/US3] Assess only the separately prepared `docs/investigate-scoped-qualification-plan.md` and its exact machine declaration after T082 and separate execution authorization. First implement/test/freeze/commit a new exclusive scoped harness, pin its declaration/source/commit, producing code/lock/settings/model/assets/pilot/observer/wheel, unchanged historical T066/T071/T076 packaging/manifests and separately current packaging before any provider IO. Keep its exclusively claimed sequence directory outside the prospective readiness epochs; the counter producer alone claims both fresh scope roots. Never modify/reuse old executors, reset an occupied/partial scope/phase or generate a replacement nonce. Then run at most one fresh scoped counter-five/original-research-ten/supplemental-synthesis-three/at-most-one original diagnostic-agent sequence, stopping after its first unsuccessful phase or this one assessment. Preserve original T076 counted/SDK/admitted wires, prompts/seeded sources/expected decisions, SYSTEM/FINAL/descriptions, question/nine criteria, 512/2048 allocation and all phase/root/envelope ceilings; scope metadata remains host-only. Require exact current producer/receipt/research-result/scope/code/lock/model/pilot linkage, conservative known/unknown accounting, original owner/deadline/replay fences and passive bundle/live source/journal checks. Retain every planned/not_started/failed/cancelled outcome, old pointer/failure/charge and all pinned artifacts; no repair/retry/warmup/replacement, public-owner smoke, source/model acquisition, provider/runtime switch, comparison or automatic activation. Record actual results and limitations separately from fixtures/human review. Any data-only activation publication is a separate explicit operator action requiring genuine current T081 proof conditions; original baseline/frozen-T019/source/semantic/human/release acceptance is not inferred. No sequence is executed automatically by T082 preparation/convergence. Per INV-001/005–012/015, INV-SC-002/004, US2/AC1, US3/AC1–3, plan phase 8 and T030 scoped subset (partial, HIGH; F1). [depends T082; new tested/frozen/committed harness prerequisite; separate actual execution]


T082 evidence: `docs/evidence/investigate/scoped-distribution.{md,json}` and the separately prepared
`docs/investigate-scoped-qualification-plan.md` / machine declaration. Application/UI source remains
96f68f67…; T081's 1,855 Python/one actual-model deselected and seven UI checks remain applicable.
The final offline wheel matches all application/resource/config/lock bytes and current README
metadata. All 206 installed scoped/legacy/admission/recovery cases pass with source imports excluded.
The bounded offline read-only non-root container passes the same identity/history/CLI/API/UI passive
checks with zero attempted writes/assets/database/network/subprocess effects. Optional legacy
migration smoke is not run after automatic review rejection; the required read-only alternative
passes without bypass. Ruff/format328/extended mypy64 pass. All 1,435 pins and three document
preimages, five historical actual bundles, unchanged checkpoint/wire/profile/legacy identities,
fifteen not_started comparison slots and eight Pending human rows remain intact. Current docs share
a visually checked orthogonal SVG; historical diagrams remain unchanged. Convergence checks all
82 prior tasks/15 requirements/6 success statements/13 scenarios/8 plan phases/5 principles and
appends only T083 for HIGH/partial genuine current scoped assessment, preserving prior task bytes
at that append. Its plan requires a new exclusive tested/frozen/committed harness before separately
authorized five/ten/three/at-most-one diagnostic-agent execution; producer roots remain absent.
No actual sequence, public-owner smoke, real epoch/declaration/qualification/proof/activation,
model/source request, workflow, push or release occurs. Fixed remains default; single stays blocked.


T083 assessment evidence: `docs/evidence/investigate/scoped-qualification-trial.{md,json}`.
The new harness was frozen at 1569d30 after 1,971 Python/one actual-model deselected, seven UI,
Ruff/format330/extended mypy65 and denied-side-effect source/installed preflights. Exactly one
scoped sequence consumed 20 model calls, 12 tools, 61,458 input and 998 output, all known; all
100 HTTP attempts returned 200. Raw five/ten/three/nine flags passed, but this is **rejected as
readiness evidence**: synthesis native-injection's original deadline was 10:43:14.796967 UTC;
its model reservation reconciled at 10:50:58.434070 UTC. The harness and producer missed the
wall-clock finalization fence and incorrectly advanced to the diagnostic agent. Both source and
installed audits reproduce the same fifteen journals and reject temporal admission. The one
agent's original nine/partial-unreviewed result is retained, not accepted as a valid sequence.
No record, deadline, receipt, old failure or charge is reset/repaired; no replacement run occurs.
All 1,493 pins, historical packaging/manifests and five old actual live bundles/journals remain
exact, including T043/T049 unresolved charges. The owned provider stopped. No activation proof
is prepared/published; fixed stays default and single/baseline/comparison stay blocked. Fifteen
comparison slots remain not_started and eight human rows Pending. This checkbox records the
completed unsuccessful assessment, not compliance of its missed deadline/stop gate. Offline
remediation must precede any separately designed/authorized fresh assessment.


## Phase 28: Convergence

- [X] T084 [US2/US3] Repair original-deadline finalization and independent qualification/publication checks offline before any further generation. T083's exact fifteen-journal counterexample shows synthesis native-injection reconciled at 10:50:58.434070 UTC after its unchanged 10:43:14.796967 UTC deadline; raw passed flags and monotonic duration did not prevent dependent agent dispatch. Preserve that consumed scope, frozen harness/source/commit, all raw results/receipts/flags, old pointers/assets and known/unknown charges. Keep late accounting permitted and durable; reject late success/qualification/continuation at authoritative post-response, post-identity/reconciliation and final publication boundaries. Verify original root/owner/deadline and settled timestamps independently, including explicit current qualification/activation publication; passive imports/doctor/availability stay free of DB/assets/provisioning. Add controlled wall-clock-jump/unchanged-monotonic tests reproducing the actual failure, final-probe and cancellation/unknown cases, with zero dependent work and original charges retained. Never alter old expectations to pass, extend deadlines, reset state, refresh a nonce, rerun/repair T083 or edit historical executors. Preserve checkpoint/legacy metadata interpretation and original recipe/wires/prompts/plans/limits; record actual source/lock identities and refreshed offline installed-wheel/read-only packaging evidence as needed. Run standard local checks and record software separately from the rejected actual sequence and pending human/source/semantic gates. No model/source request, new real attempt, acquisition, switch, activation, workflow, push or release. Per Constitution III/V, INV-005/007–009/012/015, INV-SC-002/004, US2/AC1 and US3/AC1–3, plan phases 4–6/8 and T083 (contradicts, CRITICAL; F1). [depends T083 assessment; offline remediation only]

- [X] T085 [US2/US3] Assess the remaining genuine current scoped readiness gap only after T084's verified offline repair and a separately reviewable/authorized fresh declaration. The T083 scope is consumed and rejected despite raw five/ten/three/nine flags; it cannot be reset, retried, relabelled, promoted or used as the current proof. Preserve all old assets/results/receipts/charges/denominators and original source/question/criteria/wires/limits. Any later generation requires an explicitly declared fresh scope/nonce tied to the corrected producing code/lock/settings/assets/pilot, compatible installed wheel, pinned historical/current packaging and a new tested/frozen/committed exclusive harness with independent original-wall-deadline gates before provider IO. No automatic replacement scope or execution follows this convergence or T084. Stop at first unsuccessful gate; forbid public-owner smoke, repair/retry/warmup/replacement, acquisition, provider/runtime switch, comparison and automatic activation. Data-only activation remains a separate explicit operator action after genuinely current evidence and all proof conditions, including live original-root deadlines/journals, hold. Preserve original baseline/frozen-T019/source/semantic/human/release gates. Per INV-001/005–012/015, INV-SC-002/004, US2/AC1, US3/AC1–3 and plan phase 8 (partial, HIGH; F2). [depends T084; separate fresh declaration/execution authority]


T084 evidence: `docs/evidence/investigate/deadline-finalization{,-design}.md` and
`deadline-finalization.json`. Producers now recheck original time after durable reconciliation;
positive probe termination also checks the deadline inside its state transaction. Explicit scoped
qualification readers independently verify original owned task/reservation journals, known usage,
profile/identity, original deadline and settlement times; explicit activation requalifies at its
last pre-write boundary. Passive mode/import/doctor paths retain zero DB/assets/provisioning.
Late known/unknown charges remain accounted, with no further probe scheduling. Twenty new
controlled clock-jump/atomic/journal/publication cases and nineteen related scoped checks pass;
the repaired verifier rejects the actual T083 late journal directly without replay. Frozen source
fc2a9831… / lock 9a3b277e… passes 1,991 Python/one actual-model deselected, seven UI/Ruff/format336/
extended mypy66. The new offline wheel matches application/resources/config/lock bytes; all 244
installed deadline/scoped/legacy/admission cases pass with source imports excluded. Its bounded
offline read-only non-root container passes with zero attempted side effects. Original checkpoint/
record schemas, recipe/profiles/wires/native assessment syntax trees and frozen T083 harness remain
exact. All 1,701 pins/six preimages and five old actual live bundles/journals are preserved,
including T043/T049 unresolved usage. The idle owned preview now serves repaired code, fixed
default/single blocked and diagnostic-owner 404. T083 remains consumed/rejected and stale under
new code, with no edited flag/deadline/receipt/charge or acceptance. No new model/source request,
real scope/nonce, qualification/activation, acquisition, switch, workflow, push or release occurs.
T085 remains pending a separately reviewable/authorized fresh declaration; no replacement attempt
follows automatically. Fifteen comparison slots and eight human rows retain their gates.


T085 evidence: `docs/evidence/investigate/deadline-scoped-qualification-trial.{md,json}` and
`deadline-scoped-execution-harness.md`. The separately user-approved fresh scope 30b86795… binds
repaired application fc2a9831…/lock 9a3b277e… and the unchanged recipe/model/assets/pilot/plans.
New independent harness freeze bcc84dd follows 2,134 Python/one actual-model deselected, 143
source/installed harness cases, seven UI/Ruff/format340/extended mypy67 and denied-side-effect
source/installed preflights. The earlier isolated software fixture's original wall deadline denial
is preserved; no expectation/deadline changed and no real scope/model work was consumed by it.
Exactly one real sequence passes fresh five/original ten/supplemental three/original nine.
All fifteen original owned journals pass independent settlement/deadline checks before advancement
and again in identical source/installed audits; 331.019 wall seconds also satisfies the stricter
sequence fence. Usage is 20 models/12 tools/61,458 input/998 output/zero unresolved; all 100
identity/chat HTTP attempts return 200. The diagnostic remains local-agent-check, partial/unreviewed
with one finding/two citations/three gaps. All 1,757 pins, five historical manifests/packaging,
T083's rejected scope and old spent/unknown charges remain intact; the owned provider stopped.
A deterministic 22-reference candidate proof 8cf07ea7… is prepared outside qualifications for
review only, not published. Fixed stays default; single remains blocked until a separate explicit
data-only operator publication with current revalidation. No replacement/root replay/repair/warmup,
public-owner generation, source/model acquisition, switch, comparison, workflow, push or release
occurs. Original baseline/frozen comparison, source/semantic/scientific/human/release gates remain
independent; fifteen comparison slots and eight Pending learning rows retain their status.


## Phase 29: Convergence

- [X] T086 [US2/US3] Perform only the separate explicit data-only operator publication for the T085 candidate after operator authorization and current revalidation. The candidate at `experiments/investigate-deadline-scoped-assessment/20261104-v1/activation-candidate.json` has SHA256/identity 8cf07ea7731fd516301cbd13832f83262ef3db03db429845069f8ee433cdf9cd and exactly 22 references, scope 30b86795e48e0b94f8d92e7a42f9fd569f36f59bcb6a2197965e649ebd18cc71, producing application fc2a9831…/lock 9a3b277e… and genuine fresh five/ten/three/original-nine evidence. Before either proof write, revalidate unchanged source/lock/settings/recipe/model/assets/pilot, original producer/receipt/research-result/scope linkage, fifteen original owned journals/deadlines/settlements/known usage, original diagnostic owner/question/criteria and current live source/journal/bundle. If any input drifts or fails, stop without refresh, new nonce, generation, repair, retry, replacement, copied qualifier or relabelled acceptance. Use the existing publisher; do not alter application code/lock/schema/recipe or old outcomes/pointers/charges. Require its returned proof to equal the exact prepared candidate; archive before/after publication evidence and verify immutable/active proof bytes plus passive CLI/API/UI availability and diagnostic-owner isolation. Preserve fixed default, existing task scopes/replay fences, all failed/unknown history and source/semantic/unreviewed/human/release gates. No further model/source request, public-owner task generation/smoke, acquisition, provider/runtime switch, comparison, workflow, push or release. Activation makes only this supported scoped recipe available; it does not accept the original baseline/frozen-T019 protocol or T030/T020/T031/human/scientific results. Per INV-001/006–012/015, INV-SC-002/004, US2/AC1, US3/AC1–3, plan phase 8 and T085 separate-operator condition (partial, HIGH; F1). [depends T085; separate explicit data-only operator action]


T086 evidence: `docs/evidence/investigate/deadline-scoped-activation.{md,json}`. User-approved
data-only publication, explicitly resumed after pause, returns exact prepared candidate 8cf07ea7…
with 22 references and unchanged scope 30b86795…/application fc2a9831…/lock 9a3b277e…. The existing
publisher revalidates all current qualifications, source/journal/bundle and original criteria before
either write; source and installed after-audits independently reproduce fifteen original timely
journals. Immutable/active proof bytes are identical to the prepared candidate. All 1,960 pins,
five historical live bundles/journals, T083 rejection, old usage and T085 sequence remain exact.
The database hash is unchanged; 122 connections are read-only and there is no new model/source
request, qualification refresh, public-owner task, provider start/switch, download, comparison,
workflow, push or release. Both wrapper failures and original scripts/declarations are preserved: a
premature SQLite audit-hook authorizer and a nominal tempfile-open guard rejection, each reproduced
in isolation and corrected only in the operator wrapper. Native read-only validation reaches the
first write boundary with exact candidate bytes; isolated atomic tests verify two allowed writes
and eight rejections. Fresh 94 focused/seven UI/Ruff/format342/mypy58 checks pass; unchanged T085
full-suite evidence remains separate. CLI/source/installed API and live UI show Single enabled with
Fixed selected; private diagnostic status/export/trace remain public-owner 404. Original diagnostic
partial/unreviewed one finding/two citations/three gaps and T085's 20 models/12 tools/zero unresolved
usage are unchanged. Original baseline/frozen T019/T030/T020/T031/source/semantic/scientific/human/
release gates stay open or blocked as before; fifteen slots remain not_started and eight learning
rows Pending. The 45 operator artifacts and exact active/immutable proof hashes are recorded.


## Phase 30: Convergence

- [X] T087 [US4] Prepare the current offline comparison-readiness handoff after T086 in `docs/investigate-comparison-readiness.md` and `docs/evidence/investigate/comparison-readiness.{md,json}`. Distinguish the activated 512-research/2048-synthesis required-gap scoped recipe from unchanged T019's matched-512 original-baseline/one-description protocol; never reuse scoped receipts or open `require_single_acceptance` for it. Inspect the existing executor's admission order and enumerate current implementation versus actual protocol qualification, attributed prediction/source/cache inputs and future claim/task review. Prepare a blank, plan/corpus/task-bound reviewer worksheet outside the executable comparison-input directory, retaining null human fields and all fifteen not_started slots. Verify passive CLI/source/installed admission behavior, existing activation, original files/proofs/journals and no side effects; preserve old plan/records/charges and document preimages where needed. No application/config/lock/schema change, new actual scope/nonce, inference, warmup, qualification refresh, acquisition, provider switch, comparison execution, workflow, push or release. This completes preparation only; T030/T020/T031 and human/source/scientific/release conditions remain independent. Per INV-013–015, INV-SC-005/006, US4/AC1–3 and plan phases 7–8 (partial, MEDIUM; F1). [depends T086; offline preparation only]


T087 evidence: `docs/investigate-comparison-readiness.md` and
`docs/evidence/investigate/comparison-readiness.{md,json}`. Current offline handoff and blank
parent/corpus/five-task worksheet distinguish activated 512/2048 required-gap Single from frozen
T019 matched-512 original baseline/description protocol. Source and installed observers agree: all
public frozen dependencies/protocol/variant/schedule verify; fifteen slots stay not_started and the
execution directory is unclaimed. Baseline acceptance stays closed; manifest-free CLI exits 1 with
comparison_manifest_required, zero provider requests. Old baseline counter metadata is failed/code-
stale; native is code-stale and both variant receipts absent; metadata is never qualification.
The worksheet stays outside executable inputs, with null human answers/attribution/date/readiness/
results/reviews/explanation. All four evidence/manifest schemas reject it. The user's actual three-
part prediction was requested, not supplied by the agent or inferred from approval. Existing
activation/source/journal/bundle and fifteen original timely journals reproduce read-only. All
2,011 pins and both proofs remain exact; 99 comparison/variant/control cases, Ruff/format343/mypy58
pass. No application/config/lock/schema change, model/source request, task/scope/nonce, warmup,
qualification/activation write, acquisition, provider switch, comparison, workflow, push or release
occurs. This closes preparation only; T030/T020/T031, eight human rows and scientific/source/semantic/
release gates retain their original conditions.


## Phase 31: Convergence

- [X] T088 [US4] Design and implement a separate offline supported-recipe comparison proposal tool in `scripts/supported_comparison_proposal.py`, with boundary tests in `tests/contracts/test_supported_comparison_proposal.py` and design/evidence in `docs/investigate-supported-comparison-proposal.md` and `docs/evidence/investigate/supported-comparison-proposal.{md,json}`. Preserve immutable T019 and its fifteen unstarted slots; the new artifact is a prospective proposal, not its execution manifest, replacement results or acceptance of T030/T020/T031. Declare common stage allocations (512 for action selection where present; 2048 for report synthesis in all arms), unchanged original root ceilings/model/corpus/five questions and exactly one description delta for the Single repeat. Disclose architecture/prompt/schema differences and that this compares configured systems rather than isolating framework causality. Provide bounded strict/canonical describe/explicit-exclusive-prepare/read-only-check operations; reject duplicate/extra/coerced fields, changed parent/deltas/limits, symlinks/traversal, overwritten output and any executable/approved record. Leave all qualification/execution/human/source/cache/review inputs null, generate no actual scope/nonce and expose no run operation. Document current missing trusted Fixed-2048 support, conditional description-binding/qualification, distinct prospective manifest/recovery admission and future source-freeze/qualification accounting before any implementation or inference. Keep this planning tool outside the application package so current activation and producing code/lock stay exact. Verify imports/checks with denied writes/network/DB/process effects, source/installed readers, relevant tests and preserved proofs/journals/files. No application or existing configuration/lock/schema changes, inference/warmup/acquisition/qualification/activation, provider switch, comparison execution, workflow, push or release. Per INV-013–015, INV-SC-005/006, US4/AC1–3, plan phases 7–8 and T087 protocol gap (partial, HIGH; F1). [depends T087; proposal tooling/design only]


T088 evidence: `docs/investigate-supported-comparison-proposal.md` and
`docs/evidence/investigate/supported-comparison-proposal.{md,json}`. Checkout-only planning tool
implements passive describe/check and explicit exclusive preparation of strict canonical proposal
92e27c4b…; no run operation or execution authority exists. Same five public questions/model/corpus/
root ceilings, 512 ordinary-turn and 2048 dedicated-synthesis maxima, alternating fifteen-slot
schedule and exactly one description delta are declared separately from unchanged T019. Early
native finishes remain within their original 512 turn; no post-result reclassification/retry is
proposed. Prompt/schema/routing/exposure differences are disclosed as configured-system comparison,
not causal framework superiority. Qualification/execution/human/source/cache/results/review fields
remain null; original executor rejects the format. A pre-implementation missing-script failure is
preserved; 31 new plus 99 existing checks pass (130), with Ruff/format347/mypy59. Exact canonical/
coercion/duplicate/extra/delta/limit/path/symlink/exclusive/hash/reference-drift/runtime-denial
boundaries pass. Source and installed observers agree under denied writes/network/DB/process
effects; 2,028 pins and both actual activation proofs stay exact. Fifteen original timely journals
and current source/journal/bundle reproduce read-only. Application fc2a9831…/lock9a3b277e… and Fixed
default/scoped Single enabled are unchanged. Missing Fixed2048, conditional description binding/
qualification and distinct comparison/recovery admission remain future runtime work; coherent
integration/source freeze and separately declared qualification/accounting precede any inference.
No model/source request, real root/scope/nonce, qualification/activation, acquisition/warmup/switch,
comparison, workflow, push or release occurs. Original T030/T020/T031, old failures/unknown charges,
fifteen original slots, eight human rows and source/semantic/scientific/release gates are retained.


## Phase 32: Convergence

The user approved continuation after the concrete T088 proposal/tool checkpoint. Implement this
prospective protocol separately; original T019/T030/T020/T031 and all historical results retain
their meaning. This is offline runtime engineering, not permission to execute either comparison.
Package changes intentionally stale the retained T086 activation proof. Complete the runtime
chain and verify producing identities before preparing any separately declared actual work.

- [X] T089 [US4] Implement only a distinct trusted Fixed report-2048 binding/workflow in `src/research_assistant/supported_fixed.py`, with meaningful fixture boundary tests in `tests/contracts/test_supported_fixed.py` and evidence in `docs/evidence/investigate/supported-fixed.{md,json}`. Bind the adopted T088 proposal hash, exact report allocation and one-report/no-retry policy into configuration/checkpoint identity. Preserve ordinary Fixed4000 and legacy comparison512 constructor/configuration/wires, original root ceilings or stricter requested limits, ownership/source/evidence policy, one reservation before actual model IO, known/unknown accounting and original-deadline/replay fences. Reject invalid/copied/coerced bindings, widened roots, mismatched queued/recovered roots and rehashed over-cap packets before dispatch; verify actual controlled wire/reservation/provenance and failures without a second generation. Constructors/imports/doctor stay passive. Expose no CLI/API comparison option or acceptance bypass. Preserve prior files/proofs/journals/charges, record current code/lock, run relevant standard checks and reload only the owned preview after verification for Fixed usability and stale Single reporting. No actual model/source request, new qualification/activation/scope/nonce, acquisition/warmup/switch, comparison, workflow, push or release. Per INV-007–015, INV-SC-003/005, US3/AC1–3, US4/AC1–2 and T088 matched-synthesis design (partial, HIGH; F1a). [depends T088; first bounded runtime task]
- [x] T090 [US4] Add a separately typed conditional research-description variant and its complete-wire/counting/profile/qualification identities for the T088 prospective protocol. Preserve all legacy mixed-variant refusals, public recipe constants and baseline wires; exactly one research-description leaf may differ between candidate arms, with forced synthesis schema/allocations/expectations unchanged. Use distinct comparison scope/linkage and no copied receipt or namespace-only fake policy. Test exact deltas, strict identity, source drift, original owned journal/deadline checks, cancellation/unknown charges and zero dependent scheduling on failure. Keep imports/readiness passive and perform no actual qualification, inference, public activation or original-plan rewrite. Per INV-005–012/013, INV-SC-002/003/005 and T088 (partial, HIGH; F1b). [depends T089]
- [x] T091 [US4] Implement distinct prospective manifest/factory/admission, provenance and scope-bound recovery for the T088 comparison using T089/T090. Authenticate immutable plan/current producing code/lock/settings/assets/sources, per-arm actual qualifications and attributed prediction/source/cache records before claiming any slot and again before dependent roots. Preserve public Single rejection of evaluation bindings and the original baseline barrier/executor. Exclusively record fifteen slots/creation intents and retain failures/partials/unstarted/unknowns; reject uncertain resend, replacement proof/scope, hidden retry/repair and late publication. Verify scheduler/recovery/report/claim denominators with fixtures only; no real execution or invented reviewer inputs. Per INV-007–015, INV-SC-003–006 and US3/US4 (partial, HIGH; F1c). [depends T090]
- [x] T092 [US4] Verify the completed offline prospective integration with standard full checks, relevant installed-wheel/read-only packaging and historical readers; record actual producing identities and truthful availability, preserving all prior assets/proofs/results/receipts/charges and original T019 status. No actual model/source request, qualification/activation, comparison, workflow, push or release. Per INV-001/011–015 and plan phase 8 (partial, HIGH; F1d). [depends T091]
- [x] T093 [US4] Prepare only the separately reviewable bounded qualification/execution prerequisites for the final verified prospective runtime: exact frozen source/lock/wires/settings/assets/pilot and distinct per-arm qualification scopes/ceilings/accounting/stop conditions, original journal/deadline checks and attributed human/source/cache records. Declare no readiness from old receipts, fixtures, approval or preparation; leave missing inputs null and stop before IO. Original T030/T020/T031/held-out/scientific/learning/release conditions remain independent. Any later real qualification, data-only activation or research execution needs its concrete separate declaration; none follows automatically from this task. Per INV-005/007–015, INV-SC-002–006 and T088 (partial, HIGH; F1e). [depends T092; preparation only]


T089 evidence: `docs/evidence/investigate/supported-fixed.{md,json}`. New library-only strict
FixedReportBinding/SupportedFixedWorkflow bind adopted proposal 92e27c4b…, exact 2048 maximum and
one-report/no-retry policy into configuration/checkpoint identity. No existing application file
is edited; default4000 and legacy512 configuration/wire/reader behavior remains exact. Lower root
limits are honored; invalid/copied/coerced/mixed/widened bindings, wrong queued/recovered roots,
rehashed over-cap packets and binding drift reject before dispatch/publication. Controlled calls
verify reservations/provenance and no second generation after unknown failure, cancellation or
uncertain recovery; original usage/deadlines persist. Full frozen suite: 2,190 passed/one actual-
model deselected (1675.04s); 155 focused, seven UI, Ruff/format351/mypy59 and 43 installed cases pass.
Offline wheel source/resources match; existing cached pinned build backend succeeds after a task
cache miss, with no dependency change. Source/installed read-only audits agree, preserving all
2,053 files, five old live bundles/journals, latest bundle and fifteen original timely journals.
Application fc239ddb… intentionally stales the retained 8cf07ea7… proof; lock9a3b277e… is unchanged.
CLI/API/UI show Fixed default/enabled and Single blocked; no refresh or copied qualification is
made. Owned preview PID58127 was verified/no live public root then replaced by PID52084 serving
verified frozen source on loopback8002; diagnostic routes remain public-owner404. No actual model/
source request, research root/scope/nonce, qualification/activation, acquisition/warmup/switch,
comparison, workflow, push or release occurs. T090–T093 remain; original T019/T030/T020/T031 and
human/source/semantic/scientific/release conditions are unchanged.


### T090 software checkpoint — 5 November 2026

Separately typed conditional research-description binding/counter and comparison
qualification identities/journal/serial-verification boundary implemented. All 62 prior
application files remain exact; new source `dd396c9b11239485a739d525b392adb75ba4d54b9e1390f6358198ca790203f2`, unchanged lock.
Ruff/format/mypy passed; full 2261 passed / 1 real-model deselected;
installed new-contract tests 71 passed. Matching passive audits preserve 2,090 prior pins,
15 timely historical roots, older unknown charges and the immutable stale Single proof.
No actual qualification/inference/source request/activation/comparison or public routing
change. No workflow/push/release. [Evidence](../../docs/evidence/investigate/conditional-description.md).
T091–T093 remain; original T019 and human/source/learning acceptance remain open.


### T091 software checkpoint — 6 November 2026

Distinct prospective manifest/admission, finite preparation producer, trusted per-slot factory,
root/checkpoint/provenance binding and exclusive fifteen-slot coordinator/recovery implemented.
Fixture verification preserves original scopes/deadlines/charges, unstarted/failure/partial
and claim denominators; uncertain dispatch/creation cannot resend or replace a root, and late
charges cannot publish. Public Single/original executor remain closed to these evaluations.
Frozen source `de40b96b23d0963b311e73bcf04fae41ca0d345aa52a282ee8a796cf0ce74024`, unchanged lock. Ruff/format/mypy passed;
default coverage 2,315 unique passes across an unchanged frozen prefix/remainder, one actual-model
excluded; installed 71 passed. An original 120-second fixture correctly expired
after a retained 1,082.918606-second wall-clock interval; it passed unchanged in isolation and
the complete 464-test remainder. This does not claim an uninterrupted default invocation pass.
Matching passive source/wheel audits preserve 2,119 pins, all 64 original application resources
current or archived, 15 historical timely roots and old unknown charges/proofs. Fixed stays
default; Single stays blocked stale. No actual qualification/inference/source request/activation/
comparison, human input, workflow, push or release.
[Evidence](../../docs/evidence/investigate/supported-comparison.md).
T092–T093 remain; original T019 and human/source/scientific/learning/release gates stay open.


### T092 integration checkpoint — 6 November 2026

Final offline prospective integration verified on unchanged T091 runtime/source/lock. Found and
fixed Docker COPY/context omission of comparison-public-fixtures.json: offline filtered-context
wheel fails before the fix, then succeeds; all 72 application resources and 14 shared inputs match
checkout/installed bytes. No Linux image build is claimed. Fresh Ruff/format373/mypy69 and three UI
checks pass; pinned unchanged T091 default coverage (2,315 unique cases across prefix/remainder,
one actual-model excluded) and 71 installed checks are reused explicitly, preserving the recorded
clock-gap failure/unchanged rerun. Fresh source/installed historical and passive import/help/doctor
audits match, preserving 2,219 artifacts, original timely roots/unknown charges and stale proof.
Fixed default/enabled and Single blocked stale; private diagnostic routes404. No actual IO,
qualification/activation/comparison/scope/nonce, workflow, push or release.
[Evidence](../../docs/evidence/investigate/prospective-integration-verification.md).
T093 preparation remains; original research/human/source/learning/release gates stay open.


### T093 prerequisite preparation — 6 November 2026

Prepared the checkout-only prospective prerequisite declaration and explanatory contract against
verified runtime f2170b0/integration3dd3d40, unchanged application de40b96b…/lock9a3b277e…. Pins exact
resolved settings, four local assets, current 50-paper/50metadata/42abstract/5full-text pilot and
index, protocols/bindings/profiles,36 exact native wires and distinct null-attempt scope templates.
Records original qualification/trial/execution ceilings, 128-vs-512/2048 allocations, original
journal/producer/deadline checks and all fifteen slots with stop/accounting conditions. Source and
isolated installed passive checks agree:36 wire files,6 incomplete templates rejected,2,245 prior
pins intact,zero forbidden effects/provider-source requests/runtime scopes. Missing actual native
chains/trials/current identity, human prediction/source/cache attribution and execution freeze stay
null; authorization/readinessfalse. No actual qualification/activation/comparison, hidden warmup,
workflow,push or release. [Contract](../../docs/prospective-comparison-prerequisites.md) and
[evidence](../../docs/evidence/investigate/prospective-prerequisites.md).
T089–T093 offline engineering/preparation is complete. Original T019/T030/T020/T031, protected
held-out work and source/semantic/scientific/human-learning/release gates remain open. Further
actual work needs its concrete separate declaration and missing inputs; it never follows from
preparation or blanket approval.


## Phase 33: Convergence

T093 completes offline preparation, not current native/trial/comparison evidence. The user's
6 November 2026 approval continues the bounded T093 native-only envelope. Human prediction,
source/scope and backend/cache inputs remain independently attributed facts, not supplied by
that approval. No trials, comparison, public activation, source/model acquisition, provider
switch, workflow, push or release follows from native qualification.

- [x] T094 [US1/US4] Implement and fixture-verify a checkout-only prospective native-qualification operator and a concrete immutable declaration for T093's two agent arms, exact frozen source/lock/settings/assets/pilot/protocol/wires and explicit distinct caller attempt identities. Preserve the frozen application package. Bind operator/declaration/prerequisite hashes, exclusively claim one invocation before dispatch, impose no more than the two original 1,320-second claims (2,640 seconds total), recheck producing identities, and stop all dependent phases/arms on failure/cancellation/unknown/late/replaced inputs. Checking/import/help must be passive; fixture evidence cannot qualify actual work. No automatic nonce, resume, replacement, retry, repair, warmup, trial, activation or research execution. Commit the verified harness/declaration before actual IO. Per INV-005/007–009/011–012/015, INV-SC-002/004, plan phases 4/8 and T093 (missing, HIGH; F1; first bounded contract).
- [x] T095 [US1] Execute only the current user-approved T093 native envelope through T094's frozen concrete one-shot declaration: baseline arm then description arm, each five counting / ten native research / three native synthesis probes, original 128-token wires, original phase/root/claim deadlines, at most 36 model calls / 28 roots / 4,608 requested output tokens overall, no hidden warmup/retry. Stop at the first unsuccessful gate; retain every failure, partial, unknown charge and unstarted phase/arm. Verify original owned journals/producer intents/source/model identities and record actual protocol-only outcomes without public activation, trial/comparison generation or human/source/scientific acceptance. No automatic new declaration or replacement scope after a failure. Per INV-005/007–009/011–012/015, INV-SC-002 and T093 (missing, HIGH; F2). [depends T094; current native-only approval]
- [ ] T096 [US2/US4] Assess the three still-missing current preparation trials using T093's exact question, arm bindings, original root limits and existing nine agent criteria. First prepare a separate concrete bounded trial declaration; actual generation requires its specific authorization and current actual native references for both agent arms. Retain original owned journals and every failure/unknown charge; Fixed permits one report call capped at 2,048, Single ordinary turns512/forced synthesis2,048 with early finish unchanged. Do not copy historical/fixture receipts, repair/retry/widen, activate public Single or infer scientific/human acceptance. Per INV-006–012/015, INV-SC-002–004, US2/AC1 and T093 (partial, HIGH; F3). [depends T095 current successful qualification; separate trial declaration/authority]
- [ ] T097 [US4] Execute and review the distinct T088 prospective fifteen-slot protocol only after current T095/T096 evidence, actual attributed prospective prediction/source-scope/cache records and a separately declared/authorized immutable execution freeze. Preserve all planned/failed/partial/unstarted slots, original deadlines and unknown charges, independent task/claim review denominators and undefined empty-claim precision. This does not execute or rewrite original T019/T020/T031, supply the eight human learning records, open held-out/source/scientific/release gates or justify framework superiority. Per INV-013–015, INV-SC-005–006, US4/AC1–3 and T093 (partial, HIGH; F4). [depends T096 and missing external inputs; no automatic generation]


T094 checkpoint: frozen checkout-only operator/concrete native declaration verified and ready for
T095 only after this checkpoint commit. Final17 operator fixtures pass; ten unchanged producer
cases passed in the preceding26-case batch. Public-observation retention RED then GREEN, passive
source/installed preflight agreement, Ruff/format/mypy69 and2,296 preserved pins. No application
source change, actual model/source IO, qualification scope, trial/comparison/activation, human
input, workflow,push or release. [Declaration](../../docs/investigate-prospective-native-qualification-plan.md)
and [evidence](../../docs/evidence/investigate/prospective-native-operator.md).


T095 one-assessment checkpoint — 6 November 2026: the frozen native-only invocation stopped at
its first baseline counter gate with model_transport_error before model identity/chat dispatch.
Original ledger:1 settled model attempt,0 reported input/output,0 tools,0 unresolved. All claim/
phase/root/journal/deadline identities and timely reconciliation verified query-only. The other
five phases remain unstarted; variant scope/proof/evidence absent. No TCP11434 listener was reported
by post-failure local inspection. Source/installed passive checks reject the consumed invocation;
no retry,service start,new scope,trial/comparison/activation,warmup,source acquisition,workflow,push
or release. All2,296 prior pins and frozen operator/declaration/test/plan files retain their hashes.
[Actual outcome](../../docs/evidence/investigate/prospective-native-qualification.md).
The assessment/stop is recorded; current native qualification has NOT passed. T096/T097 remain
blocked by that actual gate and their own declaration/human/source/cache conditions. A restored
existing endpoint and a separately concrete fresh declaration/authority are required before any
new qualification; the consumed scope/deadline cannot be reused. Original gates remain open.


## Phase 34: Local model service restoration

The user approved continuation after T095 reported an unavailable existing local endpoint.
The consumed T095 declaration and original failed root remain immutable. This scope permits
restoring the already installed service and inspecting metadata; it does not permit model
acquisition, a tag/digest substitution, runtime/provider change or an automatic replacement run.

- [x] T098 [US1/US2] Restore only the existing Ollama0.40.11 service on127.0.0.1:11434 under the current continuation approval, preserving existing model/key assets and disabling startup pruning/cloud access. Record ownership and original manifest fingerprints, perform metadata-only model identity checks, and retain a mismatch/unavailable result without modifying expected identity, assets, tags or old qualification. No inference, downloads, upgrade, login/startup registration or public listener. Per INV-003/005/007/011/015, INV-SC-002/004, T095 and plan phase8 (partial, HIGH; service availability; first bounded contract).
- [x] T099 [US1] Only if restored live model/tag/digest/runtime/template match the frozen T093 requirement, prepare/commit a separate concrete fresh native-only declaration for the current approval and execute it once through the unchanged T094 operator. Use new explicit caller identities, preserve the consumed T095 attempt, retain all original128-token wires, five/ten/three phases, per-root/phase/claim ceilings, at most36 model calls/28 roots/4,608 requested output tokens, and stop at the first unsuccessful gate. No retry/replacement after this attempt, warmup, trial/comparison, public activation, provider/model change, source acquisition or human/research acceptance. Per INV-005/007–009/011–012/015, INV-SC-002 and T093/T095 (partial, HIGH; separately fresh assessment). [depends T098 verified matching identity; no automatic execution after mismatch]


T098 checkpoint —6 November2026: existing installed Ollama0.40.11 restored on owned loopback
PID18652/port11434 with startup pruning/cloud disabled. Metadata-only frozen-adapter inspection
matches the pinned model/digest/template/tokenizer/context; original manifest unchanged. No model
pull,upgrade,tag change,boot registration,inference or warmup. All2,333 prior pins and T095's failed
root/charges/deadline remain intact. Fresh source/installed read-only checks and Ruff/format/mypy
pass. [Restoration](../../docs/evidence/investigate/model-service-restoration.md).
A separate fresh T099 declaration is prepared at
[the bounded plan](../../docs/investigate-restored-native-qualification-plan.md), to be committed
before native-only execution. T096/T097 and all human/source/research/release gates remain open.


T099 actual native checkpoint —6 November2026: both fresh comparison agent scopes passed all
five counting/ten native research/three native synthesis probes on the restored pinned model.
Total36 model calls across28 original roots;111,380 input/1,329 output tokens, 22 tool attempts,
zero unresolved usage. Two expected frozen-text negative controls remain charged fatal errors.
Source/isolated installed audits agree on all original tasks/owners/contexts, producer intents,
reservations and root/phase/claim/operator deadlines; all36 sanitized public observations retained.
Completed invocation reuse is rejected without IO. All2,333 prior pins and the model manifest remain
unchanged. T095's failed scope/deadline/zero-token attempt is not retried, refreshed or reclassified.
[Evidence](../../docs/evidence/investigate/restored-native-qualification.md).
This T099 current native success supplies T096's qualification precondition; the historical
T095 outcome remains failed. T096 still needs its separately concrete guarded-trial declaration
and authority. T097 still needs actual trials, attributed prediction/source/cache inputs and
its own execution freeze/review. No trial/comparison/activation,hidden warmup/retry,source
acquisition,provider switch,human/source/scientific acceptance,workflow,push or release occurred.
Fixed remains default; public Single stays blocked. All original and protected gates remain open.


T096 preparation checkpoint —7 November2026: a separate concrete three-trial declaration and
checkout-only one-shot operator are prepared under the current continuation approval. Application
package/native proofs remain unchanged. Eighteen boundary fixtures pass; the31-case preceding
batch also verifies the synthetic original-journal/strict-criteria reader and17 native operator
fixtures. Source/isolated installed passive preflight agree with zero forbidden effects. All2,606
prior pins and a central database preimage/original-row snapshot are retained. This checkpoint
has no trial generation or acceptance; commit before the explicit bounded assessment.
[Trial declaration](../../docs/investigate-prospective-preparation-trials-plan.md).


T096 actual assessment checkpoint —7 November 2026: the separately frozen/committed three-trial
invocation stopped after Fixed returned an insufficient report with 0 findings / 0 citations.
The original citation requirement failed; both agent arms remain unstarted. Original partial
root/report/bundle and all seven settled reservations retained: 1 model call, 10,364 input / 103
output tokens, 6 tools, 0 unresolved, no retry/overrun/late publication. Source/isolated installed
audits agree; 2,606 prior pins and every old domain row remain unchanged. Consumed reuse rejected.
No replacement declaration, comparison/public activation, source/model acquisition, human/source/
scientific acceptance, workflow,push or release. T096 remains open with no accepted current trial;
T097 retains this gate plus independent prediction/source/cache attribution and its own freeze.
[Actual stopped assessment](../../docs/evidence/investigate/prospective-preparation-trials.md).

### T096 continuation: first bounded coverage-audit contract

The user's next 7 November 2026 approval continues offline diagnosis of the stopped trial.
Implement `scripts/inspect_preparation_coverage.py` with self-contained controlled tests and
`docs/evidence/investigate/preparation-coverage.{md,json}`. Trace literal registered paper-ID
mentions through the saved ranked hits, selected papers, retained/candidate passages and exact
supplied packet. Distinguish search/selection, retrieval, packing and model-response boundaries;
literal mentions are observations, not parsed permission or semantic user intent. Verify portable
hash/record linkage without calling it original-source/journal authenticity or current readiness.
Use the existing T096 original-owned-journal audit and immutable artifact hashes separately.

Reads/import/help must perform no generation, source acquisition, database migration or writes.
The explicit reader emits a bounded metadata-only result to stdout and has no execution/retry/
repair/activation route. Test prefix collisions, absent/negated mentions, each coverage boundary,
missing/inconsistent objects and changed/traversing/symlink references before implementation.
Preserve application code, all T093/T096 declarations/operators, original failure/criteria,
source/model assets, old database rows and both unstarted arms. No new model call or replacement
scope, changed question/retrieval policy, provider switch, public activation, human/source review,
comparison, workflow, push or release follows. This supports INV-001/010–012/015, US3/AC3,
INV-SC-003/004 and the still-open T096; it does not complete the three preparation trials.


T096 offline coverage checkpoint —7 November 2026: implemented the passive preparation-bundle
reader and verified all six coverage boundaries. The named registered paper was rank ten, outside
Fixed's selected first five; no passage from it was retained or supplied. All 16 other candidate
passages reached the model, with zero packing omissions. This identifies a selection gap, not
model abstention causality or semantic correctness. Source/isolated installed read guards agree;
67 affected tests (26 new) and lint/format/mypy pass. All 2,664 prior pins and current database
bytes are unchanged. App, frozen declarations/operators, failed citation gate and both unstarted
arms remain intact; no generation, new scope, retry, acquisition, activation or comparison.
[Diagnosis and next prerequisite](../../docs/evidence/investigate/preparation-coverage.md).
Resolve the frozen paper-specific question versus Fixed top-five routing mismatch before any
separately declared new assessment; no automatic policy change or replacement run follows.
T096/T097 and all original independent acceptance/learning/release gates remain open.

## Phase 35: Explicit Fixed paper selection

The user's next approval continues correction of the diagnosed selection gap. The inherited
Discover US2 selected-paper contract is incomplete in `ResearchRequest` and the fixed executor;
this is general explicit selection, not a special case for the failed trial's paper.

- [x] T100 [US2] Implement the bounded [explicit-selection design](../../docs/fixed-paper-selection-design.md): optional ordered one-to-five registered `paper_ids` in Fixed requests, strict validation and reserved source-verified selection with existing filters; preserve default canonical request/wire bytes and keyword routing. Carry selection through CLI/API and accessible search-result controls; reject it for Single and frozen comparison/preparation builders. Verify scope, invalid IDs/filter conflicts, no substitution, source integrity, original ledger/deadline/recovery, historical bundle reads and changed-source qualification rejection with synthetic inputs before any actual generation. Preserve old application preimages, all original journals/source/model assets/declarations/operators/failed and unstarted outcomes; no migration, dependency change, actual model/live-source IO, automatic refresh/retry, public activation, comparison, workflow, push or release. Per INV-001/007–012/015, inherited Discover US2/DSC-006/011, Constitution I–V (partial, HIGH; first bounded correction contract).


T100 checkpoint —7 November 2026: explicit Fixed paper selection is implemented through an
opt-in strict request subtype, reserved corpus/filter/source-verified selection, CLI/API and
accessible search-result controls. Default request/schema/wire and original Single checkpoint
schema remain unchanged; frozen comparison builders deny the new input. Selected scope binds
packing, original ledger/deadline and recovery without repeat/substitution. All2,403 default cases
pass in three disjoint manifest-verified partitions;10 UI cases, Ruff/format/mypy and passive
source/installed compatibility checks pass. The initial Single schema regression was corrected
without changing its expectation; failed/selector logs retained. Wheel72 resources/14 shared inputs
match; existing locked dependencies reused read-only after offline cache resolution was unavailable.
All2,680 prior pins preserved, including ten active source replacements archived in72 original
resource preimages. Original database/journals/assets/declarations/operators and failed/unstarted
trial outcomes are unchanged. No actual-model/live-source request, qualification refresh, activation,
comparison, human/source/scientific acceptance, workflow,push or release.
[Evidence](../../docs/evidence/investigate/fixed-paper-selection.md).
Current source differs from T099/T096; their original native results are historical and cannot
qualify the new source. T096/T097 remain open. A separate selection-aware preparation protocol and
matching qualification are prerequisites before new actual work; no automatic replacement follows.

## Phase 36: Selection-aware preparation prerequisites

The user approved continuation on 8 November 2026 after T100. Follow the separate
[bounded protocol design](../../docs/selected-preparation-protocol-design.md); old trial/proposal
and actual/human/source/release gates retain their original meaning.

- [x] T101 [US1/US2] Prepare and fixture-verify a strict selection-aware checkout protocol and new current-source native-only operator/declaration. Bind current code/lock/settings, explicit Fixed selection and original Single question/corpus, unchanged arm/profile/binding identities, T093's immutable native-wire/assets/pilot reference and all 36 freshly reconstructed native wire hashes. Keep old operators, snapshots, attempts and comparison admission unchanged. Passive import/help/check must have zero writes, database opens, provisioning or network/model IO. The new native action has only two caller-declared 5/10/3 chains, 128-token probes and original 36-call/28-root/4,608-output/2,640-second ceiling, exclusive one-shot claims and stop/accounting/observation retention. Commit the tested protocol/operator/concrete declaration before actual IO. No trial, activation, comparison, acquisition, provider switch or human/scientific acceptance. Per INV-001/005/007–012/015, plan phases4/8 and T096/T100 (partial, HIGH; first bounded contract).
- [x] T102 [US1] Execute the approved current-source native-only declaration once after T101 verification/commit and matching existing-service metadata. Preserve original root/phase/claim/operator deadlines, intents, owners, wire allocations, reported/unknown charges, safe observations and all unstarted phases. Stop at the first unsuccessful gate; no retry/replacement/repair/warmup or changed expectation. Verify actual original journals and source/installed passive readers before recording protocol-only outcomes. Do not execute selection-aware trials, activate Single or compare research systems from this qualification. Per INV-005/007–009/011–012/015, INV-SC-002 and the current approval (partial, HIGH). [depends T101; native-only scope]

T101 checkpoint —8 November 2026: strict selection-aware protocol and separate current-source
native-only operator/declaration are fixture-verified. All131 affected cases and31 new operator
cases after the passive fix pass; Ruff/format/mypy pass. Source/installed passive readers agree on
36 reconstructed native wires, registered selection, settings/assets/source/index and2,806 prior
pins with zero forbidden effects. The guard caught a database-opening index helper before any
connection; corrected with file-only checks, retaining the unused draft and failure. Application/
lock, old operators/attempts/failures and comparison admission are unchanged. Concrete declaration
is frozen for commit before IO. No native/trial/comparison/activation or human/source/scientific
acceptance at this software checkpoint.
[Evidence](../../docs/evidence/investigate/selected-preparation-protocol.md).

T102 checkpoint —8 November 2026: the declaration committed in 8859c17 ran once against the
matching existing pinned service. Both current-source native chains passed 5/10/3. Original 28
owned roots and 36 calls account for 111380 input/1329 output
tokens, 22 tool attempts and 0 unresolved charges. Both expected unavailable
frozen-text controls remain charged; 36 safe observations match phase evidence. Independent
source/installed passive audits agree on original ownership, reservations, operation IDs,
root/phase/claim/operator deadlines and 2,806 prior pins; consumed declaration is rejected without
effects. Old declarations/results/failures and unstarted T096 agents are unchanged. No research
trial, comparison, public activation, human/source/scientific acceptance, acquisition, workflow,
push or release. Selected preparation trials need their own typed executor/concrete declaration;
T096/T097 remain open. [Evidence](../../docs/evidence/investigate/selected-preparation-native.md).

## Phase 37: Selected-paper preparation trial executor

The user approved continuation after T102 on 8 November 2026. Follow the separate
[trial design](../../docs/selected-preparation-trials-design.md); native qualification remains
protocol evidence and does not accept research or refresh the old T096 declaration.

- [x] T103 [US1/US2] Implement and fixture-verify a checkout-only selected preparation trial operator and strict concrete three-root declaration. Bind T101 protocol/T102 actual native references and unchanged current source/lock/settings/model. Give selected Fixed its own typed scope/root/intent/owner and explicit request, report-2048 allocation and ordinary reserved pipeline; deny old comparison impersonation. Reuse sealed agent admission/original inputs, bindings, allocation/early finish and all nine criteria. Check frozen inputs at root/tool/publication/model-RPC gates. Preserve original per-root budgets/deadlines, failed reports, usage and safe artifacts; stop subsequent arms on first failure/unknown/cancel/late/changed input; no nonce generation, resume, retry, repair, replacement or warmup. Verify strict records/paths, fixture rejection, unchanged authority, source/installed passive readers and local standard checks. Commit the tested operator/declaration before actual IO. Per INV-001/007–012/015, Constitution I–V and T101/T102 (partial, HIGH; first bounded contract).
- [x] T104 [US1/US2] Run the separately declared selected preparation batch once after T103 verification/commit and matching existing-service metadata, under this approval and unchanged three-root/21-call/60,000-input/10,048-effective-output envelope. Archive central database preimage before appending roots; preserve historical T096 original records/reservations and all other assets/journals/pins. Audit actual original owned ledgers/deadlines, safe artifacts, reported/unknown charges and every failed/unstarted outcome with matching passive source/installed readers. Stop first unsuccessful gate with no automatic retry/replacement. Record protocol outcomes separately from quality/human/source/scientific acceptance; no public activation, comparison, acquisition, workflow, push or release. [depends T103]

T103 checkpoint —8 November 2026: selected preparation executor and concrete three-root
declaration are verified with 112 affected cases plus Ruff/format/mypy. Source/installed
passive readers agree on current actual native proofs and 3,097 prior pins with no forbidden
effects; existing journals are query-only. Selected Fixed has a separate typed scope/root/intent/
owner, original reserved pipeline and one 2048 report; agents keep sealed admission and all nine
criteria. Frozen checks guard source-tool reservation, model RPC and publication. Central database
preimage is hash-bound before IO; no trial ran. Historical helper preimage and all development
failures retained. Application/lock, old declarations/expectations/T096 outcomes unchanged. Commit
tested inputs before the declared assessment. No activation/comparison or human/source/scientific
acceptance. [Evidence](../../docs/evidence/investigate/selected-preparation-executor.md).

T104 checkpoint —8 November 2026: one declared batch executed from software checkpoint
5aa7ba4ab0f79b945be701a07e928ea072dcc644. Outcome: selected_preparation_stopped_first_unsuccessful_gate; phases
selected_fixed_report2048=failed, single_required_gaps=unstarted, single_variant=unstarted. Original
1 started roots retain 1 model/2 tool attempts,
3072 input/210 output reported/reserved tokens and
0 unresolved charges. Source/installed audits and consumed guards agree on
original ledgers/deadlines, safe observations, historical T096 task/reservations/zero citations
and its two unstarted agents. Active database appended new roots; exact pre-run bytes remain
in the declaration-bound preimage and all other historical pins stay intact. No retry/repair/
replacement/warmup, changed expectation, comparison, public activation or human/source/scientific
acceptance. T096/T097 and independent gates remain open.
[Evidence](../../docs/evidence/investigate/selected-preparation-trials.md).

## Phase 38: Source-linked review of the stopped selected report

The user approved continuation after T104. Follow the
[bounded review design](../../docs/selected-report-review-design.md). Correct selection/packing and
settled usage do not supply the missing cited finding or semantic/source acceptance.

- [x] T105 [US1/US2] Implement and fixture-verify a passive checkout selected-report inspector with strict hash-bound bundle/draft references, complete checkpoint/packet/public-response linkage, supplied passage text/levels/locators and exact-quote draft validation using existing structural rules. Drafts must remain explicitly agent-authored/unreviewed and cannot impersonate actual model reports, human review, readiness or qualification. Reject malformed/coerced/extra authority fields, changed hashes, unsupported IDs/levels, quote tampering and unsafe paths; import/help/inspect have zero writes, DB opens, networking, provisioning or model IO. Build a concrete source-linked candidate from T104's already supplied METHODS paragraph, request a specific semantic judgement and record only a reply actually supplied. Preserve all prior pins/preimages, current database bytes, app/lock, operators/declarations, failed/unstarted outcomes and citation gate. Verify source/installed passive output, local checks and a bounded consistency review, then commit. No generation, retry/replacement, prompt/schema/source tuning, activation, comparison or human/scientific/learning acceptance from fixtures or generic approval. Per INV-001/010–015, Constitution I–V and plan phases7/8 (partial, HIGH; first bounded contract).

T105 checkpoint —8 November 2026: passive selected-report inspector, strict quote-anchored
agent draft and concrete source-review worksheet implemented. All 63 affected cases,
including 17 new review cases, plus Ruff/format/mypy pass. Guarded source/installed inspection
agrees on original context/public JSON and draft, with zero writes/DB/network/process/model IO
and 3,194 prior pins unchanged. Provider optional-field handling and caller reference-path mistakes
were corrected before final checks, retaining original logs/preimages and draft contents.
A specific source-judgement question was sent; no verdict is recorded without an actual reply.
Candidate remains agent-authored/unreviewed; actual model zero findings/citations and all original
failed/unstarted outcomes remain unchanged. No application/lock/schema/gate change, generation,
tuning, new attempt, activation/comparison or human/source/scientific/learning acceptance.
[Worksheet](../../docs/selected-report-source-review.md);
[evidence](../../docs/evidence/investigate/selected-report-review.md).

## Phase 39: Offline one-variable Fixed policy proposal

The user approved continuation after the concrete T105 worksheet. Record the precise instruction
against that context without inventing personal audit, scientific/learning acceptance or an
unstated semantic verdict. Follow the [bounded proposal design](../../docs/fixed-policy-proposal-design.md).

- [x] T106 [US1/US2] Implement and fixture-verify a passive checkout-only Fixed report-policy proposal preparer. Bind the original selected bundle/draft/worksheet, a narrowly scoped exact-wording continuation receipt and current app/lock/settings/counter profile. Preserve original wire bytes as control; derive a generic candidate with only the system-message addition, with no answer/quote/source-specific cue and no changed schema/request/evidence/options/ceilings. Verify conservative local counts/control identity and original context/input/output limits, then demonstrate current PackedEvidence rejects the candidate. Reject malformed/coerced/extra authority fields, unsafe or changed refs, quote/context linkage errors and scope inflation. Import/help/prepare must have zero writes/DB/network/provisioning/model IO. Preserve all original assets/pins/database bytes, failures/unstarted outcomes and app/lock/native/operator/declaration bytes. Produce guarded source/installed-equal artifacts and a concrete non-execution proposal; run meaningful local checks and commit. No attempt ID, execute/retry/repair/replacement, actual prompt tuning, model-quality/human/scientific acceptance, activation/comparison/acquisition/workflow/push/release. Per INV-001/010–015, Constitution I–V, T104/T105 and plan phases7/8 (partial, HIGH; first bounded contract).

T106 checkpoint —8 November 2026: strict offline Fixed policy preparer and concrete paired
wire proposal implemented. All 43 affected cases, including 20 new cases, plus Ruff/format/mypy
pass. Source/installed guarded outputs agree on one system-content delta and conservative
4138/4194 estimates (+56); original output/context/root limits fit.
Current packet validation rejects the candidate. User's exact continuation wording is recorded
for offline preparation without claiming a personal audit or unstated semantic verdict. All 3,229
prior pins/current database bytes, unreviewed draft/pending record and failed/unstarted outcomes
remain unchanged. No app/lock/default prompt/schema/gate change, new attempt, model/source IO,
execution, tuning, qualification, activation/comparison or scientific/learning acceptance.
Future actual action needs versioned private packet/runtime/qualification, source-review basis
and a separate bounded declaration. [Proposal](../../docs/fixed-policy-proposal.md);
[evidence](../../docs/evidence/investigate/fixed-policy-proposal.md).

## Phase 40: Versioned private Fixed policy contract

The user approved the next private runtime step after T106. Follow the
[contract design](../../docs/fixed-policy-runtime-design.md). This foundation supplies no model
execution bridge or qualification and does not reinterpret old failed/unstarted outcomes.

- [x] T107 [US1/US2] Implement and fixture-verify separate strict private policy binding/runtime identity/packet/pair records and pure sequential root-budget admission. Rebuild source-equivalent control/candidate packets with an explicit fresh producer, exact generic policy, one system-content delta, current conservative counts and original ceilings. Preserve default PackedEvidence validation, app/lock, agent/native/default wires and original receipts; reject all private/candidate records at the old packet boundary. Deny changed binding/root/request/context/profile/wire, captured-producer replay, duplicate/out-of-order stage, unknown/unsettled usage, cancellation/expired or changed original deadline and insufficient cumulative input/output/context. Output admission forecasts with dispatch=false; legacy/fixture/dictionary passed markers cannot open a model bridge. Verify deterministic source/installed-equal zero-effect previews with explicit non-executing preview identities/relative clock, all prior pins/database unchanged, local checks and a bounded consistency review; commit actual evidence. No actual root/attempt/model IO, new qualification, retry/repair/replacement, default/schema/gate change, semantic/source/scientific/learning acceptance, public activation/comparison/acquisition/workflow/push/release. Per INV-001/007–015, Constitution I–V and T106 (partial, HIGH; first bounded contract).

T107 checkpoint —8 November 2026: separate versioned private packets/identity and pure
sequential root-budget contract implemented. All 79 affected cases, including 36 new cases,
plus Ruff/format/mypy pass. Source/installed zero-effect previews agree with explicit fresh
producer/relative example clock, conservative 4113/4169 counts and 3,259 prior
pins/database bytes unchanged. Captured root not replayed; default validator rejects both new
envelopes and unwrapped candidate. Original deadline/ownership/context, 20k input/4k output/120s
and strict sequential settlement/capacity checks retain original limits without 4096 up-front
output or retry/widening. Legacy/passed markers cannot grant execution; all forecasts deny
dispatch and perform no reservation. No app/lock/default/agent/native/gate change, actual root,
model/source IO, qualification, tuning or semantic/scientific/learning acceptance. A dedicated
qualified execution bridge remains separate work.
[Evidence](../../docs/evidence/investigate/fixed-policy-runtime-contract.md).

## Phase 41: Private policy protocol producer

Follow the [bounded qualification design](../../docs/fixed-policy-qualification-design.md).

- [x] T108 [US1/US2] Implement and fixture-verify an executable checkout-only private policy protocol producer and independent query-only verifier, with strict concrete declaration, public positive/empty-passage cases, original owned ledger/clocks, sequential control/candidate reservations, pinned transport/identity, safe public observations and preserved known/unknown usage on every failure. Deny replay/resume/retry, changed inputs, fixture-to-actual impersonation and any research execution grant from this protocol. Import/help/check stay passive; preserve all old pins, app/lock/central database and failed/unstarted outcomes. Verify local standard checks and source/installed parity, record actual evidence and commit the software/declaration before actual model IO. Per INV-001/007–015, Constitution I–V and T107 (partial, HIGH; first bounded contract).
- [x] T109 [US1/US2] After T108 verification/commit and matching existing local-service metadata, execute its separately declared public synthetic protocol qualification once, at most two roots/four model calls, stopping first unsuccessful gate. Independently audit original ledgers, clocks, safe outputs, charges and unstarted stages; preserve failures without criterion changes, retry or replacement. Record actual protocol evidence separately from research quality and human/source/scientific/learning acceptance. No research calibration or public activation. [depends T108]

T108 checkpoint —8 November 2026: executable private public-protocol producer and independent
query-only verifier implemented. All 86 affected checks (30 new) and Ruff/format/mypy pass.
Source/isolated-installed passive outputs agree with zero forbidden effects and 3,285 prior
pins/central database unchanged. Concrete two-root/four-call declaration prepared but unconsumed;
sequential original reservations, strict clocks/ownership/identity and known/unknown charges are
verified under failure, cancellation and tampering. No fixture/legacy/research grant, app/default/
lock change, actual model IO or research/human/source/scientific acceptance. Commit this software
and declaration before the separately recorded actual protocol run.
[Evidence](../../docs/evidence/investigate/fixed-policy-qualification-software.md).

T109 checkpoint —8 November 2026: one declared actual public protocol invocation executed from
1f1fa5e, stopping on the first control positive-criterion failure. Original control returned
schema-valid insufficient, zero findings/citations and one gap despite one supplied synthetic
metadata passage and zero omissions. One model/zero tools, 661 input/48 output, zero unresolved;
original owned ledger/clock/identity and safe output independently agree in query-only source/
installed audits. Candidate and empty case remain unstarted; no retry/replacement or expectation
change. All 3,321 prior pins and app/lock/central database unchanged. Actual qualification remains
failed, with no protocol proof or research/source/human/scientific/learning acceptance. Candidate
policy performance was not measured. Further engineering must preserve this consumed attempt.
[Evidence](../../docs/evidence/investigate/fixed-policy-qualification-actual.md).

## Phase 42: Candidate-specific public qualification

The user's “finish it” instruction authorizes continued implementation. Follow the
[candidate design](../../docs/fixed-policy-candidate-design.md), preserving the stopped T109
paired experiment and its original criteria. No failed control is reclassified.

- [x] T110 [US1/US2] Implement and fixture-verify a strict candidate-only public protocol producer/declaration and independent query-only verifier, reusing T107 packets and unchanged T108 public positive/empty criteria. Bind current code chain/app/lock/settings/model/profile, parent failed evidence, exact policy/fixtures, fresh caller invocation and original owned roots. At most two one-chat roots/2048 output each; preserve charges, safe outputs, original clocks and failures; stop subsequent roots on any failure. Deny fixture/legacy grants, replay/resume/retry, drift and research/public activation. Verify passive source/installed parity and old pins, local checks and commit the concrete declaration before actual IO. Per INV-001/007–015 and Constitution I–V (first bounded contract).
- [x] T111 [US1/US2] Execute the separately committed candidate-only public declaration once after matching existing local metadata. Retain first-failure stop, original accounting and unstarted cases; independently audit source/installed journals and issue actual protocol evidence only on both unchanged criteria passing. Preserve T109 and all past outcomes; no automatic research/default/public activation. [depends T110]

T110 checkpoint —8 November 2026: separate candidate-only public qualification producer and
query-only verifier implemented; 18 new cases and Ruff/format/mypy pass. Source/installed
passive outputs agree with zero forbidden effects and 3,340 old pins unchanged. Exact positive/
empty criteria and T109 failure preserved; app/lock/defaults/central DB unchanged. Concrete two-
root/two-call declaration prepared but unconsumed. User's “you decide” paragraph delegation is
recorded as agent-supported judgement, without human/scientific/learning acceptance. Commit the
software/declaration before actual public candidate qualification.
[Evidence](../../docs/evidence/investigate/candidate-policy-software.md).

T111 checkpoint —8 November 2026: committed candidate-only declaration executed once. Positive
candidate returned schema-valid insufficient with zero findings/citations and five gaps; unchanged
criterion failed and empty case stayed unstarted. One model/zero tools, 716 input/133 output,
zero unresolved. Source/installed query-only audits agree on original owned clocks/reservation/
identity and wire/response. All 3,366 pins/central database/app/lock/defaults unchanged. Reader-only
stage metadata corrected with preimages preserved. No retry, candidate promotion, qualification,
research/public activation or human/scientific/learning acceptance. Continue independent existing
Single readiness engineering; preserve this consumed failed candidate experiment.
[Evidence](../../docs/evidence/investigate/candidate-policy-actual.md).

## Phase 43: Complete current supported Single

Follow the [completion design](../../docs/current-single-completion-design.md). The current-source
refresh of T085/T086's unchanged recipe is independent of failed Fixed/candidate experiments and
does not adopt their policy or alter their criteria. User instructed “finish it”.

- [x] T112 [US1/US2/US3] Implement/verify a strict current supported-recipe scope/declaration and checkout operator, reusing original core phases and frozen original-wall/journal/wire verifiers. Bind operator/helper/config/model/source/code/lock/settings, caller scope and central database preimage. Enforce exclusive serial phases, per-RPC frozen/owned-root checks, original limits, first-failure stop and independent producing proofs. Test drift/order/replay/deadline boundaries; verify source/installed passivity, prior pins and local checks. Commit concrete software/declaration before actual IO. No new policy or public activation. [first bounded contract]
- [x] T113 [US2/US3] Execute T112's committed current scope once after matching existing service metadata, at most 28 model calls across original 15 roots and four phases. Preserve all charges/failures/unstarted stages and central DB preimage; audit original journals/deadlines/receipt/result/live cited bundle and original nine criteria with independent source/installed readers. Stop first unsuccessful gate; no automatic retry/replacement/public-owner smoke or activation. [depends T112]
- [x] T114 [US2/US3] Only on genuine successful T113 proofs, complete the separate explicit data-only activation with the existing publisher and exact 22-reference proof. Preserve old active pointer bytes in a bound preimage, revalidate every input/journal and return/passive availability/owner isolation before recording completion. Keep Fixed default and scientific/human/learning/comparison gates separate. No generation, workflows, push or release. [depends T113]

T112 checkpoint —8 November 2026: current unchanged supported-Single scope/operator and concrete
declaration verified with 197 affected cases (12 new/current revision reverified), Ruff/format/mypy.
Source/installed passive context agrees with zero forbidden effects and 3,388 prior pins/central
DB unchanged. Exact native wires/counter/assets prepared and central DB preimage bound before IO.
Original T084 wire/wall/journal/receipt/live-bundle helpers and core scoped producers reused; no
Fixed candidate adoption or gate relaxation. Real passive preparation path error corrected before
IO, retaining logs. Commit this scope before once-only T113; no actual roots/model requests,
activation/comparison or human/source/scientific/learning acceptance.
[Evidence](../../docs/evidence/investigate/current-single-software.md).

T113 checkpoint —8 November 2026: current unchanged supported recipe passed once from eaddff0:
counter5/5, research10/10, synthesis3/3 and all nine actual-agent criteria. 20 models/12 tools,
61458 input/998 output, zero unresolved; 100 guarded HTTP requests/15 original timely roots.
Source/installed query-only audits independently agree on original journals, scoped producing
proofs and live cited partial bundle. One diagnostic task appended; all 40 old central tasks/rows
match the exact preimage and all 3,417 prior pins are preserved with explicit database alias.
No retry, new Fixed policy, public-owner smoke, activation/comparison or human/scientific/learning
acceptance. T114 data-only publisher remains separate.
[Evidence](../../docs/evidence/investigate/current-single-actual.md).

T114 checkpoint —8 November 2026: exact 22-reference current supported Single proof published
through existing data-only API after independent T113 success. Source/installed query-only
revalidation and returned/immutable/active proofs agree; CLI/API HTTP200/browser confirm Single
enabled with Fixed default. Owner isolation passes and no public-owner smoke or model request
occurred. All 3,571 pins preserved, with old active bytes archived; source/lock/central database/
model/defaults unchanged. Initial stdout-marker bookkeeping failure corrected before publication,
retaining preimages and the exact candidate. No legacy/comparison/human/scientific/learning or
release acceptance. Supported Investigate engineering is usable; later guide milestones and
independent research/human records remain explicit.
[Evidence](../../docs/evidence/investigate/current-single-activation.md).

## Guide interface closure — 9 November 2026

- [ ] T115 [US1/US3] Implement guide §15 CLI parity per `docs/guide-closure-design.md`: first test missing public MCP command/real separate-process initialization-discovery-call-close and exact direct payload/original charges; add a passive public `mcp --corpus` wrapper over existing locked MCP2.3.0/frozen ResearchTools with one host-owned zero-model root, original limits, root lease, stderr-only startup and explicit cleanup. Add `run --mode coordinated|coordinate` and existing-owned-queued `run --task` aliases without changing native schemas, request/limits/deadline or supported gates. Reject mixed new-request arguments, foreign/mode/evaluator roots and client ownership. Preserve private protocol behavior and unavailable modes. Run affected checks and record evidence; no actual inference, acquisition, migration, dependency change, workflow or release. [INV-004/007/008/011/015/016; first bounded contract]
