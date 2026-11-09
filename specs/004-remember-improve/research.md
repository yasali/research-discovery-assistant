# Remember and Improve research

Read-only planning research,2026-11-09, explicitly dispatched under Spec Kit plan Phase0. Agents
inspected local primary implementation and instructions; they made no app/Git/asset changes and ran
no model/source request or protected evaluation read. No research prototype was needed.

- **Presence and compilation.** Native requests and argparse/UI defaults materialize false/None,
  so they cannot identify omission. Use new sparse personal draft/preview/submission records with
  exact presence-preserving serialization. Explicit leaf→selected current preference→native default.
  Multiple selected records targeting a leaf are rejected; merged reversed dates are invalid.
  Alternative rejected: silently apply defaults to existing normalized native endpoints.
- **Deletion race.** Resolve refs and preview hash under preference BEGIN IMMEDIATE, held through
  native admission. CAS edit/delete/purge take the same lock. No persistent preview/cache and no DB
  unlink/recreate. Sidecars publish via existing task-create callback before root row commit; expose
  only with a matching owned task/request. Alternative rejected: post-create attribution that could
  fail after admission, or preview-only checking that admits stale deleted defaults.
- **Personal lifecycle.** Separate preference/feedback DBs and task-local companions; first explicit
  save/submission provisions only its personal store. Existing task schema/migrations remain intact.
  Alternative rejected: storing preferences in task checkpoints or silently enabling LangGraph Store.
- **Feedback binding.** Reuse evaluation.material_claims(report) occurrence IDs, not Coordinate
  content hashes. Resolve Fixed/Single through existing saved readers and Coordinate through its
  independent service. Derive citation/passages/source/version bindings server-side. Distinguish
  unreviewed submission, explicit review and development-only draft/export from scientific truth.
- **Idempotence.** Owner-key uniqueness plus canonical payload bytes/hash in a write transaction.
  Return an existing exact retry before source revalidation; conflict on different payload. New
  review/promotion revalidates original binding. Explicit expected review/draft versions prevent races.
- **Retention.** Preserve TaskRecord/request, reservations/events and execution-lock inode. Only
  admission-marked public-user payload artifacts may be deleted; legacy/internal/qualification/
  evaluation records default protected. Tombstone pending before unlink, fail closed on unexpected
  paths/symlinks, block post-delete diagnostic publication and expose exact retained-data notice.
  Alternative rejected: deleting/sanitizing task rows or rmtree run root, which breaks identity,
  accounting, FK interpretation and lock serialization. Native publishers and deletion serialize
  using the existing task lock plus short Store transactions; no new task DB tables are required.
- **Evidence dependencies.** Acquire the run operation lock and register a conservative feedback
  protection pin before dependent use. Do not inspect protected held-out paths to infer eligibility.
  Missing eligibility/pins are not inferred from owner/evaluation=None alone. Partial failures remain
  protected/pending for explicit retry rather than adopting orphaned deletion or review records.
- **Browser/API.** Existing LocalRequests protects POST. Use POST action endpoints for all writes;
  no new client-selected owner or arbitrary output path. Concise only changes view expansion/spacing;
  claims/qualifiers/uncertainty/source bytes remain inspectable and native wire bytes unchanged.

All choices preserve Python3.12, uv/lock, existing dependencies, Fixed default, native schemas,
current-proof gates and separate scientific/human/release boundaries. No unresolved design question
requires a user approval beyond the existing completion instruction.
