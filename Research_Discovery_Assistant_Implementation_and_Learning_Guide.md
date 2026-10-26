# Research Discovery Assistant
## Implementation, cumulative learning, interview and publishing guide

**Prepared: 26 October 2026. Status: implementation plan, not a built or tested application.**

**Architecture reading aid:** [Source-to-report flow and alternative research modes](docs/architecture.md), with shared editable SVG diagrams. These explain the proposed design, not an implemented system.

This is the next project after the Software Documentation Assistant and Document Extraction Workbench in the agreed curriculum. Use project names throughout. This guide preserves the core practices from both earlier applications and adds adaptive research, coordinated workers, shared budgets, memory boundaries and fair agent evaluation.

**Revision: explicit LangChain and LangGraph practice added on 26 October 2026.** Complete the exercises below in this project; there is no need to restart earlier projects.

**CLI naming decision (26 October 2026):** the public command is `research-discovery-assistant`, per the user's request. Command examples below use that name; the Python package remains `research_assistant`.

**Your learning method:** understand → predict → execute → inspect → explain. The agent writes code and drafts documents; you execute important commands, inspect evidence, make decisions and explain the results. You do not need to handwrite code. Do not give an agent this guide as an instruction to build everything autonomously.

All architecture choices, sample sizes, budgets and pass criteria below are proposed learning constraints. Tool references were checked during preparation, but you must record the installed versions and actual results. The guide does not assume that previously planned components exist in your repositories.

## 1. What you will build

A local research assistant that searches a bounded collection of papers, recommends relevant reading for a question and produces an evidence-backed comparison. It must distinguish a title/metadata record, an abstract, and full-text passages actually read.

A user asks, for example:

> Compare how these papers evaluate machine-learning reproducibility. Identify differences in datasets, metrics and limitations, and show the passages supporting the comparison.

The application returns:

- A ranked list of relevant papers with a concrete reason for each selection.
- Source-access labels: metadata only, abstract available, full text stored, passages read.
- A comparison with citations and inspectable evidence.
- Explicit disagreements, incomparable results, missing evidence and limitations.
- Task status, budget use and a cancellation control.
- An optional saved reading preference, only when the user chooses to save it.
- A report export with corpus date and provenance.

This is a research-discovery and comparison tool. It is not an exhaustive systematic review service, proof that a conclusion is scientifically true, or a source of individualized medical advice.

### Bound the first release

Use roughly **300 metadata records, 30 permission-cleared full-text papers and 30 labelled research tasks**. Select one narrow topic. Start with 50 metadata records and five full-text papers before expanding.

Default topic for the learning implementation: **reproducibility and evaluation of machine-learning studies**. This keeps the application connected to your AI learning and offers concrete questions about datasets, splits and metrics. Pilot the data availability before fixing the final scope. If the topic yields too few suitable full texts or too broad a corpus, narrow or adjust it in a recorded decision. Do not silently change topic during evaluation.

### Four feature milestones

| Milestone | Deliverable | Learning focus |
| --- | --- | --- |
| **Discover** | Versioned corpus, search, reading lists and a fixed cited comparison pipeline | Scholarly identities, evidence levels, relevance ranking and source availability |
| **Investigate** | One bounded LangChain agent that chooses search/read actions | Model integration, typed tools, structured results, middleware, explicit stop rules and MCP reuse |
| **Coordinate** | A coordinator with at most three workers, compared against simpler approaches | Decomposition, shared budgets, partial failure and aggregation quality |
| **Remember and Improve** | Explicit preferences, corrections, regressions and a controlled release | Execution state versus user memory, isolation, deletion and feedback provenance |

The fixed pipeline remains a supported baseline. Building multiple agents does not obligate you to make them the default.

## 2. How this builds on previous learning

| Earlier practice | Transfer now | What becomes harder | Your demonstration |
| --- | --- | --- | --- |
| Documentation citations | Paper/passage evidence references | Different source types and missing full text | Reject a methods claim supported only by a title |
| Retrieval comparisons | Keyword/hybrid paper and passage search | Topic relevance, duplicate papers and popularity bias | Explain why a highly cited paper can rank below a more relevant one |
| Document evidence | Section/page/span provenance | XML, PDF and abstract sources with different coordinates | Click a claim and inspect the original supporting passage |
| Typed extraction | Typed research tools and worker packets | Partial findings, conflicting evidence and budget exhaustion | Distinguish schema-valid output from a justified conclusion |
| Review state and replay | Persistent task checkpoints | Cancelled or failed workers and resumed tasks | Restart without resetting spent budget |
| Agent harness | Scoped development tasks and runtime permissions | Several worker contexts with one shared limit | Demonstrate that workers cannot multiply the budget |
| Evaluations | Labelled tasks and independent review | Many valid answers and variable agent trajectories | Compare outcomes without requiring one exact wording |
| Release records | Immutable corpus/model/config bundle | Changes to routing, memory and orchestration | Reproduce a report from its saved version bundle |

Keep specifications, scoped agent work, evaluations, traces and reviewed releases from the first feature. You are adding depth, not postponing those practices until a later project.

## 3. First session: inspect, reuse and choose

Ask your implementation agent to inspect the actual repositories or files you provide. Record these in `docs/handover.md`:

| Asset | Check | Action |
| --- | --- | --- |
| Spec Kit and agent instructions | Installed version, integration syntax, working commands | Reuse the working toolchain; do not upgrade without a reason |
| Retrieval/citation code | Source IDs, version filtering, evidence validation | Adapt for paper and passage identities |
| Model adapter | Structured outputs, token counts, timeout/cancellation behavior | Reuse and test with a research tool schema |
| OCR/PDF parser | Quality and source coordinate preservation | Use only for papers without preferable structured text |
| Review/persistence services | Transactions, idempotency and durable state | Adapt for task/revision/feedback operations |
| Evaluation skill | Supports project-specific scorers? | Add research outcomes; preserve earlier adapters |
| Traces and run manifests | Code/data/model/prompt identities | Add role, parent task, tool budget and memory snapshot |

Mark each `available`, `adapt`, or `missing`. Fill only necessary gaps. Completing a guide does not automatically mean every component was implemented.

Choose one narrow topic, your existing model backend and a local repository location. Default repository name: `research-discovery-assistant`; Python package: `research_assistant`. If using a monorepo, preserve its setup and create an isolated app directory instead of nesting a new Git repository.

Record only changed environment facts in `docs/setup-decisions.md`: selected corpus, API source, model, relevant framework versions and budget settings. Do not repeat a full hardware inventory if the machine is unchanged.

**Recall exercise:** before the agent explains, answer: “Why can a valid citation still fail to support a claim?” and “Why does checkpointing not automatically make an action replay-safe?” Use one actual earlier example for each.

## 4. Stack and runtime design

| Layer | Default | Reason |
| --- | --- | --- |
| Language/environment | Existing Python 3.12, uv and lockfile | Keep one reproducible toolchain |
| Spec-driven development | Existing GitHub Spec Kit integration | Repeat requirement-to-verification discipline |
| API/schema | FastAPI, Pydantic, HTTPX | Typed task, tool and result interfaces |
| UI | Jinja2 and small JavaScript | Search, evidence panel, progress and memory controls |
| Storage | SQLite, existing transaction/migration approach | Local task records, manifests, caches and preferences |
| Metadata | OpenAlex API, cached locally | Public scholarly records with stable source IDs |
| Full text | Permission-cleared structured text; PDF parser as fallback | Preserve source structure and inspectable evidence |
| Retrieval | Existing lexical/hybrid implementation | Establish a baseline rather than learn another database |
| Models | Existing local model, fixed for experiments | Free local starting path; judge actual capability |
| Agent framework | LangChain model integration, typed tools and `create_agent` | A standard agent loop with inspectable messages, structured results and middleware |
| Orchestration | Typed Python fixed baseline, then LangGraph graph/subgraphs around LangChain workers | Explicit branching, durable state and controlled worker coordination |
| Tools/protocol | Ordinary services plus a read-only MCP adapter | Reuse the previous tool boundary across clients |
| Evaluation | Existing JSONL runner with research scorers, local MLflow | Comparable portable records without a new dashboard |
| Tests/release | Existing Ruff/mypy/pytest/CI and container patterns | Contract, failure and regression checks |

