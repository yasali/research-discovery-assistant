# Personal interfaces

All routes use the existing trusted local owner, same-origin JSON POST guard and65KiB request
bound. Reads are passive. No caller-selected identity, permissions, model/provider or arbitrary
server output path. Foreign IDs are indistinguishable from unavailable IDs.

- GET /api/personal/preferences returns owned active values and storage_present; absent storage
  returns empty without creation. GET by ID is owner checked.
- POST /api/personal/preferences saves a displayed exact typed value. POST /{id}/edit and /delete
  require expected_version. POST /purge removes only owned preference/cache data; DB inode persists.
- POST /api/personal/preview accepts sparse draft+selected id/version refs; returns exact native
  request/presentation/applied origins/explicit overrides/hash. It stores nothing.
- POST /api/personal/tasks accepts draft+preview hash; re-resolves under preference write lock and
  delegates to unchanged Fixed/Single/Coordinate admission while locked. Schedule after release,
  sharing the existing jobs map. Unavailable modes stay unavailable and stale refs create no root.
- GET /api/personal/tasks/{id}/context and /retention return owned historical metadata and exact
  retained-data disclosure; absence does not infer eligibility. POST /artifacts/delete explicitly
  deletes eligible terminal owned payloads or retries a pending deletion, never research execution.
- GET /api/personal/tasks/{id}/claims resolves the owned original report independently of execution
  readiness and returns stable material-claim occurrence IDs and permitted citation/source refs.
- POST /api/personal/feedback accepts owned run/claim/source reference, bounded note and idempotency
  key; same key/payload returns original, different payload conflicts. GET list/by ID is passive.
- POST /feedback/{id}/reviews requires expected prior review version, explicit outcome/source basis.
  POST /regression-drafts requires accepted-for-development review. POST draft /versions and /exports
  append immutable versions/download records, never overwrite original reports or benchmark files.
- CLI personal subcommands mirror store/preview/task/feedback/retention actions with sparse JSON
  draft inputs; existing run/status/export commands keep their native meaning. No --owner parameter.
- UI displays exact values before save/apply, tracks inherited versus explicit edits/clears, exposes
  edit/delete/purge and historical retention, and shows feedback unreviewed/reviewed development
  statuses. No action pretends to authenticate expertise or record human learning automatically.

Review basis is restricted to the immutable submission's bound source references. Development
exports embed the exact submission, review and draft records. Creating a new export requires the
latest review to be the draft's accepted-for-development review; a later rejection or request for
more evidence blocks new exports. Existing exports remain inspectable historical unapproved
artifacts. No such record is scientific acceptance. Feedback uses a bounded ten-second wait for
its run-operation lock; deletion and artifact snapshots keep their nonblocking behavior.
