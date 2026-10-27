# Saved review inspection — 27 October 2026

The user approved continuation of the preceding checkpoint. This is recorded as engineering
continuation, without adding judgements for the five undisplayed claims or task completion.
T036 makes the separate scores already produced by `score` inspectable in the application.

Run `research-discovery-assistant reviews --run ACTUAL_TASK_ID`, read
`GET /api/tasks/ACTUAL_TASK_ID/reviews`, or expand **Saved reviews** in a saved report and choose
**Load saved reviews**. Each record shows its own supported/audited and audited/total counts,
unaudited claims, purpose, reviewer, source basis, optional task review and artifact/report hashes.
Claim details include the exact report claim and evidence IDs. Empty sets remain unmeasured.

The implementation verifies every artifact's regular-file bounds, SHA-256, strict existing schema,
task/report binding and recomputed score. It rejects symlinks, malformed or rehashed invalid records,
and inconsistent task-review references. The read is owner-scoped and uncached, with limits of
32 records, 2 MiB per file and 8 MiB total. Any invalid record fails the entire read rather than
displaying a favorable subset. Missing records do not create a directory. Stable error responses
do not expose local paths or artifact contents.

Records may overlap or disagree and remain separate. A later positive review does not supersede
a negative review. Fixture judgements remain labelled software fixtures. These consistency checks
do not authenticate reviewers or independently establish source support. Original reports continue
to retain their creation-time `unreviewed` status; their separate reviews are displayed alongside
them. No report, historical evaluation summary, claim judgement, resource ledger, corpus or model
was rewritten. No new inference, source acquisition, held-out access or pilot expansion occurred.

## Agent-run verification

- Twelve initial reader contracts failed because the read service was absent. After implementation,
  the evaluation module has 24 passing tests, covering conflicting records, ownership, no directory
  creation, digest/schema/score/task/report/claim rejection, inconsistent task-review hashes,
  symlink rejection and per-file/total/count bounds.
- One API/CLI integration test passes against a real fixture journal with model dispatch disabled.
  It checks missing/foreign tasks, an empty record list, exact CLI/API agreement, fixture purpose,
  undefined empty-claim precision, no implicit success, unchanged run bytes, and safe corruption
  errors. Write/publication/migration/dispatch entry points are denied during inspection.
- Three isolated Node rendering tests pass: conflicting records retain individual coverage and
  purposes; hostile reviewer/source/claim strings stay literal text with HTML sinks forbidden;
  empty sets do not imply success; a failed refresh clears prior judgements and allows retry.
  Native disclosure controls and a labelled button expose the panel; loading/error status uses
  `role=status` and `aria-live=polite`. These tests do not establish visual or keyboard QA.
- The three existing approval scores were read and retained as three independent artifacts covering
  C1–C5. Their five supported/five audited counts and all ten total development claims are unchanged;
  task success and overall semantic acceptance remain unassessed.
  The [inspection receipt](../../../evals/reviews/claims-c1-c5-20261027/inspection-verification.json)
  binds the code/report/score hashes and verifies 17 unchanged files under each of the three roots,
  with network, subprocess, dispatch, migration and artifact-write entry points denied during reads.
  All 15 historical bundles and 127 review-packet file hashes also still verify; the five original
  rejected responses remain rejected under their original error codes.
- Locked Ruff lint/format, strict mypy (33 modules), pytest (**208 passed**, one actual-model test
  deselected), JavaScript syntax, the three Node tests and Git whitespace checks pass. The Node
  rendering command is included in CI; no remote CI run or push is claimed.

Browser verification was attempted through the in-app browser. Its existing connection-error tab
could not be bound because the browser URL policy blocked that error page. No alternate browser,
raw browser protocol or local-file-serving workaround was used. Live visual/keyboard verification
of this new panel is **skipped**; the API/CLI and isolated DOM results above are the actual checks.

Scientific/source/task-completion and human learning gates remain separate. T013/T023/T028 remain
open; T036 completes only the bounded saved-review inspection capability.
