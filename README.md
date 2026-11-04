# Research Discovery Assistant

A local research assistant for finding relevant papers and comparing them using inspectable source
passages. Development follows the [project guide](Research_Discovery_Assistant_Implementation_and_Learning_Guide.md)
and the [Discover](specs/001-discover-research/spec.md) and active
[Investigate specifications](specs/002-investigate-research/spec.md).

## Current implementation

The [guarded single-mode checkpoint](docs/evidence/investigate/public-single.md) passes 1,855
Python cases (one actual-model case deselected), seven UI cases and local lint/typing checks.
Discover's fixed workflow remains the default. Investigate's LangChain agent, task-scoped recovery
and explicit required-gap factory are implemented; public single stays disabled because no genuine
fresh scoped activation proof exists. Check configured availability without starting work:

```bash
uv run --locked --no-sync research-discovery-assistant modes --json
```

The [scoped readiness guide](docs/investigate-scoped-readiness.md) explains the separate proof,
current qualification/source checks and owner/budget boundaries. [Distribution evidence](docs/evidence/investigate/scoped-distribution.md)
records installed-wheel and offline read-only container checks. T076's [one actual candidate](docs/evidence/investigate/required-gaps-trial.md)
passed its original structural criteria with a partial, semantically unreviewed report. It does not
supply current scoped qualification, baseline/comparison acceptance, scientific review or human
learning evidence. The first [scoped assessment](docs/evidence/investigate/scoped-qualification-trial.md)
was rejected after an original native root deadline was missed. Qualification now checks original
owned journals as well as producer records; a separately declared fresh assessment is still required.

The package, evidence/control services, bounded source adapters, frozen search and fixed cited
comparison interface are implemented. Available commands:

```bash
uv sync --locked
uv run research-discovery-assistant --help
uv run research-discovery-assistant --version
uv run research-discovery-assistant doctor
uv run research-discovery-assistant doctor --json
uv run research-discovery-assistant modes --json
uv run research-discovery-assistant collect --config configs/topic.json --limit 5 --json
uv run research-discovery-assistant freeze --collection collection-bf407630f98303bfeffed1b1
# Use the corpus_id printed by freeze:
uv run research-discovery-assistant build-index --corpus ACTUAL_CORPUS_ID
uv run research-discovery-assistant search --corpus ACTUAL_CORPUS_ID --query reproducibility
uv run research-discovery-assistant serve --port 8002
# Explicit, licence-recorded network acquisition (existing cache is reused):
uv run research-discovery-assistant import-text --manifest configs/fulltext-pilot.json --live
# For a recorded transient failure only; honours Retry-After and permits one retry:
uv run research-discovery-assistant import-text --manifest configs/fulltext-picv.json --live --retry-failed
# Select the fifty-record pilot after the imports listed in its manifest exist:
uv run research-discovery-assistant curate-pilot --manifest configs/pilot-curation.json
```

The project selects existing CPython 3.12.14 through `.python-version`; compatible runtime and
development dependencies are recorded in `uv.lock`. The Python import is `research_assistant`;
the executable is `research-discovery-assistant`.

`doctor` reports installed versions, data-path presence and configured model identity. It performs
no network request, inference, subprocess provisioning, database open/migration or data-directory
creation. Exit 0 means the diagnostic completed. Its `status: not_ready` accurately reflects the
current state: full feature acceptance is pending and runtime readiness is not checked. Source and corpus
presence depend on explicit collection, freeze and index commands. A present file/directory is labelled `present_unverified`; database
schema compatibility is not checked by this diagnostic.

Implemented library services include strict paper/source/passage/report contracts, explicit Alembic
migrations, immutable corpus publication, verified passage reads, owned task transitions and a
durable shared-budget ledger. Reservations are atomic, retries count, unknown usage stays charged
and crash recovery preserves the original deadline. These services are verified with synthetic
fixtures. Source adapters support bounded live collection and permission-recorded BioC parsing;
the fixed workflow uses the qualified local model with bounded transport and citation validation.

