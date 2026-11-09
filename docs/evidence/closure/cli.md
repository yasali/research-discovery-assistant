# Guide CLI parity — software checkpoint

9 November 2026, Investigate T115. Public `mcp --corpus` now starts the existing real MCP2.3.0
stdio server under a new trusted local-user internal root with zero model calls. A separately
running SDK client initialized, discovered five tools, called get_paper, checked exact direct
payload equality and closed. Only its own root was cancelled, one tool was charged there and
no model/token/unknown charge appeared. The original fixture root retained its own one direct
charge. No model/source network was used: the registered corpus was a controlled fixture.

`run --mode coordinated` aliases Coordinate. `--task` runs only the same owned queued original
root and rejects new request fields, wrong mode/owner, active or stale roots and evaluator-bound
requests. Its closed Coordinate gate remains closed. The no-hit Fixed fixture kept the same
request, limits, creation/deadline and journal; a second attempt did no work.

99 affected Python checks passed in31.29 seconds: guide CLI15, existing MCP22, personal CLI6,
foundation and personal-contract regressions. Ruff and formatting passed (511 files); mypy passed
84 source files. Exact identities and log hashes are in cli.json. Logs are retained locally under
experiments/guide-cli/20261109-v1. Before-code failures establish the missing command; development
logs retain two fixture setup failures (unprepared cache and simulated stale producer assertion),
both corrected by preparing fixtures. Production source-integrity checks were preserved.

These are agent-run software/protocol checks, not actual-model, scientific or human acceptance.
Main source, assets, database and preview were not changed. No dependency upgrade, workflow,
acquisition, model download, push or release occurred.