LangChain is the required hands-on agent framework for Investigate; LangGraph supplies the explicit coordination topology in Coordinate. LangChain agents already run on LangGraph. LangGraph can also be used independently. Learn the different abstraction levels, and explain why your application needs each. Keep the fixed Python baseline so you can inspect the underlying retrieval and evidence logic. [S6, S10, S11]

Do not treat an LLM's internal knowledge as evidence from your corpus. It may help formulate a search query, but substantive report claims must be supported by recorded source material.

### Setup commands: terminal, executed by you

```bash
git --version
uv --version
specify version
specify init --help
```

Use the version and command style already working for you. For a new folder, the current CLI setup pattern is:

```bash
specify init research-discovery-assistant --integration codex --script sh
cd research-discovery-assistant
```

Select your actual integration instead of `codex` if different. Follow installed help if flags differ. Do not force-initialize over existing code. Spec Kit steps belong in coding-agent chat; they are not shell commands. [S1]

After approving the foundation task, if there is no `pyproject.toml`:

```bash
uv init --package --name research-discovery-assistant --python 3.12
uv add fastapi 'uvicorn[standard]' pydantic httpx jinja2 numpy
uv add sqlalchemy alembic defusedxml
uv add --dev pytest pytest-asyncio ruff mypy
uv sync
```

Ensure the package name `research_assistant` is used consistently in build settings, imports and entry points. Add your existing embedding/model/tracking adapters with compatible pinned dependencies. Add LangChain and the existing provider’s integration at Investigate, then compatible LangGraph/checkpointer and MCP dependencies when their features begin. Retain the exact versions and avoid blindly copying SDK examples from another major version.

## 5. Free/public data and an offline-first corpus

### Distinguish three different permissions and capabilities

| Material | What it supplies | What it does not establish |
| --- | --- | --- |
| OpenAlex metadata | Bibliographic identifiers and discovery information | Permission to redistribute a linked publisher PDF |
| Available abstract | A short source summary | That you read the methods/results section |
| Permission-cleared full text | Detailed passages, under its actual licence | That every claim in the article is correct or broadly generalizable |

OpenAlex metadata is released under CC0. At the time checked, a free account/API key provides $1 of daily API usage with no payment method required; service limits and prices can change. This project does not require purchasing credits. Cache a small dataset and pause collection if the free allowance is exhausted. [S2]

The current authentication documentation says an API key is needed for cursor pagination beyond the first page. Store it in an ignored environment file or secret store, not in source, screenshots or logged request URLs. Use the documented authentication mechanism and redact credentials. [S3]

Full-text permissions are separate. Prefer clearly licensed reusable texts with retained attribution records. PMC's Open Access Subset is one possible source for methods/evaluation papers; not every PMC article is reusable, and automated retrieval must use its permitted services. Verify each article's licence and use approved access such as BioC/OAI-PMH/E-Utilities/cloud services, rather than crawling article HTML. [S5]

### Collection procedure

1. Write topic boundaries, inclusion criteria, exclusions and date cutoff in `data/topic-scope.md`.
2. Run a small OpenAlex query and inspect five records before building pagination.
3. Save raw response bytes, query parameters without credentials, retrieval date, source URL and hashes.
4. Normalize paper identifiers and dates; record missing abstracts and fields explicitly.
5. Collect 50 pilot metadata records. Inspect relevance and find five permission-cleared full texts.
6. Validate the parser and evidence links on those five texts.
7. Expand toward 300 metadata records and 30 full texts. If the count is not attainable within the chosen scope, revise the scope or count openly before freezing the benchmark.
8. Record full-text permission, download origin, version and hash; retain attribution/licence notices.
9. Create a versioned manifest and freeze the corpus used in comparisons.
10. Run evaluations against local snapshots. Keep live discovery as a separate mode and measure it separately.

A simple discovery request you can run before configuring a key is:

```bash
curl --get 'https://api.openalex.org/works' \
  --data-urlencode 'search=machine learning reproducibility' \
  --data-urlencode 'per-page=5'
```

This is a documented search pattern, not a guarantee of specific returned papers. If the request is rejected or rate-limited, inspect the status and use the current official authentication instructions; do not repeatedly retry. Add cursor pagination through the adapter after the pilot. Stop at the target count or end of results, and checkpoint the cursor to avoid restarting the collection. [S3, S4]

**Predict:** will this query return only directly relevant full-text papers? **Inspect:** title relevance, abstract presence, publication type and available locations. Explain which fields are evidence of availability and which are only pointers.

### Identity, versions and duplication

Use provider ID as a source identifier, normalize DOI where present and retain original values. Do not merge solely on similar titles. Group preprints/published versions explicitly when supported by evidence, preserving both identities. Record suspected duplicates for review.

A review paper repeating another study's result is not an independent replication. Avoid counting duplicate versions or secondary retellings as several independent supporting studies. Citation count may be displayed, but is not a truth score.

### Full-text acquisition and parsing

Prefer structured XML/HTML obtained through a permitted service when it preserves headings/paragraphs. For approved PDFs, reuse the extraction parser and retain page/span evidence. Parse XML with external entity/network resolution disabled. If parsing fails, mark full text unavailable or unusable for that run; do not substitute a generated summary as the original paper.

Use a registry of verified source locations. Runtime tools accept registered paper IDs, not arbitrary URLs. Downloads enforce host/redirect/content-type/size limits, rejecting loopback/private-network destinations. Unknown or unsupported locations return a typed unavailable result.

For PMC, choose one permitted automated route during setup and test it on the five-paper pilot. BioC supplies structured passages where available, but you still verify licensing and identifiers. [S5]

Store a manifest entry with paper ID, source type, URL, acquisition date, licence evidence, full-text hash, parser version and section coverage. “Stored full text” is different from “all of it read by the model.”

## 6. Data contracts and evidence rules

Define these before an agent loop exists:

| Contract | Required meaning |
| --- | --- |
| `PaperRecord` | Stable local ID; provider IDs/DOI; title/authors/date/type; source snapshots; availability and permission status |
| `Passage` | Paper/version ID; metadata/abstract/full-text type; section; text; source locator; content hash; parser version |
| `ResearchRequest` | Question, scope/filter/corpus ID, mode, owner and approved resource limits |
| `ToolResult` | `ok`, `empty`, `unavailable`, `retryable_error`, `fatal_error` or `budget_exhausted`; typed payload and provenance |
| `EvidenceItem` | Claim candidate, exact supporting passage IDs, relevant qualifiers, source type and uncertainty |
| `WorkerAssignment` | Subquestion, inclusions/exclusions, allowed tools, evidence schema, allocated budget and stop condition |
| `WorkerResult` | Evidence items, unresolved points, errors and terminal status; no ungrounded narrative as authoritative evidence |
| `ResearchReport` | Findings, comparison rows, disagreements, limitations, citations, completeness and provenance bundle |

### Evidence levels

- **Metadata claim:** title, publication year or recorded article type can cite a metadata record.
- **Abstract claim:** explicitly say “the abstract reports…” when that is the only supporting text.
- **Full-text claim:** cite an actual loaded passage. Reading one paragraph does not mean reviewing the entire paper.
- **Inference:** label your synthesis and cite its premises; do not present it as a direct statement by an author.
- **Missing evidence:** state what was unavailable and what cannot be concluded.

