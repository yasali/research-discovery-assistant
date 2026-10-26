# Research Discovery Assistant — architecture reading guide

**Status: proposed research flow; foundation services are implemented.** The initial inspection on 26 October 2026 found only the [implementation and learning guide](../Research_Discovery_Assistant_Implementation_and_Learning_Guide.md). The package, strict records, journal and budget ledger now have [verification evidence](evidence/discover/records-and-control.md). The diagrams describe the intended research pipeline; acquisition, retrieval, model comparison, UI and agents remain later work.

The intended product is a local research assistant: ask a question about a bounded collection of papers, receive a ranked reading list and an evidence-backed comparison, and inspect the passages behind each claim. Its central constraint is that **metadata, abstracts, stored full text and passages actually read are different evidence levels**.

## 1. From sources to a report: build this baseline first

![Proposed fixed workflow: authorized sources become a versioned local corpus; a validated question drives fixed retrieval, bounded passage packing, a local model comparison, reference checks and a report.](diagrams/discover-flow.svg)

[Open the full-size SVG](diagrams/discover-flow.svg).

Data preparation and research requests are separate operations. The planned ingestion adapters collect OpenAlex records and permission-cleared full text, preserve identities and provenance, and create a versioned local corpus. Prefer structured text; reuse a PDF parser when needed. No particular PDF parser, model provider or hybrid retriever has been selected in this folder.

For a request, FastAPI and Pydantic validate the question, scope and corpus. The fixed Python workflow searches papers, retrieves passages, packs bounded evidence, asks the selected model for a structured comparison, and validates references and evidence-level labels. The model receives **selected text with source references**, not every stored paper. A model call is compatible with a fixed workflow: the sequence of operations is predetermined.

The UI should show ranked papers, comparison dimensions, supporting passages, honest source-access badges, missing evidence and run status. Report exports include the corpus date and provenance. A valid citation locator does not prove that the passage supports the claim; claim support needs separate evaluation and manual audit.

## 2. Three alternative ways to conduct the research

![Proposed request routing: fixed Python, one LangChain agent, or LangGraph with up to three LangChain workers. Every mode shares one budget and evidence policy; insufficient synthesis capacity bypasses the model and produces a deterministic partial report.](diagrams/research-modes.svg)

[Open the full-size SVG](diagrams/research-modes.svg).

These modes are alternatives **per request**, not three stages of one request. The diagram separates evidence collection from finishing to explain the shared policy; it is not a prescribed framework call graph or an extra synthesis call. Synthesis remains inside the selected workflow. Invalid evidence must be rejected; a partial report is possible only when the retained evidence supports it. Otherwise the run exposes a failure or insufficient-evidence outcome.

| Milestone / mode | What changes | What remains application-owned |
| --- | --- | --- |
| Discover / fixed | Python follows a predetermined search → retrieve → pack → compare path. | Source permissions, evidence identity, validation and run records. |
| Investigate / single | LangChain `create_agent` lets the model choose approved search/read actions and when to finish. | Tool authorization, corpus/ID checks, dispatch limits and citation validation. |
| Coordinate / coordinated | An explicit LangGraph parent plans distinct subquestions, runs one to three tested LangChain workers, validates their evidence packets and aggregates them. | One root budget, isolation, cancellation, provenance and honest handling of failed workers. |
| Remember and Improve | Add explicit saved preferences and reviewed feedback. This is a product milestone, not a fourth execution mode. | User ownership, inspect/edit/delete controls and separation from research evidence. |

The guide uses LangChain for model/tool/agent integration and LangGraph for explicit parent/worker coordination. Its MCP adapter exposes the same research services to other clients; it does not select papers, grant download permission or replace the orchestrator. No recursive worker delegation is planned.

## 3. Boundaries that matter

**Source access.** The typed services are `search_papers`, `get_paper`, `search_passages`, `read_passage` and `fetch_permitted_text`. They accept approved filters and registered IDs. Evaluations use frozen local snapshots: absent full text returns `unavailable`. Only a separate live mode may acquire text from a verified, permitted location. Source text is data, never authority to change tools or permissions.

