# Investigate convergence — 31 October 2026

**Outcome: tasks appended; feature acceptance remains open.** This is a present-state assessment
against the active specification, plan, tasks and constitution. It is not a branch comparison or
an acceptance inferred from commit history. The convergence command appended Phase 8 (T030–T032)
without modifying prior task bytes or application code. Subsequent bounded implementation completed
T032's current-document corrections and T022's reporting work; T030 and T031/T020 remain open.

Scope: fifteen functional requirements, six success criteria, thirteen story acceptance scenarios,
eight edge cases, eight plan design phases and five constitution principles. Source assessment was
bounded to the named tool/transport/runtime/state/evidence/control/comparison components and their
existing tests. The current 688-test suite, seven UI checks and installed/runtime reproduction
provide software evidence. This is not a fresh independent scientific/source/security audit.
No convergence extension hooks are configured.

| Finding | Type / severity | Evidence | Disposition |
| --- | --- | --- | --- |
| F1: supported actual-agent execution | partial / HIGH | `execution.require_single_acceptance` remains closed after T014/T025; safe diagnostics cannot recover the missing old HTTP 500 body | T030: separately bounded provider/agent investigation and evidence-backed acceptance, preserving the uncertain old reservation. |
| F2: actual five-question/one-variable exercise | partial / HIGH | Immutable T019 plan has fifteen unstarted slots; T029 executor exists, but actual-agent and prediction/source/cache inputs are missing | T031 continues the existing T020 once; no duplicate run or failure replacement. Independent human reviews remain external. |
| F3: stale current documentation | partial / MEDIUM | Runbook/register still described absent comparison commands and earlier software counts | T032 completed after this assessment: current help/runbook/architecture/register/pointers now link T029/T021 and retain actual failures. |

Initial findings: three partial, zero missing, zero contradicts, zero unrequested; two HIGH, one
MEDIUM, zero CRITICAL/LOW. After T032, two partial findings remain. No scoped constitution-MUST
violation was identified; deliberate fail-closed behavior does not constitute an accepted agent
or a reason to weaken a gate. Human learning/semantic/source outcomes are external evidence, not
software features to fabricate. Existing quality/held-out/release thresholds are unchanged.

| Requirement | Current evidence / remaining limit |
| --- | --- |
| INV-001 | Fixed default and old bundle reads preserved; public single selection is disabled honestly. Local API/UI and historical regressions pass. |
| INV-002 | Host/framework boundary map and architecture responsibilities exist; ownership, permission, ledger, evidence and publication remain host-owned. |
| INV-003 | Locked LangChain/Ollama integration and separately recorded actual direct/framework protocol comparison; no provider/model switch. |
| INV-004 | Five strict registered-ID services, wrappers and initialized private MCP parity; frozen missing text cannot acquire a source. |
| INV-005 | All ten original native outcomes and separate 5/10 → 9/10 → 10/10 policy experiments retained; old qualifications do not qualify changed code. |
| INV-006 | Guarded `create_agent` and structured finish implemented/tested; real supported agent acceptance remains F1. |
| INV-007 | Shared atomic ledger, actual transport admission, disabled automatic agent retries/repairs, raw/unknown accounting and last-unit races verified. |
| INV-008 | Original 12 tools / 10 models / 20k input / 4k output / 120 seconds and bounded 10-second tools preserved. Trusted comparison per-call cap is 512. |
| INV-009 | Typed task-only checkpoints, exclusive recovery, five hard-exit boundaries, original deadlines and unmatched-operation replay fences verified. |
| INV-010 | Producer-call evidence membership and structured comparison/partial publication verified; integrity checks do not certify semantic support. |
| INV-011 | Passive single status/trace/report/bundle reads and public gated controls; imports/doctor remain passive. Current installed/container/browser checks pass. |
| INV-012 | Labelled controlled guard/tool/injection/admission/retry/cancellation/recovery/middleware cases pass; actual protocol/model evidence is separately recorded. |
| INV-013 | Reviewed public task subset and strict comparison controls exist; actual exercise/audits remain F2. No held-out reading, tuning or architecture superiority result. |
| INV-014 | Eight exercise records/prompts exist; actual human prediction/execution/explanation/transfer fields remain pending. No mastery inferred from authorization. |
| INV-015 | Current CLI/runbook/architecture/register, acceptance and this convergence record updated under T032/T022; original failures and open gates retained. |

Success criteria: INV-SC-001 has direct/wrapped/real-MCP software evidence. INV-SC-002 retains the
actual integration, ten native outcomes and failed actual-agent traces; supported framework
acceptance remains partial. INV-SC-003's citation membership and budget/ownership/injection/recovery
regressions pass structurally. INV-SC-004 has fixed execution and saved single inspection; new single
execution remains F1. INV-SC-005 remains unmeasured until F2. INV-SC-006 has separate records, with
human explanation/transfer and mistaken-prediction/correction evidence absent. None of these
software checks establishes semantic correctness or learner completion.

Story scenarios were checked against their corresponding transport/tool/parity, guarded-runtime,
checkpoint/admission, and comparison/learning components. All eight specified edge categories have
explicit denial/accounting/record behavior or remain visible gates. The eight plan phases are
implemented as engineering/evidence work through T029/T021, with phase 7 actual comparison and
phase 8 full acceptance deliberately unfinished. Constitution I–V are preserved by producer-bound
evidence, frozen source policy, one ledger, separate task/review lifecycles and specification-led
measured development. No coordinated workers, preference/feedback store or automatic acquisition
was introduced.

The reviewed implementation includes `adapters/langchain_model.py`, `research_tools.py`,
`langchain_tools.py`, `mcp_tools.py`, `agent_tokens.py`, `agent_capabilities.py`, `investigate.py`,
`agent_state.py`, `agent_evidence.py`, `execution.py`, `single_artifacts.py`,
`agent_variants.py`, `investigate_comparison.py`, the original fixed services and their named tests.
[Software acceptance](acceptance.md) records exact reproduction/platform skips;
[comparison controls](comparison-controls.md) record fifty-nine new offline boundary cases.
[Learning records](../../learning/investigate/progress.md) remain separate.

Next implementation boundary is T030's concrete bounded diagnostic plan and offline review before
any separately scoped new generation. T031 must wait for that actual-agent outcome and actual
attributed prediction/source/cache inputs. Continue existing original roots only through their
allowed passive inspection/recovery policies; never resend uncertain work or refresh a qualification
to erase a failure. Coordinate, held-out evaluation, model/source expansion and release are outside
this convergence outcome.