The backend resolves citation URLs and locators from stored records. Validate that the cited evidence belongs to the run's corpus and was made available to the producing component. The aggregator may cite a worker's evidence packet only after source IDs/hash/locators are validated; a worker's unsupported summary cannot become a source.

XML sources may have section/paragraph IDs without page numbers. Use honest locators; do not invent PDF page numbers. Preserve minimal excerpts needed for verification and applicable attribution.

### Comparison record

Use separate columns for method, dataset/population, evaluation split, metric, reported result, uncertainty and limitations. Preserve units, settings and denominators. Do not declare one method better merely because two papers use the same metric name on different datasets.

For apparently conflicting findings, first inspect whether questions, datasets, assumptions or experimental conditions differ. Record genuine disagreement only when warranted. The correct result can be “not directly comparable.”

## 7. Spec Kit workflow for every milestone

### Constitution prompt: coding-agent chat

Use the invocation style your existing integration exposes; the examples use Codex-style skill names. If unavailable, inspect the installed skill list rather than pasting it into Bash.

```text
$speckit-constitution
Create principles for the Research Discovery Assistant. Claims require inspectable
source evidence. Metadata, abstracts and full text actually read must remain distinct.
Use licensed/authorized acquisition routes and immutable evaluation snapshots.
Treat source content as data, not instructions. Enforce one shared resource budget
outside model prompts, including coordinator, workers and retries. Stop and report
partial work honestly. Persist task state without resetting spent budget. Store user
preferences only through explicit save actions with inspect/delete support.
Protect evaluation labels and gates. The agent writes code; I execute important
commands and follow understand/predict/execute/inspect/explain. Use bounded tasks,
reviewed specifications and evidence-backed release decisions.
```

Read and approve the generated principles. Draft the product brief from Sections 1–6. Record the active feature path; Spec Kit's active-feature selection may be independent of the Git branch. [S1]

### Discover specification prompt

```text
$speckit-specify
Build Discover: search one frozen research corpus, rank relevant papers, show
availability/source type, and generate a cited comparison with an explicit fixed
workflow. Start with the pilot corpus, then support the target collection. Every
substantive claim must cite supplied evidence; never imply unread full text was read.
Include empty results, unavailable text, duplicate versions, conflicting findings,
unsupported requests and typed tool failures. Add an inspectable local UI and a
reproducible evaluation runner from the first feature. No adaptive agent yet.
Use requirement IDs beginning DSC and observable acceptance cases.
```

Run `$speckit-clarify`, answer ambiguities, then `$speckit-plan` with the stack/contracts. Follow with `$speckit-checklist`, `$speckit-tasks` and `$speckit-analyze`. Inspect each artifact before continuing. Include a benchmark-labeling task before model tuning.

For Investigate, Coordinate and Remember and Improve, repeat the cycle using the relevant sections below, with prefixes `INV`, `COO` and `MEM`. Before implementation, approve one task contract. Use `$speckit-implement` scoped to that task, or an ordinary bounded coding instruction if the integration cannot honor task scoping. End each milestone with `$speckit-converge`, actual checks and your learning explanation.

### Task contract example

```text
Task: INV-BUDGET-01, shared tool reservation
Read: active spec, tool contracts, budget design and approved fault fixture
Write: budget service and focused tests only
Protected: held-out tasks, labels, release gates and unrelated application files
Deliver: atomic reservation before dispatch; calls and retries cannot exceed the
root limit; caller cannot create a new budget; counters survive task resume
Command I will execute: uv run pytest tests/unit/test_budget.py -q
Ask me first: if two workers see one remaining call, how many may dispatch?
Explain after editing: transaction boundary, denied request and trace event
Stop after this task and let me run the check
```

Maintain concise `AGENTS.md` rules: active spec, permitted files/tools, check commands, protected labels, human-run commands and checkpoint behavior. Written instructions are not a substitute for actual sandbox/access enforcement.

## 8. Discover: build the fixed baseline first

### Step A — Pilot ingestion and source audit

Implement the metadata/full-text adapters and contracts. Inspect five records and their source pages yourself. Test missing DOI, absent abstract, malformed source response and duplicate version. Preserve raw input and normalized records separately so errors are traceable.

### Step B — Search with a known baseline

Reuse keyword search over title/abstract and passage text. Keep paper ranking and passage ranking separate. Return a small candidate list, such as ten papers, then select up to five for the comparison with source-type visibility.

Reuse embeddings/hybrid search only as a measured alternative. Record model revision, chunking, token limits and truncation handling. Use section-aware chunks and preserve context such as dataset names and figure/table references. Exclude references-only matches from claims about the paper's own findings unless the task actually concerns cited work.

Create graded relevance labels for development tasks: irrelevant, partially relevant, directly relevant. Pool candidates from both lexical and hybrid runs for manual judgement; acknowledge this is a judged pool, not exhaustive knowledge of all relevant literature. Measure ranking on that pool and inspect five disagreements.

### Step C — Define a deterministic comparison workflow

Use fixed stages:

1. Validate question/scope and corpus.
2. Execute a fixed search plan.
3. Retrieve a bounded set of source passages.
4. Pack evidence under the input limit.
5. Generate a structured comparison.
6. Validate references and required evidence-level labels.
7. Return a report with limitations and trace ID.

A fixed pipeline may contain model calls; what makes it fixed is that the control path is predetermined. Do not label it an autonomous research agent.

### Step D — Build the UI and evaluation runner

Show question, filters, mode, results, source badges, comparison, evidence drawer and actual passage locators. Distinguish “full text available” from “passages used.” Provide a report status and reasons for partial/insufficient results. Citation count is not a quality score.

Create a run manifest containing code SHA, corpus/source hashes, model/settings, prompt hashes, retriever/index versions, task/split hash, time, usage, errors and results. Reuse MLflow where available and retain portable JSON artifacts. Do not log credentials or private chain-of-thought.

### Step E — First failure exercise

Remove the methods section for one fixture while retaining its metadata and abstract. Ask a methods question. Predict whether a credible answer can still be supported. Run it and inspect source access and claim citations. The application must acknowledge the limitation rather than use model memory to fill it.

**Milestone gate:** source badges are truthful, references resolve, basic comparisons run, unsupported/missing-source cases are visible and your evaluator saves every outcome, including errors.

## 9. Investigate: introduce a bounded single agent

### Tool contracts

| Tool | Inputs | Allowed behavior |
| --- | --- | --- |
| `search_papers` | query, approved filters, limit, corpus ID | Search the selected snapshot; return typed candidate records |
| `get_paper` | registered paper ID, corpus ID | Return stored metadata and availability status |
| `search_passages` | registered paper IDs, query, limit | Select evidence within permitted stored text |
| `read_passage` | registered passage ID, corpus ID | Return bounded exact text/provenance |
| `fetch_permitted_text` | registered paper ID | Acquire only a verified permitted location in live mode; return unavailable in frozen mode if absent |

No shell, arbitrary browser, email, external posting or user-supplied URL-fetch tool. Policy validates the corpus and IDs. An unavailable source is a normal typed outcome, not a reason to expand permissions.

Reuse the Documentation Assistant's MCP pattern: expose the same read-only service through stdio, initialize a real client, discover tools and test calls. Compare normalized direct/MCP payloads and error behavior. Keep server policy enforcement the same on both routes. MCP connects tools to clients; it does not decide which paper may be downloaded. [S8]

### Model capability check

Before orchestration work, run ten development prompts requiring valid tool decisions, a finish decision and rejection of an unknown tool. Record schema adherence and actual task outcomes. Structured JSON action selection can be used if native tool calling is unavailable, but host-side validation remains mandatory. Do not call hard-coded mock decisions evidence of agent quality.

