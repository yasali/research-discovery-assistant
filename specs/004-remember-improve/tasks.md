# Tasks: Remember and Improve

Use the user's whole-guide completion authorization. Work in codex/finish-guide isolated checkout;
main preview remains unchanged. Coordinate software T007 is verified; its actual probes wait for
final package freeze. No actual model/source IO, protected evaluation inspection, downloads,
provider switch, workflow, push or release is implied by these engineering tasks.

## Phase 1: Setup and shared contracts

First bounded checkpoint: independent records and strict compatibility before personal storage.

- [x] T001 Write and observe failing contract tests in `tests/contracts/test_personal_contracts.py`, freeze native plus Coordinate schema hashes in `tests/fixtures/personal_legacy_schemas.json`, then implement `src/research_assistant/personal_contracts.py`. Define four strict preference kinds: topic≤1600 exact nonblank, ordered publication years1000–9999 or null, strict boolean full_text_only, standard|concise presentation; opaque IDs/positive versions; presence-preserving sparse drafts/preview/context with at most4 unique selected refs; immutable feedback/review/development-draft records with1–100 claim-bound source refs; root/owner-bound retention/protection records. No owner/permission/model/budget fields in public inputs, no native-schema or dependency changes. Verify passive imports. [MEM-001–014]

## Phase 2: Foundational personal storage

- [x] T002 Test and implement explicit-write-only preference SQLite lifecycle in `src/research_assistant/preferences.py` and `tests/recovery/test_preferences.py`: absent reads create nothing, existing reads use read-only access, first explicit save provisions, owner-qualified parameterized queries, one active record/kind/owner, hash integrity, positive CAS versions and exact edit/delete/purge transactions. Test foreign/stale/symlink/corrupt/incompatible paths and concurrent independent connections; owner purge must preserve DB inode and unrelated preference/feedback/task data. [MEM-001–003/005/012/013]

## Phase 3: US1 and US2 explicit preview and safe admission

Independent test: apply four exact defaults, override/clear values, delete concurrently with submit,
and prove no stale reference creates a task or bypasses an unavailable mode.

- [x] T003 [US1] Implement pure sparse preview compilation and native admission guard in `preferences.py`, plus `tests/contracts/test_preference_preview.py` and `tests/integration/test_personal_admission.py`. Resolve explicit presence→selected current preference→native default; preserve null/false and reject empty questions/reversed merged dates/duplicate targeting. Return exact request, origins, separate presentation and canonical preview hash. Re-resolve while holding preference BEGIN IMMEDIATE through native admission. Reuse `Store.create_task(publish=...)` and add narrow optional host callback seams in `workflow.py`, `execution.py`, `coordinate_api.py` to publish owner/task/request-bound historical attribution before root commit; defaults remain unchanged. No persistent preview/cache or model call. [MEM-004–006/012/013]
- [x] T004 [US2] Cover stale edit/delete/purge versus admission across independent connections/processes in `tests/recovery/test_preference_admission_races.py`; verify original native request/root ceilings, identical explicit literals after deletion, no deleted value in future defaults/cache/prompt construction, no task on stale preview/hash, and unavailable Single/Coordinate rejection. Preserve all existing task/readiness schemas and historical request retention labels. [MEM-003–006/MEM-SC-001/002/005]

## Phase 4: US4 historical artifact retention

Independent test: delete only eligible terminal owned payload files; preserve original request,
accounting, events, protected/source/model sentinels and execution-lock inode through races/crashes.

- [x] T005 [US4] Test then implement `src/research_assistant/retention.py` with `tests/recovery/test_personal_retention.py`. Use trusted public-admission eligibility companions; missing/legacy/internal/qualification/evaluation records default protected. Serialize on existing execution lock and Store write transaction, preflight anchored no-follow known flat payload layouts, write durable pending before unlink, preserve lock/root/journal/events/times/hashes, support explicit interrupted-delete retry, and refuse foreign/active/protected/unexpected paths. Add narrow retained-read/status/publication guards in `storage.py`, `workflow.py`, `execution.py`, `single_artifacts.py`, `coordinate_api.py`; original DB revision stays0002. Block post-tombstone diagnostic/checkpoint recreation. Label retained historical request and limits of deletion. [MEM-011–014/MEM-SC-005]

