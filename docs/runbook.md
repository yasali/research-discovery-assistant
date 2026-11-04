# Local Research Discovery Assistant runbook

Use Python 3.12.14 and uv 0.12.5 from the repository root. No Spec Kit, sibling-project or model
upgrade is required. Explicit setup installs the locked application environment:

```bash
uv sync --locked
uv run research-discovery-assistant --help
uv run research-discovery-assistant doctor --json
```

`doctor` reads versions/path presence; it does not connect to storage/providers, migrate, acquire
assets or infer. Missing data/model readiness is expected on a clean checkout.

## Current fixed / single availability

```bash
uv run --locked --no-sync research-discovery-assistant modes --json
uv run --locked --no-sync research-discovery-assistant modes --settings /absolute/path/to/local.toml --json
```

These commands, `GET /api/modes` and the UI availability read inspect bounded stored proof and
referenced records, without database access, model-asset loading, provider requests or provisioning.
Fixed remains default. Real single remains `single_mode_not_ready`: the current code has no genuine
fresh scoped activation proof. Document approval, an old native receipt or T076's partial candidate
cannot enable it. No settings/request field chooses the trusted scope, profile, owner or host budget.

Once separately qualified and explicitly activated, the sole supported recipe is the frozen pilot,
required-gap synthesis-2048 path with ordinary local-user ownership and original-or-stricter limits.
Creation/execution/recovery independently check current qualifiers, model assets and source bytes.
Availability is configured readiness; it does not replace full admission. Missing/corrupt/stale/
revoked proof blocks new work. Recovery retains the original scope, owner, deadline and ledger;
it cannot adopt a new active scope or resend uncertain work. Saved reads remain passive after
revocation and diagnostic local-agent-check roots remain isolated from ordinary API owners.

See [current readiness](investigate-scoped-readiness.md), [source verification](evidence/investigate/public-single.md)
and [installed/container verification](evidence/investigate/scoped-distribution.md). The next
[scoped qualification plan](investigate-scoped-qualification-plan.md) is preparation only and
requires a new tested/frozen/committed exclusive harness before separately authorized requests.
The diagnostic commands in the historical sections below record earlier contracts; they do not
refresh current readiness or authorize repeating an old sequence.

## Reproduce software checks without source/model downloads

```bash
uv run --locked --no-sync ruff check .
uv run --locked --no-sync ruff format --check .
uv run --locked --no-sync mypy src/research_assistant
uv run --locked --no-sync pytest -q
node --test tests/ui/*.test.cjs
```

On macOS, a long verification run can use `caffeinate -i uv run --locked --no-sync pytest -q -x`
to hold a temporary idle-sleep assertion for that process. Machine suspension can expire the
application's original wall-clock deadlines; verification must not extend/reset those deadlines
or change expectations to hide an interrupted run.

The fixtures explicitly create isolated synthetic corpora/journals, inspect/export citations and
exercise cancellation/crash recovery. Actual-model/live-source markers are excluded. The installed
wheel smoke is also available; use a new temporary environment and an empty working directory:

```bash
uv build --wheel --out-dir /tmp/rda-dist
uv export --locked --no-dev --no-emit-project -o /tmp/rda-requirements.txt
uv venv --python 3.12.14 /tmp/rda-wheel-env
uv pip sync --python /tmp/rda-wheel-env/bin/python --require-hashes /tmp/rda-requirements.txt
uv pip install --python /tmp/rda-wheel-env/bin/python --no-deps /tmp/rda-dist/*.whl
```

Then run `/tmp/rda-wheel-env/bin/python /ABSOLUTE/REPOSITORY/scripts/verify_installed.py
--expected-lock LOCKFILE_SHA256` from an empty directory. Obtain the SHA-256 of this checkout's
`uv.lock`; do not substitute a guessed value. The script checks packaged metadata/UI and performs
only its explicit temporary migration, with zero provider calls.

## Use the existing frozen pilot

The selected local pilot is fifty metadata records, forty-two abstracts, five permission-checked
texts and 713 passages. Its cached bytes are intentionally outside Git. If those local assets are
available, use their exact snapshot; live recollection is a new unreviewed snapshot, not an identical
replacement. Current corpus ID:

```text
corpus:3b7b03c6d4bb188ae4eb13913dd0336a961f6adf9cb7f932f4d4b875706a98ac
```

```bash
uv run research-discovery-assistant search --corpus CORPUS_ID --query evaluation
uv run research-discovery-assistant serve --port 8002
```