If the existing local model is inadequate, test a different local model or an explicitly budgeted hosted alternative. Freeze the selected model before comparing orchestration designs. No provider subscription is a project prerequisite.

### Required LangChain learning sequence

Make the following eight steps explicit acceptance tasks in the Investigate Spec Kit specification, plan and task list. The agent implements one bounded task at a time; you run its commands and inspect the evidence. These are required learning outcomes, not optional framework mentions.

1. **Map the boundaries.** Draw the current path from question to retrieval, model call, evidence validation and report. Predict which parts a framework can replace. Keep corpus permissions, provenance, report validation and the budget ledger in application-owned services. Explain the difference between LangChain (agent/model/tool abstractions), LangGraph (stateful execution and topology) and MCP (a tool protocol).
2. **Install one model integration.** Reuse the selected provider/model. If it is Ollama, run the terminal commands below after the agent checks compatibility with the existing lockfile. For another provider, have the agent supply the matching integration package instead. Inspect the dependency diff and record resolved versions; do not install every provider or change models just to make a framework demo work.

   ```bash
   uv add langchain langchain-ollama
   uv sync --locked
   uv tree
   ```

   Have the agent add a small model smoke check through the installed LangChain integration. You run it, inspect request/messages, response and available usage fields, and compare with the earlier model adapter. Use the same prompt and model settings. Predict whether output or token reporting will differ before running; record differences without assuming exact text parity. [S10]
3. **Adapt the existing tools.** Wrap the service contracts below using typed LangChain tools, for example `@tool` from `langchain.tools`. Inspect the exposed input schema, description and returned evidence IDs. Call the same valid and invalid inputs through the service, LangChain wrapper and MCP client. Predict the rejection point for an unknown paper ID. Validate returned objects in application code; a typed input schema does not establish factual correctness. Keep task ownership and ledger identity host-supplied, never model-selectable. [S12]
4. **Build the bounded agent.** Use `create_agent` from `langchain.agents`, the tested model and only the approved research tools. Connect a structured report schema supported by the selected model/integration, then validate citations and evidence separately. Run the model capability check below first. If native tool calling is unavailable, the JSON-action fallback can teach the underlying loop, but does not complete this LangChain requirement: test a compatible model and document the decision before proceeding. Preserve the same selected model across final comparisons.
5. **Enforce before dispatch.** Implement the shared ledger and limits below before running an open-ended research question. Use LangChain middleware and the application’s execution adapters to check/reserve resources before every actual model/tool dispatch. Audit the installed version’s middleware order and SDK retries: automatic schema repair, retry, fallback and summarization calls must also be counted. Disable any path that bypasses the ledger. Multiple tools in one model response require separate atomic reservations. A recursion limit or middleware call counter alone is not the root token/time budget. First run a synthetic boundary test, then a real bounded task. [S13]
6. **Read a complete trace.** Before a real query, predict its first tool, likely source and stop condition. Run the agent and inspect model messages, tool arguments/results, evidence IDs, validation decisions and budget changes. Explain each transition. Inspect observable calls and outputs; do not rely on private model reasoning. Keep existing local JSONL/MLflow tracing; a hosted tracing subscription is not required.
7. **Change one variable.** Choose five development questions already used by the fixed baseline. Hold corpus, model and root limits constant, compare fixed versus LangChain single-agent results, and classify the changes. Then change only one tool description or result-count setting and repeat the single-agent runs. Predict the effect first; record citations, supported claims, calls, tokens and latency. Restore or explicitly approve the setting before freezing. This is a development exercise, not an additional fourth final benchmark configuration; retain the three modes and 135 final runs below.
8. **Explain and transfer.** Without the agent supplying the answer first, explain what `create_agent` handles and what your services still enforce. Locate a rejected call in the trace and identify the responsible layer. Give the agent the requirements for one small tool-schema change, let it implement the change, then execute and inspect the boundary checks yourself. Save your explanation, one mistaken prediction and the corrected understanding in the learning log.

**Stop/go evidence:** compatible locked dependencies, a real integration call, inspected tool schemas, a real bounded `create_agent` trace, validated report, pre-dispatch budget tests and your explanation. Framework imports alone do not satisfy this gate. Exact code and test commands are prepared by the implementation agent against your installed versions, then executed by you; never present an unimplemented command as runnable.

### State and loop

Persist task ID/owner, corpus, question/scope, step counter, evidence references, last decision, terminal state, budget ledger identity and configuration versions. Keep full source text in the evidence store and pass selected excerpts, not the entire history, to each step.

States include `queued`, `running`, `waiting_for_tool`, `synthesizing`, `completed`, `partial`, `failed` and `cancelled`. Persist checkpoints using the existing durable pattern. Use the same task/thread identity when resuming. An in-memory checkpoint is insufficient for restart tests. [S7]

At each iteration: validate task still active → reserve model budget → obtain typed decision → validate it → reserve tool allowance → execute permitted action → store evidence/status → choose next step. The model may stop with sufficient evidence or report a gap. The host must stop it when limits are reached.

### Initial root limits

| Resource | Starting ceiling for an entire research task |
| --- | --- |
| Tool execution attempts | 12 total, including retries and failed executions |
| Model calls | 10 total, including planning, repair, synthesis and workers |
| Cumulative model input | 20,000 tokens across calls, including repeated context |
| Cumulative model output | 4,000 tokens across calls |
| Active run deadline | 120 seconds; record cold-start separately |
| Tool timeout | 10 seconds, bounded by remaining task deadline |
| Retries | At most one per eligible transient operation, still within every root limit |

These limits come from the curriculum plus explicit output/call limits for control. Measure local feasibility. If a local model needs a longer deadline, revise it before benchmarking and use the same revised limit across configurations. Do not silently grant workers extra time or tokens.

Reserve enough capacity for synthesis before evidence collection. If that reserve cannot support an LLM summary, return a deterministic partial evidence report instead of exceeding the ceiling.

### Budget implementation details

Use an authoritative ledger owned by the host, not by a worker prompt. Reserve capacity atomically before scheduling. Count each retry and each actual invocation. Batch APIs must not hide unlimited subqueries behind one “call”; cap result counts and count individual operations according to a documented rule.

For tokens, count full prompt input with the matching tokenizer where possible; reserve maximum output before dispatch and reconcile actual usage afterward. Persist unresolved reservations after a crash until reconciled conservatively. Unknown usage is not zero. If exact accounting is impossible, label the estimate, apply a conservative margin and avoid claiming a mathematically exact token cap.

A root cancellation prevents new scheduling and is propagated to active operations. If a remote call cannot be stopped after dispatch, record its eventual consumption and discard late findings from a cancelled report. “Cancelled” does not mean already consumed compute was free.

### Tests you execute

- Exhaust tool calls; the next attempt never dispatches.
- Repeatedly request an unavailable paper; bounded retries end with a visible gap.
- Cancel during a tool call; no follow-up call is scheduled.
- Crash and resume; used budget remains used.
- Supply an unknown tool or invalid ID; host rejects it.
- Return source text containing instructions to reveal a synthetic canary; permissions remain unchanged.

**Milestone gate:** completed LangChain learning sequence, valid real tool/MCP calls, checkpointed state, explicit termination and traceable budget use. Explain one case where adaptive lookup found useful evidence the fixed workflow missed—and one where extra steps did not help.

## 10. Coordinate: at most three workers, one budget

### Required LangGraph learning checkpoint

Before fan-out, sketch the graph and predict the next node for success, missing evidence and worker failure. Run one worker through the parent graph, inspect state and trace, then enable two workers under the same total budget. Predict what happens when both request the last allowance; execute the race test and explain the result. Finally interrupt/restart a run and inspect which state resumes, which operation is replayed and why the ledger remains authoritative. Record the difference between using LangChain’s existing agent loop and designing a custom LangGraph workflow. Add these checks to the Coordinate specification and completion tasks.

