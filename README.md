# Research Discovery Assistant

Find papers in a frozen local collection and compare them using inspectable source passages.
Fixed comparison remains the default. The bounded LangChain Single agent, explicit LangGraph
Coordinate parent/workers, saved preferences, feedback and guarded report retention are implemented.
New agent execution requires current source-bound qualification proofs; installed libraries and
software tests do not grant model or scientific acceptance.

Development follows the [project guide](Research_Discovery_Assistant_Implementation_and_Learning_Guide.md),
[constitution](.specify/memory/constitution.md) and four feature specifications:
[Discover](specs/001-discover-research/spec.md), [Investigate](specs/002-investigate-research/spec.md),
[Coordinate](specs/003-coordinate-research/spec.md) and
[Remember/Improve](specs/004-remember-improve/spec.md).

## Run locally

Use Python 3.12 and the committed uv.lock. The public executable is research-discovery-assistant;
the Python import package remains research_assistant.

```sh
uv sync --locked
uv run research-discovery-assistant doctor --json
uv run research-discovery-assistant modes --json
uv run research-discovery-assistant coordinate availability
uv run research-discovery-assistant serve --port 8002
```

Open [the local interface](http://127.0.0.1:8002). Search and saved report inspection use the frozen
registered corpus. Search does not invoke a model. The development pilot has 50 metadata records,
42 abstracts, 713 passages and five permission-recorded full texts; scientific relevance and semantic
review remain separately recorded. No command implicitly downloads model/tokenizer assets.

`doctor` reports installed versions and path presence without opening/migrating a database, making
network/model calls, provisioning subprocesses or creating data directories. Its not_ready status
means complete acceptance/runtime checks have not been established by that passive diagnostic.
Use modes/coordinate availability for their specific proof checks.

## Research and saved controls

```sh
uv run research-discovery-assistant search --corpus CORPUS_ID --query reproducibility
uv run research-discovery-assistant run --corpus CORPUS_ID --query "Compare reported methods" --mode fixed
uv run research-discovery-assistant run --corpus CORPUS_ID --query "Inspect supplied evidence" --mode single
uv run research-discovery-assistant run --corpus CORPUS_ID --query "Inspect supplied evidence" --mode coordinated --workers 2
uv run research-discovery-assistant run --mode coordinated --task QUEUED_TASK_ID
uv run research-discovery-assistant status --run TASK_ID
uv run research-discovery-assistant trace --run TASK_ID
uv run research-discovery-assistant cancel --run TASK_ID
uv run research-discovery-assistant resume --run TASK_ID
uv run research-discovery-assistant export --run TASK_ID --format bundle > run.json
uv run research-discovery-assistant inspect-bundle --path run.json
uv run research-discovery-assistant coordinate status --task COORDINATE_TASK_ID
uv run research-discovery-assistant coordinate export --task COORDINATE_TASK_ID --format bundle --output coordinate.json
```

`coordinate` and `coordinated` are CLI aliases for the same dedicated Coordinate envelope. --task
executes only an owned queued original root; it cannot change the request, limits, deadline or spent
usage. Single/Coordinate creation and recovery require their current proofs and original source
scope. Public worker counts follow actual qualification; software supports 1–3, while the prospective
actual declaration covers1–2. Saved records remain inspectable when execution is unavailable.

Every mode reserves before dispatch against one root: 12 tool attempts, 10 model calls,20000 input
and 4000 output tokens, 120 seconds. A tool has 10 seconds. Workers receive stricter action caps and
share the same token pool; they never create additive child budgets. Unknown consumption stays
charged. Recovery reuses authenticated completed outputs and refuses uncertain replay. Host source
checks precede publication; structurally valid citations do not establish semantic correctness.

[Coordinate architecture](docs/coordinate.md) explains distinct assignments, private histories,
StateGraph/Send routing, deterministic whole-claim aggregation, exact-source deduplication and
missing-role gaps. Shared support is not independent confirmation. No multi-mode quality or latency
superiority has been established.

## Explicit personal controls

The UI offers exact-value save/edit/delete, explicit selection and preview/apply, feedback/review,
development drafts/exports and deletion of eligible terminal report artifacts. Nothing is saved,
applied, reviewed or used for training automatically. Concise presentation preserves all claims,
qualifiers, gaps, units, denominators and citations.

```sh
uv run research-discovery-assistant personal preferences list
uv run research-discovery-assistant personal preview --input draft.json
uv run research-discovery-assistant personal run --input submission.json
uv run research-discovery-assistant personal context --task TASK_ID
uv run research-discovery-assistant personal retention --task TASK_ID
uv run research-discovery-assistant personal feedback list
```

Read [personal controls](docs/personal.md) before preparing strict JSON input. Stale/deleted selected
versions cannot create a task. Historical requests retain admitted preference values. Feedback stays
unverified; explicit review can create a separate unapproved development draft without modifying
reports, sources or benchmarks. Artifact deletion preserves root metadata, request values,
accounting/events and lock; protected qualification/evaluation/source/model data and independent
exports/backups are outside its scope.

## MCP and explicit preparation

```sh
uv run research-discovery-assistant mcp --corpus CORPUS_ID
```

This explicit stdio command exposes the existing five frozen research tools through MCP 2.3.0.
It creates its own trusted local internal root with zero model allowance; protocol bytes go to
stdout and startup metadata to stderr. It serves registered local evidence only and closes its own
root when the client disconnects. There is no HTTP listener, client-selected owner or acquisition
route. [Real public CLI protocol checks](docs/evidence/closure/cli.md) compare it with direct tools.

Preparing new source data is a separate explicit operation: collect, import-text --live, curate-pilot,
freeze and build-index have their own rights, configuration and accounting. The current instruction
does not expand the corpus or acquire models. Settings accept literal loopback model endpoints;
public-source acquisition policy is separate. Paths in an explicit TOML settings file resolve
relative to that file. See [the runbook](docs/runbook.md) and each command's --help.

## Verification and progress

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
node --test tests/ui/*.test.cjs
```

Actual-model/live-source tests are marked and excluded by default. Dated evidence records report
exact source hashes, denominators and limits: [Coordinate software](docs/evidence/coordinate/software.md),
[personal controls](docs/evidence/personal/controls.md) and [CLI closure](docs/evidence/closure/cli.md).
The [final software checkpoint](docs/evidence/closure/static-schema-final.md) verifies current
coverage of2930 default cases,255 installed cases and28 UI cases. Its record preserves the initial
two test-setup failures and complete corrected-file reruns, with source/lock and case inventories.
Earlier [personal verification](docs/evidence/personal/software.md) and
[dependency restoration](docs/evidence/closure/lock-restoration.md) retain their original scopes.
Local checks are used; no GitHub Actions workflow is created.

The main checkout's earlier Single proof remains unchanged. This isolated checkout now has genuine
[final-source Single qualification and activation](docs/evidence/closure/final-single.md), available
at http://127.0.0.1:8003/. All prior failed outcomes and charges remain preserved.

A [compact workspace preview](docs/ui/research-workspace-preview/index.html) is available separately
at http://127.0.0.1:8004/. It demonstrates question/mode/actions, expandable filters and example
prompts without research or saved data. [Desktop/mobile evidence](docs/evidence/ui/workspace-preview.md)
records this UI checkpoint. The packaged app and its qualification remain unchanged; production
promotion requires a separate source-changing verification/qualification checkpoint.

[Feature register](docs/feature-register.md), [roadmap](docs/implementation-roadmap.md),
[architecture](docs/architecture.md), [personal learning](docs/learning/personal.md) and
[Coordinate learning](docs/learning/coordinate.md) distinguish engineering from human learning and
scientific acceptance. The separately declared
[source-grounding follow-up](docs/evidence/coordinate/source-grounding-actual.md) passed the original
one-/two-worker gates and activated Coordinate for those counts. T008/T009/T018 are complete.
Three workers remain unavailable pending separate actual evidence. The
[earlier failed question](docs/evidence/coordinate/final-actual.md), including empty methods retrieval
and a results evidence-level mismatch, remains a known model limitation; source-targeted success
does not establish general autonomous retrieval reliability. Earlier lock/service/binding failures
remain recorded under their original scopes; no failed case is retrospectively accepted.
The active local Spec Kit selector is independent of branch naming. Documents
were approved by the user; that approval does not imply source audits, learner mastery or research
acceptance. Held-out tasks/labels, fair comparison, release and pushing remain separate gates.

Historical status prose is preserved in
[the pre-final README snapshot](docs/evidence/closure/README-before-final.md), with its original links
interpreted from repository root. Use this page for current implementation status.
