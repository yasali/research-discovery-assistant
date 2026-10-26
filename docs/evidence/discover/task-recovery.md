# Task control and crash recovery — 26 October 2026

T019 adds hash-anchored stage checkpoints, an exclusive OS execution lock, explicit compatible
resume and shared CLI/API control. Checkpoints bind request, original configuration/limits, code,
lockfile and corpus identities; include retained retrieval context, packing, bounded parsed model
output and stage events; and are anchored by the task journal. They never contain model reasoning
channels or provider credentials. New task JSON fields have defaults; no automatic database migration
is introduced. Older active tasks without a checkpoint return `checkpoint_unavailable` on resume.

Recovery requires an owned, active, unexpired task, compatible workflow/checkpoint/code/lock/config,
verified artifacts and an available exclusive lock. It retains the original task/owner, timestamps,
limits and every reservation. It continues at the recorded next stage. If that next dispatch already
has a reservation but no saved output, it produces an `interrupted_operation` partial evidence report;
it never reuses a permit or silently sends the call again. A saved model response can continue through
citation validation without another call. Terminal tasks cannot resume. Polling/status/export do not
start or resume execution; the read-only lock probe creates no file or directory.

Cancellation is serialized with checkpoints and final publication. Late/unknown usage stays recorded
while cancelled findings remain unpublished. Partial model findings, as well as complete findings,
must pass the original deadline both before and after artifact publication. Expired synthesis falls
back to a host evidence-only partial report; it does not publish late model prose. Unexpected execution
or artifact-write failure records a failed root when journal storage remains available.

Available CLI commands (local server-owned namespace, no client-selected owner):

```bash
uv run research-discovery-assistant run --corpus CORPUS_ID --query 'QUESTION' --mode fixed
uv run research-discovery-assistant status --run TASK_ID
uv run research-discovery-assistant cancel --run TASK_ID
uv run research-discovery-assistant resume --run TASK_ID
uv run research-discovery-assistant export --run TASK_ID --format markdown
```

The run command accepts the same year/full-text filters as the UI. JSON partial status is explicit;
partial is exit 0, operation failure is 1, invalid input is 2. Markdown is printed to stdout. No task
command migrates storage or downloads sources/models. The UI now offers explicit resume only for an
interrupted task with a checkpoint; incompatible/expired requests return typed errors.

Agent checks: locked Ruff, format, strict mypy and **166 passing pytest tests, one live-model test
deselected**; JavaScript syntax and Git whitespace checks pass. Seventeen new recovery checks cover
checkpoint continuation, expiry, changed configuration/source, busy/foreign ownership, schema/code/
byte corruption, workflow incompatibility, explicit API recovery and CLI read/cancel/resume/export.
Three genuine child-process exits occur during dispatch, after a settled response before checkpoint,
and after response checkpoint. Unresolved/settled usage survives each exit; recovery never increases
model/tool counts for a completed or uncertain operation. Saved response recovery retains the
controlled finding only after validation. These are synthetic transport/software checks, not model
research-quality or human semantic review.

Actual CLI no-match run `task:1f80d548f6144203bb389c4d663361f3` produced a saved partial report;
status/export read it with one tool attempt and zero model calls. Actual browser diagnostic
`task:3f7ef4e36f964d9785d455b5412967d4` was explicitly interrupted after saving the paper search.
Status showed one attempt and an inactive execution. Clicking Resume retained the original deadline
`2026-10-26T22:44:44.847878+00:00`, recorded exactly one `explicit_resume` event and finished with six
tool attempts, zero model calls and zero unresolved reservations. Zero model capacity was explicitly
set for this diagnostic. Its six verified passages remain evidence-only, not generated conclusions.

T020 still extends trace/bundle portability and verifies loaded-code identity, model/profile/schema
identities and safe diagnostics in greater detail. T013 human label review and scientific acceptance
remain pending; this checkpoint does not close the Discover gate.