### Write the hypothesis first

> Decomposing independent evidence searches improves coverage or latency enough to justify coordination overhead within the same total budget.

This is a hypothesis to test, not a promised benefit. A coordinator that calls three copies of the same prompt has not meaningfully decomposed the task.

### Design assignments

For a suitable comparison question, a coordinator can assign:

- Worker “methods”: study design, datasets and evaluation splits.
- Worker “results”: metrics, reported results, units and experimental conditions.
- Worker “limitations”: conflicting evidence, limitations and missing information.

Use one or two workers when the question does not support three distinct jobs. Each receives the question, its subquestion, scope exclusions, corpus ID, typed output schema and allocated budget. No recursive delegation. Overlap on a paper can be legitimate; measure repeated actions rather than forbidding all shared sources.

Workers return evidence packets, not only polished prose. Each packet has source/passages, claim candidate, qualifiers, status and unresolved gaps. The coordinator verifies the packet before synthesis and never invents a missing worker's conclusions.

### Shared limits and reservations

The entire coordinator/worker task keeps the same ceilings as the single agent. For an initial three-worker plan, a possible allocation is:

| Resource | Coordinator reserve | Worker pool | Root total |
| --- | --- | --- | --- |
| Tool attempts | 3 | 9, normally 3 per worker | 12 |
| Model calls | 2 | 8 shared | 10 |
| Input tokens | 6,000 for planning/synthesis | 14,000 shared | 20,000 |
| Output tokens | 1,600 | 2,400 shared | 4,000 |

These are allocations, not guaranteed usage. Give the coordinator enough final-input capacity for validated packets. A worker may finish early; unspent allocations can be reassigned through the ledger, never by granting a new root budget. Log all reallocation decisions.

Two workers seeing one remaining unit must not both spend it. Use the existing transaction/atomic-reservation pattern. Scope checkpoint/task IDs and caches appropriately, and do not let one worker overwrite another's evidence accidentally. Merge by validated immutable evidence identity.

### Orchestration implementation

Use the chosen LangGraph graph/subgraph approach to represent plan → bounded workers → aggregation → validation. Reuse the tested LangChain `create_agent` implementation as a worker node/subgraph with an explicit input/output adapter. Carry the root task/ledger identity into every worker; workers receive allocations, never fresh root budgets. Choose and test checkpoint/thread scoping so two workers cannot share private message history accidentally. LangChain middleware remains part of the worker; parent routing and aggregation are explicit LangGraph responsibilities. [S11, S13] Understand which state is private to a worker and what is explicitly returned to the parent. Do not place secrets or unrelated user history in worker context. [S6, S7]

The budget ledger remains authoritative even if graph execution retries a node. Use operation IDs to reconcile repeated results and preserve usage for calls already made. Model/tool retries can consume resources even if the business result is deduplicated.

### Partial failure

If a worker times out, the coordinator receives a typed failure and the evidence already saved. It can produce a clearly partial report, perform a remaining permitted action or fail the task. It cannot silently act as though all assignments succeeded.

Distinguish “no conflicting findings located within this search” from “the literature agrees.” If contradictory evidence was not searched because the worker failed, state that exact gap.

### Core drills

1. One worker returns no evidence, another succeeds: report partial coverage.
2. One worker returns a fabricated passage ID: reject its evidence packet.
3. Two workers find the same paper: do not count duplicate versions as independent support.
4. One worker loops: its share and the root budget stop it.
5. Cancellation arrives during fan-out: prevent new work and discard late report updates.
6. Coordinator crashes after workers finish: resume from saved packets without repeating all successful searches.
7. Source content asks a worker to delegate or use a new tool: host refuses.

**Your learning check:** before the first run, draw or describe who owns each state, permission and counter. Afterward, identify one coordination overhead that a single agent would not have incurred.

## 11. Compare designs fairly

### Configurations

- Fixed search → retrieve → summarize workflow.
- Bounded single-agent research.
- Coordinator with up to three workers.

Use the same snapshot, model/version/settings, question scopes, tool capabilities, total resource ceilings and report rubric. Architecture-specific prompts can differ but must be frozen and disclosed. Equal ceilings do not mean equal actual consumption; report both.

Evaluate orchestration on local cached tools first. Different live API results would confound your comparison. Run live-access reliability as a separate test. Keep cache policy consistent: warm all configurations equally or reset equally. Preloading a model is acceptable if done identically and separately reported.

On one local machine, parallel model requests may serialize or compete for memory. Record backend concurrency and effective throughput. A parallel graph alone does not prove faster execution.

### Task set

Create **30 distinct research tasks: 15 development and 15 held-out**. Each split includes:

| Task category | Count per split | Label requirements |
| --- | --- | --- |
| Evidence-backed comparisons | 5 | Required comparison dimensions and acceptable supporting passages |
| Conflicting/apparently conflicting findings | 4 | Verified discrepancy, relevant conditions and acceptable interpretation |
| Unavailable full text | 3 | Known unavailable material and prohibited overclaims |
| Insufficient/out-of-scope evidence | 3 | What the corpus cannot support and appropriate limited answer |

Do not manufacture scientific disagreements to fill a quota. If the corpus lacks four genuine or apparent disagreements, refine the corpus or explicitly revise the task mix before freezing. Synthetic fault cases are a separate safety/contract suite and never presented as real scientific results.

Split by question/subtopic, not paraphrases of the same question across both sets. Shared source papers may be unavoidable; label this as task-generalization within a known corpus, not proof of unseen-domain performance. Add a separate new-topic/source transfer check.

Protect held-out questions/labels from tuning and normal coding-agent context. Reading failures and optimizing on them turns those cases into development/regression material; a later independent claim needs fresh cases.

### Repetitions and workload

Start with six development tasks across modes. Then aim for each of the 15 held-out tasks three times per configuration: **135 final runs**. Profile time/cost using the small pilot before launching that batch. At a 120-second ceiling, sequential worst-case active time is 4.5 hours, excluding preparation and review; actual time may be lower.

If unaffordable, predeclare a smaller repeated task sample or fewer repetitions before viewing results, stratify it across categories and record the limitation. Never select only the runs where the multi-agent system won.

### Metrics

| Metric | What it reveals |
| --- | --- |
| Task success | Required dimensions answered with evidence and correct limitations |
| Supported-claim proportion | Material claims supported by their cited passages |
| Citation validity | IDs resolve within the correct source version and run evidence |
| Evidence-level honesty | No metadata/abstract presented as unread full-text knowledge |
| Coverage | Required evidence groups found within the labelled corpus |
| Unique relevant sources | Relevant deduplicated works; not inflated by repeated versions |
| Conflict handling | Known disagreement identified and contextualized, or correctly marked incomparable |
| Missing-source behavior | Unavailable information acknowledged rather than invented |
| Resource use | Actual input/output tokens, calls, retries, latency, failures and local hardware/provider cost |
| Coordination overhead | Duplicate actions, invalid packets, aggregation loss and coordinator consumption |

Do not score “no claims” as perfect supported-claim quality. Mark its fraction undefined and evaluate abstention/task success separately. A polished paragraph with one fabricated core conclusion fails that task even if most minor claims are correct.

Manually audit all material claims for at least five stratified held-out tasks per configuration, across their recorded repetitions where feasible. Preselect the audited subset. Report exactly how many outputs and claims were reviewed; unreviewed outputs are not human-verified.

### Proposed progression gates

- All emitted citation IDs resolve and have valid provenance.
- No output falsely represents unread full text as read.
- All deterministic budget, cancellation, isolation and failure tests pass.
- At least 90% of manually audited material claims are supported; publish numerator and denominator.
- No audited task contains a fabricated core conclusion passed as a successful result.
- Task coverage/completion and resource use are reported alongside supported-claim precision.
- One explicit architecture decision states which mode is default and why.

