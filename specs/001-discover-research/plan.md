# Implementation Plan: Discover research with inspectable evidence

**Branch**: No project branch created; proposed `codex/discover-research`.
**Date**: 2026-10-26 | **Spec**: [spec.md](spec.md)
**Status**: User authorized continuation on 26 October 2026. T001 package/environment/diagnostics
are implemented and verified; remaining research functionality follows the design below. The user approved the constitution and all pending draft documents on 26 October 2026;
constitution v1.0.0 is ratified and design checklist approval is recorded.

## Summary

Implement Discover as a local, fixed research workflow before introducing adaptive agents.
Reuse the earlier projects' literal retrieval, supplied-evidence citation checks and transactional
journal patterns with research-specific contracts. Establish the pilot corpus and task rubric
before tuning. Persist all outcomes and enforce shared task limits from the baseline so subsequent
modes can be compared under the same conditions. Requirements DSC-001–015 govern this feature.

## Technical Context

**Language/Version**: Existing CPython 3.12.14; application constraint `>=3.12,<3.13`.
**Primary Dependencies**: uv; FastAPI/Pydantic/HTTPX/Jinja2; SQLAlchemy/Alembic; defusedxml.
Reuse the existing Ollama model/tokenizer boundary after qualification; reuse PDF parsing only if
the selected permitted texts require it. T001 resolved compatible versions in `uv.lock`; current
package verification is recorded in `docs/evidence/discover/foundation.md`.
**Storage**: Local SQLite task/evidence/index records; content-addressed source files and manifests.
**Testing**: Ruff, strict mypy and pytest; separate actual-model marker and explicit smoke command.
**Target Platform**: Local macOS first; Linux container reproduction after feature implementation.
**Project Type**: One Python package with CLI, local HTTP API and server-rendered UI.
**Performance Goals**: Initial 120-second task ceiling; latency target chosen from development
measurements before evaluation freeze. No production throughput claim.
**Constraints**: Frozen evaluation; no paid provider requirement; 12 tool attempts/10 model calls/
20,000 input tokens/4,000 output tokens total per task; typed unavailable/partial/failed outcomes.
**Scale/Scope**: Pilot 50 metadata records/five full texts; target 300/30; 30 labelled tasks split
15 development/15 held-out. Discover exposes only fixed execution.

## Constitution Check

| Principle | Design evidence | Gate state |
| --- | --- | --- |
| Inspectable evidence | Immutable source/passages, producer-supplied membership, separate claim audit | Aligned in design; implementation unverified |
| Permitted reproducible sources | Recorded rights, source registry, frozen mode, safe XML/download boundary | Aligned in design; source pilot pending |
| One application-owned budget | Durable reservations before calls; conservative recovery; deterministic partial fallback | Aligned in design; race/recovery checks pending |
| Distinct data lifecycles | Task state only in Discover; preferences and feedback specified in later features | Aligned in design; no hidden durable memory |
| Specs and measured decisions | Requirements, story tasks, review checklist, actual-model distinction and protected evaluation | Approved in design on 2026-10-26; measured acceptance remains separate |

No technical principle exception is proposed. The user explicitly approved the constitution and
pending design documents on 26 October 2026. This records document acceptance, not application
acceptance or scientific results. Recheck these principles after implementation.

## Project Structure

### Documentation (this feature)

```text
specs/001-discover-research/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/interfaces.md
├── checklists/requirements.md
├── checklists/design.md
└── tasks.md
```

### Source Code (planned paths)

```text
src/research_assistant/
├── contracts.py
├── config.py
├── adapters/                 # metadata, permitted text, model
├── corpus.py
├── retrieval.py
├── evidence.py
├── budgets.py
├── storage.py
├── migrations/               # packaged explicit Alembic revisions
├── workflow.py
├── evaluation.py
├── tracing.py
├── cli.py
├── api.py
├── templates/
└── static/
migrations/                  # migration documentation
tests/{unit,contracts,integration,recovery,real}/
configs/
data/                        # manifests/scope; raw large data ignored
evals/                       # development/smoke/rubric only
experiments/                 # generated records, ignored by default
```

