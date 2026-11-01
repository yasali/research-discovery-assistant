# Research Discovery Assistant — current architecture

Discover's fixed baseline is implemented. The local interface searches the frozen 50-record,
five-text pilot, produces bounded cited comparisons, and preserves status, usage, recovery and
provenance. Investigate adds a bounded LangChain agent, shared direct/wrapped/private-MCP tools,
strict task checkpoints and passive single-run inspection. Public single execution remains blocked
by the recorded failed actual-agent/provider checks; fixed is the default. Actual research-quality
acceptance remains [open](evidence/discover/acceptance.md). Custom LangGraph workers and saved
preferences remain later milestones. See [local controls](evidence/investigate/controls.md) for the
mode controls. The current [software acceptance](evidence/investigate/acceptance.md) and
[convergence](evidence/investigate/convergence.md) records distinguish verified engineering from
remaining actual-agent, comparison and human evidence.

![Implemented fixed workflow: explicit registered-source ingestion creates a frozen corpus; local UI or CLI requests drive bounded retrieval, synthesis admission, evidence packing, Ollama generation, application checks and saved reports. Insufficient capacity bypasses the model.](diagrams/discover-flow.svg)

[Open the full-size current-flow SVG](diagrams/discover-flow.svg).

Explicit preparation uses HTTPX adapters for OpenAlex metadata and permitted PMC BioC XML. Rights,
identifiers, raw hashes, parser identity and normalized paragraphs are preserved before freezing a
corpus and building its SQLite FTS5 index. The current parser is structured BioC; no PDF/OCR or
embedding pipeline runs in Discover. Frozen research requests never acquire missing sources.

A question enters through the Jinja2/JavaScript UI or CLI. FastAPI/Pydantic validate public inputs;
the host assigns ownership, limits and immutable creation-time context. A fixed Python workflow
ranks at most ten papers, selects at most five and retrieves at most four passages per selection.
Search alone does not invoke a model. For synthesis, the evidence packer selects complete paragraphs
and counts the complete prompt with the pinned Qwen tokenizer and a conservative template guard.
It sends bounded text, source IDs and a structured response schema to the local Ollama/Qwen3 Instruct
adapter. It does not send every stored paper or delegate tool choice to the model.

The host reserves capacity before dispatch. Missing evidence, unavailable assets or insufficient
capacity produce a deterministic evidence-only partial result when safe. Packing, model and schema
failures use the same honest fallback; fatal source-integrity failures expose failure. Application
checks enforce source/version/hash and producing-call citation membership before publication. They
check reference integrity, not semantic support. Reports preserve comparison conditions, units,
denominators, gaps and evidence levels; human source/claim review is a separate gate.

| Responsibility | Current implementation |
| --- | --- |
| Collection, rights and safe XML | `adapters/openalex.py`, `adapters/fulltext.py`, `acquisition.py` |
| Frozen corpus and verified passages | `corpus.py`, `contracts.py`, `storage.py` |
| Separate paper/passage ranking | `retrieval.py` — literal lexical FTS5 baseline |
| UI/API/CLI | `templates/index.html`, `static/`, `api.py`, `cli.py` |
| Mode routing and passive single artifacts | `execution.py`, `single_artifacts.py` |
| Shared direct/framework/private-MCP tools | `research_tools.py`, `langchain_tools.py`, `mcp_tools.py` |
| Bounded native-tool agent and admission | `investigate.py`, `adapters/langchain_model.py`, `agent_tokens.py` |
| Producer evidence and durable agent history | `agent_evidence.py`, `agent_state.py` |
| Isolated comparison description and receipts | `agent_variants.py`, `agent_readiness.py`, `agent_capabilities.py` |
| Frozen comparison checking and one-shot scheduling | `investigate_comparison.py`; T027 cap in `workflow.py` |
| Fixed stages and evidence validation | `workflow.py`, `evidence.py` |
| Token accounting and model transport | `adapters/tokenizer.py`, `adapters/model.py`; pinned local model/profile |
| Durable host control | `budgets.py`, `storage.py`, packaged explicit migrations |
| Trace, export and review-gated scores | `tracing.py`, `export.py`, `evaluation.py` |