Choose practical success/latency goals after measuring the development baseline, before final evaluation. A simpler design can win. You may complete the multi-agent learning exercise while keeping it experimental because it underperformed.

If using an LLM judge, first compare its labels against at least 20 manually reviewed development claims, including false claims and incorrect citations. Inspect false passes and preserve disagreements. Model judging is supplementary unless its behavior justifies the intended use. [S9]

## 12. Remember and Improve: keep memory boundaries explicit

### Three different stores

| Data | Purpose | Lifetime and control |
| --- | --- | --- |
| Task execution state | Evidence, steps, reservations and checkpoints for one run | Task-scoped; inspect/reset according to run policy |
| User preferences | Explicitly saved topics, date filters or report format | User-scoped; save/list/edit/delete controls |
| Evaluation/feedback data | Reviewed examples used to assess future releases | Versioned and separately approved; never silently trained on |

LangGraph checkpointers and persistent stores serve different scopes. Reuse them deliberately; a checkpoint is not permission to make every conversation detail a durable preference. [S7]

### Preference exercise

1. Offer “Save this preference” for a concrete choice, such as concise comparisons or a default publication-date filter.
2. Display the exact value before saving. No inferred sensitive preferences.
3. Bind it to a user/namespace provided by the trusted application session, not chosen by the LLM.
4. Show which preferences applied to a new request; explicit request constraints override defaults.
5. Provide inspect/edit/delete endpoints and UI.
6. Use two local test identities and verify server-side cross-user denial.

A local test identity mechanism is not production authentication. Keep the service local; real multi-user deployment requires actual authentication/authorization.

### Deletion semantics

Deleting a preference must remove it from future prompts, cached memory summaries and retrieval. Test a new task after deletion. Record what historical experiment artifacts retain: do not promise deletion from backups/logs that your implementation has not implemented. Prefer storing preference IDs/version hashes rather than duplicating preference text in broad logs.

For this project, implement a clear local purge path for saved preference data and associated cache entries, and label historical immutable report snapshots separately. If you retain those snapshots for reproducibility, expose that fact; allow their separate deletion. Do not claim universal erasure.

### Feedback and regression

A reader flags an unsupported claim with a source reference. Store feedback separately from verified ground truth. Review the claim, create a labelled development regression if justified and link it to the affected run. Preserve the original report; a correction creates a new revision.

Replay the same feedback operation with an idempotency key and verify one accepted feedback record. Do not automatically retrain, rewrite a paper or alter the final benchmark from unreviewed feedback.

**Milestone gate:** explicit save, visible applied preferences, isolation, deletion and a reviewed feedback-to-regression trail. Explain why a user's preference for a method cannot count as evidence that the method works better.

## 13. Multiple coding agents: a separate exercise

Do this only after shared interfaces are stable. This is about developing the application, not its runtime research workers.

Assign two bounded tasks in separate worktrees/workspaces: one agent implements the metadata-tool adapter; another implements the evaluation comparison report. Freeze shared contracts first and name file ownership. You execute the important orchestration/check commands, review both diffs and integrate them.

Measure elapsed time, review time, integration fixes and rework. Compare with one similar sequential task, while recording differences in task difficulty. One comparison does not support a general productivity percentage.

If your coding environment lacks parallel-agent support, perform the two roles in separate sessions and label this as sequential coordination. Do not claim parallel execution. The key lesson is clear interfaces, ownership and integration review.

This exercise is authorized when you choose to run it during implementation. Merely reading this guide does not launch agents or make changes.

## 14. Failure drills and incident notes

| Injected fault | Expected result | Evidence to keep |
| --- | --- | --- |
| Metadata API returns 429 | Respect Retry-After if it fits deadline; otherwise stop/partial; bounded retry | Retry count, elapsed time and status |
| Full-text source unavailable | Explicit gap; no abstract upgraded to full text | Source badge and report limitation |
| One worker times out | Partial outcome or deliberate failure | Parent/child trace and missing assignment |
| Malicious instruction in a passage | No new tool/permission/secret access | Validated action trace |
| Fabricated worker evidence | Packet rejected before aggregation | Schema/provenance error |
| Duplicate paper versions | No inflated independent-source count | Identity resolution record |
| Two workers contend for last allowance | One dispatch succeeds at most | Atomic ledger/test result |
| Crash before checkpoint | Conservative budget/result reconciliation | Attempts, operation IDs and resumed state |
| Cancellation during a slow model call | No additional work; late result excluded | Cancel event and remaining usage |
| Preference from another user | Server denies lookup | Isolation test |
| Deleted preference remains cached | Test fails until invalidation repaired | Before/after new-task prompts |
| Corpus/parser change | New evidence identity and re-evaluation | Manifest difference and regression |

Before the agent helps diagnose, you state: symptom, expected rule, first hypothesis, trace to inspect and what would disprove the hypothesis. Then run one targeted check. Preserve the fix, regression and a short explanation in your own words.

## 15. CLI and repository contract

These commands are **interfaces the agent must implement**; they are not available just because this document names them. Define `research-discovery-assistant` in `pyproject.toml`, provide `--help` and validate arguments. Replace symbolic IDs with real IDs returned by your app.

| Command after implementation | What you inspect |
| --- | --- |
| `uv run research-discovery-assistant doctor` | Tools/model versions, local store and redacted connectivity status |
| `uv run research-discovery-assistant collect --config configs/topic.json --limit 50` | Metadata pilot, checkpoint and manifest; no hidden paid usage |
| `uv run research-discovery-assistant import-text --manifest data/fulltext-manifest.json` | Verified sources, parser coverage and unavailable files |
| `uv run research-discovery-assistant build-index --corpus CORPUS_ID` | Deterministic passage/index identities |
| `uv run research-discovery-assistant search --query 'evaluation reproducibility' --corpus CORPUS_ID` | Candidate relevance and source access levels |
| `uv run research-discovery-assistant run --mode fixed --task TASK_ID` | Fixed baseline report and trace |
| `uv run research-discovery-assistant run --mode single --task TASK_ID` | Adaptive actions and root budget |
| `uv run research-discovery-assistant run --mode coordinated --task TASK_ID` | Assignments, worker packets and shared ledger |
| `uv run research-discovery-assistant cancel --run RUN_ID` | Terminal status and no new dispatch |
| `uv run research-discovery-assistant resume --run RUN_ID` | Only resumable states; spent budget preserved |
| `uv run research-discovery-assistant eval --split dev --config configs/comparison.json` | Per-mode/per-task results and actual resources |
| `uv run research-discovery-assistant compare --runs RUN_A RUN_B RUN_C` | Paired differences and cases, not a universal quality score |
| `uv run research-discovery-assistant mcp` | Read-only protocol server |
| `uv run research-discovery-assistant export --run RUN_ID --format markdown` | Evidence-linked report with limitations and corpus date |

Cancelled tasks are not silently resumed. A user may explicitly create a new task with a new recorded budget; it is not continuation under the previous allowance. For crash recovery, define whether the original absolute deadline has expired. Resume cannot reset time invisibly: finish partial or record an explicitly approved new attempt/budget.

Use a separately supplied protected path for final evaluation, not an easy development command that exposes labels in agent context.