## Phase 5: US3 feedback and development-only review trail

Independent test: concurrent same/conflicting feedback key, exact source occurrence binding,
explicit review/versioned development draft/export, with immutable originals and no scientific grant.

- [x] T006 [US3] Test then implement `src/research_assistant/feedback.py`, `tests/contracts/test_personal_feedback.py` and `tests/recovery/test_feedback_idempotency.py`. Separate explicit-write-only feedback DB; stable material_claims(report) occurrence IDs; owner/run/report/manifest/corpus and server-derived citation/source/paper/version binding; notes≤4000; owner-scoped idempotency comparing canonical payload bytes/hash under BEGIN IMMEDIATE. Exact retries return immutable submission before source revalidation, conflicts preserve payload. Review events use expected prior version and needs_more_evidence|rejected|accepted_for_development; only accepted review creates separate immutable versioned development drafts/export. Protect dependent original runs under per-run operation lock before use; no source/benchmark/training/report rewrite or human acceptance from fixtures. [MEM-007–010/013/014/MEM-SC-003/004]

## Phase 6: Explicit local product controls

- [x] T007 [US1] [US2] [US3] [US4] Implement `src/research_assistant/personal_api.py`, trusted public-admission companion wiring in `api.py`/`cli.py`/`coordinate_api.py`, and exact-value save/apply/edit/delete/purge/feedback/review/development-export/retention controls in `templates/index.html`, `static/app.js`, `static/app.css`. Test `tests/integration/test_personal_api.py` and `tests/ui/personal_controls.test.cjs`. Use same-origin JSON POST actions, shared jobs map, sparse presence tracking, visible origins, readiness-independent owned saved reads and lossless concise presentation. CLI sparse JSON drafts preserve native commands; no --owner, server output path, automatic save/review or unavailable-mode activation. [MEM-002–014]

## Phase 7: Verification and final qualification handoff

- [x] T008 Verify meaningful affected/full checks, all old/native schema fingerprints, source/main/assets preservation, installed-wheel origin/passivity and unchanged dependency inventory. Record `docs/personal.md`, `docs/evidence/personal/software.md` and truthful `docs/learning/personal.md`; human/scientific/actual-mode gates remain separate. Revisit pending feature003 T008/T009 only after final package/lock freeze and separately tested/committed current Single/Coordinate declarations, preserving original bounds and first unsuccessful/unstarted outcomes. No automatic retries, download, benchmark inspection, provider switch, workflow or release. [MEM-001–014/MEM-SC-001–006]

## Dependencies and implementation strategy

T001→T002→T003→T004→T005→T006→T007→T008. Story services are independently testable, but shared
contracts/native admission/retention source edits are sequential. During T006, pure export formatting
and immutable feedback tests may run in parallel once their shared contracts are fixed; this is a
scheduling opportunity, not delegated coding authorization. Plan research delegation is complete.
The MVP is exact save/apply/delete with owner/version/clear precedence and no stale admission.
Only mark tasks complete with actual recorded checks; no generated record impersonates human review.

## Phase 8: Convergence

- [x] T009 Reproduce and correct intermittent concurrent first-save publication/lifecycle failures in `personal_storage.py` per MEM-002/MEM-008/MEM-SC-003/005 and plan: atomic explicit-write-only personal storage (partial, HIGH). Observe deterministic thread/process tests before the fix, including publication visibility and disappearing rollback-journal windows; serialize only explicit provisioning where needed and preserve strict symlink/hardlink/schema/inode checks, private permissions, passive missing/existing reads and owner isolation. Verify preference and feedback first-write/idempotency races, all affected personal/native controls, installed identity/passivity and updated current-source standard checks. Preserve the initial broad-suite failure and prior candidate/declaration as historical unstarted evidence; freeze a new exact source/qualification declaration only after the correction is verified. No inference, migration repair, source/model acquisition or weakened guard is implied.