The local [search interface](http://127.0.0.1:8002) runs with `serve`. Search and evidence reads use
only the frozen local collection and verify original source hashes. The current development
snapshot has 50 records, 42 abstracts, 713 passages and five permission-checked full texts. It remains
unreviewed for scientific relevance. `freeze` explicitly provisions/migrates storage; `doctor`,
API reads and Python imports do not. Fixed comparisons are available through **Compare papers with
citations**. The interface displays status/usage, cancellation, exact citations and a Markdown download.
Reloading a saved `?run=TASK_ID` URL reads its result without starting work. Explicit compatible crash
resume is available in the interface and CLI. Single-agent controls and saved reads are implemented;
new single execution requires the fixed scoped recipe and a verified current activation proof,
which is absent. Coordinated workers and
preferences remain later features.
The [architecture diagrams](docs/architecture.md) distinguish implemented guarded routes from later work.

## Explicit configuration

Defaults use `data/` relative to the current working directory and the earlier project's local
Ollama/Qwen3 Instruct candidate. An explicit TOML file can override these values:

```toml
data_dir = "../local-research-data"
model_endpoint = "http://127.0.0.1:11434"
model_tag = "qwen3:4b-instruct-2507-q4_K_M"
```

```bash
uv run research-discovery-assistant doctor --config /absolute/path/to/local.toml --json
```

Paths in a configuration file resolve relative to that file. Loading settings does not create
them. Settings are validated, unknown keys are rejected and errors do not echo configuration
values. This local-model configuration accepts literal loopback endpoints; public-source download
permissions are enforced by the separate acquisition service.

## Development checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
```

The current application-source suite passes **1,855 cases**, including strict record identities,
source/owner/budget admission, revocation, cancellation and child-process recovery. Seven UI cases
and Ruff/format/mypy pass. See [current source evidence](docs/evidence/investigate/public-single.md)
and [distribution verification](docs/evidence/investigate/scoped-distribution.md). Software checks
remain separate from actual-model adequacy, source/semantic review and human learning.
Actual-model and live-source tests are separately marked and excluded by default.

## Specification and progress

Use the installed Spec Kit 1.1.3 Codex skills. The local active feature is
`specs/002-investigate-research`, explicitly activated by the user on 27 October 2026. Discover remains the default implemented baseline with human review open; feature selection is independent of Git branch names.

- [Feature register](docs/feature-register.md)
- [Ordered tasks and T001 contract](specs/001-discover-research/tasks.md)
- [Design and interface contracts](specs/001-discover-research/plan.md)
- [Source/code reuse inventory](docs/handover.md)
- [Whole-project roadmap](docs/implementation-roadmap.md)

The user explicitly approved the constitution and all pending draft documents on 26 October
2026. Constitution v1.0.0 is ratified and design approval is recorded; software verification does not establish scientific claim quality or
learner mastery. Source adapters now support bounded OpenAlex collection/cursor recovery and
permission-recorded BioC parsing. Raw responses and normalized checkpoints stay under ignored
`data/raw/`; repeated completed collections read verified cached bytes without a network call.
`OPENALEX_API_KEY`, if supplied for cursor pagination, is sent in a header and never written to the
checkpoint. The first five-record check used no key. Five texts have recorded permissions and parser audits. Explicit counted retries recovered two
rate-limited imports. The selected pilot stays at fifty records through immutable curation;
human relevance and semantic review remain separate. See the [pilot evidence](docs/evidence/discover/pilot-complete.md).

The offline evidence service packs whole passages into a bounded complete request and validates
producer-scoped citations against the immutable corpus. Its default token count is explicitly an
estimate; backend/tokenizer qualification is separate. Fifteen development proposals and the
[rubric](evals/rubric.md) are prepared; human source/label review is still pending. These services
are connected to the fixed comparison workflow. Reports remain labelled semantically unreviewed;
human task/label review precedes tuning and research-quality evaluation.

Explicit local-model commands are now available:

```bash
uv run research-discovery-assistant model-check
uv run research-discovery-assistant model-smoke --qualify
```

`model-check` performs zero inference. The smoke runs two public protocol probes under one isolated
budget; it does not run research-quality evaluation. Existing pinned tokenizer assets are required
under the configured data directory, with hashes in `configs/model-profile.json`; no command
implicitly downloads them or model weights. The default pytest run excludes actual-model tests.
The local model passed these two protocol probes; token counting remains a qualified conservative
method rather than a universal exact-parity claim. The [comparison interface evidence](docs/evidence/discover/comparison-interface.md)
separates controlled software checks and browser checks from actual-model scientific evaluation.

Recorded task controls are available without the server:

```bash
uv run research-discovery-assistant run --corpus ACTUAL_CORPUS_ID --query evaluation --mode fixed
uv run research-discovery-assistant status --run ACTUAL_TASK_ID
uv run research-discovery-assistant trace --run ACTUAL_TASK_ID
uv run research-discovery-assistant cancel --run ACTUAL_TASK_ID
uv run research-discovery-assistant resume --run ACTUAL_TASK_ID
uv run research-discovery-assistant export --run ACTUAL_TASK_ID --format markdown
uv run research-discovery-assistant export --run ACTUAL_TASK_ID --format bundle > run.json
uv run research-discovery-assistant inspect-bundle --path run.json
```

Resume requires a compatible, unexpired interrupted checkpoint and preserves all original usage and
the original deadline. An uncertain dispatch is not resent: it produces an evidence-only partial
report. Terminal tasks cannot resume. See [task recovery verification](docs/evidence/discover/task-recovery.md).

Run manifests record code/lock/schema/model/counter/source identities, safe stage events and observed
host versions. New roots preserve creation-time context even when cancelled or failed before a report;
`trace` returns safe diagnostics for those outcomes. Evaluation runs also bind task/split/repetition
and frozen taskset identities into their portable provenance. A server whose packaged files changed must restart before new comparisons. Bundle
inspection works offline without a journal; original source/index/model assets remain required for
raw-source rechecking and full reproduction. See [provenance verification and its limits](docs/evidence/discover/run-provenance.md).

Development evaluation tooling is available behind actual label review:

```bash
uv run research-discovery-assistant eval --split dev --config configs/evaluation-dev.json
uv run research-discovery-assistant compare --runs ACTUAL_TASK_ID_A ACTUAL_TASK_ID_B
uv run research-discovery-assistant claims --run ACTUAL_TASK_ID
uv run research-discovery-assistant score --run ACTUAL_TASK_ID --audits human-audits.jsonl
uv run research-discovery-assistant reviews --run ACTUAL_TASK_ID
```

Unreviewed development inputs return `labels_unreviewed` before dispatch. The current 15 task
criteria and 29 relevance judgements are approved and frozen as a partial pool. Ranking scores keep
unjudged papers explicit; claim precision requires report-bound audits and is undefined for an empty
audit set. Failed/cancelled runs remain recorded. See [evaluation tooling](docs/evidence/discover/evaluation-tooling.md).

The [runbook](docs/runbook.md) covers clean checks, installed-wheel verification, frozen serving,
inspection/cancellation/recovery/export and review-gated evaluation. The pinned Docker image builds
locally and passes read-only/network-disabled diagnostics and installed-package checks; it contains
no model/corpus assets. The GitHub workflow is defined but has not been triggered by a push. See
[reproduction evidence](docs/evidence/discover/reproduction.md) and [fault drills](docs/evidence/discover/fault-drills.md).

[Convergence](docs/evidence/discover/convergence.md) closes the identified software gaps.
The [Discover acceptance record](docs/evidence/discover/acceptance.md) remains open for actual human
task/source/claim review; document approval is already recorded.

The [development review handoff](docs/development-review-handoff.md) includes a reproducible offline
worksheet for the existing 15 proposals and 50/5 pilot; human judgements remain blank. Deferred live
trace and bundle controls now have [browser verification](docs/evidence/discover/browser-verification.md).

[Investigate](specs/002-investigate-research/spec.md) is now the active engineering scope under explicit
user approval. Its [ordered tasks](specs/002-investigate-research/tasks.md) preserve Discover as the
default and retain separate native-tool, source, quality and learning gates. See [sequencing status](docs/engineering-sequencing.md).

The [dev-01/PICV decision](docs/evidence/discover/dev-01-review-decision.md) and
[subsequent batch approval](docs/evidence/discover/development-batch-review.md) record all 29 accepted
relevance judgements and 15 task criteria. This frozen partial pool permits an exploratory
development pass; pool adequacy and whole-pilot source review remain open.

The first approved-subset development pass retained [all 15 partial outcomes](docs/evidence/discover/development-evaluation.md),
including validation failures and timeouts. No published complete report or scientific acceptance
was established. The user subsequently [approved C1–C5](docs/evidence/discover/claim-review-results.md):
5 supported / 5 audited claims, covering 5 of 10 published claims. Task success remains unmeasured.
A [conservative abstract-label fix](docs/evidence/discover/abstract-label-correction.md) preserves the
original corpus/model/limits and every historical outcome.

Saved reports now expose **Saved reviews → Load saved reviews**. The read-only CLI/API and panel
verify separate review artifacts and show reviewer attribution, purpose and claim coverage without
merging conflicting judgements or rewriting reports. See [verification and browser limits](docs/evidence/discover/saved-review-inspection.md).

New comparisons use the [v3 context guard](docs/evidence/discover/abstract-context-guard.md): an
explicit abstract inside a full-text file cannot establish non-abstract context. Historical v2 runs
remain inspectable, while model readiness and recorded comparisons distinguish packet versions.
The two bounded v3 protocol probes passed; scientific acceptance remains separate.

Investigate’s first [guarded LangChain integration](docs/evidence/investigate/integration.md) is
implemented. `uv run research-discovery-assistant integration-smoke --backend langchain` explicitly
compares two public protocol calls through the direct and framework adapters under one root. Fixed
mode remains default; this command does not qualify tools, MCP, an agent loop or scientific quality.

The [shared frozen research tools and typed LangChain wrappers](docs/evidence/investigate/tools.md)
are also implemented. They enforce the same host context, source verification and single root charge
through direct and framework calls. [Private stdio MCP](docs/evidence/investigate/mcp.md) now passes
real initialization, discovery and parity checks using the same service. The separate
[full-history counter](docs/evidence/investigate/counter.md) also passed four actual counting shapes.
The first [ten native capability probes](docs/evidence/investigate/capability.md) completed with
5/10 passes: the model shortened registered IDs in five tasks, and the host rejected those lookups.
The approved [ID-copy experiment](docs/evidence/investigate/id-copy-experiment.md) reached 9/10,
followed by the approved [query-copy experiment](docs/evidence/investigate/query-copy-experiment.md)
at **10/10**. The combined instruction is frozen. General single-mode execution remains disabled;
the diagnostic assessment below records actual runtime readiness.

The [single-mode record foundation](docs/evidence/investigate/single-records.md) is now implemented:
explicit single/single-v1 records preserve the same root ledger and recovery limits, with paired
provenance and fixed-runner guards. The [internal bounded framework proposal runtime](docs/evidence/investigate/runtime.md)
is implemented and passes 32 controlled HTTP checks. [Producer-bound evidence validation and
report publication](docs/evidence/investigate/evidence-publication.md) now pass 21 additional boundary
checks. The [one actual-agent assessment](docs/evidence/investigate/agent.md) ran after refreshed
4/4 counter and 10/10 native qualification, and **failed (0/1)**: the model requested another
research tool during forced synthesis. The host blocked it and published a claim-free partial.
**629 software tests pass** overall. `uv run --locked research-discovery-assistant agent-smoke`
is an explicit inference diagnostic, with every outcome retained; it does not enable general
single-mode runs. The [finish-only binding fix and separate trial](docs/evidence/investigate/synthesis-only.md)
passed counter 5/5 and native 10/10 first, but the actual trial failed with provider HTTP 500 and
one uncertain reservation. Agent readiness is blocked; no retry or retuning followed. The
[safe diagnostic implementation](docs/evidence/investigate/provider-diagnostics.md) now preserves
bounded status/phase/category and valid usage without raw provider text. It made no actual model
calls and does not establish the historical cause. [Durable recovery](docs/evidence/investigate/recovery.md)
is now implemented internally: verified output is reused, while unmatched spent/unknown operations
cannot be resent. [Cancellation and admission checks](docs/evidence/investigate/admission.md) now
pass 31 additional cases; unknown consumption cannot authorize an explicit retry.
[Local mode controls](docs/evidence/investigate/controls.md) now accept `run --mode fixed|single`
and API mode selection, and passively inspect saved single traces/reports/bundles. The interface
defaults to fixed and shows single as unavailable. Single creation/resume returns
`single_mode_not_ready` before scheduling or provisioning; actual-agent acceptance remains blocked.
No setting or request bypasses that gate. GitHub Actions workflows are prohibited; verification stays local.

The [five-question comparison plan](docs/evidence/investigate/comparison-plan.md) is now defined
from the existing reviewed public subset. Its fifteen new slots are not started. It identifies a
fixed/single per-call output mismatch and declares common comparison-only settings plus one isolated
tool-description change. The [shared fixed-call cap](docs/evidence/investigate/comparison-cap.md)
is implemented through trusted library construction, with unchanged public defaults and root ceilings.
The [isolated description variant](docs/evidence/investigate/description-variant.md) is also implemented,
with separate qualification scopes and verified baseline preservation. The
[guarded comparison controls](docs/evidence/investigate/comparison-controls.md) provide a passive
`comparison-check --plan configs/investigate-development.json` and an explicit one-shot
`comparison-run --plan ... --manifest ...`. Execution requires a separate frozen manifest,
compatible current receipts, actual-agent acceptance and attributed prediction/source/cache records.
The checker cannot grant those gates. All fifteen slots, interrupted creation intent and original
usage remain visible; review denominators stay separate. No comparison or actual model call was
performed in these checkpoints.

The current [software acceptance snapshot](docs/evidence/investigate/acceptance.md) records 688
Python tests, seven UI fixtures and installed-wheel/container/passive browser checks.
[Convergence](docs/evidence/investigate/convergence.md) retains the actual-agent provider investigation,
unexecuted comparison and absent human evidence as remaining work. No model-quality, learner or
release pass follows from those software results.

A separately declared [current-code provider investigation](docs/evidence/investigate/provider-acceptance.md)
subsequently passed counter 5/5 and native 10/10, but its one fresh agent task again failed at
final-synthesis HTTP 500. Safe diagnostics and unknown consumption are preserved; single execution
and the fifteen-task comparison remain blocked. No replacement run or public gate change followed.

[Safe provider-reported error kinds](docs/evidence/investigate/provider-error-kinds.md) now retain
allowlisted parse/template categories without raw model error text. The current software suite has
712 passing Python tests and seven UI fixtures. This diagnostic-only change does not resolve the
recorded HTTP 500, refresh qualification or enable single-agent execution.

The one [error-kind observation](docs/evidence/investigate/provider-error-kind-trial.md) still
received an unclassified HTTP 500; its unknown consumption remains charged. Subsequent
[template/history inspection](docs/evidence/investigate/template-history.md) used metadata reads
and offline rendering only. It found no justified request-format correction and establishes no
provider-renderer parity. Public single and the controlled comparison remain blocked.

The latest [conditional synthesis implementation](docs/evidence/investigate/synthesis-runtime.md)
preserves the full research registry and narrows the native finish schema only for host-forced
synthesis. It requires both original-ten research and supplemental-three synthesis gates.
Software verification passes 978 Python tests and seven UI checks; the
[distribution/convergence record](docs/evidence/investigate/synthesis-compatibility.md) covers
installed wheel and offline container checks. The [T061 actual assessment](docs/evidence/investigate/synthesis-view-trial.md)
passed counter 5/5 and original research 10/10, then failed supplemental synthesis 2/3: one
response returned four gaps where three are allowed. The agent did not start, and inference stopped.
The verified harness raises the software total to 1,048 Python tests and seven UI checks. T055 remains failed 8/10, and public single, the frozen comparison,
source/semantic review, human learning and release gates remain open.

The explicit [synthesis-limit guidance](docs/evidence/investigate/synthesis-limits-runtime.md)
now passes 1,104 Python tests and seven UI checks through the installed agent, both readiness
phases and recovery. It changes only the forced-synthesis tool description; the three-gap schema,
research requests, original instructions, source checks and budgets remain unchanged. This is
software verification. The [distribution and next-trial record](docs/evidence/investigate/synthesis-limits-compatibility.md)
keeps T061's failed gate and all old charges intact; no new actual-model acceptance is claimed.


The [T066 actual trial](docs/evidence/investigate/synthesis-limits-trial.md) passes counter 5/5,
research 10/10 and supplemental synthesis 3/3, then fails its agent because a partial finding omits
required explicit gaps. All usage is known; the failed response and older unknown charges remain
intact. The separately versioned [explicit-gap guidance](docs/evidence/investigate/explicit-gaps-runtime.md)
now passes 1,284 Python tests and seven UI checks, preserving research/schema/instruction/budget
and source authority. These are software checks. [Distribution and next-trial evidence](docs/evidence/investigate/explicit-gaps-compatibility.md)
keeps new actual readiness absent and public single blocked; it supplies no semantic/source/human
or release acceptance.

The [T071 actual sequence](docs/evidence/investigate/explicit-gaps-trial.md) also passes counter 5/5,
research 10/10 and synthesis 3/3, then fails its agent for omitted gaps despite the additional
description. No retry follows. The [required-gap native representation](docs/evidence/investigate/required-gaps-runtime.md)
now passes 1,495 Python and seven UI checks: only its explicitly selected forced finish requires
the gaps field, allowing an empty array for complete results while retaining original incomplete
validation. Old views, source authority, budgets and failures remain intact. These are software
checks; actual readiness is absent and public single stays blocked. The
[distribution record](docs/evidence/investigate/required-gaps-compatibility.md) prepares a separately
bounded fresh trial; it executes no model run or acceptance decision.