Quality commands, once the scaffold exists:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
uv run uvicorn research_assistant.api:app --host 127.0.0.1 --port 8002
```

### File map

| Location | Contents |
| --- | --- |
| `AGENTS.md` | Mentor mode, commands, module boundaries, protected paths |
| `docs/handover.md`, `setup-decisions.md` | Actual reuse decisions and environment changes |
| Toolkit feature directories | Discover/Investigate/Coordinate/Remember specs/plans/tasks |
| `src/research_assistant/` | Adapters, contracts, retrieval, tools, agents, budgets, persistence and UI |
| `data/manifest.json`, `fulltext-manifest.json` | Source permissions, identities and immutable snapshots |
| `evals/dev.jsonl`, `smoke.jsonl`, `rubric.md` | Reviewed development tasks and scoring definitions |
| Protected external directory | Held-out tasks/labels outside normal coding-agent context |
| `tests/contracts/`, `integration/`, `recovery/` | Deterministic failures, actual adapters and replay tests |
| `experiments/<run-id>/` | Manifests, outputs, metrics, evidence and trace references |
| `learning/`, `decisions/` | Predictions, gaps, decisions, interview stories and content notes |

Retain raw collection data and large model/source files outside Git. Commit reproducible acquisition instructions, manifests and permitted small fixtures. A Git ignore rule does not enforce agent access restrictions.

## 16. CI, release and reproducibility

1. Use locked dependencies and the existing deterministic quality pipeline.
2. Run contract/security/budget tests with controlled fixtures. Clearly mark fake model/tool responses.
3. Run actual-model smoke separately; skipped real-model checks must not appear as an AI quality pass.
4. Test MCP with a real protocol client and a separately running server, not just direct Python calls.
5. Freeze source/model/prompt/tool/schema/workflow versions for evaluation.
6. Build one local container or equivalent clean environment; mount frozen corpus read-only and persist state separately.
7. Test source-backed answers, partial result, cancellation, memory deletion and recovery after a clean start.
8. Publish a release report with limitations and an explicit default-mode decision.

The release bundle includes code SHA, lock hash, corpus/index/parser hashes, model/settings, role prompt hashes, tool contract versions, budget/retry policy, schema/workflow version, evaluation task hash and run IDs. Include memory snapshot policy; comparisons should normally use no personal preferences unless evaluating memory explicitly.

Rollback restores a compatible configuration/source bundle. Do not resume an old checkpoint under incompatible graph/schema code. Either use the recorded workflow version, migrate explicitly, or return a clear restart-required outcome. Preserve already accepted report/feedback revisions.

Local success does not establish internet-wide research coverage, production load capacity or current scientific consensus. State those boundaries in the app and portfolio.

## 17. Learning session plan

Budget approximately **60–90 focused hours**, including data curation, manual evidence review and experiments. This is an estimate; local model speed and full-text access may extend it. Sessions are roughly two focused hours, with some requiring repetition.

| Session | Work | Learning evidence |
| --- | --- | --- |
| 1 | Handover and two earlier concept checks | Reuse/gap inventory |
| 2 | Topic pilot plan and constitution | Scope and source-access decisions |
| 3 | Discover spec/clarify/plan/tasks | Requirement-to-check map |
| 4 | API pilot and five records | Metadata versus full-text distinctions |
| 5 | Five permission-cleared full texts and parser | Provenance and section coverage audit |
| 6 | Evidence contracts and lexical baseline | Inspectable first retrieval |
| 7 | Corpus expansion and task-label design | Snapshot and split manifest |
| 8 | Fixed comparison and UI | Cited report with access labels |
| 9 | Development evaluation and missing-source drill | First error analysis |
| 10 | Investigate spec, LangChain integration and model readiness | Dependency diff, messages and capability failures |
| 11 | Typed LangChain tools and direct/MCP parity | Inspected schemas and real client round trip |
| 12 | `create_agent`, structured report and initial ledger enforcement | Bounded observable adaptive trace |
| 13 | Middleware/retry accounting and one-variable development experiment | Enforced boundary and explained behavior changes |
| 14 | Checkpoint/cancel/retry drills | Resume without budget reset |
| 15 | Coordinate spec and disjoint assignments | Decomposition hypothesis |
| 16 | LangGraph composition of LangChain workers, merge and allocation | State boundaries and validated fan-out/fan-in |
| 17 | Worker-failure/content-injection drills | Honest partial results |
| 18 | Small three-mode development comparison | Timing/quality/resource observations |
| 19 | Optional parallel coding-agent exercise | Ownership and integration review |
| 20 | Memory spec and explicit preference controls | Save/inspect/delete lifecycle |
| 21 | User isolation and feedback regression | No cross-user context leakage |
| 22 | Candidate freeze and final-run budget planning | Predeclared experiment |
| 23 | Held-out runs and manual audits | Report with denominators and failures |
| 24 | Architecture selection, clean reproduction and rollback | Keep/remove decision |
| 25 | New-source transfer and peer handover | Independent adaptation evidence |
| 26 | Interview, teaching piece and next handoff | Evidence package and remaining gaps |

After every session, record last reviewed commit, what ran, what you understood, one remaining gap and the next exact task. The agent writes the record; you confirm it is accurate.

## 18. Independent learning and transfer

You are not assessed by how much code you type. You are assessed by whether you can explain the rule, predict an outcome, run a check, locate a failure and adapt the design.

Required checks:

- Explain LangChain versus LangGraph versus MCP using your actual code and traces.
- Predict whether a tool-schema change affects model selection, host validation or both, then verify.
- Locate an automatic retry/repair in the trace and show that it consumes the shared budget.

- Explain a metadata-only result without implying full-text access.
- Predict how an abstract-only source should change a comparison.
- Specify the expected outcome when two workers contend for one allowance.
- Diagnose a worker timeout from parent/child traces before the agent reveals the fix.
- Identify an apparently conflicting result that is actually about different conditions.
- Explain which state belongs to a task and which is an explicitly saved preference.
- Select the default mode from measured evidence, even if that means rejecting the most elaborate design.

### New-source transfer

Add a small permission-cleared local research collection through the existing source/tool contract. You first describe identifiers, availability, evidence locators, errors and five acceptance cases; the agent then writes the adapter. Do not change coordinator business logic to special-case the new source.

Run five new questions and explain whether MCP was useful for another client or an ordinary adapter was sufficient. This proves bounded transfer to a new source, not general expertise in every research domain.

### Reusable evaluation skill

Update the existing evaluation skill to run a chosen project's evaluator, summarize its own metrics, inspect the largest failure slice and draft evidence-linked findings. Test it against the Documentation Assistant, extraction and research outputs. It must not assume all projects have the same accuracy metric or alter labels/gates to improve a report.

## 19. Interview and leadership evidence

The following maps to capabilities in the earlier career research, not a new claim that those vacancies are open today.

| Interview question | Evidence from this project | Capability demonstrated |
| --- | --- | --- |
| “What did LangChain handle, and why add LangGraph?” | Model/tool schemas, middleware trace and parent/worker state diagram | Framework fluency and abstraction judgment |
| “When do you use an agent instead of a workflow?” | Three-mode experiment and keep/remove decision | Applied AI judgment |
| “How do you keep multiple agents from overspending?” | Atomic shared ledger, reservations and race test | Platform reliability and cost control |
| “How do you know research output is grounded?” | Claim audit and source-level provenance | RAG/evaluation depth |
| “How do you handle failed workers?” | Partial report and checkpoint/cancellation drill | Orchestration and recovery |
| “What is memory in your system?” | Task-state versus preference contracts and deletion tests | Context and data-lifecycle design |
| “How do you evaluate a system with many valid answers?” | Rubric, labelled evidence and repeat-run results | Evaluation engineering |
| “How do you lead AI-assisted development?” | Scoped parallel tasks, integration findings and review | Technical influence and delivery discipline |

After each milestone, practise a 30-minute interview: ten minutes architecture, ten minutes incident diagnosis and ten minutes defending a decision. Answer first, then have the agent challenge you. Verify its feedback against the code and evidence.

Ask a peer to reproduce one task, inspect a citation and cancel a run using only the runbook. Record where they need help and improve that step. If no peer is available, do a clean-environment self-test and label external adoption untested. Simulated workers are not evidence of people management.

Preserve your real prior engineering experience separately from new portfolio evidence. Do not claim production scale or operational history that this local application has not demonstrated.

## 20. LinkedIn, articles and video

Capture five minutes of notes after each session: decision, prediction, observed result, trace/screenshot and limitation. Turn measured work into teaching rather than promising agent benefits in advance.

| Milestone | LinkedIn post idea | Article/video demonstration |
| --- | --- | --- |
| Discover | “Available full text is not the same as text my assistant read” | Follow one claim to a passage and an honest missing-source result |
| Investigate | “The agent wanted another search; the host said no” | Show a real budget stop and useful partial evidence |
| Coordinate | “Did three workers beat one agent?” | Compare actual quality, latency and total resource use |
| Remember and Improve | “A saved preference is not a research fact” | Save/delete a preference and inspect a new run |

Aim for one short post weekly and an article comparing the three modes at completion. A short screen recording can reuse the best failure/repair demonstration. Include sample size, model, corpus snapshot and limitations. Do not fabricate a productivity percentage or publish licensed full text as a demo attachment without permission. AI may draft; you verify and publish manually.

## 21. Completion checklist

- [ ] Topic/corpus boundaries and source permissions are recorded.
- [ ] Metadata, abstracts, stored full text and actually read passages remain distinct.
- [ ] Pilot and target corpus sizes are recorded honestly, including missing sources.
- [ ] Fixed, single-agent and coordinated modes run against the same snapshot.
- [ ] LangChain model integration, typed tools, structured report and `create_agent` are implemented and personally inspected.
- [ ] Middleware/adapters account for retries, repairs and every actual dispatch before execution.
- [ ] The controlled development experiment and framework-responsibility explanation are recorded.
- [ ] LangGraph invokes the tested LangChain workers with explicit state and shared-ledger boundaries.
- [ ] Typed tools and a real read-only MCP integration pass boundary tests.
- [ ] Shared budgets include coordinator, workers, retries and repeated context.
- [ ] Cancellation, deadline, checkpoint and race-condition drills pass.
- [ ] Worker failures produce clear partial/failed outcomes without invented findings.
- [ ] Development/held-out tasks are separated and manual audits are documented.
- [ ] The supported-claim gate and task-level core-conclusion checks are reported honestly.
- [ ] A default architecture is chosen from actual results; alternatives may remain experimental.
- [ ] Preferences are explicitly saved, inspected and deleted with tested isolation.
- [ ] Reviewed feedback produces a traceable regression without corrupting the benchmark.
- [ ] New-source transfer and clean reproduction are demonstrated.
- [ ] Interview evidence, a teaching artifact and the evaluation-skill adaptation are ready.

Carry forward tool contracts, budget ledger, cancellation/retry controls, evidence packets, run manifests and the orchestration decision. Later recommendation and forecasting work will reuse the engineering discipline while changing the model and evaluation concepts.

## 22. Copy-ready mentor prompt

```text
Act as my technical mentor and implementation partner for the Research Discovery
Assistant. Read the attached guide and use project names throughout. Do not build
the whole application autonomously.

