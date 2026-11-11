# Research Discovery Assistant

Ask a research question, find papers in your local library, and compare the evidence with
inspectable source passages. The interface follows a simple **Ask → Find → Compare** flow.

![Research Discovery Assistant showing the blue workspace, question controls and actual paper results](docs/images/research-workspace.jpg)

*Current application: real search results from the frozen machine-learning reproducibility and
evaluation library. Source availability is labelled separately from evidence used in a comparison.*

## Try it

Open [the running local app](http://127.0.0.1:8003/) and enter:

> How do these studies evaluate machine-learning reproducibility, and what limitations do they report?

1. Click **Find papers** to search the local collection. Searching does not call a model.
2. Use **Read sources** to inspect passages, then check **Use in comparison** for relevant papers.
3. Click **Compare evidence** to generate a cited comparison. Read its gaps and limitations too.

The **How to compare** menu offers:

| Interface choice | What it does |
| --- | --- |
| **Guided comparison · recommended** | The default Fixed workflow searches and compares up to five papers. |
| **Research assistant** | The Single agent chooses approved searches and passage reads. |
| **Research team** | Coordinate assigns different aspects to assistants sharing one task allowance. Current local qualification enables one or two assistants. |

Available modes come from current source-bound qualification. A fresh checkout does not include
local papers, model files, run records or qualification proofs; follow the
[setup runbook](docs/runbook.md) for explicit preparation.
Research results still require source and scientific review.

Development follows the [project guide](Research_Discovery_Assistant_Implementation_and_Learning_Guide.md),
[constitution](.specify/memory/constitution.md) and feature specifications:
[Discover](specs/001-discover-research/spec.md), [Investigate](specs/002-investigate-research/spec.md),
[Coordinate](specs/003-coordinate-research/spec.md),
[Remember/Improve](specs/004-remember-improve/spec.md) and
[Research workspace](specs/005-research-workspace/spec.md).

## Run locally

The completed source, UI and documentation are on local `main`. The existing qualified app at
port8003 currently runs from `experiments/guide-completion-worktree` with its own local data and
proofs. Git integration does not move those ignored assets or transfer qualification to another
checkout; each checkout uses its own configured data and current proof checks.

Use Python 3.12 and the committed `uv.lock`. Run these commands from this checkout. The public
executable is `research-discovery-assistant`; the Python import package remains `research_assistant`.

```sh
uv sync --locked
uv run research-discovery-assistant doctor --json
uv run research-discovery-assistant modes --json
uv run research-discovery-assistant coordinate availability
uv run research-discovery-assistant serve --port 8003
```

Open [the local interface](http://127.0.0.1:8003). Search and saved report inspection use the frozen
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
scope. Public worker counts follow actual qualification: the current declaration qualifies1–2;
software support for3 does not enable it. Saved records remain inspectable when execution is unavailable.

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
The [earlier backend software checkpoint](docs/evidence/closure/static-schema-final.md) records
coverage of2930 default cases,255 installed cases and28 UI cases under its original source scope. Its record preserves the initial
two test-setup failures and complete corrected-file reruns, with source/lock and case inventories.
Earlier [personal verification](docs/evidence/personal/software.md) and
[dependency restoration](docs/evidence/closure/lock-restoration.md) retain their original scopes.
Local checks are used; no GitHub Actions workflow is created.

The completed app, with a distinct blue/white interface and a plain Ask→Find→Compare flow,
runs at http://127.0.0.1:8003/.
[Current theme qualification and handoff](docs/evidence/ui/theme-actual.md) verifies Single and
Coordinate1/2-worker activation on the final UI package. Fixed remains the default; count3 needs
separate actual evidence. Real search, source inspection, selection and personal preview were
checked on desktop/mobile. The [current UI software record](docs/evidence/ui/theme-software.md)
reports178 targeted source/178 installed/28 Node cases, including asset-version/icon regressions
and exact limits. Historical proofs remain preserved; the completed code is now on local `main`. The earlier [standalone UI preview](docs/ui/research-workspace-preview/index.html)
is a historical design artifact; the working8003 app now contains the actual interface.

[Feature register](docs/feature-register.md), [roadmap](docs/implementation-roadmap.md),
[architecture](docs/architecture.md), [personal learning](docs/learning/personal.md) and
[Coordinate learning](docs/learning/coordinate.md) distinguish engineering from human learning and
scientific acceptance. All005 engineering tasks are complete. The
[earlier failed broader question](docs/evidence/coordinate/final-actual.md) and its empty retrieval/
evidence-level mismatch remain known model limitations; source-targeted qualification does not
establish general autonomous retrieval reliability. Historical lock/service/binding failures and
all charges remain recorded under their original scopes; no failed case was retrospectively accepted.
The active local Spec Kit selector is independent of branch naming. Documents
were approved by the user; that approval does not imply source audits, learner mastery or research
acceptance. Held-out tasks/labels, fair comparison, release and pushing remain separate gates.

Historical status prose is preserved in
[the pre-final README snapshot](docs/evidence/closure/README-before-final.md), with its original links
interpreted from repository root. Use this page for current implementation status.
