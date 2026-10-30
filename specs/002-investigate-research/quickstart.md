# Investigate validation guide

Discover remains the default. Investigate T001–T010 are implemented and verified. Shared frozen tools and typed framework wrappers
pass their contract checks, and real private stdio MCP passes protocol parity checks.
Native-tool capability and adaptive orchestration remain planned
until their task evidence exists.
Use Python 3.12.14, uv and the committed lock; no Spec Kit or sibling upgrades.

## Existing checks

```bash
uv run --locked research-discovery-assistant doctor --json
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy src/research_assistant
uv run --locked pytest -q
node --test tests/ui/saved_reviews.test.cjs
```

Doctor/import checks must create no data, migrate nothing and perform no provider/source request.
The two-message integration must preserve all fixed-mode regressions and historical bundle reads.

## First integration checkpoint available now

The selected packages are locked and installed. After `uv sync --locked`, run:

```bash
uv run --locked pytest tests/integration/test_langchain_model.py -q
uv run --locked research-discovery-assistant integration-smoke --backend langchain
```

The second command explicitly performs two local-model calls, requiring existing model assets and
v3 fixed qualification. See [actual integration evidence](../../docs/evidence/investigate/integration.md).
The latter uses public synthetic metadata, the same fixed packet/settings through both adapters and
one isolated root. Inspect exact forwarded messages/options, both public responses and raw/normalized
usage. No native-tool/research-quality pass follows from its success.

## Subsequent checkpoints

1. Inspect the five strict tool schemas. Call valid, unknown and wrong-corpus IDs directly, through
   wrappers and a real initialized private stdio MCP client; compare normalized payload/error behavior.
2. Qualify a new full-history/tool-schema counter and run all ten predeclared public capability prompts.
   Retain invalid/finish/unknown-tool/failed outcomes. Native inadequacy is an explicit stop.
3. Only then run a bounded real `create_agent` task; inspect tool proposals, actual dispatch permits,
   final evidence membership and missing-source gaps under the original root ceilings.
4. Exercise last-unit races, repeated unavailable text, in-flight cancellation, uncertain crash/replay
   and incompatible recovery. Confirm no denied dispatch, fresh budget or late cancelled finding.
5. Use five reviewed development questions for the controlled comparison and one-variable repeat,
   retaining all outcomes. Keep independent task/claim reviews and eight human learning records open
   until actually supplied. Never inspect held-out material during these engineering checks.

See [contracts](contracts/interfaces.md), [data model](data-model.md), [plan](plan.md) and tasks for
exact scope and implemented commands. Public probe success does not establish learner mastery.

## Full-history counter qualification

`uv run --locked research-discovery-assistant agent-counter-smoke --qualify` explicitly runs five
public counting shapes on the existing local model under one isolated root. It executes no tools
and does not test native decision adequacy. The original four wires remain unchanged; T025 adds
finish-only/history counting and requires a v2 receipt. Historical v1 receipts do not qualify that
new shape. See [original results](../../docs/evidence/investigate/counter.md) and the
[synthesis-only decision](../../docs/investigate-synthesis-decision.md).
Changed package/profile/schema/lock or model identity invalidates the separate saved qualification;
imports and doctor never refresh it. A failed explicit qualification saves a failed active receipt.

## Native capability assessment

`uv run --locked research-discovery-assistant agent-capability-probes --qualify` explicitly runs ten
independent public native-tool tasks after current counter qualification, using only isolated
synthetic fixtures. This is inference, not a passive inspection command. The first frozen batch
completed with 5/10 passes; registered-ID prefixes were dropped. Do not rerun or start orchestration
to bypass that failure. See [actual outcomes](../../docs/evidence/investigate/capability.md) and the
[approved ID-copy decision](../../docs/investigate-native-gate-decision.md). The failed native receipt
is correctly rejected by readiness checks. The default remains fixed; single mode is unavailable.

## Approved ID-copy experiment

