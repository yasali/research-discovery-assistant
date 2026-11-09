# Implementation Plan: Remember and Improve

**Branch**: `codex/finish-guide` · **Date**: 2026-11-09 · [Specification](spec.md)

## Summary

Implement explicit personal preferences, separate unverified feedback/development drafts, and
truthful owned report-artifact retention. Preserve all native task/request/report/bundle schemas,
original ledgers and readiness gates. Coordinate software is verified; its actual qualification
remains pending until this final package is frozen. Main preview/assets stay unchanged.

## Technical Context

Python3.12.14/uv0.12.5; existing FastAPI/Pydantic2.14.1/SQLite/SQLAlchemy2.1.6 and frontend. No new
framework or dependency/version change. Local single-user application with trusted test identities;
not production authentication. Separate personal/preferences.sqlite3 and personal/feedback.sqlite3
with explicit provisioning only on writes. Original state.sqlite3 schema revision remains0002.
Use existing immutable task files for owner/root-bound attribution, retention and protection
companions; no personal payloads in native model history, corpus or opaque LangGraph stores.

Testing uses pytest/contracts/integration/recovery plus Node DOM controls. Writes are bounded by
existing65KiB requests; topics≤1600 characters, feedback notes≤4000,1 active preference/kind/owner,
4 preference kinds and finite reference lists. Reads/import/help/doctor never provision or infer.

## Constitution Check

I: preference/feedback prose cannot be citations; source bindings come from original owned reports.
II: no acquisition/source/model mutation; source text cannot grant memory or purge authority.
III: personal admission delegates unchanged to native task creation; one original budget/deadline.
IV: task, preferences and feedback have distinct stores/lifetimes; explicit save/delete/review;
request constraints win; no automatic training, report rewrite or benchmark modification.
V: spec→research→contracts/tasks/analysis precedes code; controlled checks remain separate from
actual native qualification, human learning and scientific/release acceptance. No exception.

Post-design: unchanged gates and original metadata must still be tested; public modes cannot be
activated by saved defaults, reviews, fixtures or an installed framework.

## Architecture and research decisions

Research agents were explicitly dispatched by the planning skill and worked read-only. Their
findings are consolidated in [research.md](research.md).

1. Strict independent personal records. Native schemas stay unchanged. Sparse explicit draft
   fields preserve omission versus null/false. Selected id/version refs resolve only through an
   explicit preview/apply flow; ordinary native task endpoints remain fully explicit.
2. Separate SQLite personal stores, rollback-journal mode, owner-qualified parameterized SQL,
   record hashes, BEGIN IMMEDIATE and CAS versions. Missing-store reads return empty/unavailable;
   first explicit write alone provisions. Never unlink/recreate a DB to purge one owner.
3. Preview has no persisted cache. Presence wins over defaults, then native defaults. An explicit
   empty question is invalid; explicit null dates and false full-text values never resurrect defaults.
   Concise is deterministic presentation only; no model prompt/wire/report rewrite.
4. Personal submission re-resolves selected refs and preview hash while holding the preference
   write lock through native create_task/create. Every edit/delete/purge uses the same lock. Release
   before execution. Optional host admission callbacks publish separate attribution/retention
   companions inside existing Store.create_task(publish=...), with default behavior unchanged.
5. Retention is conservative. Trusted public CLI/API admission alone issues a root/owner-bound
   eligibility companion; generic/internal/legacy/qualification/evaluation creation is protected by
   default. No original DB migration. Deletion retains task/request, all reservations/events,
   original times/status/hash identities and execution.lock inode, and explains those retained data.
6. Explicit artifact deletion takes the existing exclusive execution lock, rechecks terminal/root/
   eligibility/protection inside a Store write transaction, preflights anchored no-follow known
   task-local payloads and writes durable pending before unlinks. Pending/deleted blocks new reads
   and publication; explicit retry handles interrupted deletion. Never rmtree the run root. Only
   declared flat objects/readiness/Coordinate plan payloads are eligible; source/model/eval paths
   and unexpected/symlinked layouts are refused.
7. Feedback uses material_claims(report) occurrence IDs and original owned report/source identity.
   Its own DB has owner-scoped idempotency. Existing exact retries precede revalidation; new writes,
   review and promotion validate original evidence under the per-run operation lock. Feedback-linked
   reports are conservatively protected before use; pins cannot impersonate qualification.
8. Submissions remain scientifically unverified. Explicit review events select needs-more-evidence,
   rejected or accepted-for-development. Only the latter permits immutable versioned development
   drafts/export. Local attribution is not authenticated expertise. Original reports/audits and
   final task labels are unchanged. No model-generated review or implicit benchmark/training path.
9. POST action routes fit existing same-origin/JSON protections. Shared jobs enforce workspace
   admission. Presentation/state/read controls remain passive and owner scoped. Deletion-aware
   status shows report:null and checkpoint unavailable while retained task/accounting stay visible.

## Project Structure

```text
src/research_assistant/
  personal_contracts.py       # independent typed values, sparse drafts, feedback/retention records
  preferences.py              # passive reads, explicit provisioning, CAS, preview/admission lock
  feedback.py                 # owned immutable submissions/reviews/development drafts/export
  retention.py                # eligibility, pins, guarded reads, durable safe artifact deletion
  personal_api.py             # trusted local routes + task/claim dispatch
  storage.py                 # narrow admission/publication companion seams; original schema unchanged
  workflow.py, execution.py   # unchanged-default admission callbacks and retained-read guards
  single_artifacts.py        # deletion-aware saved read boundary
  coordinate_api.py          # matching native callback/read/status guards
  api.py, cli.py              # public controls and shared job scheduling
  templates/, static/         # exact-value save/apply/edit/delete and feedback/retention UI
```

Tests follow contracts→storage/concurrency→admission→retention→feedback→controls. Full verification,
installed origin/passivity and current qualification follow final source freeze. No opaque memory
cache, implicit migration, new model call, framework upgrade or constitutional exception is needed.
