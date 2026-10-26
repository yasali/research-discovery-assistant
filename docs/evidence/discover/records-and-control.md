# Discover T002–T006 and CLI naming — verification

**Date**: 26 October 2026. **Executor**: coding agent under the user's request to rename and continue.

## Delivered

- Public executable/help is `research-discovery-assistant`. The short executable was removed by
  package reinstallation; active guide/spec/README examples use the requested name. The Python
  package remains `research_assistant`. Historical T001 command evidence is preserved.
- Strict frozen source, paper, passage, corpus, request, task, tool-result, claim and report records.
  Exact text hashes, typed paragraph/page locators, source/version membership, source-access labels
  and declared permission evidence are checked. Public requests cannot pick owner or ledger IDs.
- Explicit packaged Alembic revisions, owner-scoped task journal, verified raw-source/passages and
  immutable snapshot publication. Unknown schema versions are rejected without auto-migration.
- Host-owned durable reservation ledger. Attempts/retries count, repeated permit IDs are denied,
  eligible retries cannot fork, and unresolved usage remains charged across process exit/restart.
  Cancellation and original deadline block new reservations; late usage reconciliation is retained.
- Pilot topic/cutoff/configuration and review fields, with **zero real records collected/audited**.

## Actual checks

| Check | Result |
| --- | --- |
| Renamed CLI `--help` and `doctor --json` | Exit 0 using installed executable; help uses full name; doctor reports overall `not_ready`. |
| Executable paths after `uv sync --locked` | `.venv/bin/research-discovery-assistant` exists; `.venv/bin/research-assistant` absent. |
| pytest | **65 passed**, including the original diagnostic checks. |
| Ruff | All checks passed. |
| Format check | All files already formatted. |
| Strict mypy | No issues in 12 source files. |
| Migration from a clean working directory | Packaged revisions apply through `0002_reservations`; no checkout-relative path required. |

Tests were observed failing for absent record/storage/budget modules before implementation. Key
cases cover wrong source/version/parser, changed bytes, malformed hashes, permission omissions,
unavailable full text, invalid locators, false access badges, owner isolation, immutable publication
and failed cancellation replay. One explicitly demonstrates that a plausible unsupported claim can
still be schema-valid: semantic support requires external evidence review.

The last-unit race runs eight independent ledger/store callers in a thread pool; exactly one
reservation succeeds. A child interpreter reserves model capacity then calls `os._exit(23)`;
reopening the database retains the charged counters and original task deadline. Additional checks
cover counted retries, duplicate retry denial, cumulative prompt accounting, unknown-to-known usage,
idempotent reconciliation, conflicting usage rejection, expiry and within-process clock rollback.
Observed usage above the reservation is saved before signalling failure, preventing an error from
rolling back the cost record.

## Interpretation and limits

These checks validate record integrity and service behavior with clearly synthetic sources. They
do not validate licence truth, scientific claim support, real model token-count parity, source
availability or application-level model/tool middleware that has not yet been implemented.
Migration/publication touched temporary test databases only. The default application corpus/store
remain unprovisioned; doctor observes presence without opening/migrating them. Actual acquisition,
model inference, adaptive agents and human claim/source audits remain later work.

Next: T007 source-boundary tests, then permitted OpenAlex/full-text adapters and the real pilot.