The durable journal retains task roots, reservations and checkpoints. Recovery preserves the
original deadline and spent/unknown usage; uncertain dispatched work is not resent. Cancellation
stops new dispatch and excludes late model findings. A cancelled/failed root without a report still
has a safe CLI/API trace; historical missing context remains explicit. Published reports and
portable bundles retain their recorded code/lock/corpus/model/schema identities. Evaluation roots
also bind development task, split, repetition and frozen taskset hashes. No trace or export read
starts work, migrates storage or downloads assets. See the [runbook](runbook.md).

![Roadmap only: fixed Python is current; a planned LangChain agent and planned LangGraph parent with LangChain workers will share application-owned corpus, model, limits and evidence controls.](diagrams/research-modes.svg)

[Open the full-size roadmap SVG](diagrams/research-modes.svg).

The diagram above preserves the original roadmap. Fixed is still the available public execution
route. Single selection and saved-run controls are implemented, with execution disabled until an
evidence-backed acceptance change resolves its gate. Internally, `investigate.py` uses installed
`create_agent` with guarded middleware, native tool calls and structured finish. `agent_state.py`
reconstructs typed public history from task-only checkpoints. `research_tools.py` owns the common
frozen services, with LangChain wrappers and a private stdio MCP boundary. Coordinate remains a
later explicit LangGraph worker topology. The roadmap is not the current agent call graph.

The internal [findings finish view](investigate-finish-schema-decision.md) keeps the native name
ModelComparison while bounding findings/gaps. `finish_schemas.py` owns its fixed schema and portable
binding; the original ModelComparison and source validators remain authoritative. Candidate-only
ToolStrategy binding verifies the exact schema/description before preserving its declared native
representation through the SDK. Counter/profile identity, qualification and experiment namespaces,
saved calls, provenance and recovery all bind the same view. Historical missing bindings mean full
schema. This diagnostic candidate is software-verified, unqualified on the actual model, and cannot
enable public single or accept the old comparison protocol.

Task checkpoints, explicitly saved preferences and reviewed feedback have different lifecycles.
Only task state and evaluation records exist now. Preferences cannot be inferred from task text,
worker prose cannot become source evidence, and feedback cannot silently rewrite historical
reports or benchmark labels. The fixed mode remains the baseline for later controlled comparisons
under the same corpus, model, tools and root ceilings; no multi-mode quality result exists yet.

Both SVGs share the editable standard-library generator
[generate_architecture.py](diagrams/generate_architecture.py). Regenerate with
`python3 docs/diagrams/generate_architecture.py`. Connectors are asserted horizontal/vertical. Full
portrait previews, including bottom branches and labels, were visually inspected on 27 October
2026; square thumbnail cropping was corrected in the temporary preview canvas. See
[browser verification](evidence/discover/browser-verification.md) for the completed runtime checks.

The guarded development comparison starts from T019's immutable five-task definition and a separate
final execution manifest. A passive CLI check authenticates the parent and exact references without
model IO or storage provisioning. Explicit execution additionally requires actual-agent acceptance,
current code/lock/settings, five compatible receipts, original source/index bytes and attributed
prediction/source/cache records. Host scheduling then alternates matched 512-cap fixed and single
baselines serially, followed by the five isolated description variants. The registry delta and
qualification namespace are per instance; baseline definitions and active receipts are unchanged.

The executor persists all fifteen slots and creation intent before each original-budget root, then
records that root before dispatch. One exclusively claimed directory per parent prevents batch
resend after a crash, even when the root link is unknown. Current inputs are rechecked before each
new root; cancellation, uncertainty, overrun or admission failure stops subsequent scheduling.
Reported/reserved consumption and unstarted slots remain visible. Claim support, audit coverage
and task success remain independent; empty precision and absent reviews are unmeasured. T020 has
not run. A fixed default, framework fixture pass or read-only container pass does not resolve the
recorded actual-agent provider failure or establish scientific quality.
