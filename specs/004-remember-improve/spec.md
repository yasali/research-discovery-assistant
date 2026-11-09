# Feature Specification: Remember and Improve

**Feature**: `004-remember-improve` · **Created**: 2026-11-09  
**Status**: Engineering under the user's whole-guide completion and continuation instructions.  
**Input**: Complete guide §12 after Coordinate software checkpoint T007. Its actual qualification
remains separate and deferred to final package freeze. Preserve the working main preview, existing
source/model assets, historical outcomes and Fixed default. Scientific, human and release gates
stay independent.

## User Scenarios & Testing

### User Story 1 — Save and visibly reuse a concrete preference (Priority: P1)

A researcher saves a topic, publication-date/full-text filter or presentation style after seeing
its exact value. They inspect, edit and explicitly apply it to a new request. The interface shows
what was applied; their explicit choices override defaults. Nothing is inferred from conversations.

**Independent Test**: Save a concrete date/topic choice, apply it to an empty draft, override one
field and inspect the final request and applied-preference attribution.

**Acceptance Scenarios**:
1. Given an unsaved choice, when Save is invoked after displaying its exact value, then one owned
   preference is persisted; opening/searching/running alone does not save a preference.
2. Given saved defaults, when a new draft is prepared, then applied values and origins are visible;
   explicit values, including an explicit clear/false value, take precedence.
3. Given a concise presentation preference, when viewing a report, then source references,
   conditions, qualifiers and uncertainty remain inspectable and the report is not rewritten.

### User Story 2 — Isolate, edit and purge personal defaults (Priority: P1)

The researcher lists, inspects, edits and deletes saved preferences and associated cached values.
Their trusted local identity owns the records. A stale client cannot silently reuse a deleted or
superseded default. Historical requests/reports have a separately described retention policy.

**Independent Test**: Use two local identities, attempt cross-owner reads/writes, delete a saved
choice and start a new request. Inspect whether any deleted default or stale cached reference is used.

**Acceptance Scenarios**:
1. Given another identity's record ID, when reading/editing/deleting/applying it, then access is
   denied server-side and ownership cannot be selected through the request body or model output.
2. Given an edited/deleted preference, when a stale version is applied or submitted, then the
   request is rejected before task creation/inference; the original saved value is not restored.
3. Given deletion, when starting a fresh request, then the deleted value is absent from automatic
   defaults, prompt construction, memory summaries and preference retrieval/cache paths.
4. Given an explicit user value equal to an earlier preference, when the user supplies it as their
   own request constraint, then deletion does not prohibit that new explicit choice.

### User Story 3 — Keep feedback separate from verified evidence (Priority: P1)

A reader flags a material claim and supplies an owned run/source reference. Their feedback starts
unreviewed. An explicit review can create a linked, versioned development-regression draft. The
original report and final benchmark remain unchanged. A preference or note is never source evidence.

**Independent Test**: Submit identical feedback twice with one idempotency key, review it explicitly,
create/export a development-regression draft and inspect its links and unverified/approved states.

**Acceptance Scenarios**:
1. Given identical owned feedback and an idempotency key, when replayed, then one record is returned;
   the same key with different content is rejected without overwriting either payload.
2. Given unreviewed feedback, when inspected, then it is labelled separately from ground truth and
   cannot silently train, rewrite a report, change a source or alter evaluation labels.
3. Given explicit review, when a development-regression draft is created, then its original run,
   claim/source references, reviewer attribution and review/version history are inspectable.
4. Given a missing/unregistered/cross-run reference, when submitting or promoting feedback, then it
   is rejected; worker prose, saved preferences and model memory cannot become corpus evidence.

### User Story 4 — Understand and control historical report retention (Priority: P2)

The researcher sees that deleting a default does not rewrite historical request/report snapshots.
They can separately delete eligible owned user-report artifacts. Protected qualification,
evaluation, source/model and release evidence is excluded. Remaining minimal accounting/hashes and
any retained historical data are labelled; the product does not promise universal erasure.

**Independent Test**: Delete an eligible terminal owned report, inspect retained accounting and
future reads, and prove that active/protected/foreign artifacts and source/model files are untouched.

**Acceptance Scenarios**:
1. Given preference deletion, when historical artifacts are inspected, then retained historical
   values and their separate deletion policy are stated accurately.
2. Given a permitted explicit artifact deletion, then only the selected owned report data is
   removed, its deletion is visible, and usage/deadline accounting cannot be reset or replayed.
3. Given an active, qualification/evaluation, source/model or protected release record, when artifact
   deletion is requested, then it is refused without modifying protected bytes.

### Edge Cases

