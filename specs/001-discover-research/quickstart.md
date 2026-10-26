# Discover validation quickstart

**Current status**: T001–T006 foundation services are implemented. Spec Kit, CLI help/version/doctor
and quality commands below are available. Research, acquisition and HTTP interfaces remain proposed until their
tasks are implemented. No corpus collection or model run has happened here.

## Available now

Run from `/Users/Yasir.Ali/yasir_docs/research-discovery-assistant`:

```bash
specify version
specify integration status --json
.specify/scripts/bash/check-prerequisites.sh --json --paths-only
```

Expected: CLI/integration 1.1.3 and the active feature path `specs/001-discover-research`.
The helper's `BRANCH` field is a feature identifier; it does not prove a Git branch exists.

## Foundation commands available now

The project selects existing CPython 3.12.14 and has a resolved lockfile. Synchronize its environment:

```bash
uv sync --locked
uv run research-discovery-assistant --help
uv run research-discovery-assistant doctor
```

Expected: help and truthful readiness/version reporting, with missing store/corpus/model readiness
explicit. `doctor` must not download assets, create a corpus, migrate storage or invoke inference.

## After the pilot/retrieval tasks

Run the approved acquisition/import/index commands with actual generated IDs, then search:

```text
research-discovery-assistant collect --config configs/topic.json --limit 50
research-discovery-assistant import-text --manifest data/fulltext-manifest.json
research-discovery-assistant build-index --corpus ACTUAL_CORPUS_ID
research-discovery-assistant search --query 'evaluation reproducibility' --corpus ACTUAL_CORPUS_ID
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

## Software checks available now

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/research_assistant
uv run pytest -q
```

Actual-model smoke must have a separate marker/command and result record. Fixture success does
not establish model quality. Record skipped checks, actual source/claim review, counts and failures.
No held-out evaluation path is included in this guide; supply it separately after freeze.
