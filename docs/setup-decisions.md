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