The user approved one separately versioned system-instruction append. Its explicit command is
`uv run --locked research-discovery-assistant agent-capability-probes --experiment
configs/agent-id-copy-experiment.json --qualify`. It requires the hash-pinned baseline artifacts and
copies their frozen fixtures into new task journals. The actual run completed at 9/10; only the
system suffix changed, and original files are intact. See [comparison evidence](../../docs/evidence/investigate/id-copy-experiment.md).
The approved [query-copy experiment](../../docs/evidence/investigate/query-copy-experiment.md)
subsequently passed 10/10 with the same controls. Its separately versioned explicit inference command
is `agent-capability-probes --experiment configs/agent-query-copy-experiment.json --qualify`.
The combined trusted instruction is frozen; T011 may proceed. Passive readiness inspection must
select that exact experiment and compatible code/model identities. Earlier policies retain their
failures. General single-mode CLI/API/UI selection is still unavailable.

## Single-mode record foundation

T011 [record/ledger/recovery/provenance checks](../../docs/evidence/investigate/single-records.md)
pass. This boundary preserves fixed defaults and rejects single in the existing fixed executor/API.
T012 [internal framework proposal runtime](../../docs/evidence/investigate/runtime.md) is implemented
with 32 controlled HTTP checks. T013 [evidence validation/publication](../../docs/evidence/investigate/evidence-publication.md)
passes 21 additional checks. T014's [actual assessment](../../docs/evidence/investigate/agent.md)
refreshed counter 4/4 and native qualification 10/10, then **failed the one agent case (0/1)**.
The model selected another research tool during forced synthesis; the host blocked it and published
a claim-free partial. `uv run --locked research-discovery-assistant agent-smoke` is the implemented
explicit diagnostic for the pinned public plan, with no acquisition/migration. Its recorded exit
was 1; preserve the failed run instead of retrying to select a pass. See the
[synthesis-only decision](../../docs/investigate-synthesis-decision.md). Its implemented binding fix
and [separate trial](../../docs/evidence/investigate/synthesis-only.md) passed counter 5/5 and native
10/10, then failed at provider HTTP 500 on final synthesis. The host retains one uncertain reservation
and blocks agent readiness; no further generation followed. The
[diagnostic decision](../../docs/investigate-provider-failure-decision.md) uses saved evidence
and fixtures. [T026 diagnostics](../../docs/evidence/investigate/provider-diagnostics.md)
preserve bounded safe provider metadata and valid counters; that checkpoint passed 510 software tests
with zero actual provider requests. The historical cause remains undetermined and uncertainty stays
charged. Further inference/public acceptance remains gated.
Single selection is implemented through T017 below, with execution still blocked. New runtime code
must receive matching qualification before actual inference. GitHub Actions workflows are prohibited;
verification stays local.

T015 [task-only durable recovery](../../docs/evidence/investigate/recovery.md) is implemented in the
internal library. `InvestigationRunner.resume(task_id, owner_id)` preserves the original root and
uses verified saved results without replaying spent/uncertain operations. It revalidates exact
identities, source bytes, reservation snapshot and the original deadline. Existing schema/CAS
transactions suffice; no migration or generic object serializer is added. All 542 software tests
pass, with zero actual provider calls.

T016 [cancellation/admission drills](../../docs/evidence/investigate/admission.md) add 31 offline
checks for in-flight cancellation, late output, contention and retry/repair boundaries. Unknown
consumption cannot authorize an explicit retry; single mode still performs no automatic retry or
schema repair. At that checkpoint 573 software tests passed, with no provider calls or qualification refreshes.

T017 [local mode controls](../../docs/evidence/investigate/controls.md) add explicit CLI/API selection
and saved single status/trace/Markdown/bundle inspection. Fixed remains default. `GET /api/modes`
passively reports single as disabled; the UI shows its unavailable reason. `run --mode single` and
single API creation/resume return `single_mode_not_ready` without creating a root or dispatching.
There is no user setting to bypass actual-agent acceptance. Sixteen new Python cases and four new
UI fixtures pass; the full suite has 589 Python tests and seven UI fixtures. The browser's passive
accessibility read confirms the fixed default and disabled single choice. Actual-agent, scientific,
source, human and release gates remain open.