Open `http://127.0.0.1:8002/`. Find papers, inspect their source access/paragraph/hash/licence and use
Compare papers with citations. At most five candidates supply bounded comparison context. Missing
text is not fetched in frozen execution. Source availability does not imply a whole paper was read.
The current model needs its existing pinned assets and explicit protocol qualification:

```bash
uv run research-discovery-assistant model-check
uv run research-discovery-assistant model-smoke --qualify
```

`model-check` performs no inference. The optional smoke explicitly runs two public synthetic probes
under an isolated ledger; it is not research-quality acceptance. No command downloads model assets.
Restart the local server after changing packaged code/lock bytes; stale processes refuse new work.

## Inspect, cancel, recover and export

```bash
uv run research-discovery-assistant run --corpus CORPUS_ID --query 'QUESTION' --mode fixed
uv run research-discovery-assistant status --run TASK_ID
uv run research-discovery-assistant trace --run TASK_ID
uv run research-discovery-assistant cancel --run TASK_ID
uv run research-discovery-assistant resume --run TASK_ID
uv run research-discovery-assistant export --run TASK_ID --format markdown
uv run research-discovery-assistant export --run TASK_ID --format bundle > run.json
uv run research-discovery-assistant inspect-bundle --path run.json
```

Saved `?run=TASK_ID` URLs and status/export reads do not execute or resume work. Cancellation prevents
new dispatch and late findings. Resume requires an owned, compatible, unexpired interrupted checkpoint
and preserves spent/unknown usage and the original deadline. Uncertain dispatched work is not resent;
the host returns partial retained evidence. Terminal tasks cannot resume. Unsupported/incompatible
or expired work returns typed errors. Failed artifact writes remain failed diagnostics when no report
can be published; no empty success is manufactured. `trace` reads a saved manifest for a published
report or safe journal diagnostics otherwise, without scheduling work or creating a run directory.
New roots include creation-time code/lock/corpus/model context; older missing context is explicit.
Diagnostics do not recheck source authenticity or expose late response findings.

Bundles verify artifact consistency offline, not raw-source authenticity or scientific support.
Keep original source/index/model assets for full source rechecking/reproduction. Claims and review
artifacts have separate immutable lifecycles:

```bash
uv run research-discovery-assistant claims --run TASK_ID
uv run research-discovery-assistant score --run TASK_ID --audits human-audits.jsonl --review human-task-review.json
uv run research-discovery-assistant compare --runs TASK_ID_A TASK_ID_B
uv run research-discovery-assistant eval --split dev --config configs/evaluation-dev.json
```

The fifteen public development criteria and partial relevance pool have attributed source review;
current code/model qualifications and the particular experiment scope still govern execution.
This generic fixed evaluation command is distinct from the guarded Investigate comparison below. Evaluation task/split/repetition and frozen taskset hashes are host-owned and retained in
root/portable provenance; public requests cannot select them. Empty audit precision is undefined, and fixture/schema/citation passes do not establish
semantic support. No held-out path is discovered or supplied here. See `docs/evaluation-plan.md`.

## Container software reproduction

```bash
docker build --tag research-discovery-assistant:local .
docker run --rm --read-only --network none research-discovery-assistant:local doctor --json
```

The image pins Python/uv manifests and locked runtime packages and contains no research/model bytes.
It defaults to read-only diagnostics. Use native local serving for the verified UI/model deployment;
the loopback model policy is unchanged and no public/container listener exception is included.
The image includes the packaged model/agent profiles and native/copy/agent plans. The current
[offline distribution check](evidence/investigate/scoped-distribution.md) derives an image from an
already cached locked dependency base, adds only the application wheel and runs with network off,
read-only root, non-root user, bounded CPU/memory/PIDs and temporary space. It does not claim a
fresh registry build of this Dockerfile. Model/source assets are not included. GitHub Actions workflows are prohibited; run verification locally. Current Investigate
software reproduction and its separate open model/research gates are recorded in
[Investigate acceptance](evidence/investigate/acceptance.md).

Actual results and limitations: [fault drills](evidence/discover/fault-drills.md),
[reproduction evidence](evidence/discover/reproduction.md), [provenance](evidence/discover/run-provenance.md).

Current gate: [acceptance](evidence/discover/acceptance.md). Completed engineering review and remaining
external review are recorded in [convergence](evidence/discover/convergence.md).

For source-grounded human input, prepare the offline [development-review worksheet](development-review-handoff.md).
Preparation does not change evaluation labels or run the model.

