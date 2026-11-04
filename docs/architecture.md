# Research Discovery Assistant — current architecture

Discover's fixed baseline is implemented and remains the default. Investigate implements one
bounded LangChain agent using LangGraph's agent runtime, shared research services, task-only
checkpoints and passive saved-run inspection. The explicit required-gap public factory is guarded
by a current scoped activation proof; the real proof is absent, so public single stays blocked.
T076's successful exact candidate remains a partial, semantically unreviewed historical result,
with no fresh scoped qualification or baseline/frozen-comparison acceptance inferred.

![Implemented route overview: CLI or UI input is host-validated; fixed remains default; conditional single requires the activation proof and current checks, then a host-guarded LangChain loop calls local Ollama and frozen tools until finish. Application source/citation checks precede journal and report publication.](diagrams/investigate-scoped-flow.svg)

[Open the full-size current route SVG](diagrams/investigate-scoped-flow.svg). This is a simplified
new-request view; fixed retrieval/synthesis details are below. Per-dispatch host checks also enforce
proof revocation, current scope/code/owner, source permissions and the original shared budget.
Research tool observations return to the agent; a native finish goes to application evidence
validation. Denied single admission creates no task or model/tool dispatch. The active agent uses
LangChain wrappers over ResearchTools; the separately verified private MCP adapter exposes those
same host-owned services and is not an extra acquisition route.

Availability reads only bounded proof/referenced bytes and portable records, without model assets,
database access or provisioning. Admission independently checks current qualifiers/assets and the
frozen pilot/source bytes. A 22-reference canonical proof pins scoped counter/research/synthesis/
agent producers, receipts, declarations and intents; an explicitly invoked data-only publisher
requires all actual evidence/current-source/journal checks before writing it. No request selects
trusted recipe/scope/profile/owner/budget metadata. Public ownership is local-user; diagnostic
local-agent-check roots remain isolated. Original task scope/configuration is immutable, and
recovery retains spent/unknown usage and deadline. Saved reports remain readable after revocation.
See [current readiness](investigate-scoped-readiness.md) and [distribution checks](evidence/investigate/scoped-distribution.md).

Scientific/source [acceptance](evidence/discover/acceptance.md), the fifteen-slot comparison and all
eight human learning rows remain open. Custom LangGraph parent/workers and saved preferences are
later milestones. There is no completed multi-mode quality comparison.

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
| Fixed public recipe and proof admission | `public_single.py`, `single_activation.py` |
| Scoped qualification / runtime identities | `single_readiness.py`, `readiness_epochs.py`, `runtime_readiness.py` |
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

The roadmap above is preserved as a historical planning artifact; its planned-agent labels are
not the current implementation status. The current guarded route is the first SVG on this page.
`investigate.py` uses installed create_agent with native tools and guarded middleware, while
`agent_state.py` reconstructs typed task history without serializing opaque framework objects.
Coordinate remains a later explicit parent/worker graph.

Historical diagnostic finish views and failure records keep their original meanings. The current
conditional recipe fixes the required-gap binding and 512 research / 2,048 forced-synthesis limits,
with unchanged cumulative ceilings. Scope metadata lives outside counted model/tool arguments;
absence preserves legacy profile/wire/path interpretation. The separate no-argument baseline/
frozen-T019 gate stays closed even when a candidate proof is supplied in controlled fixtures.
A successful fixture or one historical structural candidate is not actual current readiness or
source/semantic acceptance.

Task checkpoints, explicitly saved preferences and reviewed feedback have different lifecycles.
Only task state and evaluation records exist now. Preferences cannot be inferred from task text,
worker prose cannot become source evidence, and feedback cannot silently rewrite historical
reports or benchmark labels. The fixed mode remains the baseline for later controlled comparisons
under the same corpus, model, tools and root ceilings; no multi-mode quality result exists yet.

The two historical SVGs share the editable standard-library generator
[generate_architecture.py](diagrams/generate_architecture.py). Regenerate with
`python3 docs/diagrams/generate_architecture.py`. Connectors are asserted horizontal/vertical. Full
portrait previews, including bottom branches and labels, were visually inspected on 27 October
2026; square thumbnail cropping was corrected in the temporary preview canvas. See
[browser verification](evidence/discover/browser-verification.md) for the completed runtime checks.

The new route SVG uses [generate_investigate.py](diagrams/generate_investigate.py), reusing the
same standard-library drawing primitives without rewriting the historical SVGs. Regenerate with
`python3 docs/diagrams/generate_investigate.py`. Its connectors are asserted orthogonal. Full
portrait QA on 4 November 2026 uses a temporary square preview canvas to avoid Quick Look's
portrait crop; all nodes, bottom branches and narrow labels are visually inspected.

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
not run. A fixed default, framework fixture pass or read-only container pass does not refresh the
current scoped qualification, accept the original baseline/comparison or establish scientific quality.
