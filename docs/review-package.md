# Discover — first implementation review

Spec Kit 1.1.3 is initialized and verified in this project. The whole application is assigned;
Discover is the first feature. The guide's Section 7 requires specification and bounded-task review
before application implementation. This page makes that first decision concrete.

## Proposed scope

- Local research assistant for reproducibility/evaluation of machine-learning studies.
- Pilot 50 metadata records and five permission-cleared full texts; expand toward 300/30 after review.
- Fixed search → retrieve → pack selected passages → structured comparison → reference checks → report.
- Keep metadata, abstract, stored full text and actually read passages visibly distinct.
- Requalify the existing local Ollama/Qwen3 Instruct model. No paid provider or model download is assumed.
- One durable task budget, including retries and synthesis; cancellation/recovery cannot reset usage.
- Truthful unavailable/partial/failed outcomes; semantic claim audit remains separate from citation checks.
- LangChain, LangGraph workers and preferences follow as separately specified milestones.

## Documents prepared

| Artifact | What to review |
| --- | --- |
| [Constitution draft v0.1.0](../.specify/memory/constitution.md) | Evidence, source permissions, budgets, memory boundaries and development governance. Adoption date remains pending. |
| [Discover specification](../specs/001-discover-research/spec.md) | Three user stories, 15 functional requirements, six measurable acceptance targets and explicit assumptions. |
| [Implementation plan](../specs/001-discover-research/plan.md) | Technology choices, module boundaries, fixed pipeline, durable control and verification approach. Links to research/data-model/contracts/quickstart are in this feature directory. |
| [Design review checklist](../specs/001-discover-research/checklists/design.md) | Twelve reviewer-owned requirements-quality questions; none marked approved. |
| [Task list and first task](../specs/001-discover-research/tasks.md#first-task-contract-dsc-t001) | Twenty-five ordered tasks with requirement mapping; T001 has explicit permitted files and outcomes. |
| [Reuse inventory](handover.md) | What exists in the earlier projects, what needs adaptation and what remains new work. |

## First code change: T001

Create the Python 3.12 package, compatible locked environment, quality configuration, CLI help and
read-only `doctor` status. The package is `research_assistant`; the executable is
`research-assistant`. `doctor` must report missing capabilities truthfully and perform no acquisition,
migration or inference. The task includes focused verification and a record of actual results.

The current 15/15 author specification checks and requirement/task coverage are documentation
evidence. No application code, installed project environment, corpus or model-quality result is
claimed. Implementation's installed checklist gate remains pending reviewer approval or an explicit
instruction to proceed despite pending review.
