# Tasks: Discover research with inspectable evidence

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md) and [contracts](contracts/interfaces.md).
**Status**: User authorized continuation on 26 October 2026; T001–T012, T014–T022, T024–T027 and T029–T037 are implemented and verified within their stated scopes. Human review/acceptance T013/T023/T028 remains open; see `docs/evidence/discover/{convergence,acceptance}.md`.
See `docs/evidence/discover/model-transport.md`, `evidence-packing.md` and `pilot-complete.md` for current results.
The user approved the constitution and all pending draft documents on 26 October 2026.
The design checklist records blanket approval; scientific acceptance still requires actual evidence.
**Tests**: Required by DSC-015. Write boundary/contract tests before the corresponding implementation.
**Format**: `Tnnn [USn] description`, with mapped requirements. Paths below are planned files.

## Phase 1: Setup

- [X] T001 Scaffold Python 3.12 package, locked dependencies, ignore rules, quality configuration and read-only CLI help/doctor in `pyproject.toml`, `.python-version`, `.gitignore`, `src/research_assistant/{__init__,cli,config}.py`, `tests/unit/test_foundation.py`, `README.md` and `AGENTS.md`. Establish safe project-local Git handling before Git mutations. [DSC-013, DSC-015; evidence: ../../docs/evidence/discover/foundation.md]

## Phase 2: Foundational contracts and durable control

- [X] T002 Write contract rejection cases in `tests/contracts/test_records.py`, then strict source/request/report/result schemas in `src/research_assistant/contracts.py`. [DSC-003, DSC-005, DSC-007, DSC-010]
- [X] T003 Write integrity/migration tests in `tests/integration/test_storage.py`, then explicit Alembic migrations and verified source/task journal services in `migrations/` and `src/research_assistant/storage.py`. [DSC-002, DSC-003, DSC-010, DSC-012]
- [X] T004 Write denied-dispatch, last-unit race, unknown-usage, crash/deadline and cancellation tests in `tests/unit/test_budgets.py` and `tests/recovery/test_ledger.py`. [DSC-009, DSC-010, DSC-015]
- [X] T005 Implement atomic reserve/reconcile and trusted root identity in `src/research_assistant/budgets.py`, with no implicit retry or usage reset. [DSC-009, DSC-010]

## Phase 3: User Story 1 — Search and source inspection (P1)

**Independent outcome**: Search a controlled frozen corpus and inspect exact source access without a model.

- [X] T006 [US1] Record topic/cutoff/inclusion criteria and pilot review fields in `data/topic-scope.md`, `configs/topic.json` and `docs/source-review.md`. [DSC-001, DSC-014]
- [X] T007 [US1] Write malformed metadata, permission, redirect/private-host, size, unsafe XML and frozen-no-network cases in `tests/contracts/test_sources.py`. [DSC-002, DSC-003, DSC-008, DSC-015]
- [X] T008 [US1] **Adapter/CLI and 50-record metadata collection verified.** Implement bounded OpenAlex normalization/raw snapshots/cursor collection in `src/research_assistant/adapters/openalex.py`; inspect five records, then collect toward the pilot under current verified access policy. [DSC-001–003, DSC-008]
- [X] T009 [US1] **Five permission-checked texts imported and source/parser audit recorded; human semantic acceptance remains separate.** Implement one verified permitted structured-text acquisition/import route and registered-source policy in `src/research_assistant/adapters/fulltext.py`; audit five full texts with licence and parser/section evidence. Add reused PDF parsing only if those sources require it. [DSC-001–003, DSC-005, DSC-008]
- [X] T010 [US1] Implement immutable corpus/passages/manifests and version-aware deduplication in `src/research_assistant/corpus.py`; record actual pilot counts/shortages in `docs/source-review.md`. [DSC-001–003, DSC-005]
- [X] T011 [US1] Write deterministic paper/passage ranking and source-change cases in `tests/unit/test_retrieval.py`, then bounded literal FTS retrieval in `src/research_assistant/retrieval.py`. [DSC-003–005]
- [X] T012 [US1] Implement search/source-access UI, escaped evidence, corpus/filter controls and CLI/API search/read routes in `src/research_assistant/{api,cli}.py`, `templates/index.html` and `static/`; verify via `tests/integration/test_search_api.py`. [DSC-004, DSC-005, DSC-008, DSC-011, DSC-013]