## Prepare the recorded claim audit

The first development pass is local at
`experiments/dev/eval-e1b27874a77c4da58e1892063aabc9ac/`. It produced fifteen partial reports;
[results and limitations](evidence/discover/development-evaluation.md) distinguish software output
from scientific review. From this checkout with original frozen assets, choose a new output path:

```bash
uv run --locked --no-sync python scripts/prepare_claim_review.py \
  --evaluation-dir experiments/dev/eval-e1b27874a77c4da58e1892063aabc9ac \
  --output experiments/claim-review/my-review
```

The script verifies task/root/report/bundle bindings before export, preserves the preselected five
tasks including failed/empty cases, and creates blank claim/task drafts. It does not execute work or
author judgements. Read `review-card.md` with its exact sources and frozen criteria, then supply
actual support/core/fabrication and task-outcome reviews. Blank drafts cannot pass the scorer.
Existing output directories are protected from overwrite. Partial relevance pools do not yield
ranking scores; report support/task success and audited/unaudited denominators separately.

## Inspect separate saved reviews

```bash
uv run research-discovery-assistant reviews --run ACTUAL_TASK_ID
node --test tests/ui/saved_reviews.test.cjs
```

In a saved report, expand **Saved reviews** and select **Load saved reviews**. This makes only a
read request to `/api/tasks/ACTUAL_TASK_ID/reviews`. Records retain their own claim coverage,
reviewer, purpose and source basis, including conflicting judgements and fixture reviews. A missing
review is unmeasured; original report and evaluation artifacts stay unchanged. Hash/score checks
do not authenticate the named reviewer or establish scientific acceptance. Reads are bounded to
32 regular files, 2 MiB each and 8 MiB total; invalid records fail with `invalid_review_artifact`.
See [the inspection evidence](evidence/discover/saved-review-inspection.md), including the skipped
live browser check.

## Evidence packet compatibility

New host packets use `evidence-v3`. Historical `evidence-v2` reports/bundles remain inspectable under
their original rules, but legacy packets cannot start new inference. `model-check` reports the
current packet version and performs zero inference; an older qualification is insufficient. Run
`uv run research-discovery-assistant model-smoke --qualify` explicitly to repeat the two public,
bounded protocol probes when qualification is needed. They do not run development questions or
prove research quality. See [v3 verification](evidence/discover/abstract-context-guard.md).

An explicit ABSTRACT paragraph inside a full-text source remains an abstract for supplied-context
completeness. Missing non-abstract context is sent in the counted prompt and retained in partial
fallback gaps. A broad INTRO label alone does not prove methods are absent. The `compare` command
includes packet version among controlled conditions; do not treat v2/v3 policies as equivalent.

## Guarded LangChain protocol integration

```bash
uv sync --locked
uv run --locked pytest tests/integration/test_langchain_model.py -q
uv run --locked research-discovery-assistant integration-smoke --backend langchain
```

The explicit smoke performs one direct and one LangChain public two-message model call using
the same admitted packet/model/settings and one isolated two-call root. Existing local assets and
v3 qualification are required. It writes under ignored `experiments/integration-smoke/`, preserves
all passed/failed/cancelled/not-started outcomes and records raw/normalized usage. Imports, doctor
and command help do not invoke it. See [actual evidence and limits](evidence/investigate/integration.md).
The result is protocol-only. The separately verified internal shared tools and typed wrappers now
have their own [boundary evidence](evidence/investigate/tools.md). Run their deterministic checks with
`uv run --locked pytest tests/contracts/test_research_tools.py tests/contracts/test_langchain_tools.py -q`.
These checks use synthetic frozen sources and no model. The [private MCP boundary](evidence/investigate/mcp.md)
is also implemented. `uv run --locked pytest tests/integration/test_mcp_tools.py -q` performs real
stdio initialization/discovery/calls against temporary synthetic sources, with zero model calls.
Imports and construction start no subprocess; entering `private_mcp(service)` explicitly starts
one private child under a host-owned existing task. No standalone public MCP listener is exposed.
The [full-history counter](evidence/investigate/counter.md) has a separate profile/qualification.
`uv run --locked research-discovery-assistant agent-counter-smoke --qualify` explicitly runs five
public model counting checks, with no tool execution or automatic retry. It saves a separate
passed/failed v2 active qualification, leaving fixed qualification unchanged. T025 adds one
finish-only/history shape after the four unchanged original wires. Historical v1 receipts cannot
qualify the new shape. Changed code, schemas,
profile, lock or model identity invalidates its readiness; imports/doctor never run these probes.
The [ten native-tool probes](evidence/investigate/capability.md) now have an explicit
`agent-capability-probes --qualify` command. It runs ten separate bounded synthetic tasks with
inference and preserves all failures. The first batch passed 5/10; five tasks dropped ID prefixes.
The original failed native receipt remains historical. The [ID-copy decision](investigate-native-gate-decision.md)
was approved and its one-run [ID-copy experiment](evidence/investigate/id-copy-experiment.md) reached
9/10. The subsequently approved [query-copy experiment](evidence/investigate/query-copy-experiment.md)
passed 10/10 and froze the combined instruction. Its explicit inference command is
`agent-capability-probes --experiment configs/agent-query-copy-experiment.json --qualify`; it requires
the pinned parent/original artifacts and current counter qualification. Earlier policy scopes cannot
inherit its pass. Single-mode contract work can proceed; changed code requires matching qualification.
For passive inspection, open the saved capability JSON and learning guide.
No automatic source/model acquisition or hosted tracing is enabled.

