# Research Discovery Assistant — inspected reuse inventory

Inspected 26 October 2026. The user assigned implementation of the whole guide and asked explicitly
about Spec Kit. This record distinguishes actual source inspection from historical setup notes.

| Asset | Status | Actual inspected evidence and action |
| --- | --- | --- |
| Spec Kit | available | CLI 1.1.3; initialized current Codex skills/templates/scripts; retain version. |
| Earlier repositories | available | `../docs-assistant` and `../document-extractor` both contain source and tests. Their older setup/handover notes are partly stale and are not current implementation status. |
| Lexical retrieval | adapt | `docs_assistant/retrieval.py` uses literal keyword compilation, bounded SQLite FTS ranking and source integrity checks. Preserve those patterns, add separate paper/passage ranking. |
| Citation validation | adapt | `docs_assistant/citations.py` validates request-supplied evidence membership and exact stored spans. Replace GitHub line locators with paper/version/section/page locators. |
| Local model | adapt | Existing Ollama adapters and manifest identify Qwen3 4B Instruct 2507, pinned digest/tokenizer assets and bounded calls. Recheck the research schema, tool use, cancellation and accounting. No inference has run here. |
| Parsing/provenance | adapt | Extraction project contains PDF/OCR adapters and evidence transforms. Prefer permitted structured text; reuse PDF-specific code only when necessary. |
| Transactions/persistence | adapt | Extraction `storage.py` uses explicit SQLite transactions, identity validation and journal services; adapt to tasks, immutable evidence and a shared reservation ledger. |
| Traces/evaluation | adapt | Both projects contain domain-specific evaluation/trace modules; preserve portable records and add research-specific scorers. Do not copy extraction accuracy as a research metric. |
| UI/API | adapt | Existing FastAPI/Jinja2/plain-JavaScript pattern and dependency families; create research-specific source panels/status controls. |
| General evaluation skill | missing in inspected inventory | No dedicated cross-project evaluation skill located in the inspected skill lists. The guide's transfer exercise remains a later task. |
| Research corpus/labels | missing | No papers, permission records or task labels have been collected for this project. |
| LangChain/LangGraph/MCP | missing from inspected prior Python environment | Their imports are absent in the extraction environment. Add compatible locked dependencies at their milestones; do not claim inherited working integration. |

## Current project state

Spec Kit is initialized and Discover is the active specification. The user ratified constitution
v1.0.0 and approved all pending drafts on 26 October 2026. Foundation, source adapters and frozen
search services now pass 104 deterministic checks. Fifty live metadata records (42 abstracts,
one licensed full text) are cached and searchable through the CLI/API/UI. Source/semantic review,
model qualification and release remain separate. No model call or scientific evaluation has run.

Git initially discovered `/Users/Yasir.Ali` as an ancestor repository. The user subsequently supplied
a project-local repository and moved the documents into it on 26 October 2026. Its root is now
`/Users/Yasir.Ali/yasir_docs/research-discovery-assistant`, with initial commit `f44f303`.
The user authorized committing the prepared changes. The hidden `.agents` and `.specify` directories
were restored byte-for-byte from the prior `research-discovery-assistant__` folder; integration
integrity and documentation links passed. Spec Kit resolves the active feature independently of Git.

## Next bounded task

Inspect the [pilot import evidence](evidence/discover/pilot-import.md). T008's 50-record metadata
pilot is complete. T009's import service works; four more licensed texts are needed. A second
BioC import stopped on rate limit. Complete that pilot before model tuning. The [source review](source-review.md) distinguishes actual data from remaining audits.