## Phase 4: User Story 2 — Fixed cited comparison (P1)

**Independent outcome**: Produce an inspectable comparison and an honest missing-methods result.

- [ ] T013 [US2] **Fifteen criteria and 29 source judgements accepted in a frozen partial pool; full-pool adequacy/review coverage remains open. Three software smoke scenarios and rubric are prepared.** Define reviewed development/smoke tasks, graded relevance pool and claim rubric in `evals/{dev,smoke}.jsonl`, `evals/rubric.md` and `docs/evaluation-plan.md` before model tuning. Record held-out protection policy without reading or creating final gold labels in normal agent context. [DSC-014]
- [X] T014 [US2] Write supplied/wrong-version/fabricated citation, incomplete-context and missing-methods cases in `tests/contracts/test_evidence.py`. [DSC-005–007, DSC-015]
- [X] T015 [US2] Implement bounded complete-prompt packing, per-producing-call membership and trusted locator construction in `src/research_assistant/evidence.py`. [DSC-005–007, DSC-009]
- [X] T016 [US2] **Bounded transport, pinned assets and two public protocol probes verified; this is not research-quality acceptance or universal token parity.** Adapt bounded Ollama transport/schema/token accounting into `src/research_assistant/adapters/model.py`; provide transport fixtures in `tests/integration/test_model_transport.py` and an explicit readiness smoke in `tests/real/test_model.py`. Requalify current model identity/research schema separately. [DSC-006, DSC-007, DSC-009, DSC-015]
- [X] T017 [US2] Implement fixed validate/search/retrieve/pack/generate/check/report stages and deterministic partial fallback in `src/research_assistant/workflow.py`; test controlled outcomes in `tests/integration/test_fixed_workflow.py`. [DSC-006, DSC-007, DSC-009, DSC-010; evidence: ../../docs/evidence/discover/fixed-workflow.md]
- [X] T018 [US2] Implement comparison/evidence/status UI and Markdown report generation in `src/research_assistant/templates/`, `static/` and `export.py`; preserve dimension units, uncertainty and incomparable results. [DSC-005, DSC-007, DSC-011–013; evidence: ../../docs/evidence/discover/comparison-interface.md]

## Phase 5: User Story 3 — Reproduce and inspect runs (P2)

**Independent outcome**: Inspect/export outcomes and recover or cancel work under its original ledger.

- [X] T019 [US3] Write late-response, crash-after-dispatch, expired-deadline and incompatible-schema cases in `tests/recovery/test_tasks.py`; implement legal state transitions, cancel/resume services and CLI/API routes in `src/research_assistant/{storage,workflow,api,cli}.py`. [DSC-009–011, DSC-013, DSC-015; evidence: ../../docs/evidence/discover/task-recovery.md]
- [X] T020 [US3] Implement safe observable trace/run manifests and portable artifact persistence in `src/research_assistant/tracing.py`; verify hashes, error recording and absent credentials/private reasoning in `tests/integration/test_manifests.py`. [DSC-012, DSC-015; evidence: ../../docs/evidence/discover/run-provenance.md]
- [X] T021 [US3] Implement development JSONL evaluator/scorers and recorded-run comparison in `src/research_assistant/evaluation.py`; include failures, undefined empty-claim precision and explicit audited denominators. Verify with `tests/unit/test_evaluation.py`. [DSC-013–015; evidence: ../../docs/evidence/discover/evaluation-tooling.md]

## Phase 6: Integration and Discover gate