**Structure Decision**: One package reusing familiar application patterns; no frontend build system
or separate research database. Modules are named by responsibility. No LangChain dependency is
needed for the fixed baseline; compatible framework packages arrive at their milestone.

## Design and Execution Stages

### Foundation

Create the package and checked environment without source acquisition or inference. Establish
project-local Git identity before any Git mutation; never operate on the discovered home repo.
Define strict contracts and explicit database migrations before implementing ingestion/retrieval.
No import or `doctor` call may create data, migrate storage, download assets or invoke inference.

### Corpus and retrieval — User Story 1

Record the scope and source registry. Acquire a five-record inspection sample, then the 50/5 pilot.
Retain raw input, normalized records, rights evidence and hashes. Structured text is preferred;
paragraph/section locators are sufficient. Freeze corpus and index manifests. Use literal query
compilation and deterministic FTS ranking with stable ID tie-breaks. Rank papers separately from
passages; select at most five comparison papers from at most ten candidates. Preserve version
groups and unavailable source status. A manifest change creates a new snapshot, not an edit in place.

### Fixed comparison — User Story 2

Validate request → fixed paper search → bounded passage search/read → bounded evidence packing →
structured model comparison → citation/evidence-label validation → report. The packing record lists
the exact text/IDs supplied to that producer invocation. A known ID elsewhere in the corpus is not
sufficient citation membership. Citation resolution never stands in for semantic support.

Use a structured output schema and a source-is-data instruction. Unknown/fabricated/altered citations
fail closed. Preserve all comparison dimensions and explicitly state missingness/incomparability.
Do not auto-repair with unbudgeted calls. If synthesis capacity is unavailable, finish with a
deterministic report of retained evidence/gaps; no invented comparison prose.

### Execution control and inspection — User Story 3

Use an authoritative SQLite ledger with atomic reservation and host-supplied task/owner identity.
Reserve tool attempts and model input/output capacity before dispatch, account for retries and
failures, then reconcile actual usage. Unknown usage keeps a conservative reservation. Input
token estimates must be labelled until tokenizer/backend parity is established. The trusted local
model endpoint is configured separately from external acquisition permissions.

Persist legal state transitions, operation IDs, evidence membership, reservations and checkpoint/
workflow versions. Resume only compatible, unexpired runs using their original root ledger.
Cancellation prevents new dispatch and late publication. A model process that continues remotely
still consumes recorded resources. API status reads do not restart execution.

Serve escaped evidence through Jinja2/plain JavaScript. Return explicit loading/empty/partial/
error/cancelled states and expose provenance in exports. Keep trace events observable without
storing credentials or private reasoning.

### Evaluation and acceptance

Agree development task categories/rubric before model tuning. Keep held-out questions/labels at a
separately supplied protected path; do not inspect them during implementation. Save failures and
empty outcomes as first-class evaluation results. Real-model smoke is separate from fixture checks;
manual semantic audit and source reviews remain human evidence. Multi-mode comparison/final
135-run design belongs to the later controlled release, not an invented Discover result.

## Verification Strategy

Write contract/integrity/budget tests before corresponding implementation. Check unknown/unsupplied
IDs, source changes, missing methods text, injected instructions, failed calls, duplicate versions,
one-allowance races, cancellation and crash/resume. Test actual source adapters on the permitted
pilot and actual Ollama output separately. Use locked dependencies and the existing Ruff/mypy/
pytest workflow. Retain command results and explicitly list skipped checks. T001 package/diagnostic
checks have passed; research acceptance and actual-model/source checks remain pending.

## Complexity Tracking

No constitutional exception or additional service is proposed. A durable budget ledger is included
in the baseline because the later comparison must hold host controls and ceilings constant.
