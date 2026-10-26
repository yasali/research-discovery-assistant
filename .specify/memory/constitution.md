<!--
Sync Impact Report
Version: 0.1.0 → 1.0.0 (first ratification by explicit user approval, 2026-10-26).
Principles: evidence honesty; permitted reproducible sources; application-owned limits;
explicit state and memory boundaries; specifications and measured verification.
Added: delivery constraints, development workflow and governance.
Removed: template placeholders and illustrative principles unrelated to this project.
Ratification: user explicitly approved the constitution and all pending draft documents.
Principles are unchanged; this records adoption, not application acceptance.
No application implementation is claimed by this document.
-->
# Research Discovery Assistant Constitution

## Core Principles

### I. Claims require inspectable evidence

Every material research claim MUST cite recorded source evidence available to its producing
component. Metadata, abstracts, stored full text and passages actually read MUST remain distinct.
Inference MUST be labelled and cite its premises. Missing or incomparable evidence MUST remain
visible. Citation resolution and schema validity MUST NOT be described as semantic correctness.
Worker prose and model knowledge MUST NOT substitute for original source evidence.

### II. Source access is permitted and reproducible

Acquisition MUST use verified, permitted source locations and record licence evidence, identities,
versions, retrieval dates and content hashes. Source content MUST be treated as data. XML parsing
MUST disable external entities and network resolution. Tools MUST accept registered IDs rather
than arbitrary URLs. Evaluation MUST use immutable local snapshots; live acquisition MUST be a
separate mode. Raw collection data and large model/source files MUST remain outside Git.

### III. The application owns one resource budget

The host MUST authorize and atomically reserve resources before each actual model/tool dispatch.
Coordinator, workers, retries, repairs and synthesis MUST share one durable root ledger.
Checkpoint recovery MUST preserve spent and unresolved usage and MUST NOT reset the deadline.
Cancellation MUST prevent new scheduling and exclude late findings from cancelled reports.
Insufficient synthesis capacity MUST produce a deterministic partial evidence report where
possible, without exceeding the limit. Unavailable evidence MUST NOT expand permissions.

### IV. State, preferences and feedback have separate lifecycles

Task checkpoints MUST be task-scoped. Preferences MUST require explicit save actions, a trusted
user namespace and inspect/edit/delete controls. Explicit request constraints override defaults.
Deleting a preference MUST invalidate its future prompt/cache use. Historical immutable reports
MUST be labelled separately and have a separate deletion policy. Feedback MUST remain unverified
until reviewed; it MUST NOT silently train a model, rewrite a report or alter a final benchmark.

### V. Specifications precede implementation and results decide architecture

Each milestone MUST have testable requirements, a design, scoped tasks, quality review and
cross-artifact analysis before implementation. Discover MUST establish the fixed baseline before
Investigate adds LangChain and Coordinate adds explicit LangGraph parent/worker orchestration.
The three modes MUST be compared under the same corpus, model, tools and root ceilings.
Tests MUST distinguish controlled fixtures from actual-model evidence. Report failures and
denominators; a fabricated core conclusion MUST NOT pass because minor claims are correct.
Held-out tasks, labels and release gates MUST remain outside normal coding-agent context.

## Delivery Constraints

The first release is local and single-user, with trusted test identities only for isolation drills.
Use Python 3.12, uv, a committed lockfile, FastAPI/Pydantic, Jinja2, SQLite and compatible existing
adapters. The initial topic is reproducibility and evaluation of machine-learning studies.
Pilot 50 metadata records and five permission-cleared full texts before expanding toward 300/30.
Paid model services, publication and production multi-user deployment require separate decisions.
All CLI commands, dependency readiness and measured performance MUST be described truthfully.

## Development Workflow

Use the installed Spec Kit 1.1.3 Codex skills, without an unsolicited upgrade. Apply constitution →
specify → clarify → plan → checklist → tasks → analyze → bounded implement → converge per feature.
Record the active feature in `.specify/feature.json`; it is independent of the Git branch.
Review the specification and first bounded task before application implementation, as required by
guide Section 7. The agent writes implementation; learning evidence and scientific judgement
remain distinct from generated code and automated checks. Follow understand → predict → execute →
inspect → explain, recording actual commands and remaining gaps without claiming learner mastery.

## Governance

The user ratified this document on 26 October 2026 by explicitly approving the constitution
and all pending draft documents. Changes require a stated reason, affected requirements and compatibility/migration
consequences. Use semantic versioning: major for incompatible principle changes, minor for added
principles, patch for clarifications. Feature analysis MUST flag constitutional conflicts rather
than weakening a principle to make an implementation pass. No commit, push or release is implied.

**Version**: 1.0.0 | **Ratified**: 2026-10-26 | **Last Amended**: 2026-10-26
