# Deferred browser verification completed — 27 October 2026

Browser controls became available again after the earlier automatic-review usage limit. The live
server on `127.0.0.1:8002` served the committed `5b7935b` application. Two explicitly named software
diagnostic roots used **zero model capacity**, the existing frozen pilot and no external acquisition:

- `task:21ed5581e138455887c91f79cda25ec3`: evidence-only partial report, `budget_exhausted`, six tool
  attempts, zero model calls/input/output and zero unresolved reservations. The saved-run URL
  restored its status, honest evidence-only limitation, access badges, source passages and exports.
- `task:d0b2fbfb9a844dd4ba2abbe1f0346eb8`: cancelled before execution, zero tool/model usage and no
  report. Its saved-run URL restored cancelled status and exposed Inspect trace without report
  downloads. The trace showed `task-diagnostic-v1`, captured code/lock/corpus/expected-model context,
  deterministic trace ID and empty reservations, with source verification explicitly not rechecked.

Inspect trace was clicked for both roots and its JSON visibly rendered. The partial root's Download
run bundle control was clicked and the owned server recorded HTTP 200 for that exact export route.
No downloaded-browser-file byte comparison is claimed. Independently, the same root's CLI bundle
was written to `/tmp/rda-browser-bundle-20261027.json`; offline inspection returned
`verified_artifact_consistency`, status partial, semantic review unreviewed and original assets
required for raw-source rechecking. The cancelled trace screenshot is
`/tmp/rda-cancelled-trace-browser-20261027.png` (local, not committed).

These checks close the deferred live trace/control verification from T020/T026. The earlier blocked
attempt remains accurately recorded in its historical evidence. This is application behavior
verification, not a real-model comparison, human relevance review or semantic acceptance result.

The separate generated review worksheet's `file:` preview was denied by the browser URL policy;
its offline JSON/HTML checks and that limitation are recorded in
[the development-review handoff](../../development-review-handoff.md). No alternate browser,
indirect serving route or raw browser command was used to bypass the policy.