T011 [single-mode records and recovery allowlists](evidence/investigate/single-records.md) are
implemented. Existing fixed task creation/execution rejects single with `mode_not_available`;
accepting the record schema does not enable public single execution. T012 [internal framework proposal
runtime](evidence/investigate/runtime.md) passes 32 controlled HTTP checks. T013 [producer-bound
validation and publication](evidence/investigate/evidence-publication.md) pass 21 additional boundary
checks. T014's [one actual-agent assessment](evidence/investigate/agent.md) **failed (0/1)** after
current-code 4/4 counter and 10/10 native qualification. `uv run --locked
research-discovery-assistant agent-smoke` explicitly runs the pinned public case in
`configs/agent-runtime-check.json`; it requires an existing compatible corpus and qualifications,
performs no migration/acquisition, and saves observation, usage and report/bundle hashes under
`experiments/agent-smoke/`. Exit 0 requires an actual model-produced cited report meeting every
structural criterion. The recorded exit was 1: a research-tool choice during forced synthesis was
blocked, leaving a claim-free host partial. Do not rerun it to select a pass. T025's
[finish-only binding fix](evidence/investigate/synthesis-only.md) passes its fixture/package checks.
After explicit service restoration and counter 5/5 / native 10/10 qualification, its separately
declared one-run trial failed with HTTP 500 during the correctly narrowed final call. One uncertain
reservation remains charged; agent counter readiness was invalidated. Do not refresh and retry
that operation to clear uncertainty. The [next diagnostic boundary](investigate-provider-failure-decision.md)
uses existing evidence and fixtures before any new generation. Its
[safe diagnostics](evidence/investigate/provider-diagnostics.md) are implemented: optional single
trace records retain host phase/route/status/category, payload state and valid counters without
provider error text. Matching-model error envelopes obey the existing JSON/encoding/256-KiB bounds;
unknown counters stay charged independently. The old HTTP 500 cause remains undetermined. This
diagnostic checkpoint made no actual provider calls or qualification refresh. Recovery support is
recorded below; no retry/resend or public single-mode readiness is granted by diagnostics.

T015 [durable recovery](evidence/investigate/recovery.md) now exposes internal
`InvestigationRunner.resume(task_id, owner_id)` only. It verifies the original root, deadline,
identities, source bytes and exact reservation snapshot under the existing exclusive lock. Saved
results are reused; reserved or settled operations without matching durable output block recovery.
Even empty checkpoints require explicit compatible resume. Strict public checkpoints use existing
CAS/Store transactions, with no schema migration or generic object serializer. New portable single
bundles include the terminal checkpoint. T016 [cancellation/admission drills](evidence/investigate/admission.md)
verify late-output exclusion, atomic last-unit races and explicit retry restrictions. A retry requires
a settled, non-overrun parent with a retryable outcome; uncertain usage is not permission to resend.
Single mode has no automatic retries or schema repairs. T017 [local controls](evidence/investigate/controls.md)
now route CLI/API requests and saved reads by the recorded mode, with fixed as the default. `run --mode single`
and single API creation/resume return `single_mode_not_ready` before scheduling or provisioning.
The UI disables single with an explanation; saved single status/trace/exports remain passive and
do not require current model assets. Enabling execution requires a later evidence-backed acceptance
change, as well as compatible qualification; there is no settings bypass. The historical T021 record has 688 passing Python tests
and seven UI fixtures; current source/distribution checks are linked above. That controls checkpoint
performed no actual inference. Code changes invalidate qualification
until explicitly refreshed. Scientific/source and human gates remain open.