- [X] T022 Run the missing-methods, injection, duplicate-version, unavailable-source, cancellation and recovery drills; record actual results in `docs/evidence/discover/fault-drills.md`. Do not alter protected labels or gates to pass. [DSC-003, DSC-007–010, DSC-015]
- [ ] T023 Run actual-adapter/model smoke and reviewed development claims; record scope, source counts, numerator/denominator, failures and skipped checks in `docs/evidence/discover/acceptance.md`. Expand corpus only after pilot review. [DSC-001, DSC-014, DSC-015]
- [X] T024 Run Ruff/format/mypy/pytest and clean runbook reproduction; add deterministic CI/container configuration in `.github/workflows/quality.yml`, `Dockerfile` and `.dockerignore`. Update `README.md` and `docs/runbook.md`. [DSC-011–013, DSC-015; evidence: ../../docs/evidence/discover/reproduction.md]
- [X] T025 Perform Spec Kit convergence and source/requirement review, append remaining work without weakening criteria, and record the Discover gate in `docs/feature-register.md` before the separate Investigate specification. Scientific acceptance remains open; see `docs/evidence/discover/{convergence,acceptance}.md`. [DSC-001–015]

## Dependencies and Execution Order

T001 → T002 → T003 → T004 → T005 establish the foundation. T006 precedes acquisition;
source tests T007 precede T008–T010; T010 precedes retrieval T011 and UI T012. Development labels
T013 precede any tuning or real-model evaluation. T014 precedes evidence implementation T015;
T016 requires source/contracts/ledger readiness; T017 requires T011/T015/T016; T018 follows T017.
T019–T021 complete operational inspection/evaluation before T022–T025. Tests are written and
observed failing at their boundary before implementation. Work on shared files remains sequential.

No parallel coding-agent exercise is launched by this task list. The limited read-only design
research requested by the installed planning skill is separate from runtime worker implementation.

## First task contract: DSC-T001

**Task**: T001, package/environment foundation and truthful readiness reporting.

**Read**: Approved constitution, Discover specification/design and setup/reuse notes.

**Write**: Only T001's listed package/configuration/help/readme/instruction files and focused
foundation check. Add `.venv`/cache directories only as ignored local environment artifacts.

**Protected**: Original guide, source/model assets, sibling repositories, held-out data/labels and
release gates. Never stage or commit against the home repository. Do not fetch papers, download
models, invoke inference or add adaptive research in this task.

**Deliver**: Python 3.12 package imports as `research_assistant`; installed entry point
`research-discovery-assistant --help`; read-only `doctor` with truthful version/readiness/missing capability
reporting; compatible resolved lockfile and Ruff/mypy/pytest configuration.

**Validation completed**: `uv run research-discovery-assistant --help`,
`uv run research-discovery-assistant doctor`, `uv run pytest tests/unit/test_foundation.py -q`, then the scoped
lint/type checks. See the linked evidence for actual commands, cache settings and results. The agent
executed software checks; human learning/semantic/source inspection is not inferred from them.

**Explain after editing**: Interpreter versus tool interpreter; lockfile versus installed readiness;
CLI/package names; why doctor performs no acquisition/inference; current repository root.

**Stop condition**: Deliver this bounded task and its verification evidence before the next task's
review. Do not represent author-generated code as learner understanding or overall project completion.

## Phase 7: Convergence

- [X] T026 [US3] Persist host-owned creation-time trace/code/lock/corpus/model context and expose safe trace diagnostics for cancelled/failed roots without a published report; retain any observed model identity and unknown usage without publishing late findings. Verify queued cancellation, in-call cancellation and failed artifact publication in focused contract/API tests. Per DSC-012, US3/AC1 and T020 (partial, HIGH).
- [X] T027 [US3] Bind development evaluation ID, task ID, repetition, split and frozen taskset hash into the immutable task context and portable run provenance; verify exported bundles retain those bindings and reject mismatched context. Public requests must not choose this host context. Per DSC-012, DSC-014 and T021 (partial, HIGH).
- [ ] T028 Record externally supplied actual human task/relevance/source/claim review evidence, then execute and report the qualified development acceptance run with all failures and declared denominators. Preserve the 50/5 pilot and protected held-out boundary; document approval and software fixtures cannot substitute for scientific review. Completes remaining T013/T023 obligations per DSC-001, DSC-014, DSC-015 and Constitution V (partial, HIGH).

T026/T027 verification: 184 tests passed, one actual-model test deselected; locked Ruff/format/mypy,
JavaScript syntax, installed-wheel and offline/read-only container smoke passed. See
`docs/evidence/discover/convergence.md`. T013/T023/T028 remain open for actual human evidence;
blanket authorization already permits the engineering work and is not a semantic review.

