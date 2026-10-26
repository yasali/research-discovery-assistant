# Discover design decisions and reuse research

**Date**: 2026-10-26. Evidence comes from the supplied guide, installed Spec Kit and inspected sibling
source code. No public API policy, external price, installed model readiness or benchmark result is
newly verified by this document. Recheck source-service policies at the acquisition task.

## R1 — Retain Spec Kit and explicit feature state

**Decision**: Use installed CLI 1.1.3 and project-local Codex skills, with the active feature in
`.specify/feature.json`.
**Rationale**: Already working in the earlier projects; current installed help supports this setup.
**Alternatives considered**: Toolchain upgrade or ad-hoc docs without the installed workflow; neither
is needed. Git branch names remain independent of spec feature directories.

## R2 — Adapt existing modules by responsibility

**Decision**: Adapt literal FTS compilation, bounded query execution, producer-supplied evidence
membership, exact source-span checks, explicit transaction and usage patterns. Port selected
responsibilities into new research modules; do not import sibling apps or copy domain heuristics.
**Rationale**: These behaviors are visible in current `docs_assistant/retrieval.py`, `citations.py`
and extraction `storage.py`/model adapters; earlier setup notes are not current code inventories.
**Alternatives considered**: Import whole sibling applications, copy their domain contracts, or
assume every earlier planned module exists. All introduce coupling or unsupported readiness claims.
The documentation context/model code has tutorial-specific selection heuristics; extraction code
has invoice-specific contracts. Reuse complete-prompt packing, omission/accounting and bounded
transport patterns, while replacing those domain decisions.

## R3 — Fixed lexical baseline before alternatives

**Decision**: Separate paper ranking from passage ranking; literal query terms, stable tie-breaks,
ten candidate papers and up to five compared papers.
**Rationale**: Gives an inspectable, reproducible control path and matches the guide's initial bounds.
**Alternatives considered**: Vector database/hybrid retrieval by default. Keep hybrid as a measured
alternative only after a judged relevance pool exists; no new database is necessary initially.

## R4 — Treat full text as a permissioned versioned source

**Decision**: Retain source registry, rights evidence and hashes; prefer structured text with honest
section/paragraph locators. Select and verify one permitted automated route on the pilot.
**Rationale**: The guide distinguishes metadata permissions from full-text reuse and model access.
**Alternatives considered**: Fetch publisher URLs automatically, scrape article HTML, or force PDFs
through an LLM. These do not establish permission or faithful original evidence. PDF reuse is a
fallback requiring its own parser/version/coverage evidence, not automatic OCR of every paper.

## R5 — Requalify the existing local model

**Decision**: Start with the inspected Ollama Qwen3 Instruct candidate and existing tokenizer assets.
Check current runtime/model identity, research schema, evidence labels, usage, cancellation and
limits before using it for acceptance.
**Rationale**: Reuses prior acquisition while exposing domain-specific capability uncertainty.
**Alternatives considered**: Download a new model or silently use a paid provider. Neither is needed
without measured incompatibility. Native tool calling is a later Investigate readiness check.

## R6 — Host-owned durable control from Discover

**Decision**: Persist resource reservations and operation IDs before dispatch; reconcile conservatively
after failures/crashes. Reserve capacity for synthesis and return deterministic partial evidence
when it cannot fit.
**Rationale**: Prompts, framework loop counts and checkpoint replay alone cannot enforce total task
spend. This boundary must remain comparable when agents are introduced.
**Alternatives considered**: In-memory counters, per-worker full budgets, refunding unknown usage or
granting a new deadline on resume. Each violates the guide's control/recovery rules.
No shared reservation ledger was found in the inspected applications. `TraceJournal`'s serialized
`BEGIN IMMEDIATE` writes and extraction journal transactions are reusable patterns, not an existing
ledger implementation. Reserve/reconcile schema and race/crash tests are new work. Persist a
restart-safe absolute deadline and use monotonic elapsed checks within a process; do not persist
an unqualified monotonic timestamp as a deadline meaningful after restart. Cancelling an owned
client/helper does not prove remote Ollama compute stopped; retain unresolved usage conservatively.

## R7 — Explicit migrations and immutable artifacts

**Decision**: SQLAlchemy/Alembic with explicit migration commands, versioned source artifacts and a
SQLite index/journal. No data creation at module import or automatic schema migration on reads.
**Rationale**: Familiar transaction boundary with traceable state evolution and recovery.
**Alternatives considered**: New storage service, implicit create-on-import, mutable corpus edits.
Not required for the local target and less reproducible for this project.

## R8 — Separate software checks, model quality and human evidence

**Decision**: Controlled fault fixtures test contracts; actual source/model smoke tests adapters;
reviewed labels and manual claim audits establish limited research quality. Record each separately.
**Rationale**: Correct IDs or a successful HTTP response do not prove scientific support.
**Alternatives considered**: Mock traces as agent-quality evidence, LLM-only judging, or automatic
benchmark revisions. The guide explicitly requires stronger, inspectable evidence.

## Unknowns assigned to bounded tasks

Exact locked dependency versions, pilot full-text availability, parser coverage and model performance
require execution under the task list. They do not block defining contracts, and no readiness value
is fabricated. The user approved the specification, first task and other pending drafts on 26 October 2026.