GitHub Actions workflows must not be created. Run verification locally; no remote CI is part of this checkpoint.

T019's [comparison definition](evidence/investigate/comparison-plan.md) and
`configs/investigate-development.json` are plan-only artifacts. The fixed-only `eval` loader rejects
that schema. T029 now provides separate guarded comparison commands. Do not treat historical fixed outputs as matched
controls: public fixed uses a 4000 per-call output cap and single uses 512. T027
[comparison controls](evidence/investigate/comparison-cap.md) add a trusted fixed-call cap of 512,
with unchanged defaults and cumulative limits. T028 isolates the description variant and T029
implements the guarded executor. T020 execution remains blocked. Original root
ceilings, failed outcomes, unknown usage and review denominators remain unchanged. The requested
human prediction is separate from document approval and is not supplied by the agent.

T028 [isolated variants](evidence/investigate/description-variant.md) bind a trusted parent plan,
one exact description leaf and a derived profile without changing defaults. Qualification/failure
records use their own parent/binding directory; they never fall back to baseline active files.
No public variant option is exposed. The definition is not runnable through `eval`.

```bash
# Passive; absent manifest returns comparison_manifest_required, without provisioning:
uv run --locked research-discovery-assistant comparison-check --plan configs/investigate-development.json
# For a separately prepared, frozen manifest after all actual gates pass:
uv run --locked research-discovery-assistant comparison-check --plan configs/investigate-development.json --manifest experiments/investigate-comparison-inputs/execution.json
uv run --locked research-discovery-assistant comparison-run --plan configs/investigate-development.json --manifest experiments/investigate-comparison-inputs/execution.json
```

No executable manifest or human prediction has been supplied. The checker does not grant
actual-agent acceptance or refresh qualification. Its strict manifest binds current code/lock,
normalized settings, exact derived profile, five qualification hashes and attributed prediction/
source/cache records. See the [manifest fields](../specs/002-investigate-research/quickstart.md).
The executor provisions only after full admission, saves fifteen slots and creation intent, and
refuses a second execution for that parent even after interruption. Cancel/uncertainty/overrun or
a failed admission stops later scheduling. Inspect an existing root through the ordinary saved
controls; never reset usage or rerun the batch to replace a failure.

Current [convergence findings](evidence/investigate/convergence.md) retain T030 actual-agent
investigation and T031/T020 controlled execution. A substantive prediction/source/cache input is
separate from approval, and no actual-model investigation is launched by these documentation
commands. All scientific/source/human/release gates remain explicit.

T030's separately declared [current-code diagnostic sequence](evidence/investigate/provider-acceptance.md)
ran once after these software checks. Counter 5/5 and native 10/10 passed, but the fresh agent task
again failed at HTTP 500; its 8,571-input/512-output uncertain reservation is retained and counter
readiness was invalidated. No further trial is included. The new actual safe diagnostic is
inspectable without current runtime/assets; it identifies a server error, not its specific cause.

T033's [safe error kinds](evidence/investigate/provider-error-kinds.md) retain fixed enums only.
That checkpoint passed 712 Python tests and seven UI checks. T034's one declared
[actual observation](evidence/investigate/provider-error-kind-trial.md) still failed at HTTP 500
with no recognized prefix and an 8,568-input/512-output unknown reservation. Counter readiness was
invalidated again; refreshing and rerunning it is not a remedy. T035's
[offline inspection](evidence/investigate/template-history.md) changed no live wire or provider
setting and could not establish a cause. Do not strip SDK IDs, shorten source evidence, raise
limits, switch models or enable single mode based on those renderer controls.

T036's [passive envelope observer](evidence/investigate/provider-envelope-observer.md) and T037's
[one observation](evidence/investigate/provider-envelope-trial.md) retained an opaque error string;
no cause was identified. T038's [offline extension](evidence/investigate/provider-scalar-observer.md)
passes 765 Python tests and seven UI checks. It adds fixed scalar labels and one encoded-object
layer without changing application code or requests. Its new hash requires a separate declaration
before actual use; old trials, unknown usage and closed public-single gate remain authoritative.

T039's [bounded scalar observation](evidence/investigate/provider-scalar-trial.md) still failed
with an unclassified plain error string; generation stopped and 8,572/512 unknown tokens remain
charged. T040's [actual render-only check](evidence/investigate/provider-render.md) then accepted
both saved public request shapes through the provider renderer, with zero generation and no
qualification writes. The original cause remains unresolved; do not infer a parser fix or rerun
an agent merely from this renderer success. All provider requests in that declaration are finished.