False/cleared constraints versus omitted defaults; multiple open drafts; stale versions; concurrent
edits/deletion; duplicate/conflicting idempotency keys; another owner's IDs; unavailable source
bytes; unreviewed feedback; a reviewed note mistaken for scientific acceptance; interrupted purge;
symlink/path substitution; foreign/active/protected run deletion; report/source content containing
instructions; missing storage; import/help/doctor/status attempting provisioning; legacy artifacts;
public agent readiness becoming stale after final package changes.

## Requirements

### Functional Requirements

- **MEM-001**: Keep task execution state, explicitly saved user preferences and feedback/regression
  records in distinct lifecycles; never infer or save sensitive/conversation preferences implicitly.
- **MEM-002**: Offer exact-value save, list, inspect, edit, delete and local purge controls for
  concrete topic/date/full-text/presentation preferences, with bounded validated values.
- **MEM-003**: Bind all personal records and actions to a trusted application identity; reject
  cross-owner access and request/model-selected ownership.
- **MEM-004**: Display exactly which defaults/versions affect a new request; explicit constraints,
  including clear/false values, override defaults. Preferences never widen tools, corpus permissions,
  model/provider access or resource ceilings.
- **MEM-005**: Detect stale/deleted references before task creation/inference; invalidate future
  prompt/cache/summary/retrieval use on edit/delete, including stale drafts. Do not ban new explicit
  user choices merely because their text matches a deleted default.
- **MEM-006**: Preserve existing request/artifact interpretation and supported modes. Keep Fixed as
  the default; saved preferences cannot activate unavailable modes or bypass readiness.
- **MEM-007**: Store claim/source-referenced feedback separately from verified ground truth and
  label it unreviewed on submission. Validate ownership and original run/claim/source linkage.
- **MEM-008**: Make feedback submission idempotent within its owner; replay returns the same record,
  conflicting content under the same key is rejected, and concurrent submissions cannot duplicate it.
- **MEM-009**: Provide an explicit attributed review and versioned development-regression draft/
  export trail. No automatic retraining, report rewriting, source changes or benchmark/held-out edits.
- **MEM-010**: Keep original reports immutable during feedback/review; any proposed correction is
  a separate linked revision/draft, with its review status explicit.
- **MEM-011**: Explain preference/cache purge separately from historical request/report retention;
  provide owner-checked deletion of eligible terminal user-report artifacts, preserve minimal
  original accounting, and refuse protected/active/foreign evidence deletion. Do not claim erasure
  from backups/logs or retained data that the product has not removed.
- **MEM-012**: Expose local controls and inspectable applied values/review states through CLI/API/UI.
  Imports/help/doctor/status/listing stay passive; only explicit writes provision personal storage.
- **MEM-013**: Preserve source/model assets, held-out tasks/labels, qualification/release evidence,
  sibling repositories and the working main preview. No download, provider switch, paid service,
  workflow, push/release or actual-mode acceptance follows from this feature.
- **MEM-014**: Record controlled software checks, actual-model protocol evidence, human review/
  learning and scientific acceptance separately; fixtures and generated notes cannot impersonate
  human source judgement, learner mastery or ground truth.

### Key Entities

Preference value/version/reference; applied-preference preview/context; feedback submission/review;
linked development-regression draft; user-report retention/deletion record; trusted user namespace.
Original task/report/source records remain distinct from these personal records.

## Success Criteria

- **MEM-SC-001**: Save/inspect/edit/apply/delete/purge work for each supported preference type;
  exact applied values/origins are visible and all explicit-clear/false precedence cases pass.
- **MEM-SC-002**: Two-identity tests deny every foreign read/write/apply/purge; deleted/stale defaults
  affect zero newly admitted tasks, while fresh explicit user choices remain permitted.
- **MEM-SC-003**: Concurrent identical feedback submissions produce one accepted record; conflicting
  replays preserve the first payload and return an explicit conflict.
- **MEM-SC-004**: Reviewed feedback exports resolve to the original owned claim/source/run and an
  explicit development-only draft; original reports and final benchmark bytes remain unchanged.
- **MEM-SC-005**: Missing-storage reads create zero data directories/files or model/source requests;
  eligible deletion removes only its declared artifacts and preserves protected bytes/accounting.
- **MEM-SC-006**: Local compatibility/control checks pass and distinguish software from actual-mode,
  scientific and human acceptance; no preference or feedback record is accepted as a citation.

## Assumptions and Dependencies

Use the existing local single-user/trusted-test-identity setting; this is not production multi-user
authentication. Select conservative bounded topic/date/style defaults; do not infer personal interests.
Explicit apply/save/review/delete actions are required. Historical/protected records are preserved by
default, with separately described eligible user-report deletion and retained accounting. Exact
storage/contracts are resolved in planning. Final current Single/Coordinate qualification follows
completed package freeze, so this code change cannot reuse the earlier source hash as current.