T019 [comparison definition](../../docs/evidence/investigate/comparison-plan.md) reuses the five
previously declared reviewed public tasks and pins their historical partial bundles. Fifteen new
slots are `not_started`. The JSON is not accepted by the fixed `eval` command. T027–T029 must add
matched per-call output settings, isolated one-description variant support and a gated executor.
No actual run, profile change, qualification refresh or human review follows from this definition.

T027 [shared-cap controls](../../docs/evidence/investigate/comparison-cap.md) are implemented for
trusted library construction only. Default fixed wires/configuration and root ceilings are unchanged;
wrong-cap recovery and configuration drift cannot dispatch or publish. All 607 Python tests and
seven UI fixtures pass. T028/T029 remain; no comparison was executed or qualification refreshed.

T028 [description bindings](../../docs/evidence/investigate/description-variant.md) now isolate
one planned tool-description leaf across counting, SDK tools, qualification and recovery. Default
wires/checkpoint identities and active baseline profiles/receipts stay intact. All 629 Python tests
and seven UI fixtures pass; actual qualification and comparison execution remain gated.

T029 adds [guarded comparison controls](../../docs/evidence/investigate/comparison-controls.md).
The passive check is safe before local model/source provisioning:

```sh
uv run research-discovery-assistant comparison-check --plan configs/investigate-development.json
```

Without a final manifest it returns `comparison_manifest_required`, exit 1, with current code/lock
hashes and zero provider requests. It authenticates the unchanged parent before following any
reference. It does not migrate storage, create directories, acquire sources or warm the model.

Future execution requires a strict `investigate-comparison-execution-v1` manifest under
`experiments/investigate-comparison-inputs/`. Its fields are `parent_plan_hash`, `frozen_at`,
`code_hash`, `lock_hash`, `settings_hash`, `variant_profile`, `prediction`, `source_review`,
`cache_backend`, and `qualifications`. Settings are canonical JSON with an absolute resolved data
directory. File references contain `path` relative to that inputs directory and `sha256` of exact
bytes; symlinks, traversal, changed files, duplicate keys and unknown fields are rejected.
`qualifications` pins `fixed`, `baseline_counter`, `baseline_native`, `variant_counter`, and
`variant_native` active receipt bytes; their existing immutable result checks still apply.

The prediction record requires three substantive fields (`tool_use`, `cited_evidence`, `latency`)
and `retrospective: false`. Source readiness requires the exact five task IDs, corpus hash,
`scope_and_limitations` and `ready_for_development_exercise: true`. Cache/backend records require
that corpus hash, `conditions`, `same_resident_model: true`, `frozen_source_cache: true`,
`concurrent_requests: 1`, and `implicit_warmup: false`. Every record includes its `kind`, parent
hash, `recorded_at` no later than the manifest freeze, and `attributed_to`. These are attributed
inputs, not independent proof of human judgement or cache state. Blanket document approval does
not supply a prediction or source review. Do not generate those answers on the user's behalf.

`comparison-check --plan ... --manifest ...` checks these inputs and current admission gates without
inference. `comparison-run` requires both explicit paths and passes those same checks before any
root/output provisioning. It refuses any already claimed parent execution directory, even after
an incomplete creation intent. There is no comparison resume, fixture flag, gate override, hidden
warmup or automatic replacement. Later slots remain unstarted after interruption, cancellation,
uncertain usage, overrun or admission failure. Original roots retain their existing inspection,
trace/export and cancellation controls. Task success and claim support require separate review;
empty claims never imply perfect precision and cache attribution never implies latency causality.

Actual-agent acceptance is still blocked by T014/T025. No T020 comparison, provider generation,
qualification refresh or source acquisition follows from this engineering checkpoint.