T041's [completion-path audit](evidence/investigate/completion-path.md) finds numeric backend timing
evidence consistent with output-cap exhaustion; the exact cause remains unproven and log counts
cannot reconcile application usage. T042's [opt-in compact candidate](evidence/investigate/compact-synthesis.md)
passes 779 Python and seven UI checks while preserving default/frozen protocol bytes. It is an
internal development-check selection, not a new public mode or permission switch.

T043's [one candidate trial](evidence/investigate/compact-synthesis-trial.md) passed current-code
counter 5/5 and native 10/10, then failed its one actual compact agent at HTTP 500. The suffix was
exercised, but the 8,761/512 uncertain reservation remains charged and readiness invalidated. All
original criteria, failed roots and the frozen T019 parent remain unchanged. No further trial is
declared. Port 8002 runs the verified code; passive page/mode reads confirm fixed default and
single disabled. Do not accept the baseline, comparison, semantic/source quality or human learning
from these software/qualification results.

T044's [isolated allocation](evidence/investigate/synthesis-allocation.md) and T046's
[final fixed value](evidence/investigate/final-allocation.md) pass 809 Python tests and seven UI
checks, with unchanged baseline/compact identities, original 4,000-output root and frozen T019.
Their actual trials [T045 at 1,024](evidence/investigate/synthesis-allocation-trial.md) and
[T047 at 2,048](evidence/investigate/final-allocation-trial.md) both passed counter/native gates
but failed final synthesis. All failures/unknown charges remain intact; qualification and fixture
passes do not accept the selected model's report behavior. Inference and allocation increases have
stopped. Further work requires independent provider/native completion diagnosis, not another
allocation sweep. Port 8002 serves verified code with fixed default/enabled and single disabled;
all human/source/scientific/comparison/release gates remain open.

T048's [source-derived diagnostic fix](evidence/investigate/native-error-observer.md) passes 822
Python and seven UI checks without changing the application package. T049's [one observation](evidence/investigate/native-error-trial.md)
now reports native tool argument JSON `unexpected_eof`. The actual agent still fails; unknown usage
remains charged and old bodies are not reclassified. Counter 5/5 passed, while compatible native
evidence was fully reused with no new native calls. Inference stopped. The next bounded design
must assess a smaller versioned finish schema across binding/profile/qualification/portable-trace
boundaries; no malformed-output repair, larger allocation or public acceptance follows this label.

T050–T054 now implement and reproduce that [bounded finish view](evidence/investigate/finish-compatibility.md).
The opt-in `findings-v1` profile is packaged as `agent-findings-profile.json` alongside the original
profile in the installed share directory. Only explicit diagnostic APIs select it; no public CLI
or UI selector was added. Its exact schema survives ToolStrategy/SDK conversion with independent
bounded/full/source checks. Saved calls and canonical provenance retain the binding, while missing
bindings preserve historical full-schema reads. Candidate experiments and qualifications use
separate finish-binding namespaces, including failure invalidation.

Current software: 887 Python, seven UI, Ruff and extended mypy pass; installed wheel and offline,
read-only 512 MiB container checks verify profile packaging, empty UI/explicit temporary migrations,
passive help/doctor and the retained actual failed bundle. Python 3.12.14, uv 0.12.5 and the lock are
unchanged. Port 8002 runs verified code with fixed enabled and single disabled. The [separate next
sequence](investigate-finish-schema-trial-plan.md) is prepared, not executed. It requires fresh
candidate counter/native evidence; original receipts cannot qualify the new registry. No old root,
unknown charge, frozen T019 slot or human/source/semantic/release judgement is rewritten.

T055’s [one fresh sequence](evidence/investigate/finish-schema-trial.md) is now complete: counter
5/5 passed; native 8/10 failed on after-result/injection finish decisions; agent never started.
Fifteen actual chats used 18,289 input/472 output and eleven tools, with zero new uncertain usage.
All baseline pointer bytes and 584 prior pins remain intact; candidate native readiness stays
blocked. Source and installed passive checks preserve old unknown charges and validate all new
wires/source snapshots/journals. Inference has stopped; the final synthesis hypothesis is untested
for this candidate. No automatic repeat, new direction, public mode or frozen comparison follows.
The harness summary label caveat and exact outcomes are retained in that assessment.
