# T030 bounded provider acceptance investigation — 31 October 2026

This declares a new engineering diagnostic sequence after T026's implemented safe diagnostics,
T015–T017 recovery/control checks and T027–T029/T021 verification. It does not replay or retry the
uncertain T025 operation, accept its consumption, change its deadline or replace either failed
trial. The user has authorized continued implementation; this scope declaration precedes any new
model request. It is separate from the fifteen-task T020 experiment and requires no invented human
prediction, source judgement or semantic score.

Question: can the unchanged existing provider complete the pinned public agent case with current
safe failure metadata, or does it produce a newly inspectable failure? The old missing error body
cannot be recovered. A new success cannot explain the old HTTP 500; a new generic server error
cannot establish a parser/runtime/truncation cause. The expected host behavior is to preserve safe
phase/route/status/category, retain available counters independently, charge unknown usage, stop
without repair and publish only an honest verified partial when possible.

Frozen identities and passive counter estimates are in
[`provider-acceptance-plan.json`](evidence/investigate/provider-acceptance-plan.json). Code SHA-256
is `b5fd819a65b46623de9ac685625774ec0e271a64587b9660071cad285f12d711`; lock remains
`9a3b277e736983f66e5eb78067dcc7895585f92e4211b3ba9ba82bedefac4cc7`.
Keep qwen3:4b-instruct-2507-q4_K_M, its existing digest/runtime/template/tokenizer/assets, baseline
registry/profile, frozen query-copy instruction, selected corpus and `agent-runtime-check.json`
question/criteria. No prompt/schema/guard/result-limit/model/provider change is selected. Only the
already verified safe diagnostics/recovery/control implementation differs from the older trial.
No active description variant, cache warmup, download, source acquisition, held-out work, migration
of application storage, paid service, workflow, push or release is included.

Execute at most this serial sequence, using existing explicit protocol helpers:

1. Preserve exact prior active counter/native receipt bytes and all original result hashes in one
   new investigation directory before qualification. Passive source/code/lock/profile/assets and
   corpus checks must pass first. No application task/root/output is provisioned by passive checks.
2. Run **one** current-code five-shape baseline counter batch, `agent-counter-smoke --qualify`.
   Its original root permits five model calls, 20,000 cumulative input, 640 output and 120 seconds;
   each output is at most 128. No research tool is dispatched. Conservative per-wire estimates sum
   to 35,703, but observed usage reconciles within that original 20,000 root; insufficient remaining
   allowance must stop rather than increase the ceiling. A failed batch stops later phases.
3. Only on a compatible 5/5 pass, run **one** unchanged ten-probe baseline-policy native batch,
   `agent-capability-probes --experiment configs/agent-query-copy-experiment.json --qualify`.
   Each original isolated root allows one model, two tool attempts, 20,000 input, 128 output,
   up to 120 seconds and bounded tool time; the existing batch deadline is 600 seconds. Retain all
   ten planned outcomes, failures and unstarted rows; do not replace a failure or adjust expectations.
   Anything other than compatible 10/10 stops before the agent phase.
4. Only on those compatible passes, run **one** fresh `agent-smoke` root using the unchanged pinned
   public task and original nine structural acceptance criteria. Limits stay 12 tools, 10 models,
   20,000 input, 4,000 output, 120 seconds, 10-second tools bounded by remaining time, 512 output per
   call and no automatic retry/repair. Record actual safe diagnostics, usage and original
   observation/report/provenance/bundle hashes. Do not replay any saved old wire or use its root.

Maximum declared envelope: **25 model generations, 240,000 cumulative input, 5,920 output, 32 tool
attempts and 840 active seconds**, across the explicit original isolated roots. Actual HTTP identity
requests are separately recorded by existing guarded phases and are not generations. Identity
checks may request only the existing loopback version/tags/show routes; no implicit chat/warmup is
allowed. Existing helpers retain each outcome and admission/timeout behavior; a failed phase ends
this sequence. Service unavailability is a retained failure, not permission to repeat a batch.

A new directory under `experiments/investigate-provider-acceptance/` records the plan hash, source/
lock and prior active hashes, exact invoked phases and their immutable result hashes. Active
baseline qualification pointers may change explicitly during these two batches; original receipts
and all previous experiment/source/model bytes stay intact. An agent failure invalidates readiness
as before. Aggregate reported/reserved usage and unresolved counts are retained; no uncertainty is
converted into zero. Failure text/private reasoning/headers remain outside safe result records.

After the one sequence, stop. A failed or uncertain result retains the public single gate and needs
another evidence-backed decision; do not repeat to select a pass. A structurally passing cited trace
is engineering evidence only and still needs an explicit, tested acceptance implementation before
public single mode can change. It does not supply semantic/source/task-success/learning evidence,
qualify a description variant, start T020, select an architecture or release. Record the result in
`docs/evidence/investigate/provider-acceptance.{md,json}`; leave T030 incomplete if the acceptance
gap remains. The separately requested comparison prediction remains pending.
