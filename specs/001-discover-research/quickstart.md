# Discover validation quickstart

**Current status**: specification/design only. Spec Kit commands below are available; application
and quality commands are proposed until their corresponding tasks are implemented. No dependency
installation, corpus collection or model run has happened here.

## Available now

Run from `/Users/Yasir.Ali/yasir_docs/research-discovery-assistant`:

```bash
specify version
specify integration status --json
.specify/scripts/bash/check-prerequisites.sh --json --paths-only
```

Expected: CLI/integration 1.1.3 and the active feature path `specs/001-discover-research`.
The helper's `BRANCH` field is a feature identifier; it does not prove a Git branch exists.

## After foundation implementation

Use the existing CPython 3.12 interpreter, a resolved committed lockfile and isolated project
environment. Exact setup commands will accompany DSC-T001 after scope review. Then:

```bash
uv run research-assistant --help
uv run research-assistant doctor
```

Expected: help and truthful readiness/version reporting, with missing store/corpus/model readiness
explicit. `doctor` must not download assets, create a corpus, migrate storage or invoke inference.

## After the pilot/retrieval tasks

Run the approved acquisition/import/index commands with actual generated IDs, then search:

```text
research-assistant collect --config configs/topic.json --limit 50
research-assistant import-text --manifest data/fulltext-manifest.json
research-assistant build-index --corpus ACTUAL_CORPUS_ID
research-assistant search --query 'evaluation reproducibility' --corpus ACTUAL_CORPUS_ID
```

These examples require future implementation and real approved configuration. Inspect actual
metadata/full-text counts, licences, passage locators, source badges and relevance. A source absent
from the frozen snapshot must remain unavailable without a runtime download.

## After the comparison/control tasks

Start the local UI with the future `uv run uvicorn research_assistant.api:app --host 127.0.0.1
--port 8002`. Ask a comparison question, inspect a claim's exact source passage and export its
provenance. Repeat with a controlled missing-methods fixture: the report must expose the gap.
Cancel a deliberately delayed run and recover a separate crashed active run without resetting
its ledger/deadline. See [contracts](contracts/interfaces.md) for outcomes and state rules.

## Required checks after implementation

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
```

Actual-model smoke must have a separate marker/command and result record. Fixture success does
not establish model quality. Record skipped checks, actual source/claim review, counts and failures.
No held-out evaluation path is included in this guide; supply it separately after freeze.