## Phase 8: Review preparation and deferred verification

- [X] T029 Prepare a reproducible offline development-review worksheet from the existing frozen pilot and explicit development proposals, retaining exact source/paragraph/hash context and blank human judgement fields without changing labels or invoking a model. Complete the deferred browser trace/export checks and update the architecture guide/diagrams to distinguish the implemented fixed flow from planned modes. Per DSC-005, DSC-011–015 and T028 preparation; T013/T023/T028 remain open until actual reviewer evidence exists. Evidence: `docs/development-review-handoff.md`, `docs/evidence/discover/browser-verification.md` and visually inspected SVGs in `docs/architecture.md`. Standard checks passed (184 tests, one actual-model test deselected); offline packet reproduction, escaping and overwrite protection passed with network/subprocess calls denied. Local-file worksheet browser preview remains denied by URL policy.

- [X] T030 Run one explicit actual-model fixed-workflow software smoke on the existing frozen pilot under its original host limits. Verify the saved outcome, trace/accounting and portable export without retries, model/corpus changes, development-label tuning or a semantic quality score. Record completion/partial/failure honestly as the actual-model integration portion of T023 (DSC-006–007, DSC-009–013, DSC-015); T013/T023/T028 remain open for their independent review obligations. Evidence: `docs/evidence/discover/actual-model-workflow.md`; one call returned a structurally valid partial result with zero material claims, reconciled usage and a verified portable export. No scientific quality pass claimed.

## Phase 9: Interrupted-state reconciliation and bounded review input

- [X] T031 Restore active Discover selection and consistent status documentation under the latest user instructions; preserve interrupted Investigate work as inactive drafts. Prepare a bounded dev-01 source-review card using exact verified PICV paragraphs, explicit attribution, proposed relevance/completion criteria and unreviewed status, without promoting labels or human learning markers. Verify the source text/hashes and standard software checks before recording this preparation complete. [DSC-005, DSC-012–015; T013/T028 preparation; evidence: `docs/evidence/discover/interrupted-state-recovery.md`; 184 tests pass, no human judgement inferred]

- [X] T032 Record the user's specific dev-01 PICV grade-2 and completion-criteria approval with exact source/card/file identities and a partial, unfrozen relevance pool. Preserve all other proposal/label states. Add a native Markdown batch-review artifact and proposed criteria for the remaining development questions to `scripts/prepare_development_review.py` and `configs/development-review-criteria.json`, keeping accepted judgements separate from pending proposals and ranking/pilot/claim/learning gates open. Verify default evaluation remains blocked before dispatch and validate the generated artifacts. [DSC-012–015; T013/T028 partial progress; evidence: `docs/evidence/discover/dev-01-review-decision.md`; one recorded judgement, 28 proposals pending, 184 tests pass]

- [X] T033 Record the user's specific remaining-batch approval for 28 relevance judgements and 14 task criteria, preserving dev-01's prior decision and all proposal/history identities. Freeze the reviewed subset explicitly as a partial pool without claiming adequacy. Keep the unreviewed-label rejection test independent of real review data and preserve its denied-dispatch assertions. Execute one fixed-mode, one-repetition development evaluation over all 15 declared tasks under original limits, retaining every outcome/usage/error and exporting report-bound audit inputs; record actual denominators and open pilot/claim/learning gates. [DSC-012–015; T013/T023/T028 progress; evidence: `docs/evidence/discover/development-evaluation.md`; 15 partial outcomes retained, 15 bundles verified, five blank claim/task audits prepared, 185 tests pass]

T033 used the now-approved, frozen partial subset under the evaluator's existing partial-pool path.
The source/task review precondition was met for all 15 declared inputs; T013 remains open for full
pool adequacy/review coverage, and ranking quality is unmeasured. No tuning, scientific acceptance,
pilot expansion or release was inferred from the exploratory pass.