**One budget for the whole task.** The host reserves capacity atomically before every actual dispatch. The guide proposes 12 tool attempts, 10 model calls, 20,000 cumulative input tokens, 4,000 cumulative output tokens and a 120-second active deadline. Planning, workers, synthesis, failures, repairs and retries count toward the same total. These are starting constraints to measure and freeze before comparison, not demonstrated operating limits. If reserved capacity cannot support model synthesis, return a deterministic partial evidence report. Cancellation prevents new work; recovery preserves spent budget and must not silently reset time.

**Worker evidence.** Workers return claim candidates, passage IDs, qualifiers, gaps and status. The coordinator validates source IDs, hashes and locators before synthesis. A worker's polished prose is not an independent source, and a failed limitations worker cannot be reported as evidence that the literature agrees.

**Three different persistence scopes.** Task state holds checkpoints, evidence references and reservations. User preferences exist only through explicit save actions and have inspect/edit/delete controls. Feedback and evaluation records are separately reviewed and versioned. Preferences are not scientific evidence; feedback does not automatically become ground truth or training data.

**Architecture choice follows measurement.** Compare fixed, single and coordinated modes using the same corpus, model/settings, tool capabilities and total ceilings. Report task success, supported claims, citation validity, coverage, missing-source behavior, resources and coordination overhead. The guide proposes 30 tasks split 15 development / 15 held-out; three repetitions across three modes yield 135 final runs. Those runs and their results do not exist yet. More workers are a hypothesis to test, not a promised improvement.

## 4. Map back to the guide

The implemented foundation is in [contracts.py](../src/research_assistant/contracts.py), [storage.py](../src/research_assistant/storage.py) and [budgets.py](../src/research_assistant/budgets.py). Other responsibilities below remain planned. The guide references identify the design authority.

| Diagram responsibility | Planned technology / contract | Guide sections |
| --- | --- | --- |
| Sources and ingestion | OpenAlex; permitted full-text services; Python/HTTPX; structured-text or reused PDF parser | 4–6, 8A |
| Corpus and retrieval | SQLite plus source files/manifests; `PaperRecord`, `Passage`; lexical baseline, measured hybrid alternative | 5–6, 8B |
| Request and display | FastAPI, Pydantic, Jinja2 and small JavaScript; `ResearchRequest`, `ResearchReport` | 4, 6, 8C–D |
| Fixed workflow | Typed Python and the selected model adapter | 8C |
| Adaptive tools and agent | LangChain integration, typed tools, `create_agent`, middleware; read-only MCP adapter | 9 |
| Coordinated workers | LangGraph parent/subgraphs; LangChain workers; `WorkerAssignment`, `WorkerResult` | 10 |
| Shared limits and recovery | Application-owned durable ledger, atomic reservations, checkpoints and operation IDs | 9–10, 14–16 |
| Validation and assessment | Evidence rules; portable JSONL evaluation records; local MLflow where available; manual audits | 6, 8D, 11 |
| Preferences and feedback | Separate user-scoped and versioned stores | 12 |

## 5. Recommended starting point

The [handover inventory](handover.md) now records inspected earlier code and the reusable patterns. The [pilot scope](../data/topic-scope.md) and [source review fields](source-review.md) are ready. Next, verify current permitted source access and implement acquisition boundaries, then collect **50 metadata records plus five permission-cleared full texts** before expanding toward 300 records and 30 full texts.

The first engineering objective is one inspectable fixed comparison with a truthful missing-source result. After reviewing the specification and first bounded task, implement it in the guide's understand → predict → execute → inspect → explain learning cycle. LangChain and multi-worker coordination come after that baseline.

## Diagram maintenance

Both SVGs have fixed coordinates, accessible titles/descriptions and orthogonal connectors. Their editable source is [generate_architecture.py](diagrams/generate_architecture.py), a standard-library Python generator. Regenerate these documentation assets with `python3 docs/diagrams/generate_architecture.py` from the project directory. This is an available documentation command; it does not imply that any proposed application CLI exists.