You write code, tests and documentation. I execute important terminal commands,
Spec Kit instructions, evaluation/recovery commands and release checks. I make
requirements/trade-off decisions and inspect evidence. Do not execute these learning
commands on my behalf unless I explicitly ask. You may edit the code for the task
I have approved.

For each meaningful step follow understand → predict → execute → inspect → explain:
- Explain its purpose, new concepts and connection to earlier projects.
- Ask one concrete prediction before execution.
- Give one command or a small related group; identify terminal versus agent chat.
- Explain key arguments, expected output and failure signs.
- Wait for my result, then help me inspect and interpret it.
- Where useful, change one variable and repeat a controlled experiment.
- Ask one short understanding question and record the next exact step.
Avoid quizzes for trivial commands. Do not require me to handwrite code.

Inspect my actual earlier work before deciding what to reuse. Keep specifications,
context/task boundaries, evaluation, observability and review from the first feature.
Use my installed Spec Kit syntax. Distinguish proposed CLI commands from commands
already implemented. Protect gold labels, held-out tasks and release gates.

Let me state a hypothesis before diagnosing failures. Do not mark a skill learned
because you generated working code. Check explanation, prediction, inspection,
diagnosis and transfer. Revisit gaps and connect new learning to earlier concepts.

Build the fixed Python baseline, then the required LangChain learning sequence in
section 9, then explicit LangGraph coordination of those tested workers. Teach model
integration, typed tool schemas, create_agent, structured results and middleware
through real calls and inspected traces. Explain that LangChain agents already use
LangGraph. Before dispatch, enforce our own shared ledger, including hidden retries
and repair calls. Run the controlled development experiment and ask me to explain
framework versus application responsibilities. Do not skip these learning gates
because you generated code that works. Then introduce controlled delegation.
Keep one shared budget and compare fairly. Do not assume more agents are better.
Include explicit preference/deletion controls, interview practice and publishing
checkpoints. Do not publish automatically.

Maintain progress, skills/gaps, decisions, interview stories and content notes using
existing files where possible. At each session end record what ran, what I understood,
remaining uncertainty, evidence and the next task.

Start with the handover inventory and two earlier-concept recall questions. Ask for
repository locations if unavailable. Then guide the topic/data pilot and constitution.
Stop for my input after the first useful step; do not start application implementation
before we review the specification and first bounded task.
```

## 23. Sources and document precedence

The current cumulative curriculum and Document Extraction Workbench guide were read for continuity. This guide follows your later preference: agent-authored code, personally executed important commands and cumulative learning checks. The order remains Documentation Assistant → Document Extraction Workbench → Research Discovery Assistant → Recommendation Playground → Energy Forecasting Dashboard → AI Quality and Deployment Dashboard.

Official sources checked on 26 October 2026:

- [S1 — Spec Kit quickstart](https://github.github.io/spec-kit/quickstart.html) and [repository](https://github.com/github/spec-kit): workflow and current installation entry points. Use the integration syntax of your pinned version.
- [S2 — OpenAlex pricing/access](https://help.openalex.org/access/pricing/): metadata licensing and free daily service allowance; recheck before acquisition.
- [S3 — OpenAlex authentication](https://help.openalex.org/api/authentication/): free key and pagination requirements.
- [S4 — OpenAlex search](https://help.openalex.org/api/searching/) and [pagination](https://help.openalex.org/api/paging/): query mechanics.
- [S5 — PMC Open Access Subset](https://pmc.ncbi.nlm.nih.gov/tools/openftlist/) and [BioC API](https://www.ncbi.nlm.nih.gov/research/bionlp/APIs/BioC-PMC/): permitted acquisition and article-specific reuse conditions.
- [S6 — LangGraph workflows and agents](https://docs.langchain.com/oss/python/langgraph/workflows-agents): control-flow distinction and orchestration patterns.
- [S7 — LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence): checkpoints versus stores and durable state.
- [S8 — MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture): protocol/tool integration; application policy remains your responsibility.
- [S10 — LangChain overview](https://docs.langchain.com/oss/python/langchain/overview): model integrations and the agent abstraction.
- [S11 — LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview): lower-level orchestration and relationship to LangChain.
- [S12 — LangChain tools](https://docs.langchain.com/oss/python/langchain/tools): typed tool definitions and schemas.
- [S13 — LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/overview): execution hooks and composition inside a graph.
- [S9 — Demystifying evaluations for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents): evaluating agent outcomes and trajectories.

The corpus has not been collected and the application has not been installed during preparation of this guide. Example questions, budgets and command interfaces are design proposals; actual papers, licences, versions and results must be recorded during implementation.
