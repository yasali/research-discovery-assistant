# Research Discovery Assistant — setup decisions

## Observed on 26 October 2026

- Project directory: `/Users/Yasir.Ali/yasir_docs/research-discovery-assistant`.
- Spec Kit CLI: 1.1.3, already installed. Its own Python is 3.14.7; this does not choose app Python.
- uv: 0.12.5. Existing managed CPython 3.12.14 is available; no new interpreter is needed.
- Existing model candidate: Ollama `qwen3:4b-instruct-2507-q4_K_M`, digest
  `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
  The extraction configuration records runtime 0.40.11; current service readiness was not tested.
- Prior environments contain FastAPI/Pydantic/HTTPX/Jinja2/pytest; inspected imports did not find
  LangChain, LangGraph, MCP or defusedxml. This project's dependencies are not yet installed.
- No new model/provider/corpus choice is inferred from the existence of earlier adapters.

## Spec Kit initialization

Executed the installed CLI with `--here --force --non-interactive --integration codex
--integration-options="--skills" --script sh`, after checking that `.specify` and `.agents` did not
exist and that current content consisted of the guide and architecture documentation. `--force`
accepted merging into that inspected nonempty directory; no application code was present to replace.
The sandbox initially denied creating protected `.agents`; the same authorized setup command
completed through the escalation mechanism. No upgrade or external integration was installed.

The current project has ten installed Spec Kit skills, shared templates and shell helpers. Active
feature state is `.specify/feature.json`, pointing to `specs/001-discover-research`. No extension
hooks were present during this setup. No project-local Git repository or branch was created.

## Proposed choices for review

Keep the guide's local deployment, Python 3.12, uv lockfile and default ML reproducibility topic.
Start with lexical retrieval, the 50-record/five-text pilot and fixed comparison. Requalify the
existing Ollama model rather than downloading or selecting a new model without evidence.
Keep live acquisition separate from frozen evaluation. Proposed task resource limits remain
12 tools, 10 model calls, 20,000 input/4,000 output tokens and 120 seconds; local feasibility has
not been measured for research workloads.

## Repository move and setup restoration — 26 October 2026

The user supplied the project repository and moved the visible project files into it, then asked
for a commit. Git now resolves the project directory as its own root, with initial commit `f44f303`.
The previous folder `research-discovery-assistant__` retained the hidden Spec Kit directories.
Restored `.agents` and `.specify` without replacing the moved documents or the new repository's Git
metadata. All 31 restored files match their prior bytes. Integration status is `ok`, with zero
missing/modified managed files, and the active feature/document links resolve correctly.

Keep `.specify/feature.json` as ignored per-checkout state, as the installed CLI's `.gitignore`
requires. Commit the reusable skills, shared infrastructure, constitution and feature documents.
This repository move and commit request do not imply approval of the pending design checklist.

## T001 — package foundation

The user said “alright continue” after the implementation/review package and repository commit.
Recorded this as authorization to proceed; reviewer-owned checklist markers and formal constitution
adoption remain pending rather than being silently marked passed.

Created `.venv` with existing CPython 3.12.14 using uv 0.12.5. `uv.lock` now records the resolved
environment. Key runtime versions are FastAPI 0.162.0, Pydantic 2.14.1, HTTPX 0.28.1, Jinja2 3.1.6,
SQLAlchemy 2.1.6, Alembic 1.20.1, defusedxml 0.7.1 and Uvicorn 0.54.0. Development versions include
pytest 9.1.1, pytest-asyncio 1.4.1, Ruff 0.17.2 and mypy 2.4.0. The package build tool is pinned to
setuptools 84.2.0. Sibling environments and Spec Kit were not upgraded.

The agent executed package/CLI/diagnostic tests and quality checks. uv synchronization used the
authorized cache-access escalation; subsequent `uv run --locked --no-sync` checks used
`UV_CACHE_DIR=/tmp/research-assistant-uv-check-cache` to avoid protected global-cache writes in the
sandbox. This is a tool-runner setting; it is not a special application runtime requirement.
No model/source acquisition, inference, database migration or corpus creation was executed.

## Naming and T002–T006 continuation

The user requested the full public CLI name. Changed the entry point, parser/help and active guide/
specification examples to `research-discovery-assistant`; the Python package stays `research_assistant`.
Reinstalled from the unchanged dependency lock: the new executable exists and the old executable is
removed. Original T001 command evidence is retained as history rather than rewritten.

Implemented strict records and owner-scoped SQLite services with packaged immutable Alembic
revisions `0001_records` and `0002_reservations`. Migration is explicit; constructor/read/doctor
paths do not provision storage. Packaged revisions work independently of the caller's directory.
The raw-source reader is host-supplied and checks registered original bytes; download/parse adapters
and their source permission enforcement arrive later.

The ledger uses `BEGIN IMMEDIATE` for atomic reserve/reconcile transactions. Each actual attempt
needs a fresh operation ID; eligible retries consume a second reservation and cannot fork. Known
usage replaces the corresponding reserve, while unknown counters remain conservatively charged.
Absolute task deadlines survive restart; monotonic elapsed time protects within-process expiry.
Observed overruns are persisted before an error and stop further active work. Token reservations
do not constitute a measured tokenizer/backend parity claim.

The agent ran 65 passing deterministic tests, including an eight-caller race and a real child process
exiting after reservation. Ruff, formatting and strict mypy passed. Migration/source publication
ran only against temporary synthetic test databases. Pilot scope/configuration/review fields are
ready; real collection, licence audit and model inference remain unperformed.

## Document ratification — 26 October 2026

The user explicitly approved the constitution and all other draft documents waiting for approval
and instructed implementation to continue. Recorded constitution v1.0.0 as ratified, the Discover
specification/plan/supporting drafts as approved, and the reviewer-owned design checklist as
approved through this blanket instruction. This supersedes earlier pending-approval notes above.
No source audit, scientific acceptance, release, push or learner assessment is implied.