- [X] T034 Record the user's approval of displayed claims C1–C5 as attributed support judgements bound to the exact review card/report/evidence IDs. Treat audited material claims as core conservatively, without inventing task-success reviews or whole-paper inspection. Save separate audit scores and aggregate audited/unaudited denominators while preserving historical reports/summaries. Diagnose the saved evidence-level/context rejections without new inference, weakened validators or changed historical outcomes; append a separate corrective task only for a demonstrated defect. [DSC-005–007, DSC-012–015; T023/T028 progress]

- [X] T035 Accept a conservative abstract claim label for a paragraph with an explicit ABSTRACT locator acquired inside a full-text source. Preserve acquisition provenance, original packet/manifests and historical exports. Add independent synthetic contracts proving this narrow case while still rejecting abstract-to-full-text upgrades, abstract labels on body text, metadata/body mismatches and unsupplied/version errors. Replay the saved development rejections offline to prove the real overclaims/context failure remain rejected; do not rewrite outcomes or call this a quality gain. [DSC-005–007, DSC-015; diagnosis in T034]

T034/T035 evidence: `docs/evidence/discover/{claim-review-results,abstract-label-correction}.md` and
`evals/reviews/claims-c1-c5-20261027/`. Five attributed supported claims out of five audited, ten
total; no task-success judgement or overall semantic acceptance. Seven new synthetic contracts;
192 tests pass, one actual-model test deselected. Offline replay with network/subprocess denied
keeps all five original responses rejected and verifies all 15 bundles, 127 packet file hashes,
three separate score artifacts and the unchanged evaluation summary/lock. No new inference,
source acquisition, historical outcome rewrite or reviewer-owned checklist edit. T013/T023/T028
remain open for the specific remaining scientific/source/task review obligations.

## Phase 10: Saved review inspection

- [X] T036 [US3] Expose separate immutable claim/task score records through read-only `reviews --run ID`, an owner-scoped HTTP read and the saved-report UI. Verify each artifact's bounded regular-file bytes, digest, schema, task/report binding and recomputed score before display. Keep overlapping/conflicting records separate with reviewer/purpose/source basis and explicit audited/total denominators; never select a favorable record, combine duplicate claims, promote fixture judgements or rewrite report semantics. Cover absent reviews, corruption/foreign binding, read-only/owner isolation and accessible escaped UI; record current approval as engineering continuation only. [DSC-011–015, Constitution I/IV/V; T021/T028 inspection follow-through]

T036 evidence: `docs/evidence/discover/saved-review-inspection.md`. 208 Python tests pass, one
actual-model test deselected; three isolated Node rendering checks, Ruff/format/mypy and JavaScript
syntax pass. CLI/API expose the three existing approval artifacts without new judgements or
historical rewrites. New-panel live browser/keyboard verification is skipped after URL-policy
denial on the existing error page; no visual pass is claimed. T013/T023/T028 remain open.

## Phase 11: Abstract-only context guard

- [X] T037 [US2] Introduce a new host-selected evidence packet version that does not count explicitly located abstracts inside full-text acquisitions as supplied body context. Reject complete output when only such abstracts are supplied, preserve abstract-labelled partial citations and source provenance, and retain exact historical v2 wire/gap/bundle validation. Bind model readiness/qualification and recorded-run comparison controls to the packet version, prevent new legacy-packet dispatch, and verify independent synthetic boundaries before the two public bounded protocol probes. Preserve historical evaluation outcomes, original assets/lock, broad INTRO semantics and review gates; do not rerun/tune the baseline or claim scientific improvement. [DSC-005–007, DSC-012, DSC-014–015, DSC-SC-002; Constitution I/V]

T037 evidence: `docs/evidence/discover/abstract-context-guard.{md,json}`. 220 Python tests pass,
one actual-model test deselected; lint/format/mypy, JavaScript syntax and three Node checks pass.
Two separate bounded public v3 protocol probes passed (1,383 input / 75 output tokens, two calls,
zero unresolved). The old qualification stamp was preserved; new readiness is v3-qualified.
All 15 historical bundles, 127 packet files and five rejection replays remain consistent with
their original v2 rules. No development-baseline rerun, historical outcome rewrite or new
scientific judgement; T013/T023/T028 and human learning remain open.
