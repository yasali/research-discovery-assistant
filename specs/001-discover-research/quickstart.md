# Discover validation quickstart

**Current status**: Foundation, bounded metadata acquisition and frozen CLI/API/UI search are
implemented. The development sample contains 50 records, 42 abstracts and five permission-checked full texts.
Fixed comparison/control, portable provenance, evaluator tooling and reproduction checks are now
implemented. Human task/source/claim review and scientific acceptance remain open.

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

## Frozen search available now

Collect metadata, freeze the printed collection ID and index/search the printed corpus ID:

```text
research-discovery-assistant collect --config configs/topic.json --limit 50
research-discovery-assistant freeze --collection ACTUAL_COLLECTION_ID
research-discovery-assistant build-index --corpus ACTUAL_CORPUS_ID
research-discovery-assistant search --query 'evaluation reproducibility' --corpus ACTUAL_CORPUS_ID
research-discovery-assistant serve --port 8002
```

These commands are implemented; replace placeholders with actual returned IDs. Full-text import and the technical five-text audit are complete. Human source/relevance and
semantic review remain separate. `curate-pilot --manifest configs/pilot-curation.json` selects the
fifty-record pilot after its named imports are available. Inspect actual
metadata/full-text counts, licences, passage locators, source badges and relevance. A source absent
from the frozen snapshot must remain unavailable without a runtime download.

## Comparison and control available now

Start the local UI with `uv run research-discovery-assistant serve --port 8002`. Comparison
controls create recorded fixed runs. Ask a comparison question, inspect a claim's exact source passage and export its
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

Use the [complete local runbook](../../docs/runbook.md) for wheel/container checks, task CLI and
review-gated development evaluation. Current unreviewed labels cannot start a quality run.
