# Discover T001 — foundation verification

**Date**: 26 October 2026. **Executor**: coding agent under the user's continuation instruction.
**Scope**: package, environment, CLI help/version and read-only local diagnostics.

This preserves the original checkpoint and its then-current short command name. The user later
renamed the CLI to `research-discovery-assistant`; see the [current checkpoint](records-and-control.md).

## Implemented

- Python 3.12.14 package/distribution with `research-assistant` executable and module entry point.
- Resolved `uv.lock`, explicit build-tool pin, Ruff/format/strict-mypy/pytest configuration.
- Typed bounded TOML settings; paths resolve relative to the supplied settings file.
- Loopback-only model configuration, safe errors and unknown-field rejection.
- Read-only `doctor`: metadata/path presence; no network/process/database/directory provisioning.
- Accurate `not_ready`, `missing`, `present_unverified` and `not_checked` observations.

## Execution evidence

The initial test collection failed because `research_assistant` did not exist yet. After package
implementation, 16 checks passed. Additional configuration boundary coverage caught an accepted
port-zero endpoint; the validator was corrected, with the final check suite passing 19 cases.

| Check | Actual result |
| --- | --- |
| `uv sync --locked --python` with the existing 3.12.14 executable | Resolved 37 packages and installed the project environment successfully. |
| `uv run --locked --no-sync research-assistant --help` | Exit 0; lists only the implemented doctor command. |
| `uv run --locked --no-sync research-assistant --version` | Exit 0; reports version 0.1.0. |
| `uv run --locked --no-sync research-assistant doctor --json` | Exit 0; Python 3.12.14; missing storage/corpus; model not checked; workflows not implemented. |
| `uv run --locked --no-sync pytest -q` | **19 passed**. |
| `uv run --locked --no-sync ruff check .` | All checks passed. |
| `uv run --locked --no-sync ruff format --check .` | 40 files already formatted. |
| `uv run --locked --no-sync mypy src/research_assistant` | No issues in four source files. |
| Regenerate architecture SVGs after formatting generator | Both SVG hashes unchanged byte-for-byte. |
| `git diff --check` | No whitespace errors. |

uv-run commands used `UV_CACHE_DIR=/tmp/research-assistant-uv-check-cache` in the sandbox to avoid
protected global-cache writes. The environment synchronization used authorized cache access. The
package also imports and prints help/version from a separate clean working directory, exercised
through subprocesses using the installed interpreter.

The read-only test disables socket creation, subprocess execution, SQLite connection and directory
creation while invoking doctor. A present invalid database file remains untouched and is labelled
unverified. Invalid configuration errors do not echo a credential canary.

## Limits and next task

No paper collection, source-rights audit, parser, model inference, research comparison or scientific
evaluation ran. These results verify the package/diagnostic boundary, not research quality or learner
understanding. Design checklist markers remain reviewer-owned and unchanged; the user's instruction
authorizes proceeding with them pending. Next task is T002: strict research/source/evidence records
and rejection tests, followed by storage and the durable shared-budget ledger.
