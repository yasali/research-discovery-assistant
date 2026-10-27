# Run provenance and portable inspection — 27 October 2026

T020 adds `fixed-run-v2` manifests and `portable-run-v1` inspection bundles. V2 records request/report/
model/checkpoint schema hashes, system/prompt/response hashes, parser versions, corpus/index hashes,
expected and observed model identity, counter profile/method/exactness, generation options, actual
host dependency versions, code/lock hashes, Git revision and package/lock dirty state. Stage events
include UTC start time, duration, outcome, safe error code and operation identity where applicable.
Reservations record creation/reconciliation timestamps; old records retain explicit missing values.

The code snapshot is captured when the package is imported, using bounded reads of packaged Python,
HTML, CSS and JavaScript plus the lockfile. Before task creation, recovery, dispatch and publication,
the workflow checks for changed bytes. A server whose files were edited must restart before new
work. This prevents a run from naming newly edited disk code while executing an older loaded source
snapshot. It is a packaged-source identity, not proof against arbitrary in-memory monkeypatching.
Fingerprinting imports remain read-only: no data-directory creation, database connection, provider
call or Git subprocess. Explicit execution may read Git identity only after verifying this exact
repository root; an ancestor repository's HEAD is never substituted.

Only a schema-validated public comparison response is retained. Its original JSON text is checked
against both the parsed result and SHA-256, then stored as an immutable artifact. Thinking/tool
channels and raw provider error messages remain excluded. A deliberately injected `secret-canary`
provider error does not appear in the exported bundle. Counter-profile changes between packing
and generation fail before HTTP dispatch; resume retains the recorded producing profile.

`GET /api/tasks/{id}/trace` verifies the saved report/source links and returns the exact original
manifest bytes with its hash as ETag. It preserves old v1 documents rather than backfilling their
bytes or missing timestamps. The UI adds manifest inspection and bundle download controls. Markdown
includes expanded provenance; no model/schema validity result becomes semantic acceptance.

The portable JSON contains the owned task, frozen corpus manifest, cited normalized passages,
reservation snapshot, current journal usage and the referenced report/manifest/packet/public-response/
checkpoint objects. Referenced hashes, request/corpus/producer membership and structured response
links are checked before export. The bundle is bounded to 16 MiB and does not contain raw source
assets, model weights, credentials or private reasoning. It is an inspection bundle; original raw
source/index/model assets remain separately hash-pinned for source rechecking and a full rerun.
Consistency of an independently supplied bundle does not authenticate its origin or certify claims.
Bundle inspection never imports it into the journal, resumes a task or fetches an asset.

```bash
uv run research-discovery-assistant export --run TASK_ID --format bundle > run.json
uv run research-discovery-assistant inspect-bundle --path run.json
```

Agent checks: locked Ruff/format/strict mypy and **170 passing pytest tests, one actual-model test
deselected**; JavaScript syntax and whitespace checks pass. Added checks cover database-independent
bundle inspection, changed object bytes, exact trace response hashes, public response/packet/report
tampering, source/code/profile binding, timestamps and raw-error redaction. Existing real-process
recovery checks still pass. No protected evaluation paths or labels were read.

Actual local diagnostic `task:c4ee1041a3b54ef98c50fc285bc7e7ec` used explicitly zero model capacity,
returned an evidence-only partial result and exported three objects in a 159,210-byte bundle at
`/tmp/research-discovery-run.json`. Inspection from `/tmp` succeeded without a research database
there, reporting `verified_artifact_consistency`, `semantic_review: unreviewed` and
`original_assets_required_for_raw_source_recheck`. Its package hash is
`5490759c4edaad3a2f778eafeffbb42267ce50770696b3c41cd8130fed7c968a`; Git dirty state was recorded
truthfully while this checkpoint was uncommitted.

The final live-browser navigation for the new bundle controls was blocked before execution by
automatic approval review because its usage allowance was exhausted. This is a verification limit,
not an application failure. Earlier comparison/recovery browser checks stand; the trace/bundle API
routes were checked with the in-process ASGI fixtures and JavaScript passed syntax checking. No
fresh live-browser manifest/bundle view is claimed.

Later work completed evaluation tooling, fault drills, packaging and the convergence assessment.
T026/T027 add creation-time root context, report-free safe diagnostic traces and portable evaluation
task/split bindings; see [convergence](convergence.md). Published historical manifest bytes remain
unchanged. Fresh browser validation of these diagnostic controls is also unperformed under the same
automatic-review usage limit. Human development-task/label and scientific source/claim review remain
pending in the [acceptance record](acceptance.md).

On 27 October, browser access was available again and the deferred partial/cancelled trace and bundle
controls were checked successfully. See [browser verification](browser-verification.md). This closes
the earlier runtime UI verification gap without changing the scientific acceptance state.
